"""Sourcing component: locate and download candidate MSCE merit-list PDFs.

Historical (pre-2016) MSCE scholarship-exam merit lists are not centrally
indexed. This module only queries sources that expose a legitimate public
API or plain HTTP access:

  * Internet Archive's advanced-search API (documented, no auth required).
  * The official MSCE Pune domain, in case old result circulars are still
    mirrored there.

Scribd and similar sites are deliberately NOT scraped here: they require an
authenticated session and gate full-document access behind their own
terms of service. If a candidate document is found there, download it
manually through the browser and drop it into `data/downloads/`.

Because these documents may simply not exist in any public, crawlable
archive, `find_candidate_documents()` can legitimately return an empty
list. In that case the reliable path is an RTI (Right to Information)
request to MSCE Pune, or a written request to the school itself -- see
README.md.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus

import requests

from .config import DOWNLOAD_DIR, REQUEST_HEADERS, REQUEST_TIMEOUT_SECONDS, SearchTarget

logger = logging.getLogger(__name__)

ARCHIVE_ORG_SEARCH_API = "https://archive.org/advancedsearch.php"
ARCHIVE_ORG_DOWNLOAD = "https://archive.org/download/{identifier}/{filename}"

# Official domain -- verify current URL structure before relying on this;
# government sites restructure without notice.
MSCE_OFFICIAL_DOMAIN = "https://www.mscepune.in"


@dataclass
class CandidateDocument:
    title: str
    source: str
    url: str
    identifier: str | None = None


def search_internet_archive(target: SearchTarget, rows: int = 25) -> list[CandidateDocument]:
    """Query the Internet Archive advanced-search API for candidate PDFs."""
    query = (
        f'({" OR ".join(quote_plus(q) for q in [target.query_variants()[0]])}) '
        f"AND mediatype:(texts)"
    )
    params = {
        "q": f"{target.query_variants()[0]} scholarship merit list",
        "fl[]": ["identifier", "title"],
        "rows": rows,
        "page": 1,
        "output": "json",
    }
    try:
        resp = requests.get(
            ARCHIVE_ORG_SEARCH_API,
            params=params,
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
    except requests.RequestException:
        logger.exception("Internet Archive search failed")
        return []

    docs = resp.json().get("response", {}).get("docs", [])
    results = []
    for doc in docs:
        identifier = doc.get("identifier")
        if not identifier:
            continue
        results.append(
            CandidateDocument(
                title=doc.get("title", identifier),
                source="archive.org",
                url=f"https://archive.org/details/{identifier}",
                identifier=identifier,
            )
        )
    return results


def find_candidate_documents(target: SearchTarget) -> list[CandidateDocument]:
    """Aggregate candidates across all sourced-supported search backends."""
    candidates: list[CandidateDocument] = []
    candidates.extend(search_internet_archive(target))

    if not candidates:
        logger.warning(
            "No candidates found via automated search. Historical MSCE "
            "merit lists are frequently not indexed anywhere crawlable. "
            "Next steps: (1) manually check Scribd/educational blogs using "
            "the query variants in SearchTarget.query_variants(), "
            "(2) file an RTI request with MSCE Pune, or (3) request a "
            "certified copy directly from the school."
        )
    return candidates


def download_document(doc: CandidateDocument, dest_dir: Path = DOWNLOAD_DIR) -> Path | None:
    """Download a PDF for an Internet Archive item (best-effort).

    Internet Archive item pages can bundle multiple files; this fetches the
    item's metadata to find the first PDF file, then downloads it.
    """
    if doc.source != "archive.org" or not doc.identifier:
        logger.info("Skipping non-archive.org source %s; download manually.", doc.url)
        return None

    meta_url = f"https://archive.org/metadata/{doc.identifier}"
    try:
        resp = requests.get(meta_url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT_SECONDS)
        resp.raise_for_status()
        files = resp.json().get("files", [])
    except requests.RequestException:
        logger.exception("Failed to fetch metadata for %s", doc.identifier)
        return None

    pdf_name = next((f["name"] for f in files if f.get("name", "").lower().endswith(".pdf")), None)
    if not pdf_name:
        logger.warning("No PDF file found in archive.org item %s", doc.identifier)
        return None

    file_url = ARCHIVE_ORG_DOWNLOAD.format(identifier=doc.identifier, filename=pdf_name)
    dest_path = dest_dir / f"{doc.identifier}_{pdf_name}"
    try:
        with requests.get(
            file_url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT_SECONDS, stream=True
        ) as r:
            r.raise_for_status()
            with open(dest_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
    except requests.RequestException:
        logger.exception("Download failed for %s", file_url)
        return None

    logger.info("Downloaded %s -> %s", file_url, dest_path)
    return dest_path
