import argparse
import csv
import json
import platform
import statistics
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from liteparse import LiteParse


@dataclass
class RunConfig:
    images_dir: Path
    output_dir: Path
    run_name: str
    num_workers: int
    warmup: int
    limit: int | None
    resume: bool

    @property
    def run_dir(self) -> Path:
        return self.output_dir / self.run_name

    @property
    def markdown_dir(self) -> Path:
        return self.run_dir / "markdown"

    @property
    def timings_path(self) -> Path:
        return self.run_dir / "timings.csv"

    @property
    def summary_path(self) -> Path:
        return self.run_dir / "summary.json"


@dataclass
class PageRecord:
    image: str
    seconds: float
    chars: int
    status: str
    error: str


class TimingLog:
    FIELDS = ["image", "seconds", "chars", "status", "error"]

    def __init__(self, path: Path):
        self.path = path

    def load(self) -> list[PageRecord]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as f:
            return [
                PageRecord(r["image"], float(r["seconds"]), int(r["chars"]), r["status"], r["error"])
                for r in csv.DictReader(f)
            ]

    def append(self, record: PageRecord):
        new_file = not self.path.exists()
        with self.path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self.FIELDS)
            if new_file:
                writer.writeheader()
            writer.writerow(asdict(record))


class OmniDocBenchParser:
    EXTENSIONS = {".jpg", ".jpeg", ".png"}

    def __init__(self, config: RunConfig):
        self.config = config
        self.log = TimingLog(config.timings_path)
        self.parser = LiteParse(
            ocr_backend="ocria-nano",
            output_format="markdown",
            num_workers=config.num_workers,
            quiet=True,
        )

    def discover(self) -> list[Path]:
        images = sorted(
            p for p in self.config.images_dir.iterdir() if p.suffix.lower() in self.EXTENSIONS
        )
        return images[: self.config.limit] if self.config.limit else images

    def warm_up(self, images: list[Path]):
        for image in images[: self.config.warmup]:
            self.parser.parse(str(image))

    def parse_one(self, image: Path) -> PageRecord:
        start = time.perf_counter()
        try:
            text = self.parser.parse(str(image)).text or ""
            elapsed = time.perf_counter() - start
            status, error = "ok", ""
        except Exception as exc:
            elapsed = time.perf_counter() - start
            text, status, error = "", "error", repr(exc)
        (self.config.markdown_dir / f"{image.stem}.md").write_text(text, encoding="utf-8")
        return PageRecord(image.name, round(elapsed, 6), len(text), status, error)

    def summarize(self, started_at: str, wall_seconds: float):
        records = self.log.load()
        ok = [r.seconds for r in records if r.status == "ok"]
        summary = {
            "run_name": self.config.run_name,
            "started_at_utc": started_at,
            "session_wall_seconds": round(wall_seconds, 3),
            "num_workers": self.config.num_workers,
            "warmup_pages": self.config.warmup,
            "pages_total": len(records),
            "pages_ok": len(ok),
            "pages_failed": len(records) - len(ok),
            "empty_outputs": sum(1 for r in records if r.status == "ok" and r.chars == 0),
            "seconds_sum": round(sum(ok), 3),
            "seconds_mean": round(statistics.mean(ok), 6) if ok else None,
            "seconds_median": round(statistics.median(ok), 6) if ok else None,
            "seconds_p95": round(statistics.quantiles(ok, n=20)[18], 6) if len(ok) >= 20 else None,
            "seconds_min": min(ok) if ok else None,
            "seconds_max": max(ok) if ok else None,
            "pages_per_second": round(len(ok) / sum(ok), 4) if ok else None,
            "liteparse_version": version("liteparse"),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        }
        self.config.summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary

    def run(self):
        self.config.markdown_dir.mkdir(parents=True, exist_ok=True)
        if self.config.timings_path.exists() and not self.config.resume:
            raise SystemExit(f"{self.config.timings_path} exists; use --resume or a new --run-name")

        images = self.discover()
        done = {r.image for r in self.log.load()}
        pending = [p for p in images if p.name not in done]
        print(f"{len(images)} images, {len(done)} already done, {len(pending)} to parse")

        started_at = datetime.now(timezone.utc).isoformat()
        self.warm_up(images)

        wall_start = time.perf_counter()
        for index, image in enumerate(pending, 1):
            record = self.parse_one(image)
            self.log.append(record)
            print(f"[{index}/{len(pending)}] {record.image} {record.seconds:.3f}s {record.status}")

        summary = self.summarize(started_at, time.perf_counter() - wall_start)
        print(json.dumps(summary, indent=2))


class Cli:
    @staticmethod
    def config() -> RunConfig:
        ap = argparse.ArgumentParser()
        ap.add_argument("--images", type=Path, required=True)
        ap.add_argument("--out", type=Path, required=True)
        ap.add_argument("--run-name", required=True)
        ap.add_argument("--workers", type=int, required=True)
        ap.add_argument("--warmup", type=int, default=5)
        ap.add_argument("--limit", type=int, default=None)
        ap.add_argument("--resume", action="store_true")
        a = ap.parse_args()
        return RunConfig(a.images, a.out, a.run_name, a.workers, a.warmup, a.limit, a.resume)


if __name__ == "__main__":
    OmniDocBenchParser(Cli.config()).run()