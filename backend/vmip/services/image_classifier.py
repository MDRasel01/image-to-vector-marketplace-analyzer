"""Image-class detection (spec 3.2 / 4.2 / table 5).

Classifies an uploaded raster into: flat_illustration, logo, line_art, gradient,
photograph, textured. Used to recommend presets and warn when an input is
unlikely to vectorize well (spec 3.2 warning behaviour). Heuristic and clearly
labelled as such — not a guarantee.
"""
from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


@dataclass
class ClassificationResult:
    image_class: str
    confidence: str          # low | medium | high
    features: dict
    recommended_preset: str
    warning: str | None = None


_PRESET_BY_CLASS = {
    "flat_illustration": "illustration",
    "logo": "logo",
    "line_art": "line_art",
    "gradient": "detailed",
    "photograph": "photo_warning",
    "textured": "photo_warning",
}


def classify_image(image_bytes: bytes) -> ClassificationResult:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    # Downscale for stable, fast feature extraction.
    img.thumbnail((512, 512))
    arr = np.asarray(img)
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape

    # Feature: unique colour count after mild quantization.
    q = (arr // 8) * 8
    unique_colors = len(np.unique(q.reshape(-1, 3), axis=0))

    # Feature: edge density (Canny).
    edges = cv2.Canny(gray, 100, 200)
    edge_density = float(np.count_nonzero(edges)) / (h * w)

    # Feature: local gradient magnitude mean (smoothness / photographic cue).
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad_mag = np.sqrt(gx * gx + gy * gy)
    grad_mean = float(grad_mag.mean())

    # Feature: proportion of near black/white pixels (line-art cue).
    bw_ratio = float(np.count_nonzero((gray < 40) | (gray > 215))) / (h * w)

    # Feature: colour entropy.
    hist = cv2.calcHist([gray], [0], None, [64], [0, 256]).flatten()
    hist = hist / (hist.sum() + 1e-9)
    entropy = float(-np.sum(hist * np.log2(hist + 1e-9)))

    features = {
        "unique_colors": unique_colors,
        "edge_density": round(edge_density, 4),
        "grad_mean": round(grad_mean, 3),
        "bw_ratio": round(bw_ratio, 3),
        "entropy": round(entropy, 3),
        "size": [w, h],
    }

    warning = None
    # Decision tree (ordered, conservative).
    if bw_ratio > 0.85 and unique_colors < 64:
        image_class, confidence = "line_art", "high"
    elif unique_colors <= 24 and grad_mean < 25:
        image_class, confidence = "logo", "medium"
    elif unique_colors <= 600 and grad_mean < 35 and entropy < 5.0:
        image_class, confidence = "flat_illustration", "medium"
    elif unique_colors > 4000 and grad_mean > 45 and entropy > 5.3:
        image_class, confidence = "photograph", "medium"
        warning = ("Photographic input: vectorization may create a very large "
                   "number of shapes and a heavy SVG. Consider a reduced-detail "
                   "preset or a different source.")
    elif edge_density > 0.18 and unique_colors > 1500:
        image_class, confidence = "textured", "medium"
        warning = ("Highly textured input: expect many paths and large output. "
                   "A reduced-detail mode is recommended.")
    elif grad_mean >= 35 and unique_colors > 1000:
        image_class, confidence = "gradient", "low"
        warning = ("Gradient-heavy input: gradients are approximated by stacked "
                   "shapes, which increases output complexity.")
    else:
        image_class, confidence = "flat_illustration", "low"

    return ClassificationResult(
        image_class=image_class,
        confidence=confidence,
        features=features,
        recommended_preset=_PRESET_BY_CLASS.get(image_class, "illustration"),
        warning=warning,
    )
