"""OCR & processing pipeline: flattened scanned PDF -> raw text per page.

Legacy MSCE merit lists are typically scanned/flattened images inside a
PDF wrapper, so text extraction (e.g. `page.get_text()`) returns nothing
useful. This module rasterizes each page at high DPI with PyMuPDF,
applies OpenCV preprocessing tuned for dense tabular scans, then runs
Tesseract OCR.
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2
import fitz  # PyMuPDF
import numpy as np
import pytesseract

from .config import IMAGE_DIR, TESSERACT_CONFIG

logger = logging.getLogger(__name__)

RENDER_DPI = 300  # 300+ DPI is the practical floor for readable small tabular text.


def render_pdf_to_images(pdf_path: Path, dpi: int = RENDER_DPI) -> list[Path]:
    """Rasterize every page of a PDF to a PNG using PyMuPDF."""
    image_paths: list[Path] = []
    zoom = dpi / 72  # PyMuPDF's base unit is 72 DPI.
    matrix = fitz.Matrix(zoom, zoom)

    with fitz.open(pdf_path) as doc:
        for page_index, page in enumerate(doc):
            pix = page.get_pixmap(matrix=matrix)
            out_path = IMAGE_DIR / f"{pdf_path.stem}_page{page_index + 1:03d}.png"
            pix.save(out_path)
            image_paths.append(out_path)

    logger.info("Rendered %d page(s) from %s", len(image_paths), pdf_path.name)
    return image_paths


def preprocess_for_ocr(image_path: Path) -> np.ndarray:
    """Grayscale, deskew, denoise, and binarize a scanned page for OCR.

    Tabular scans lose column alignment easily under naive thresholding;
    Otsu's method plus a light morphological close keeps digit/letter
    strokes intact while flattening scan-artifact noise.
    """
    img = cv2.imread(str(image_path))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    gray = _deskew(gray)

    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    _, binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    kernel = np.ones((1, 1), np.uint8)
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
    return cleaned


def _deskew(gray: np.ndarray) -> np.ndarray:
    """Correct small rotational skew common in flatbed-scanned ledger pages."""
    inverted = cv2.bitwise_not(gray)
    coords = np.column_stack(np.where(inverted > 0))
    if coords.size == 0:
        return gray
    angle = cv2.minAreaRect(coords)[-1]
    angle = -(90 + angle) if angle < -45 else -angle
    if abs(angle) < 0.1:
        return gray
    (h, w) = gray.shape[:2]
    center = (w // 2, h // 2)
    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        gray, rotation_matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def ocr_image(image: np.ndarray, config: str = TESSERACT_CONFIG) -> str:
    """Run Tesseract on a preprocessed page image, returning raw text."""
    return pytesseract.image_to_string(image, config=config)


def ocr_pdf(pdf_path: Path) -> list[str]:
    """Full per-page pipeline: PDF -> images -> preprocessed -> OCR text."""
    page_texts = []
    for image_path in render_pdf_to_images(pdf_path):
        processed = preprocess_for_ocr(image_path)
        text = ocr_image(processed)
        page_texts.append(text)
    return page_texts
