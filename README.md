# MSCE Merit List OCR Pipeline

Automated pipeline to locate, OCR, and search archived Maharashtra State
Council of Examinations (MSCE) Pre-Secondary Scholarship Examination (Class 7)
merit lists — built for the 2014 exam / 2015 result cycle, Pune district,
Haveli taluka, rural region, targeting Mahatma Gandhi Vidyalaya.

## Pipeline stages

1. **`scraper.py`** — sources candidate PDFs from Internet Archive's public
   search API and the official MSCE domain.
2. **`ocr_pipeline.py`** — rasterizes each PDF page with PyMuPDF (high DPI),
   preprocesses with OpenCV (deskew, denoise, binarize), and runs Tesseract.
3. **`parser.py`** — reconstructs OCR text into a pandas DataFrame with
   columns `[Sr No, Seat Number, Candidate Name, School Name, Taluka,
   Total Marks, District Rank, State Rank]`.
4. **`name_correction.py`** — rule-based + fuzzy correction for OCR errors
   in Indian names and school names.
5. **`search.py`** — filters to Taluka == Haveli / School contains
   "Mahatma Gandhi", then finds District Rank == 2, falling back to the
   second-highest Total Marks in that partition.
6. **`main.py`** — CLI orchestrator tying the above together.

## Setup

```bash
pip install -r requirements.txt

# System dependency: the Tesseract binary itself (not just pytesseract).
# Debian/Ubuntu:
sudo apt-get install tesseract-ocr tesseract-ocr-mar   # 'mar' = Marathi language pack
# macOS:
brew install tesseract tesseract-lang
```

## Usage

```bash
# Full pipeline: search -> download -> OCR -> parse -> search
python -m msce_ocr_pipeline.main

# Skip sourcing and process a PDF you already have (e.g. downloaded
# manually from Scribd or a school office scan):
python -m msce_ocr_pipeline.main --pdf path/to/merit_list.pdf
```

Output:
- `data/output/full_merit_list.csv` — every row parsed from every processed document.
- `data/output/target_student_match.csv` — the isolated match, if found.

## Important limitations — read before relying on this

**Automated sourcing may legitimately find nothing.** Pre-2016 MSCE
scholarship-exam merit lists were largely distributed as physical notice-
board postings and newspaper supplements; very few were ever digitized into
a crawlable public archive. `scraper.py` only queries sources with a
legitimate public API (Internet Archive) — it deliberately does **not**
scrape Scribd or similar sites, since bulk/automated scraping there violates
their terms of service. If you find a promising document on Scribd or a
blog manually, download it by hand and pass it to `--pdf`.

**If nothing turns up online, the reliable path is official, not
technical.** For a specific individual record like this, two channels are
far more likely to succeed than web scraping:

1. **RTI (Right to Information) request to MSCE Pune** — cite the exam
   name, year, seat/registration number if known, district, and taluka.
   MSCE is required to maintain and produce these records.
2. **Direct request to the school** (Mahatma Gandhi Vidyalaya) — schools
   typically retain scholarship-exam result circulars in their own records
   even when MSCE's public copies have gone offline.

## OCR text correction for Indian names — how it works and how to extend it

Scanned tabular ledgers produce fairly predictable OCR failure modes.
`name_correction.py` handles them in two layers:

1. **Rule-based substitution** (`CHAR_SUBSTITUTIONS`, `WORD_CORRECTIONS`):
   fixed find/replace for glyphs Tesseract confuses in this kind of scan
   (`0`↔`O`, `1`↔`I`, `rn`↔`m`, `Vidyaiaya`→`Vidyalaya`, `Havell`→`Haveli`,
   etc). These are applied only within alphabetic tokens so numeric columns
   (marks, ranks, seat numbers) are never touched.
2. **Fuzzy matching** (`fuzzy_match_name`, `fuzzy_contains`, via
   `rapidfuzz`): for names/schools that don't match a hand-coded rule,
   fuzzy comparison against a reference list catches near-misses. Good
   reference lists for this dataset:
   - The deduplicated set of names already parsed from *other pages of the
     same document* (a name is far more likely to be a repeat with a typo
     than a genuinely new spelling).
   - A school's admission register or a prior year's merit list, if
     available.
   - A curated list of common Marathi/Indian given names and surnames for
     the region, if you have one.

To extend correction quality for a new batch of scans:
1. Run the pipeline once and inspect `data/output/full_merit_list.csv` for
   garbled entries.
2. Add the specific misread you see to `WORD_CORRECTIONS` (exact strings)
   or `CHAR_SUBSTITUTIONS` (general glyph confusions).
3. If corruption is severe/inconsistent rather than a fixed substitution,
   rely on `fuzzy_match_name` against a reference list instead of trying to
   enumerate every variant by hand.
4. Re-run and diff the output.

If parsed row counts look low relative to visible rows in the source scan,
the issue is usually `ROW_PATTERN` in `parser.py` not matching the actual
column layout OCR produced — print the raw `page_texts` from
`ocr_pipeline.ocr_pdf()` for one page and adjust the regex to match what
Tesseract actually emitted (column spacing varies by print era and scan
quality).
