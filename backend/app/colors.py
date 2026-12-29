"""Tiny image-processing helper: find the dominant colour of a product photo.

Product photos usually sit on a white background, so near-white pixels are
ignored. The remaining pixels are snapped to the closest named colour and the
most common name wins.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

NAMED_COLORS: dict[str, tuple[int, int, int]] = {
    "white": (240, 240, 240),
    "black": (30, 30, 30),
    "grey": (128, 128, 128),
    "beige": (222, 200, 160),
    "brown": (110, 70, 40),
    "red": (190, 40, 40),
    "orange": (230, 130, 40),
    "yellow": (235, 200, 60),
    "green": (60, 140, 80),
    "teal": (30, 130, 140),
    "blue": (50, 100, 200),
    "navy": (25, 40, 100),
    "purple": (120, 70, 160),
    "pink": (230, 150, 180),
}

_NAMES = list(NAMED_COLORS)
_PALETTE = np.array([NAMED_COLORS[n] for n in _NAMES], dtype=np.float32)


def _to_hex(rgb: np.ndarray) -> str:
    r, g, b = (int(round(float(v))) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def dominant_color(image: Image.Image, background_threshold: int = 235) -> tuple[str, str]:
    """Return (colour_name, hex) for the dominant non-background colour."""
    small = image.convert("RGB").resize((64, 64), Image.BILINEAR)
    pixels = np.asarray(small, dtype=np.float32).reshape(-1, 3)

    not_background = ~np.all(pixels > background_threshold, axis=1)
    if int(not_background.sum()) >= 20:  # ignore tiny specks
        pixels = pixels[not_background]

    # Nearest named colour for each pixel (squared Euclidean distance in RGB).
    dists = ((pixels[:, None, :] - _PALETTE[None, :, :]) ** 2).sum(axis=2)
    nearest = dists.argmin(axis=1)
    winner = int(np.bincount(nearest, minlength=len(_NAMES)).argmax())

    members = pixels[nearest == winner]
    return _NAMES[winner], _to_hex(members.mean(axis=0))
