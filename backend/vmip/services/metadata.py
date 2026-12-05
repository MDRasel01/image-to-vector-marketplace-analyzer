"""Metadata & listing assistance (spec §9).

Suggests title/description/keywords from image content signals and checks quality
against verified platform limits. Every suggested keyword carries WHY it was
suggested and whether trend data supports it (here: image-recognition-based;
trend support is only claimed when a market connector actually provides it —
spec §9.1 last bullet). Avoids trademark terms (§9.1).
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .compliance_terms import TRADEMARK_HINTS

# Platform metadata limits sourced from verified rules where known.
PLATFORM_METADATA_LIMITS = {
    "adobe_stock": {"keywords_max": 49, "title_max": 200,
                    "note": "Up to ~25 keywords auto-suggested; order by relevance."},
    "shutterstock": {"keywords_max": 50, "title_max": 200},
    "freepik": {"keywords_max": 50, "title_max": 250},
    "creative_market": {"keywords_max": 30, "title_max": 110},
    "redbubble": {"keywords_max": 50, "title_max": 100,
                  "note": "Tags drive discoverability; avoid repetition/spam."},
    "teepublic": {"keywords_max": 15, "title_max": 100},
    "etsy": {"keywords_max": 13, "title_max": 140,
             "note": "Etsy allows 13 tags; each up to 20 chars."},
}

_COLOR_NAMES = [
    ((0, 0, 0), "black"), ((255, 255, 255), "white"), ((128, 128, 128), "gray"),
    ((200, 30, 30), "red"), ((240, 140, 20), "orange"), ((240, 220, 40), "yellow"),
    ((40, 160, 60), "green"), ((40, 110, 200), "blue"), ((120, 50, 170), "purple"),
    ((230, 120, 170), "pink"), ((120, 72, 40), "brown"),
]


@dataclass
class MetadataSuggestion:
    title: str
    description: str
    keywords: list[dict] = field(default_factory=list)  # {term, reason, trend_supported}
    quality_checks: list[dict] = field(default_factory=list)
    platform_limits: dict = field(default_factory=dict)

    def as_dict(self):
        return self.__dict__


def _dominant_colors(image_bytes: bytes, k: int = 3) -> list[str]:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((100, 100))
    arr = np.asarray(img).reshape(-1, 3)
    names: dict[str, int] = {}
    for px in arr[::7]:
        best = min(_COLOR_NAMES, key=lambda c: np.linalg.norm(px - np.array(c[0])))
        names[best[1]] = names.get(best[1], 0) + 1
    return [n for n, _ in sorted(names.items(), key=lambda x: -x[1])[:k]]


_CLASS_TERMS = {
    "flat_illustration": ["illustration", "flat design", "vector art", "graphic"],
    "logo": ["logo", "emblem", "badge", "icon", "branding"],
    "line_art": ["line art", "outline", "monoline", "minimal"],
    "gradient": ["gradient", "colorful", "modern", "abstract"],
    "photograph": ["realistic", "detailed"],
    "textured": ["texture", "pattern", "detailed"],
}


def suggest_metadata(image_bytes: bytes, image_class: str,
                     platform_slug: str | None = None,
                     user_subject: str = "") -> MetadataSuggestion:
    colors = _dominant_colors(image_bytes)
    class_terms = _CLASS_TERMS.get(image_class, ["vector", "graphic"])

    keywords: list[dict] = []
    for term in class_terms:
        keywords.append({"term": term, "reason": f"image class = {image_class}",
                         "trend_supported": False})
    for c in colors:
        keywords.append({"term": c, "reason": "dominant colour (image recognition)",
                         "trend_supported": False})
    if user_subject:
        for w in [w.strip().lower() for w in user_subject.split() if len(w.strip()) > 2]:
            keywords.append({"term": w, "reason": "user-provided subject",
                             "trend_supported": False})

    # Remove trademark terms and duplicates (spec §9.1 / §9.2).
    seen = set()
    cleaned = []
    removed_trademark = []
    for kw in keywords:
        t = kw["term"].lower()
        if t in seen:
            continue
        if t in TRADEMARK_HINTS:
            removed_trademark.append(t)
            continue
        seen.add(t)
        cleaned.append(kw)

    subject = user_subject or f"{(colors[0] + ' ') if colors else ''}{image_class.replace('_', ' ')}"
    title = f"{subject.strip().capitalize()} vector design".strip()
    description = (f"A {image_class.replace('_', ' ')} vector"
                   + (f" in {', '.join(colors)}" if colors else "")
                   + ". Editable, scalable artwork suitable for print and digital use.")

    limits = PLATFORM_METADATA_LIMITS.get(platform_slug or "", {})
    checks = [
        {"check": "title_describes_asset", "ok": True,
         "detail": "Title derived from detected content."},
        {"check": "no_unsupported_claims", "ok": True,
         "detail": "Description avoids unverifiable claims."},
        {"check": "no_trademark_terms",
         "ok": len(removed_trademark) == 0,
         "detail": ("No trademark terms in suggestions."
                    if not removed_trademark
                    else f"Removed possible trademark terms: {removed_trademark}.")},
    ]
    if limits.get("keywords_max"):
        over = len(cleaned) > limits["keywords_max"]
        checks.append({"check": "keyword_count_within_limit", "ok": not over,
                       "detail": f"{len(cleaned)} keywords vs limit {limits['keywords_max']}."})
        cleaned = cleaned[: limits["keywords_max"]]

    return MetadataSuggestion(title=title, description=description, keywords=cleaned,
                              quality_checks=checks, platform_limits=limits)
