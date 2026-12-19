#!/usr/bin/env python3
"""Build the binary portrait SVG from the cell grid (glyph outlines as paths).

Usage: python3 scripts/binary_png_svg.py <cells.json> <out.svg>

Every visible cell is a single 0 or 1 glyph from JetBrains Mono, drawn as a
vector outline. The PNG converter in portrait_binary_png.mjs rasterizes it.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

FONT = Path(__file__).resolve().parent / "fonts" / "JetBrainsMono-500.woff2"


def glyph_paths(em: float, sx: float) -> dict[str, str]:
    font = TTFont(str(FONT))
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    gs = font.getGlyphSet()
    scale = em / upm
    out = {}
    for ch in "01":
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        gs[cmap[ord(ch)]].draw(TransformPen(pen, (scale * sx, 0, 0, -scale, 0, 0)))
        out[ch] = pen.getCommands()
    return out


def main() -> None:
    cells_path, svg_path = sys.argv[1], sys.argv[2]
    data = json.loads(Path(cells_path).read_text(encoding="utf-8"))
    W, H = data["W"], data["H"]
    cw, pitch, baseline = data["CW"], data["pitchY"], data["baseline"]
    bold = data.get("bold", 0)
    paths = glyph_paths(data["em"], data["sx"])

    groups: dict[tuple[int, str], list[tuple[float, float]]] = defaultdict(list)
    for x, y, grey, bit in data["cells"]:
        groups[(grey, bit)].append((x * cw, round(y * pitch + baseline, 2)))

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        "<defs>",
        f'<path id="d0" d="{paths["0"]}"/>',
        f'<path id="d1" d="{paths["1"]}"/>',
        "</defs>",
        f'<rect width="{W}" height="{H}" fill="#000000"/>',
    ]
    for (grey, bit), pts in sorted(groups.items()):
        fill = f"#{grey:02x}{grey:02x}{grey:02x}"
        uses = "".join(f'<use href="#d{bit}" x="{px:g}" y="{py:g}"/>' for px, py in pts)
        thick = f' stroke="{fill}" stroke-width="{bold}" stroke-linejoin="round"' if bold else ""
        parts.append(f'<g fill="{fill}"{thick}>{uses}</g>')
    parts.append("</svg>")
    Path(svg_path).write_text("\n".join(parts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
