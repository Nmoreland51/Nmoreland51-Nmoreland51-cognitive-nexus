#!/usr/bin/env python3
"""
Deterministic icon generator for Cognitive Nexus AI.

This is a one-time asset/build helper. It only writes a real ICO file when
Pillow is available and exits with a clear error otherwise.
"""

from __future__ import annotations

import sys
from pathlib import Path

from cognitive_nexus.config import get_settings

try:
    from PIL import Image, ImageDraw
except ImportError as exc:  # pragma: no cover - environment dependent
    raise SystemExit(
        "Pillow is required to generate icon assets. Install it with: pip install pillow"
    ) from exc


ICON_SIZES = [(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)]


def _draw_icon(size: int) -> Image.Image:
    image = Image.new("RGBA", (size, size), (14, 33, 52, 255))
    draw = ImageDraw.Draw(image)

    border = max(8, size // 16)
    inner = border * 2

    draw.rounded_rectangle(
        [border, border, size - border, size - border],
        radius=size // 5,
        fill=(28, 115, 184, 255),
        outline=(190, 226, 255, 255),
        width=max(2, size // 48),
    )
    draw.ellipse(
        [inner, inner, size - inner, size - inner],
        fill=(236, 246, 255, 255),
        outline=(14, 33, 52, 255),
        width=max(2, size // 64),
    )

    node_radius = max(3, size // 40)
    points = [
        (0.34, 0.38),
        (0.50, 0.30),
        (0.66, 0.38),
        (0.34, 0.58),
        (0.50, 0.68),
        (0.66, 0.58),
    ]
    edges = [(0, 1), (1, 2), (0, 3), (1, 4), (2, 5), (3, 4), (4, 5)]
    scaled = [(int(size * x), int(size * y)) for x, y in points]

    for start, end in edges:
        draw.line([scaled[start], scaled[end]], fill=(28, 115, 184, 255), width=max(2, size // 64))

    for x, y in scaled:
        draw.ellipse(
            [x - node_radius, y - node_radius, x + node_radius, y + node_radius],
            fill=(14, 33, 52, 255),
            outline=(190, 226, 255, 255),
            width=1,
        )

    return image


def create_icon(output_path: Path | None = None) -> Path:
    settings = get_settings()
    output = Path(output_path or settings.icon_path)
    base_image = _draw_icon(256)
    output.parent.mkdir(parents=True, exist_ok=True)
    base_image.save(output, format="ICO", sizes=ICON_SIZES)
    return output


if __name__ == "__main__":
    path = create_icon()
    sys.stdout.write(f"Created icon asset at {path}\n")
