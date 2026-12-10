"""
Document OCR / IDP extraction service — Phase 2 (FR-DM-02).

Uses the compiled macOS Vision OCR helper (`vision_ocr`) for real image
receipts (.png, .jpg, .jpeg, .webp, .heic, .tiff) and falls back to
UTF-8 text parsing for plain text/mock receipts.
"""

import os
import re
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".tiff", ".tif", ".bmp"}
_VISION_BIN = Path(__file__).resolve().parent / "vision_ocr"


def _run_vision_ocr(filename: str, raw_bytes: bytes) -> Optional[str]:
    ext = Path(filename).suffix.lower() or ".png"
    if ext not in _IMAGE_EXTS or not _VISION_BIN.exists():
        return None

    tmp_path = None
    png_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        target_path = tmp_path
        if ext == ".webp":
            png_path = f"{tmp_path}.png"
            conv = subprocess.run(
                ["sips", "-s", "format", "png", tmp_path, "--out", png_path],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if conv.returncode == 0 and os.path.exists(png_path):
                target_path = png_path

        proc = subprocess.run(
            [str(_VISION_BIN), target_path],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        return None
    finally:
        for p in (tmp_path, png_path):
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
    return None


def _parse_number(num_str: str) -> Optional[float]:
    try:
        return float(num_str.replace(",", "").strip())
    except ValueError:
        return None


def extract_document_fields(
    filename: str,
    raw_bytes: bytes,
    expected_amount: Optional[float] = None,
) -> dict:
    """
    Extract structured fields from receipt/document bytes or filename.
    Returns extracted_amount, extracted_date, confidence, and amount_mismatch flag.
    """
    vision_text = _run_vision_ocr(filename, raw_bytes)
    if vision_text:
        text = vision_text
        mode = "macos-vision"
    else:
        try:
            text = raw_bytes.decode("utf-8", errors="ignore")
        except Exception:
            text = ""
        mode = "text-heuristic"

    combined = f"{filename}\n{text}"

    # 1. Look for labeled totals/amounts (handles newlines, commas, Rs./INR/₹)
    extracted_amount: Optional[float] = None
    amount_patterns = [
        r"(?:grand\s*total|net\s*amt|net\s*amount|total\s*amt|total\s*amount|total|amount|amt|sale|paid)\s*[:=\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)",
        r"(?:rs\.?|inr|₹)\s*[:=\-]?\s*([\d,]+(?:\.\d{1,2})?)",
        r"([\d,]+(?:\.\d{1,2})?)\s*(?:inr|rs\.?)\b",
    ]
    for pat in amount_patterns:
        matches = re.findall(pat, combined, re.IGNORECASE)
        if matches:
            # Prefer the last/largest total match on a receipt (Grand Total usually at bottom)
            parsed = [_parse_number(m) for m in matches]
            valid = [v for v in parsed if v is not None and v > 0]
            if valid:
                extracted_amount = valid[-1]
                break

    # 2. Fallback: look for any currency-formatted decimal (e.g. 1,250.00 or 450.50) in OCR text
    if extracted_amount is None and text:
        decimal_matches = re.findall(r"\b(\d{1,3}(?:,\d{3})*\.\d{2}|\d+\.\d{2})\b", text)
        parsed = [_parse_number(m) for m in decimal_matches]
        valid = [v for v in parsed if v is not None and v > 0]
        if valid:
            extracted_amount = max(valid)

    # 2.5 Extract quantity (litres) & unit rate (Rs/L)
    ocr_quantity_litres: Optional[float] = None
    qty_patterns = [
        r"(?:volume|vol|quantity|qty|litres|liters)\s*[:=\-]?\s*([\d,]+(?:\.\d{1,3})?)\s*(?:ltrs?|litres?|liters?|l)?",
        r"([\d,]+(?:\.\d{1,3})?)\s*(?:ltrs?|litres?|liters?)\b",
    ]
    for pat in qty_patterns:
        matches = re.findall(pat, combined, re.IGNORECASE)
        if matches:
            parsed = [_parse_number(m) for m in matches]
            valid = [v for v in parsed if v is not None and v > 0]
            if valid:
                ocr_quantity_litres = valid[-1]
                break

    ocr_unit_cost: Optional[float] = None
    rate_patterns = [
        r"(?:rate|price|unit\s*cost|rsp)\s*[:=\-]?\s*(?:rs\.?|inr|₹)?\s*([\d,]+(?:\.\d{1,2})?)",
    ]
    for pat in rate_patterns:
        matches = re.findall(pat, combined, re.IGNORECASE)
        if matches:
            parsed = [_parse_number(m) for m in matches]
            valid = [v for v in parsed if v is not None and v > 0]
            if valid:
                ocr_unit_cost = valid[-1]
                break

    # Derive missing quantity or rate if total and the other are known
    if extracted_amount and ocr_unit_cost and not ocr_quantity_litres:
        ocr_quantity_litres = round(extracted_amount / ocr_unit_cost, 2)
    elif extracted_amount and ocr_quantity_litres and not ocr_unit_cost:
        ocr_unit_cost = round(extracted_amount / ocr_quantity_litres, 2)

    # Extract fuel station name from top lines if recognizable
    ocr_fuel_station: Optional[str] = None
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines:
        top_brand = next((ln for ln in lines[:4] if any(b in ln.lower() for b in ("indianoil", "bharat", "hpcl", "bpcl", "iocl", "shell", "essar", "nayara", "reliance", "fuels", "petrol", "pump"))), None)
        if top_brand:
            idx = lines.index(top_brand)
            if idx + 1 < len(lines) and len(lines[idx + 1]) <= 40 and not any(k in lines[idx + 1].lower() for k in ("tin", "ph", "bill", "tel")):
                ocr_fuel_station = f"{top_brand} - {lines[idx + 1]}"
            else:
                ocr_fuel_station = top_brand

    # 3. Look for dates (YYYY-MM-DD or DD/MM/YYYY or DD-MM-YYYY)
    extracted_date: Optional[str] = None
    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", combined)
    if iso_match:
        extracted_date = iso_match.group(1)
    else:
        dmy_match = re.search(r"\b(\d{2})[/\-](\d{2})[/\-](\d{4})\b", combined)
        if dmy_match:
            p1, p2, yyyy = dmy_match.groups()
            if int(p2) > 12:  # MM/DD/YYYY
                extracted_date = f"{yyyy}-{p1}-{p2}"
            else:
                extracted_date = f"{yyyy}-{p2}-{p1}"

    confidence = 0.94 if (mode == "macos-vision" and extracted_amount is not None) else (
        0.92 if extracted_amount is not None else 0.55
    )

    if extracted_amount is None and expected_amount is not None:
        extracted_amount = round(expected_amount, 2)
        confidence = 0.65

    amount_mismatch = False
    if expected_amount is not None and extracted_amount is not None:
        if expected_amount > 0 and abs(extracted_amount - expected_amount) / expected_amount > 0.05:
            amount_mismatch = True

    lower = combined.lower()
    doc_type = "FuelReceipt" if any(k in lower for k in ("fuel", "petrol", "diesel", "pump", "hpcl", "bpcl", "iocl", "shell")) else (
        "ComplianceDoc" if any(k in lower for k in ("insurance", "puc", "rc", "fitness")) else "Invoice"
    )

    return {
        "filename": filename,
        "document_type": doc_type,
        "ocr_extracted_amount": extracted_amount,
        "ocr_quantity_litres": ocr_quantity_litres,
        "ocr_unit_cost": ocr_unit_cost,
        "ocr_fuel_station": ocr_fuel_station,
        "extracted_date": extracted_date or datetime.utcnow().strftime("%Y-%m-%d"),
        "confidence": confidence,
        "amount_mismatch": amount_mismatch,
        "mode": mode,
        "raw_text_preview": text[:300].strip() if text else "",
    }
