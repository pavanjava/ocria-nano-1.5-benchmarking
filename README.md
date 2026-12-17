# OCRia-nano-1.5 on OmniDocBench v1.6

End-to-end OCR benchmark of LlamaIndex's OCRia-nano model (version 1.5), run through LiteParse on a laptop CPU and scored with the official OmniDocBench evaluator.

Author: Pavan Kumar Mantha

This is an independent run. The model is by LlamaIndex, which has not endorsed or reviewed these results. CDM (formula scoring) was not run, so there is no official Overall score.

## 1. Goal and scope

- Question: how well does a small (about 32M parameter) CPU-only OCR pipeline do on full-page document parsing, and how fast is it on a laptop?
- Dataset: OmniDocBench v1.6 only, all 1,651 pages. IAM was considered and dropped.
- Mode: end-to-end (page image in, Markdown out), not element-level.
- Model: OCRia-nano only. No baseline model was run.
- Output: a blog-style public report (dashboard, HTML and PDF).

## 2. Environment

| Item | Value |
|---|---|
| Machine | MacBook Pro 14-inch (2021), Apple M1 Pro, 10 cores (8 performance, 2 efficiency), 16 GB RAM |
| OS | macOS 27.2.1, CPU only |
| Parser | LiteParse 2.23.4 |
| Model | OCRia-nano 1.5.0 (line detector, script router, 4 recognizers, LayoutNet), ONNX Runtime 1.31.1 |
| Python (parse run) | 3.14.10 |
| Evaluator | OmniDocBench at commit ae0617a6d15daadc7f80ccb26dfee7f25503bca3, in a separate Python 3.10.17 virtual environment |
| Dataset revision | aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec |

The hardware line deliberately leaves out the serial number, hardware UUID and provisioning UDID.

## 3. Project layout

The project folder is ocr-nano-1.5-benchmarking.

- data/OmniDocBench/ holds the dataset: images, OmniDocBench.json and with_mask.json.
- outputs/full_default/markdown/ holds one Markdown file per page (1,651 files).
- outputs/full_default/timings.csv holds the per-page timing log.
- outputs/full_default/summary.json holds the run summary.
- outputs/full_default/scores/ is where the evaluator result files were to be copied (from evaluator/result/, the markdown_quick_match files).
- evaluator/ is the pinned evaluator clone. It contains the real config ocria_nocdm.yaml, made from the demo config with CDM removed.
- omnidocbench_parse.py is the parsing script.

## 4. Process

### Step 1. Install the model and dataset

1. Pull the model with LiteParse's models command (the model name is ocria-nano). A first attempt failed with "ocria-nano models not found" until the model was pulled.
2. Download the dataset from the Hugging Face dataset opendatalab/OmniDocBench into data/OmniDocBench. A first attempt failed with a missing images folder because the dataset had not been downloaded yet.
3. Record the dataset revision hash from the Hugging Face cache metadata file next to OmniDocBench.json.

### Step 2. Parse all pages and time each one

The parsing script is class-based. It builds a LiteParse parser with the ocria-nano OCR backend and Markdown output, runs a 5-page warm-up that is excluded from the timings, then parses every page image. For each page it writes a Markdown file named after the image and appends a row to timings.csv (image, seconds, characters, status, error). At the end it writes summary.json.

Command-line options: images folder, output folder, run name, workers, warm-up count (default 5), a page limit for trials, and a resume flag.

Parsing was done first and scoring afterwards, so the two never compete for the laptop's CPU and memory.

Trial runs on 20 pages (worker counts 1 and 10, plus a CPU check) showed no speed difference between worker settings, about 0.67 s per page in each. The worker setting counts concurrent OCR workers and does not cap threads, and the model itself uses about two cores on average. The full run therefore used default threading and is described as "default settings (about two cores)", never as single-thread.

LiteParse converts image inputs to PDF and renders them at its default 250 DPI. The pages are therefore re-rendered, not fed to the model at their original resolution.

### Step 3. Scoring with the official evaluator

1. Clone the evaluator and pin it to the commit above. Install it natively in its own virtual environment. Docker was tried and dropped because the image was too heavy.
2. Make the real config by copying the demo config and removing CDM. Ground truth points at OmniDocBench.json, predictions at outputs/full_default/markdown, matching method quick_match, 4 workers.
3. Run the evaluator demo first to confirm the environment works (18 pages, CDM off).
4. Check the prediction folder holds 1,651 files. The evaluator matches a page by taking the image name minus its last four characters and adding .md. A missing prediction file is scored as an empty page without any warning, so the file count matters.
5. Run the real scoring. Matching took 33 min 20 s, then table TEDS took 8 min 03 s over 665 tables. There were 0 page timeouts, 0 TEDS timeouts and 0 errors.

The evaluator converts Markdown pipe tables to HTML itself, so no conversion step was needed. The parse output contained 218 pipe tables and 306 HTML tables.

### Step 4. Reporting

Results were published as a Dashboard artifact in Claude, then as standalone HTML and PDF reports in a dark developer-benchmark style using Google Fonts (Inter and JetBrains Mono). All numbers in the reports come from the evaluator log and from timings.csv and summary.json.

## 5. Results

### Accuracy (page-level, official evaluator)

| Metric | Value | Pages |
|---|---|---|
| Text edit distance | 0.19611 (about 80.4% accuracy) | 1,557 |
| Table TEDS | 61.09 | 458 |
| Table TEDS, structure only | 68.10 | 458 |
| Reading-order edit distance | 0.27502 | 1,638 |
| Display-formula edit distance | 0.8155 | 313 |

Edit distances: lower is better. Per-table (sample-level) TEDS over 665 tables is 0.551, lower than the per-page figure. The per-page figure is the one reported.

The text and table average, (80.39 + 61.09) / 2, is about 70.7. It is not the official Overall, because CDM was not run.

### Text accuracy by document type (100 x (1 - edit distance))

| Document type | Text accuracy |
|---|---|
| research report | 90.0 |
| PPT2PDF | 89.1 |
| magazine | 86.8 |
| academic literature | 85.0 |
| book | 83.5 |
| colorful textbook | 78.6 |
| exam paper | 76.9 |
| newspaper | 69.2 |
| note | 56.9 |
| handwriting | 38.8 |
| historical document | 1.6 |

### Table TEDS by document type

research report 71.3, book 70.6, academic literature 69.9, PPT2PDF 69.2, colorful textbook 60.6, magazine 37.9, newspaper 35.5, exam paper 34.4, note 28.4.

### Subsets

| Subset | Text accuracy | TEDS | TEDS structure | Reading-order ED | Formula ED |
|---|---|---|---|---|---|
| v1.5 | 80.9 | 60.1 | 66.9 | 0.256 | 0.798 |
| equation_hard | 70.0 | 65.7 | 80.0 | 0.401 | 0.854 |
| layout_hard | 76.4 | 46.2 | 51.3 | 0.232 | 0.796 |
| table_hard | 91.8 | 65.8 | 73.7 | 0.456 | 0.964 |

### Speed (full run, default settings, M1 Pro CPU)

- 1,651 of 1,651 pages parsed, 0 failures, 7 empty outputs.
- Wall time 1,831 s (30.5 min), 0.90 pages per second.
- Per page: mean 1.109 s, median 0.892 s, 95th percentile 2.957 s, minimum 0.336 s, maximum 7.257 s.
- Newspapers are slowest (about 2.68 s per page over 151 pages). PowerPoint-style pages average about 0.71 s. Time correlates with output length (0.82).
- The 20-page trial figure (0.667 s) is not representative of the full set.

## 6. Limitations

- CDM was not run (ImageMagick, TeX Live and CJK fonts were not installed), so there is no formula CDM and no official Overall score. It can be run later on a Linux machine, or with the evaluator's Docker image, on the same saved outputs.
- OCRia-nano cannot read formulas on scanned pages. The formula edit distance of about 0.8 reflects that.
- Speed is one run on one laptop with default threading. There were no repeat runs and no thread-capped runs, and thermal drift was not checked.
- Two newspaper pages hit the evaluator's 300 s quick-match timeout and used its chunked fallback: newspaper_0b1bb8d03b4287eb95f67b68c2cf9f92_1.jpg and newspaper_Chicago Tribune_0801@magazinesclubnew_page_015.png.
- Seven pages produced empty output and a few more were near-empty. They were not inspected against the ground truth.
- Pages are re-rendered at 250 DPI by LiteParse, which may differ from how other tools feed the model.
- No vendor-reported numbers are reproduced or compared here.

## 7. Licence and attribution

OCRia-nano is released by LlamaIndex under its own model licence, based on AI Pubs Open RAIL-M (modified). When last read, the licence listed evaluating or benchmarking the model and publishing the results as a permitted research purpose. It requires crediting LlamaIndex, linking the original model, including the licence, and not implying endorsement. Commercial use is restricted above a revenue or funding threshold, and a competing-service restriction applies regardless of size.

That reading was of the main page of the llamaindex/OCRia-nano repository. It was not confirmed that the 1.5 weights carry an identical licence file, so check the LICENSE file in the model repository before relying on this.

Benchmark: OmniDocBench by OpenDataLab.

## 8. Deliverables

- Dashboard: OCRia-nano-1.5 on OmniDocBench v1.6.
- OCRia-nano-OmniDocBench-v1.6-report.html and OCRia-nano-OmniDocBench-v1.6-report.pdf: the dark-theme reports.
- Data files: metrics, by_source, subsets, run and timings CSVs.