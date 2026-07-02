"""CLI entry point: run the full sourcing -> OCR -> parse -> search pipeline.

Usage:
    python -m msce_ocr_pipeline.main                 # search + download + process
    python -m msce_ocr_pipeline.main --pdf FILE.pdf   # skip sourcing, process a local PDF
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

from .config import OUTPUT_DIR, TARGET
from .ocr_pipeline import ocr_pdf
from .parser import build_dataframe
from .scraper import download_document, find_candidate_documents
from .search import locate_target_student

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def process_pdf(pdf_path: Path) -> pd.DataFrame:
    logger.info("Running OCR pipeline on %s", pdf_path)
    page_texts = ocr_pdf(pdf_path)
    df = build_dataframe(page_texts)
    logger.info("Parsed %d row(s) from %s", len(df), pdf_path.name)
    return df


def run(pdf_override: Path | None) -> int:
    all_rows = pd.DataFrame()

    if pdf_override:
        all_rows = process_pdf(pdf_override)
    else:
        candidates = find_candidate_documents(TARGET)
        if not candidates:
            print(
                "No candidate documents found via automated search.\n"
                "See scraper.py docstring / README.md for manual next steps "
                "(Scribd search, RTI request to MSCE Pune)."
            )
            return 1

        for doc in candidates:
            print(f"Candidate: {doc.title} ({doc.url})")
            local_path = download_document(doc)
            if local_path:
                all_rows = pd.concat([all_rows, process_pdf(local_path)], ignore_index=True)

    if all_rows.empty:
        print("No rows parsed from any source document.")
        return 1

    full_output = OUTPUT_DIR / "full_merit_list.csv"
    all_rows.to_csv(full_output, index=False)
    logger.info("Wrote full parsed table to %s", full_output)

    result = locate_target_student(all_rows, TARGET)
    if result.empty:
        print(
            f"No match found for {TARGET.school_name} / {TARGET.taluka} / "
            f"district rank {TARGET.target_rank} in the parsed data. "
            "Inspect data/output/full_merit_list.csv and adjust the fuzzy-"
            "match thresholds in search.py or the ROW_PATTERN in parser.py."
        )
        return 1

    result_output = OUTPUT_DIR / "target_student_match.csv"
    result.to_csv(result_output, index=False)
    print("\nMatch found:")
    print(result.to_string(index=False))
    print(f"\nSaved to {result_output}")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, help="Process a single local PDF instead of scraping.")
    args = parser.parse_args()
    sys.exit(run(args.pdf))


if __name__ == "__main__":
    main()
