"""IP / similarity risk signals (spec §8).

This module produces RISK SIGNALS only. It is explicitly not a legal clearance
and must never be described as one (spec §8 opening paragraph). Capabilities:
  * optional OCR text extraction (if pytesseract is installed) to surface
    possible brand names / protected phrases, with a confidence label;
  * a heuristic brand/trademark keyword scan over extracted/declared text;
  * recording of the user's rights declaration.
Reverse-image / licensed-similarity search is an interface stub that is only
used when terms and licensing permit (spec §8).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

from .compliance_terms import TRADEMARK_HINTS


@dataclass
class IPRiskReport:
    warnings: list[dict] = field(default_factory=list)
    ocr_available: bool = False
    extracted_text: str = ""
    similarity_available: bool = False
    disclaimer: str = ("IP detection provides risk signals only and is NOT legal "
                       "advice or a clearance guarantee.")

    def as_dict(self) -> dict:
        return {
            "warnings": self.warnings,
            "ocr_available": self.ocr_available,
            "extracted_text": self.extracted_text[:2000],
            "similarity_available": self.similarity_available,
            "disclaimer": self.disclaimer,
        }


def _try_ocr(image_bytes: bytes) -> tuple[bool, str]:
    try:
        import pytesseract  # type: ignore
        from PIL import Image
        txt = pytesseract.image_to_string(Image.open(io.BytesIO(image_bytes)))
        return True, txt.strip()
    except Exception:
        return False, ""


def analyze_ip_risk(image_bytes: bytes, rights_declaration: str | None,
                    declared_text: str = "") -> IPRiskReport:
    rep = IPRiskReport()
    ocr_ok, ocr_text = _try_ocr(image_bytes)
    rep.ocr_available = ocr_ok
    rep.extracted_text = ocr_text

    haystack = f"{ocr_text} {declared_text}".lower()
    hits = sorted({t for t in TRADEMARK_HINTS if t in haystack})
    if hits:
        rep.warnings.append({
            "type": "possible_trademark",
            "confidence": "low" if not ocr_ok else "medium",
            "detail": "Possible brand/trademark or protected terms detected in "
                      "image text or declaration.",
            "matched_terms": hits,
        })

    if not rights_declaration:
        rep.warnings.append({
            "type": "rights_undeclared",
            "confidence": "high",
            "detail": "No rights basis declared. Declare original/licensed/"
                      "public-domain before submitting anywhere.",
            "matched_terms": [],
        })

    if not ocr_ok:
        rep.warnings.append({
            "type": "ocr_unavailable",
            "confidence": "info",
            "detail": "OCR engine (pytesseract) not installed; text/brand scan is "
                      "limited to your declaration. Install tesseract to enable.",
            "matched_terms": [],
        })
    return rep
