"""Unit tests for degraded, noisy, skewed document preprocessing and OCR."""

import cv2
import numpy as np
import pymupdf

from docintel.infrastructure.adapters import (
    OpenCvImagePreprocessor,
    PyMuPdfProcessor,
)
from docintel.infrastructure.ocr.easyocr_adapter import (
    EasyOcrProcessor,
    strip_scanner_watermarks,
)
from docintel.infrastructure.ocr.rapidocr_adapter import RapidOcrProcessor


def _make_degraded_skewed_scan(text: str = "CASE NO 2026 ORDER") -> bytes:
    # Yellowed/uneven background with dark-gray low-contrast text, Gaussian noise, and 4-deg tilt
    h, w = 260, 900
    canvas = np.full((h, w, 3), (185, 205, 215), dtype=np.uint8)
    cv2.putText(canvas, text, (60, 145), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (70, 75, 80), 3, cv2.LINE_AA)

    # Rotate 4 degrees to simulate crooked scanner placement
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), 4.0, 1.0)
    skewed = cv2.warpAffine(canvas, matrix, (w, h), borderValue=(185, 205, 215))

    # Add salt-and-pepper / Gaussian noise
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 10, skewed.shape).astype(np.int16)
    noisy = np.clip(skewed.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    ok, buf = cv2.imencode(".png", noisy)
    assert ok
    return buf.tobytes()


async def test_degraded_scan_preprocessing_and_ocr() -> None:
    raw_png = _make_degraded_skewed_scan("COURT FILING 2026")

    pre = OpenCvImagePreprocessor()
    cleaned_png, meta = await pre.preprocess(raw_png)
    assert meta["engine"] == "opencv_degraded_scan"
    assert meta["upscaled"] is True
    assert len(cleaned_png) > 0

    ocr = RapidOcrProcessor()
    result = await ocr.recognize_page(raw_png)
    assert result["engine"] == "rapidocr_onnxruntime"
    assert result["preprocessing"] is not None
    assert "COURT" in result["text"].upper()
    assert "FILING" in result["text"].upper()
    assert "2026" in result["text"]


async def test_scanner_watermark_stripped_and_triggers_ocr() -> None:
    cleaned = strip_scanner_watermarks("Real Header\nScanned with OKEN Scanner\nScanned by CamScanner\nBody")
    assert cleaned == "Real Header\nBody"

    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 800), "Scanned with OKEN Scanner")
    pdf_bytes = doc.tobytes()
    doc.close()

    pages = await PyMuPdfProcessor().extract_pages(pdf_bytes)
    assert pages[0]["text"] == ""
    assert pages[0]["needs_ocr"] is True


async def test_easyocr_multilingual_processor_reads_text() -> None:
    raw_png = _make_degraded_skewed_scan("COURT FILING 2026")
    ocr = EasyOcrProcessor(default_languages=["hi", "en"])
    result = await ocr.recognize_page(raw_png, language_hint="hi,en")
    assert result["engine"] == "easyocr"
    assert result["languages"] == ["hi", "en"]
    assert "COURT" in result["text"].upper() or "FILING" in result["text"].upper()


async def test_easyocr_auto_rotates_sideways_scan() -> None:
    canvas = np.full((600, 900, 3), 245, dtype=np.uint8)
    cv2.putText(canvas, "JAIN MEDICALS", (80, 140), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (20, 20, 20), 4)
    cv2.putText(canvas, "INVOICE NO A11719", (80, 260), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (20, 20, 20), 3)
    cv2.putText(canvas, "TOTAL AMOUNT 7479.00", (80, 380), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (20, 20, 20), 3)
    sideways = cv2.rotate(canvas, cv2.ROTATE_90_CLOCKWISE)
    ok_enc, buf = cv2.imencode(".png", sideways)
    assert ok_enc

    ocr = EasyOcrProcessor(default_languages=["en"])
    result = await ocr.recognize_page(buf.tobytes(), language_hint="en")
    upper = result["text"].upper()
    assert result["orientation_deg"] == 270
    assert "JAIN" in upper or "MEDICALS" in upper
    assert "INVOICE" in upper
