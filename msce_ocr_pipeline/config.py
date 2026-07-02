"""Search targets and constants for the MSCE merit-list retrieval pipeline."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class SearchTarget:
    authority: str = "Maharashtra State Council of Examinations (MSCE), Pune"
    exam: str = "Pre-Secondary / High School Scholarship Examination (Class 7)"
    exam_year: int = 2014
    result_year: int = 2015
    district: str = "Pune"
    taluka: str = "Haveli"
    region: str = "Rural"
    school_name: str = "Mahatma Gandhi Vidyalaya"
    school_name_key: str = "Mahatma Gandhi"  # substring used for fuzzy matching
    target_rank: int = 2

    def query_variants(self) -> list[str]:
        """Candidate search-engine query strings for locating archived merit lists."""
        base_terms = [
            "MSCE Pune",
            "Scholarship Exam",
            str(self.exam_year),
            "Merit List",
            self.district,
            self.taluka,
        ]
        return [
            " ".join(base_terms),
            f"MSCE {self.exam_year} scholarship exam class 7 merit list {self.taluka} taluka {self.district} district",
            f"पूर्व माध्यमिक शिष्यवृत्ती परीक्षा {self.exam_year} गुणवत्ता यादी {self.taluka} पुणे",
            f"MSCE Pune scholarship result {self.result_year} {self.taluka} rural merit list pdf",
            f"\"{self.school_name}\" scholarship exam {self.exam_year} result",
            f"site:archive.org MSCE scholarship {self.exam_year} {self.district} {self.taluka}",
        ]


TARGET = SearchTarget()

# Columns the OCR'd tables are normalized into.
TABLE_COLUMNS = [
    "Sr No",
    "Seat Number",
    "Candidate Name",
    "School Name",
    "Taluka",
    "Total Marks",
    "District Rank",
    "State Rank",
]

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DOWNLOAD_DIR = DATA_DIR / "downloads"
IMAGE_DIR = DATA_DIR / "page_images"
OUTPUT_DIR = DATA_DIR / "output"

for _dir in (DOWNLOAD_DIR, IMAGE_DIR, OUTPUT_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Tesseract config tuned for dense numeric/tabular layouts.
# psm 6 = "assume a single uniform block of text" -- works better than psm 3
# (full-page auto) for scanned tables where column whitespace must survive.
TESSERACT_CONFIG = "--oem 3 --psm 6 -l eng+mar"

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}
REQUEST_TIMEOUT_SECONDS = 20
