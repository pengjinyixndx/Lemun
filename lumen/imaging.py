"""Tone mapping and image output."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw


def aces_tonemap(linear: np.ndarray) -> np.ndarray:
    """ACES filmic curve (Narkowicz fit) on linear RGB."""
    x = np.maximum(linear, 0.0)
    a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
    return np.clip((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0)


def to_display(linear: np.ndarray, exposure: float = 1.0, gamma: float = 2.2) -> np.ndarray:
    """Linear HDR -> 8-bit sRGB-ready array (still float, 0..1)."""
    return np.power(aces_tonemap(linear * exposure), 1.0 / gamma)


def to_uint8(display: np.ndarray) -> np.ndarray:
    return np.clip(display * 255.0 + 0.5, 0, 255).astype(np.uint8)


def save_png(path: str, linear: np.ndarray, exposure: float = 1.0) -> None:
    img = Image.fromarray(to_uint8(to_display(linear, exposure)))
    img.save(path)


def convergence_strip(images: list[np.ndarray], labels: list[str],
                      exposure: float = 1.0, gap: int = 10,
                      background=(12, 11, 10)) -> Image.Image:
    """Lay several renders of the same scene side by side, with captions."""
    panels = [Image.fromarray(to_uint8(to_display(im, exposure))) for im in images]
    w, h = panels[0].size
    label_h = 34
    total_w = len(panels) * w + gap * (len(panels) + 1)
    total_h = h + label_h + gap * 2
    canvas = Image.new("RGB", (total_w, total_h), background)
    draw = ImageDraw.Draw(canvas)
    for i, (img, text) in enumerate(zip(panels, labels)):
        x = gap + i * (w + gap)
        canvas.paste(img, (x, gap))
        draw.text((x + 4, gap + h + 8), text, fill=(210, 200, 180))
    return canvas
