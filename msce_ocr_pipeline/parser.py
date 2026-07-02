"""Tabular data parsing: raw OCR text -> a clean pandas DataFrame.

Merit-list ledgers are printed as fixed-width columns:
  Sr No | Seat Number | Candidate Name | School Name | Taluka | Total Marks | District Rank | State Rank

OCR of such a table rarely preserves true column boundaries -- whitespace
runs collapse unpredictably. The parser below is anchored on the two most
reliable tokens in each row (Sr No and Total Marks are always digits, in
known positions relative to each other) and treats everything between them
positionally, which is far more robust than assuming a fixed number of
whitespace-delimited fields.
"""

from __future__ import annotations

import logging
import re

import pandas as pd

from .config import TABLE_COLUMNS
from .name_correction import clean_ocr_text

logger = logging.getLogger(__name__)

# Sr.No  SeatNo(6+ digits)  Name...  School...  Taluka  Marks  DistRank  StateRank
ROW_PATTERN = re.compile(
    r"""^\s*
    (?P<sr_no>\d{1,4})\s+
    (?P<seat_no>[A-Z0-9]{4,12})\s+
    (?P<rest>.+?)\s+
    (?P<marks>\d{2,3})\s+
    (?P<dist_rank>\d{1,4})\s+
    (?P<state_rank>\d{1,5})
    \s*$""",
    re.VERBOSE,
)


def parse_row(line: str) -> dict | None:
    """Parse a single OCR'd line into a row dict, or None if it doesn't match."""
    match = ROW_PATTERN.match(line.strip())
    if not match:
        return None

    # Split on raw (uncleaned) text first: clean_ocr_text collapses the
    # multi-space runs that mark column boundaries, so it must run per-field
    # *after* splitting, not on the whole span beforehand.
    name, school, taluka = _split_name_school_taluka(match.group("rest"))
    name, school, taluka = clean_ocr_text(name), clean_ocr_text(school), clean_ocr_text(taluka)

    return {
        "Sr No": int(match.group("sr_no")),
        "Seat Number": match.group("seat_no"),
        "Candidate Name": name,
        "School Name": school,
        "Taluka": taluka,
        "Total Marks": int(match.group("marks")),
        "District Rank": int(match.group("dist_rank")),
        "State Rank": int(match.group("state_rank")),
    }


def _split_name_school_taluka(rest: str) -> tuple[str, str, str]:
    """Best-effort split of the free-text middle span into name/school/taluka.

    The middle span has no reliable delimiter after OCR, so this splits on
    2+ consecutive spaces (surviving column gaps) and falls back to treating
    the last token as the taluka, the second-to-last chunk as the school.
    """
    parts = [p.strip() for p in re.split(r"\s{2,}", rest) if p.strip()]
    if len(parts) >= 3:
        return parts[0], parts[1], parts[-1]
    if len(parts) == 2:
        return parts[0], parts[1], ""
    return rest, "", ""


def build_dataframe(page_texts: list[str]) -> pd.DataFrame:
    """Parse OCR text from all pages of a document into one DataFrame."""
    rows = []
    unparsed = 0
    for page_text in page_texts:
        for line in page_text.splitlines():
            if not line.strip():
                continue
            row = parse_row(line)
            if row:
                rows.append(row)
            else:
                unparsed += 1

    if unparsed:
        logger.warning(
            "%d line(s) did not match the expected row layout and were "
            "skipped -- inspect ROW_PATTERN in parser.py against the raw "
            "OCR output if this count looks high relative to parsed rows.",
            unparsed,
        )

    return pd.DataFrame(rows, columns=TABLE_COLUMNS)
