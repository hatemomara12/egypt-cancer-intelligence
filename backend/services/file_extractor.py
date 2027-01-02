"""Stateless, Zero-Retention In-Memory Medical File Text Extractor (PDF & Images).

STRICT PRIVACY & MEMORY GUARANTEES:
  - ZERO disk writes, ZERO temp files: all PDFs and images are processed strictly from RAM (`bytes` / `io.BytesIO`).
  - Magic-byte validation ONLY (never trusts filename extension or HTTP Content-Type header).
  - Hard 5 MB file size limit (HTTP 413), hard 5-page PDF cap, and 2000px image dimension downscaling.
  - EXIF metadata stripped implicitly via RGB conversion.
  - Lazy-loaded cached `RapidOCR()` singleton so non-OCR endpoints incur zero startup/RAM overhead.
  - Explicitly closes and releases all document/image/buffer handles in `finally` blocks.
  - NEVER logs filenames, raw extracted text, or PII.
"""

from __future__ import annotations

import io
import logging
import os
import re
import sys
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

# On Windows environments without a system-wide VC++ redistributable, register the venv DLL directories
# (populated cleanly by `msvc-runtime`) before importing native extensions (`fitz`, `onnxruntime`).
if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
    for _dll_dir in (Path(sys.executable).resolve().parent, Path(sys.prefix).resolve()):
        if _dll_dir.is_dir():
            os.add_dll_directory(str(_dll_dir))

import fitz  # PyMuPDF
import numpy as np
from fastapi import HTTPException
from PIL import Image

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB hard ceiling
MAX_PDF_PAGES = 5
MAX_IMAGE_DIM = 1600  # Server-side safety cap for fast, crisp CPU RapidOCR
SCAN_DPI = 150  # Bounded 150 DPI for fast crisp OCR under low RAM
MIN_EMBEDDED_PDF_CHARS = 25
MIN_READABLE_REPORT_CHARS = 10

_READABLE_CHAR_RE = re.compile(r"[A-Za-z0-9\u0621-\u064A]")
_logger = logging.getLogger("wodouh.ocr")


def detect_magic_file_type(file_bytes: bytes) -> str | None:
    """Validate true binary format strictly via magic bytes (ignores filename & Content-Type)."""
    if not file_bytes:
        return None
    if file_bytes.startswith(b"%PDF-"):
        return "pdf"
    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if file_bytes.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if len(file_bytes) >= 12 and file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP":
        return "webp"
    return None


@lru_cache(maxsize=1)
def _get_rapid_ocr() -> Any:
    """Cached RapidOCR singleton (pre-warmed on server startup or lazily on first OCR call)."""
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def warmup_rapid_ocr_background() -> None:
    """Pre-warm RapidOCR in a non-blocking daemon thread so the first upload has zero cold-start delay."""
    if os.getenv("PYTEST_CURRENT_TEST") or os.getenv("DISABLE_OCR_WARMUP", "0").strip() == "1":
        return

    def _runner() -> None:
        t0 = time.perf_counter()
        try:
            _get_rapid_ocr()
            _logger.info("RapidOCR pre-warmed in %.1f ms", (time.perf_counter() - t0) * 1000.0)
        except Exception:
            _logger.warning("RapidOCR background pre-warm skipped; will lazy-load on first OCR request.")

    threading.Thread(target=_runner, name="wodouh-ocr-warmup", daemon=True).start()


def _downscale_rgb_image(img: Image.Image) -> Image.Image:
    """Convert to fresh RGB (stripping EXIF metadata) and cap max dimension at 1600px."""
    rgb = img.convert("RGB")
    w, h = rgb.size
    max_side = max(w, h)
    if max_side > MAX_IMAGE_DIM:
        scale = MAX_IMAGE_DIM / float(max_side)
        new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
        resized = rgb.resize(new_size, Image.Resampling.LANCZOS)
        rgb.close()
        return resized
    return rgb


def _run_ocr_on_rgb_image(rgb_img: Image.Image) -> str:
    ocr_engine = _get_rapid_ocr()
    arr = np.asarray(rgb_img)
    try:
        result, _ = ocr_engine(arr)
    finally:
        del arr

    if not result:
        return ""
    lines = [str(item[1]).strip() for item in result if len(item) >= 2 and str(item[1]).strip()]
    return "\n".join(lines)


def _unreadable_message(language: str) -> str:
    if str(language).lower().startswith("ar"):
        return (
            "لم نتمكن من قراءة نص واضح من الملف المرفوع. يُرجى رفع صورة أوضح بإضاءة جيدة "
            "أو نسخ ولصق نص التقرير الطبي مباشرةً (بدون بيانات شخصية)."
        )
    return (
        "Could not extract readable medical text from the uploaded file. Please upload a clearer, "
        "well-lit image/PDF or paste the report text directly (without personal details)."
    )


def _unsupported_message(language: str) -> str:
    if str(language).lower().startswith("ar"):
        return "نوع الملف غير مدعوم. يُسمح فقط بملفات PDF أو صور PNG / JPEG / WEBP الصالحة."
    return "Unsupported file format. Only valid PDF, PNG, JPEG, and WEBP files are accepted."


def _oversized_message(language: str) -> str:
    if str(language).lower().startswith("ar"):
        return "حجم الملف يتجاوز الحد الأقصى المسموح به (5 ميجابايت)."
    return "File size exceeds the maximum allowed limit of 5 MB."


def extract_text_from_bytes(file_bytes: bytes, *, language: str = "ar") -> dict[str, Any]:
    """Validate and extract text strictly in RAM from PDF or image bytes.

    Returns:
        dict with `extracted_text`, `source_type` (`pdf_text | pdf_scanned_ocr | image_ocr`),
        `pages_processed`, `extracted_char_count`, and `extraction_ms`.
    """
    t0 = time.perf_counter()

    if len(file_bytes) > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail=_oversized_message(language))

    file_kind = detect_magic_file_type(file_bytes)
    if file_kind is None:
        raise HTTPException(status_code=415, detail=_unsupported_message(language))

    extracted_text = ""
    source_type = "image_ocr"
    pages_processed = 0

    if file_kind == "pdf":
        doc: fitz.Document | None = None
        try:
            try:
                doc = fitz.open(stream=file_bytes, filetype="pdf")
            except Exception as exc:
                raise HTTPException(status_code=415, detail=_unsupported_message(language)) from exc

            page_count = min(len(doc), MAX_PDF_PAGES)
            pages_processed = page_count

            # Pass 1: Fast embedded digital text extraction
            digital_parts: list[str] = []
            for p_idx in range(page_count):
                page = doc.load_page(p_idx)
                txt = (page.get_text("text") or "").strip()
                if txt:
                    digital_parts.append(txt)
            embedded_text = "\n".join(digital_parts).strip()

            non_ws_len = len(re.sub(r"\s+", "", embedded_text))
            if non_ws_len >= MIN_EMBEDDED_PDF_CHARS:
                extracted_text = embedded_text
                source_type = "pdf_text"
            else:
                # Pass 2: Scanned PDF -> render pages in memory (<= 160 DPI) & run local RapidOCR
                ocr_parts: list[str] = []
                for p_idx in range(page_count):
                    page = doc.load_page(p_idx)
                    pix = page.get_pixmap(dpi=SCAN_DPI, alpha=False)
                    pil_img: Image.Image | None = None
                    rgb_img: Image.Image | None = None
                    try:
                        pil_img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        rgb_img = _downscale_rgb_image(pil_img)
                        page_txt = _run_ocr_on_rgb_image(rgb_img)
                        if page_txt:
                            ocr_parts.append(page_txt)
                    finally:
                        if rgb_img is not None:
                            rgb_img.close()
                        if pil_img is not None:
                            pil_img.close()
                        del pix
                extracted_text = "\n".join(ocr_parts).strip()
                source_type = "pdf_scanned_ocr"
        finally:
            if doc is not None:
                doc.close()
    else:
        buf = io.BytesIO(file_bytes)
        raw_img: Image.Image | None = None
        rgb_img: Image.Image | None = None
        try:
            try:
                raw_img = Image.open(buf)
                raw_img.load()
            except Exception as exc:
                raise HTTPException(status_code=415, detail=_unsupported_message(language)) from exc

            rgb_img = _downscale_rgb_image(raw_img)
            extracted_text = _run_ocr_on_rgb_image(rgb_img).strip()
            source_type = "image_ocr"
            pages_processed = 1
        finally:
            if rgb_img is not None:
                rgb_img.close()
            if raw_img is not None:
                raw_img.close()
            buf.close()

    # Reject empty / unreadable scans cleanly with HTTP 422
    readable_chars = len(_READABLE_CHAR_RE.findall(extracted_text))
    if readable_chars < MIN_READABLE_REPORT_CHARS:
        raise HTTPException(status_code=422, detail=_unreadable_message(language))

    extraction_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "extracted_text": extracted_text,
        "source_type": source_type,
        "pages_processed": pages_processed,
        "extracted_char_count": len(extracted_text),
        "extraction_ms": extraction_ms,
    }
