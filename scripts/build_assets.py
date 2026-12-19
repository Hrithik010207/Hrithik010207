#!/usr/bin/env python3
"""Build the animated SVG assets for the GitHub profile README.

Usage:
    pip install fonttools brotli
    python3 scripts/build_assets.py

Reads data/snapshot.json and writes SVGs to assets/.
All motion is CSS inside each SVG, so it works inside an <img> tag with no scripts.
"""

from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
FONTS = Path(__file__).resolve().parent / "fonts"
SNAP = json.loads((DATA / "snapshot.json").read_text(encoding="utf-8"))

try:
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.varLib.instancer import instantiateVariableFont
except ImportError as exc:  # pragma: no cover
    raise SystemExit("Missing fontTools. Run: pip install fonttools brotli") from exc


# ------------------------------------------------------------------ font helpers


class Face:
    """Turn text into SVG paths so the typography renders everywhere."""

    def __init__(self, filename: str, wght: float | None = None):
        font = TTFont(str(FONTS / filename))
        if wght is not None and "fvar" in font:
            font = instantiateVariableFont(font, {"wght": wght})
        self.upm = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.gs = font.getGlyphSet()
        self.hmtx = font["hmtx"]

    def _advance(self, ch: str, size: float) -> float:
        glyph = self.cmap.get(ord(ch))
        return self.hmtx[glyph][0] * size / self.upm if glyph is not None else size * 0.5

    def width(self, text: str, size: float, ls: float = 0.0) -> float:
        if not text:
            return 0.0
        return sum(self._advance(c, size) for c in text) + ls * (len(text) - 1)

    def path(self, text, x, y, size, fill, ls=0.0, anchor="start", opacity=None, extra=""):
        missing = [c for c in text if ord(c) not in self.cmap]
        if missing:
            raise ValueError(f"Missing glyphs {missing!r} in {text!r}")
        width = self.width(text, size, ls)
        if anchor == "middle":
            x -= width / 2
        elif anchor == "end":
            x -= width
        cmds = []
        cursor = x
        scale = size / self.upm
        for ch in text:
            glyph = self.cmap.get(ord(ch))
            adv = self._advance(ch, size)
            pen = SVGPathPen(self.gs, ntos=lambda v: f"{v:.1f}")
            self.gs[glyph].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
            d = pen.getCommands()
            if d:
                cmds.append(d)
            cursor += adv + ls
        op = f' opacity="{opacity}"' if opacity is not None else ""
        return f'<path d="{" ".join(cmds)}" fill="{fill}"{op}{extra}/>'


SYNE = Face("Syne-800.woff2", 800)
ORBIT = Face("Orbitron-900.woff2", 900)
PIX = Face("PressStart2P-400.woff2")
GROT = Face("SpaceGrotesk-500.woff2", 500)
JBM = Face("JetBrainsMono-500.woff2", 500)


def svg_doc(width: int, height: int, title: str, desc: str, body: str, style: str = "") -> str:
    style_block = f"<style><![CDATA[\n{style}\n]]></style>\n" if style else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">\n'
        f'<title id="title">{escape(title)}</title>\n'
        f'<desc id="desc">{escape(desc)}</desc>\n'
        f"{style_block}{body}\n</svg>\n"
    )


REDUCED_MOTION = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }"


# ------------------------------------------------------------------------- hero

HERO = {
    "dark": dict(
        bg1="#05060F", bg2="#100626", bg3="#031226",
        name="#FFFFFF", sub="#EDF4FF", soft="#A9BCE0",
        dot="#8EA2FF", dot_op="0.17",
        label="#5EF2FF", label2="#FFC24D",
        tick_bg="#0A0E22",
        glitch_a="#FF3CAC", glitch_b="#00E5FF",
        gl_base="#FF3CAC", gl_mid="#A3FF12", gl_end="#FF5CB8",
        y_stops=("#00E5FF", "#7C5CFF", "#FF3CAC", "#FFB800"),
        role_stops=("#5EF2FF", "#A3FF12", "#FFB800", "#FF6BD6"),
        portal1="#0E1440", portal2="#1D1245", portal_border="#FFFFFF", portal_border_op="0.2",
        ring_track="#FFFFFF", ring_track_op="0.14",
        halo_op="0.3", glow_bg_op="0.26",
        gridline="#FFFFFF", gridline_op="0.04",
    ),
    "light": dict(
        bg1="#FFF7EA", bg2="#FFE6F4", bg3="#E2FAFF",
        name="#0B0B2A", sub="#1E1B4B", soft="#4B4A6A",
        dot="#1B1740", dot_op="0.10",
        label="#0E7490", label2="#B45309",
        tick_bg="#0B0B2A",
        glitch_a="#FF3CAC", glitch_b="#00D9F5",
        gl_base="#FF3CAC", gl_mid="#7C3AED", gl_end="#0891B2",
        y_stops=("#7C3AED", "#DB2777", "#D97706", "#0891B2"),
        role_stops=("#0E7490", "#4D7C0F", "#C2410C", "#BE185D"),
        portal1="#0E1440", portal2="#1D1245", portal_border="#0B0B2A", portal_border_op="0.25",
        ring_track="#0B0B2A", ring_track_op="0.18",
        halo_op="0.24", glow_bg_op="0.16",
        gridline="#0B0B2A", gridline_op="0.05",
    ),
}


def _sticker(face, label, cx, cy, deg, bg, fg, bob_cls, size=13.5, ls=0.6, padx=13, h=30):
    tw = face.width(label, size, ls)
    w = tw + padx * 2
    text = face.path(label, 0, 4.8, size, fg, ls=ls, anchor="middle")
    return (
        f'<g transform="translate({cx} {cy}) rotate({deg})"><g class="bob {bob_cls}">'
        f'<rect x="{-w / 2 + 2:.1f}" y="{-h / 2 + 4:.1f}" width="{w:.1f}" height="{h}" rx="9" fill="#000000" opacity="0.22"/>'
        f'<rect x="{-w / 2:.1f}" y="{-h / 2:.1f}" width="{w:.1f}" height="{h}" rx="9" fill="{bg}" stroke="#FFFFFF" stroke-width="2"/>'
        f"{text}</g></g>"
    )


def hero(mode: str) -> str:
    W, H = 1280, 430
    p = HERO[mode]

    name = "HRITHIK"
    name_size = 114
    while SYNE.width(name, name_size) > 680:
        name_size -= 1
    name_base = 194
    y_size = name_size
    y_width = SYNE.width("Y.", y_size)

    # roles line beside the gradient "Y."
    roles = "EMBEDDED x IOT x DATA x FULL-STACK"
    roles_x = 64 + y_width + 30
    roles_size = 19.0
    while ORBIT.width(roles, roles_size, 1.0) > (W - 54 - roles_x):
        roles_size -= 0.5
    roles_w = ORBIT.width(roles, roles_size, 1.0)
    roles_y = 254
    meta = "CHENNAI // SRM RAMAPURAM"
    meta_y = 287

    name_main = SYNE.path(name, 64, name_base, name_size, p["name"])
    name_ga = SYNE.path(name, 69, name_base + 5, name_size, p["glitch_a"], opacity=0.92)
    name_gb = SYNE.path(name, 60, name_base - 4, name_size, p["glitch_b"], opacity=0.82)
    y_path = SYNE.path("Y.", 64, 300, y_size, "url(#ygrad)")
    roles_path = ORBIT.path(roles, roles_x, roles_y, roles_size, "url(#rolegrad)", ls=1.0)
    meta_path = PIX.path(meta, roles_x, meta_y, 10, p["label2"], ls=0.2)
    label_text = PIX.path("/// SIGNAL ENGINEER", 64, 64, 13, p["label"], ls=0.6)
    label_w = PIX.width("/// SIGNAL ENGINEER", 13, 0.6)

    # portal
    cx, cy = 1024, 172
    def arc_dot(ang, r, rad, color, delay_cls=""):
        a = math.radians(ang)
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" fill="{color}"/>'

    orbit_a = "".join([
        arc_dot(22, 150, 7.5, "#A3FF12"),
        arc_dot(142, 150, 5.5, "#FFB800"),
        arc_dot(262, 150, 6.5, "#FF5CB8"),
    ])
    orbit_b = "".join([
        arc_dot(80, 126, 4.5, "#5EF2FF"),
        arc_dot(200, 126, 4.5, "#FFFFFF"),
        arc_dot(320, 126, 4.5, "#FFB800"),
    ])

    ecg_pts = (
        f"{cx - 78},{cy + 46} {cx - 46},{cy + 46} {cx - 32},{cy + 30} {cx - 16},{cy + 68} "
        f"{cx},{cy + 34} {cx + 12},{cy + 46} {cx + 78},{cy + 46}"
    )

    stickers = "".join([
        _sticker(ORBIT, "ESP32", 882, 54, -8, "#5EF2FF", "#05060F", "b1"),
        _sticker(ORBIT, "LoRa", 1160, 92, 8, "#FF4FA3", "#FFFFFF", "b2"),
        _sticker(ORBIT, "REACT", 1180, 238, -7, "#A3FF12", "#06140A", "b3"),
        _sticker(ORBIT, "PY", 878, 250, 7, "#FFB800", "#1A0F00", "b4"),
        _sticker(ORBIT, "POWER BI", 1008, 326, -3, "#B388FF", "#0D0620", "b5"),
    ])

    # ticker
    tick_top = 372
    tick_h = H - tick_top
    tick_items = [("SENSE", "#5EF2FF"), ("THINK", "#FFB800"), ("SHIP", "#FF6BD6"), ("CONNECT", "#A3FF12")]
    tick_size, tick_ls, tick_gap = 20, 2.0, 56
    seq_parts, sx = [], 0.0
    for word, col in tick_items:
        seq_parts.append(ORBIT.path(word, sx, 36, tick_size, col, ls=tick_ls))
        sx += ORBIT.width(word, tick_size, tick_ls)
        star_x, star_y = sx + tick_gap / 2, 29
        seq_parts.append(
            f'<path d="M {star_x:.1f} {star_y - 9} L {star_x + 2.6:.1f} {star_y - 2.6} '
            f'L {star_x + 9:.1f} {star_y} L {star_x + 2.6:.1f} {star_y + 2.6} '
            f'L {star_x:.1f} {star_y + 9} L {star_x - 2.6:.1f} {star_y + 2.6} '
            f'L {star_x - 9:.1f} {star_y} L {star_x - 2.6:.1f} {star_y - 2.6} Z" '
            f'fill="#FFFFFF" opacity="0.9"/>'
        )
        sx += tick_gap
    seq_w = sx
    copies = math.ceil((W + seq_w) / seq_w)
    seq = "".join(seq_parts)
    ticker_pad = 38
    ticker_inner = "".join(
        f'<g transform="translate({k * seq_w + ticker_pad:.1f} 0)">{seq}</g>' for k in range(copies)
    )

    body = f"""
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{p['bg1']}"/><stop offset="0.55" stop-color="{p['bg2']}"/><stop offset="1" stop-color="{p['bg3']}"/>
  </linearGradient>
  <radialGradient id="glowA" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#00E5FF" stop-opacity="{p['glow_bg_op']}"/><stop offset="1" stop-color="#00E5FF" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="glowB" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#FF3CAC" stop-opacity="{p['glow_bg_op']}"/><stop offset="1" stop-color="#FF3CAC" stop-opacity="0"/>
  </radialGradient>
  <linearGradient id="ygrad" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{p['y_stops'][0]}"/><stop offset="0.35" stop-color="{p['y_stops'][1]}"/>
    <stop offset="0.7" stop-color="{p['y_stops'][2]}"/><stop offset="1" stop-color="{p['y_stops'][3]}"/>
  </linearGradient>
  <linearGradient id="rolegrad" gradientUnits="userSpaceOnUse" x1="{roles_x:.1f}" y1="0" x2="{roles_x + roles_w:.1f}" y2="0">
    <stop offset="0" stop-color="{p['role_stops'][0]}"/><stop offset="0.36" stop-color="{p['role_stops'][1]}"/>
    <stop offset="0.68" stop-color="{p['role_stops'][2]}"/><stop offset="1" stop-color="{p['role_stops'][3]}"/>
  </linearGradient>
  <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#5EF2FF"/><stop offset="0.3" stop-color="#A3FF12"/>
    <stop offset="0.55" stop-color="#FFB800"/><stop offset="0.78" stop-color="#FF4FA3"/><stop offset="1" stop-color="#B388FF"/>
  </linearGradient>
  <linearGradient id="hyGrad" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFFFFF"/><stop offset="0.55" stop-color="#8CF6FF"/><stop offset="1" stop-color="#A3FF12"/>
  </linearGradient>
  <linearGradient id="portalGrad" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="{p['portal1']}"/><stop offset="1" stop-color="{p['portal2']}"/>
  </linearGradient>
  <radialGradient id="portalHalo" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="#7C5CFF" stop-opacity="{p['halo_op']}"/><stop offset="1" stop-color="#7C5CFF" stop-opacity="0"/>
  </radialGradient>
  <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">
    <circle cx="2" cy="2" r="1.6" fill="{p['dot']}" opacity="{p['dot_op']}"/>
  </pattern>
  <pattern id="glines" width="64" height="64" patternUnits="userSpaceOnUse">
    <path d="M 64 0 H 0 V 64" fill="none" stroke="{p['gridline']}" stroke-opacity="{p['gridline_op']}" stroke-width="1"/>
  </pattern>
  <linearGradient id="fadeL" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{p['tick_bg']}"/><stop offset="1" stop-color="{p['tick_bg']}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="fadeR" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{p['tick_bg']}" stop-opacity="0"/><stop offset="1" stop-color="{p['tick_bg']}"/>
  </linearGradient>
  <linearGradient id="tickLine" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#5EF2FF"/><stop offset="0.35" stop-color="#A3FF12"/>
    <stop offset="0.65" stop-color="#FFB800"/><stop offset="1" stop-color="#FF4FA3"/>
  </linearGradient>
  <clipPath id="heroClip"><rect width="{W}" height="{H}" rx="26"/></clipPath>
  <clipPath id="tickClip"><rect x="0" y="{tick_top}" width="{W}" height="{tick_h}"/></clipPath>
</defs>
<g clip-path="url(#heroClip)">
  <rect width="{W}" height="{H}" fill="url(#bg)"/>
  <rect width="{W}" height="{H}" fill="url(#glines)"/>
  <rect width="{W}" height="{H}" fill="url(#dots)"/>
  <circle cx="1050" cy="150" r="360" fill="url(#glowA)"/>
  <circle cx="120" cy="430" r="400" fill="url(#glowB)"/>

  <!-- identity -->
  {label_text}
  <rect x="{64 + label_w + 10:.1f}" y="48" width="9" height="16" rx="1.5" fill="{p['label']}" class="blink"/>
  <g class="ga">{name_ga}</g>
  <g class="gb">{name_gb}</g>
  {name_main}
  {y_path}
  {roles_path}
  {meta_path}

  <!-- portal -->
  <circle cx="{cx}" cy="{cy}" r="270" fill="url(#portalHalo)"/>
  <circle cx="{cx}" cy="{cy}" r="150" fill="none" stroke="{p['ring_track']}" stroke-opacity="{p['ring_track_op']}" stroke-width="2" stroke-dasharray="2 10" class="spin-slow"/>
  <circle cx="{cx}" cy="{cy}" r="126" fill="none" stroke="{p['ring_track']}" stroke-opacity="{p['ring_track_op']}" stroke-width="14"/>
  <circle cx="{cx}" cy="{cy}" r="126" fill="none" stroke="url(#ringGrad)" stroke-width="14" stroke-linecap="round" stroke-dasharray="230 120 140 90 95 116" class="spin-rev"/>
  <circle cx="{cx}" cy="{cy}" r="102" fill="url(#portalGrad)" stroke="{p['portal_border']}" stroke-opacity="{p['portal_border_op']}" stroke-width="1.6"/>
  <circle cx="{cx}" cy="{cy}" r="84" fill="none" stroke="#5EF2FF" stroke-opacity="0.28" stroke-width="1.4" stroke-dasharray="1 7"/>
  {ORBIT.path("HY", cx, cy + 14, 60, "url(#hyGrad)", ls=1.0, anchor="middle")}
  <polyline points="{ecg_pts}" fill="none" stroke="#5EF2FF" stroke-opacity="0.2" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <polyline points="{ecg_pts}" fill="none" stroke="#A3FF12" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" class="ecg"/>
  <g class="orb-a">{orbit_a}</g>
  <g class="orb-b">{orbit_b}</g>
  {stickers}

  <!-- ticker -->
  <rect x="0" y="{tick_top}" width="{W}" height="{tick_h}" fill="{p['tick_bg']}"/>
  <rect x="0" y="{tick_top}" width="{W}" height="2" fill="url(#tickLine)"/>
  <g clip-path="url(#tickClip)"><g transform="translate(0 {tick_top})"><g class="ticker">{ticker_inner}</g></g></g>
  <rect x="0" y="{tick_top}" width="64" height="{tick_h}" fill="url(#fadeL)"/>
  <rect x="{W - 64}" y="{tick_top}" width="64" height="{tick_h}" fill="url(#fadeR)"/>
</g>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="25.5" fill="none" stroke="{p['portal_border']}" stroke-opacity="{p['portal_border_op']}"/>
"""
    style = f"""
.spin-slow {{ animation: spin 30s linear infinite; transform-box: view-box; transform-origin: {cx}px {cy}px; }}
.spin-rev {{ animation: spinrev 16s linear infinite; transform-box: view-box; transform-origin: {cx}px {cy}px; }}
.orb-a {{ animation: spin 11s linear infinite; transform-box: view-box; transform-origin: {cx}px {cy}px; }}
.orb-b {{ animation: spinrev 19s linear infinite; transform-box: view-box; transform-origin: {cx}px {cy}px; }}
.ticker {{ animation: tick {22}s linear infinite; }}
.blink {{ animation: blink 1.1s steps(1) infinite; }}
.ga {{ animation: ga 6.5s steps(1) infinite; }}
.gb {{ animation: gb 6.5s steps(1) infinite; }}
.ecg {{ stroke-dasharray: 46 240; animation: ecg 2.8s linear infinite; }}
.bob {{ animation: bob 4.4s ease-in-out infinite; }}
.b1 {{ animation-delay: -0.2s; }} .b2 {{ animation-delay: -1.4s; }} .b3 {{ animation-delay: -2.5s; }}
.b4 {{ animation-delay: -3.3s; }} .b5 {{ animation-delay: -0.9s; }}
@keyframes spin {{ to {{ transform: rotate(360deg); }} }}
@keyframes spinrev {{ to {{ transform: rotate(-360deg); }} }}
@keyframes tick {{ from {{ transform: translateX(0); }} to {{ transform: translateX(-{seq_w:.1f}px); }} }}
@keyframes blink {{ 0%, 55% {{ opacity: 1; }} 56%, 100% {{ opacity: 0; }} }}
@keyframes bob {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-7px); }} }}
@keyframes ga {{ 0%, 88%, 100% {{ transform: translate(0, 0); }} 89% {{ transform: translate(-3px, 1px); }} 91% {{ transform: translate(3px, -1px); }} 93% {{ transform: translate(-2px, 2px); }} 95% {{ transform: translate(2px, 0); }} }}
@keyframes gb {{ 0%, 87%, 100% {{ transform: translate(0, 0); }} 90% {{ transform: translate(3px, -2px); }} 92% {{ transform: translate(-3px, 1px); }} 94% {{ transform: translate(1px, -2px); }} 96% {{ transform: translate(-1px, 1px); }} }}
@keyframes ecg {{ from {{ stroke-dashoffset: 286; }} to {{ stroke-dashoffset: 0; }} }}
{REDUCED_MOTION}
"""
    return svg_doc(
        W, H,
        "HRITHIK Y — signal engineer",
        "Animated banner. HRITHIK Y, embedded systems, IoT, data and full-stack. Chennai, India. "
        "Signal chain: sense, think, ship, connect.",
        body, style,
    )


# ---------------------------------------------------------------- section headers

HEADERS = [
    ("01", "BINARY SELF", "#39FF88", "#00E5FF", "#FF3CAC", "BIN_FILE // 0x48 0x59"),
    ("02", "TELEMETRY", "#00E5FF", "#7C5CFF", "#FFB800", "SNAP_STAMP // 18.12.2026"),
    ("03", "BONSAI", "#A3FF12", "#FFB800", "#FF6B9D", "GROW_DAILY // GIT-BONSAI"),
    ("04", "ARSENAL", "#FFB800", "#FF6B35", "#FF3CAC", "STACK_LOAD // 5 LAYERS"),
    ("05", "BUILDS", "#00E5FF", "#A3FF12", "#FFB800", "OPEN_CARD // CLICK_ME"),
    ("06", "FORKS", "#B388FF", "#FF6B9D", "#00E5FF", "FORK_TREE // CREDITS"),
    ("07", "CONNECT", "#FFB800", "#FF3CAC", "#00E5FF", "PING_ME // OPEN_LINK"),
]


def header_svg(index, title, c1, c2, c3, token):
    W, H = 1280, 88
    title_size = 40
    while SYNE.width(title, title_size) > 760:
        title_size -= 1
    title_x = 168
    title_w = SYNE.width(title, title_size)
    bar_w = min(max(title_w, 170), 380)
    body = f"""
<defs>
  <linearGradient id="bar" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{c1}"/><stop offset="0.5" stop-color="{c2}"/><stop offset="1" stop-color="{c3}"/>
  </linearGradient>
  <linearGradient id="glow" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{c1}" stop-opacity="0"/><stop offset="0.5" stop-color="{c2}" stop-opacity="0.22"/><stop offset="1" stop-color="{c3}" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="shine" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.16"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
  <pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(-28)">
    <line x1="0" y1="0" x2="0" y2="14" stroke="#FFFFFF" stroke-opacity="0.055" stroke-width="2"/>
  </pattern>
  <clipPath id="hc"><rect width="{W}" height="{H}" rx="16"/></clipPath>
</defs>
<g clip-path="url(#hc)">
  <rect width="{W}" height="{H}" fill="#060812"/>
  <rect x="740" width="540" height="{H}" fill="url(#glow)"/>
  <rect width="{W}" height="{H}" fill="url(#hatch)"/>
  <rect x="0" y="0" width="9" height="{H}" fill="url(#bar)"/>
  {ORBIT.path(index, 30, 61, 44, c1)}
  {PIX.path("///", 118, 54, 11, c2, ls=0.4)}
  {SYNE.path(title, title_x, 58, title_size, "#FFFFFF", ls=0.5)}
  <rect x="{title_x}" y="68" width="{bar_w:.1f}" height="4" rx="2" fill="url(#bar)"/>
  <circle cx="{W - 42}" cy="64" r="4.5" fill="{c3}" class="blink"/>
  {PIX.path(token, W - 38, 44, 10, c2, ls=0.4, anchor="end")}
  <rect x="-180" y="0" width="200" height="{H}" fill="url(#shine)" class="sweep"/>
</g>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="#FFFFFF" stroke-opacity="0.12"/>
"""
    style = f"""
.sweep {{ animation: sweep 5.8s linear infinite; }}
.blink {{ animation: blink 1.5s steps(1) infinite; }}
@keyframes sweep {{ from {{ transform: translateX(0); }} to {{ transform: translateX({W + 420}px); }} }}
@keyframes blink {{ 0%, 62% {{ opacity: 1; }} 63%, 100% {{ opacity: 0.12; }} }}
{REDUCED_MOTION}
"""
    return svg_doc(W, H, f"{index} — {title.title()}", f"Neon section header: {index} {title.title()}.", body, style)


# --------------------------------------------------------------------- telemetry

TEL = {
    "dark": dict(
        panel="#070812", border="#242B50", tile="#0B0F22",
        label="#B3BEE0", sub="#8B97BE", text="#FFFFFF",
        accents=["#00E5FF", "#A3FF12", "#FFB800", "#FF3CAC", "#A78BFA"],
        topbar=False, tint_op="0.26", stroke_op="0.34", shine=True, stat_fill=True,
    ),
    "light": dict(
        panel="#FFF9F0", border="#E7D5BF", tile="#FFFFFF",
        label="#6B6280", sub="#7B7191", text="#14112E",
        accents=["#0E7490", "#4D7C0F", "#B45309", "#DB2777", "#6D28D9"],
        topbar=True, tint_op="0.08", stroke_op="0.34", shine=False, stat_fill=True,
    ),
}


def _tel_icon(i, cx, cy, c):
    if i == 0:
        return (
            f'<g fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">'
            f'<rect x="{cx - 13}" y="{cy - 12}" width="21" height="15" rx="3.5"/>'
            f'<path d="M {cx - 7} {cy + 8} H {cx + 7} a4 4 0 0 1 4 4"/></g>'
        )
    if i == 1:
        pts = []
        for k in range(10):
            ang = math.radians(-90 + k * 36)
            r = 13 if k % 2 == 0 else 5.6
            pts.append(f"{cx + math.cos(ang) * r:.1f},{cy + math.sin(ang) * r:.1f}")
        return f'<polygon points="{" ".join(pts)}" fill="none" stroke="{c}" stroke-width="2.2" stroke-linejoin="round"/>'
    if i == 2:
        return (
            f'<g fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round">'
            f'<circle cx="{cx}" cy="{cy - 6}" r="6"/>'
            f'<path d="M {cx - 12} {cy + 12} a12 12 0 0 1 24 0"/></g>'
        )
    if i == 3:
        return (
            f'<polyline points="{cx - 15},{cy + 1} {cx - 8},{cy + 1} {cx - 4},{cy - 8} {cx + 1},{cy + 10} '
            f'{cx + 5},{cy - 3} {cx + 8},{cy + 1} {cx + 15},{cy + 1}" fill="none" stroke="{c}" '
            f'stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    return (
        f'<g fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round">'
        f'<circle cx="{cx}" cy="{cy}" r="6.5"/>'
        f'<line x1="{cx - 15}" y1="{cy}" x2="{cx - 6.5}" y2="{cy}"/>'
        f'<line x1="{cx + 6.5}" y1="{cy}" x2="{cx + 15}" y2="{cy}"/></g>'
    )


def telemetry(mode: str) -> str:
    p = TEL[mode]
    st = SNAP["stats"]
    con = SNAP["contributions"]
    tiles = [
        ("REPOS", f"{st['public_repos']:02d}", f"{st['owned_repos']} OWNED / {st['forks']} FORKS"),
        ("STARS", f"{st['stars_total']:02d}", "URBANPAL 1 / FORK 2"),
        ("FOLLOWERS", f"{st['followers']:02d}", f"FOLLOWING {st['following']}"),
        ("CONTRIBUTIONS", f"{con['total']:02d}", f"{con['active_days']} ACTIVE DAYS"),
        ("COMMITS", f"{st['own_repo_commits']:02d}", "OWNED REPOS"),
    ]
    W, H = 1280, 212
    TM, GAP, TW, TY, TH = 30, 15, 232, 24, 164
    defs, parts = [], []
    for i, (label, num, sub) in enumerate(tiles):
        x = TM + i * (TW + GAP)
        acc = p["accents"][i]
        defs.append(
            f'<linearGradient id="tg{i}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{acc}" stop-opacity="{p["tint_op"]}"/>'
            f'<stop offset="1" stop-color="{acc}" stop-opacity="0.015"/></linearGradient>'
        )
        tile = [
            f'<rect x="{x}" y="{TY}" width="{TW}" height="{TH}" rx="18" fill="{p["tile"]}"/>',
            f'<rect x="{x}" y="{TY}" width="{TW}" height="{TH}" rx="18" fill="url(#tg{i})"/>',
            f'<rect x="{x + 0.8}" y="{TY + 0.8}" width="{TW - 1.6}" height="{TH - 1.6}" rx="17.2" fill="none" stroke="{acc}" stroke-opacity="{p["stroke_op"]}" stroke-width="1.4"/>',
            f'<rect class="tglow" style="animation-delay:-{i * 0.45:.2f}s" x="{x + 0.8}" y="{TY + 0.8}" width="{TW - 1.6}" height="{TH - 1.6}" rx="17.2" fill="none" stroke="{acc}" stroke-width="1.8"/>',
        ]
        if p["topbar"]:
            tile.append(f'<rect x="{x + 18}" y="{TY}" width="54" height="5" rx="2.5" fill="{acc}"/>')
        else:
            tile.append(f'<rect x="{x}" y="{TY + 26}" width="5" height="{TH - 52}" rx="2.5" fill="{acc}"/>')
        tile.append(GROT.path(label, x + 20, TY + 44, 13.2, p["label"], ls=1.3))
        tile.append(ORBIT.path(f"0{i + 1}", x + TW - 18, TY + 40, 11.5, acc, anchor="end"))
        tile.append(_tel_icon(i, x + TW - 40, TY + 82, acc))
        tile.append(ORBIT.path(num, x + 20, TY + 114, 58, acc))
        tile.append(GROT.path(sub, x + 20, TY + 146, 11.2, p["sub"], ls=0.7))
        parts.append("".join(tile))

    shine_layer = ""
    if p["shine"]:
        shine_layer = (
            '<g clip-path="url(#panelClip)">'
            '<rect x="-170" y="0" width="170" height="212" fill="url(#shineGrad)" class="shinesweep"/></g>'
        )
    body = f"""
<defs>
  {''.join(defs)}
  <linearGradient id="shineGrad" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/><stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.07"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
  <clipPath id="panelClip"><rect width="{W}" height="{H}" rx="20"/></clipPath>
</defs>
<rect width="{W}" height="{H}" rx="20" fill="{p['panel']}"/>
{''.join(parts)}
{shine_layer}
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="none" stroke="{p['border']}"/>
"""
    style = f"""
.tglow {{ animation: tglow 3.8s ease-in-out infinite; }}
.shinesweep {{ animation: sh 6.5s linear infinite; }}
@keyframes tglow {{ 0%, 100% {{ opacity: 0.25; }} 50% {{ opacity: 1; }} }}
@keyframes sh {{ from {{ transform: translateX(0); }} to {{ transform: translateX(1700px); }} }}
{REDUCED_MOTION}
"""
    return svg_doc(
        W, H,
        f"Telemetry snapshot — 18 Dec 2026 ({mode})",
        "8 public repos (4 owned, 4 forks), 3 stars, 14 followers, 80 contributions in the last year, "
        "64 commits in owned repos.",
        body, style,
    )


# ----------------------------------------------------------------- contributions

CONTRIB = {
    "dark": dict(
        panel="#070812", border="#242B50", divider="#1D2445", text="#FFFFFF",
        muted="#7F8DB3", stat_labels="#93A0C4",
        cells=["#141A33", "#0E7490", "#22D3EE", "#A3FF12", "#FF3CAC"],
        stats=["#A3FF12", "#00E5FF", "#FF5CB8"],
        peak_glow="#FF3CAC", dots="#8EA2FF", dot_op="0.10",
    ),
    "light": dict(
        panel="#FFF9F0", border="#E7D5BF", divider="#E9DAC8", text="#14112E",
        muted="#7B7191", stat_labels="#6B6280",
        cells=["#EFE4D4", "#A5F3FC", "#22D3EE", "#84CC16", "#EC4899"],
        stats=["#4D7C0F", "#0E7490", "#DB2777"],
        peak_glow="#EC4899", dots="#1B1740", dot_op="0.07",
    ),
}


def _sunday(d: dt.date) -> dt.date:
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def contributions(mode: str) -> str:
    p = CONTRIB[mode]
    con = SNAP["contributions"]
    W, H = 1280, 288
    days = sorted((tuple(x) for x in con["days"]), key=lambda x: x[0])
    weeks = sorted({_sunday(dt.date.fromisoformat(d)) for d, _, _ in days})
    col_of = {w: i for i, w in enumerate(weeks)}
    x0, y0, pitch, cell = 34, 62, 18.6, 14

    cells = []
    for d, n, lvl in days:
        date = dt.date.fromisoformat(d)
        col = col_of[_sunday(date)]
        row = (date.weekday() + 1) % 7
        cx = x0 + col * pitch
        cy = y0 + row * pitch
        label = (
            f"{n} contributions on {date.strftime('%b %d, %Y')}"
            if n
            else f"No contributions on {date.strftime('%b %d, %Y')}"
        )
        cls = "cell" if lvl >= 1 else ""
        extra = ""
        if cls:
            delay = (col * 0.07 + row * 0.09) % 3.4
            extra = f' class="{cls}" style="animation-delay:-{delay:.2f}s"'
            if int(lvl) == 4:
                extra = f' class="cell hot" style="animation-delay:-{delay:.2f}s"'
        cells.append(
            f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="3.6" '
            f'fill="{p["cells"][int(lvl)]}"{extra}><title>{escape(label)}</title></rect>'
        )

    # month labels
    month_labels = []
    seen = set()
    first_date = dt.date.fromisoformat(days[0][0])
    month_labels.append((0, first_date.strftime("%b").upper()))
    seen.add((first_date.year, first_date.month))
    for i, w in enumerate(weeks):
        week_dates = sorted(
            dt.date.fromisoformat(d) for d, _, _ in days if _sunday(dt.date.fromisoformat(d)) == w
        )
        for date in week_dates:
            if date.day <= 7 and (date.year, date.month) not in seen:
                seen.add((date.year, date.month))
                month_labels.append((i, date.strftime("%b").upper()))
    month_parts = []
    last_right = -999.0
    for i, m in month_labels:
        mx = x0 + i * pitch
        mw = GROT.width(m, 12.5, 0.9)
        if mx < last_right + 12:
            mx = last_right + 12
        month_parts.append(GROT.path(m, mx, 48, 12.5, p["muted"], ls=0.9))
        last_right = mx + mw
    months = "".join(month_parts)

    # legend
    legend = [GROT.path("LESS", x0, 222, 11.5, p["muted"], ls=1.0)]
    lx = x0 + 42
    for i in range(5):
        legend.append(
            f'<rect x="{lx + i * 17}" y="211" width="12" height="12" rx="3" fill="{p["cells"][i]}"/>'
        )
    legend.append(GROT.path("MORE", lx + 5 * 17 + 4, 222, 11.5, p["muted"], ls=1.0))
    peak = con["peak"]
    peak_date = dt.date.fromisoformat(peak["date"]).strftime("%d %b %Y").upper()
    legend.append(PIX.path("///", lx + 5 * 17 + 60, 220, 9.5, p["stats"][2], ls=0.3))
    legend.append(GROT.path(f"PEAK {peak['count']} / {peak_date}", lx + 5 * 17 + 100, 222, 11.5, p["muted"], ls=1.0))
    snap_txt = dt.date.fromisoformat(SNAP["snapshot_date"]).strftime("%d %b %Y").upper()
    legend.append(GROT.path(f"SNAPSHOT {snap_txt}", 1022, 222, 11.5, p["muted"], ls=1.0, anchor="end"))

    # right stats
    stats = [
        (str(con["total"]), "CONTRIBUTIONS", p["stats"][0], 86),
        (str(con["active_days"]), "ACTIVE DAYS", p["stats"][1], 158),
        (str(con["longest_streak"]), "BEST STREAK", p["stats"][2], 230),
    ]
    stat_parts = []
    for num, label, col, base in stats:
        stat_parts.append(ORBIT.path(num, 1062, base, 58, col))
        stat_parts.append(GROT.path(label, 1064, base + 20, 12.6, p["stat_labels"], ls=1.4))
    stat_parts.append(f'<circle cx="1246" cy="48" r="4.5" fill="{p["stats"][2]}" class="blink"/>')

    body = f"""
<defs>
  <pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
    <circle cx="2" cy="2" r="1.4" fill="{p['dots']}" opacity="{p['dot_op']}"/>
  </pattern>
  <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{p['stats'][1]}" stop-opacity="0.16"/>
    <stop offset="0.5" stop-color="{p['stats'][0]}" stop-opacity="0.16"/>
    <stop offset="1" stop-color="{p['stats'][2]}" stop-opacity="0.16"/>
  </linearGradient>
  <clipPath id="panelClip"><rect width="{W}" height="{H}" rx="20"/></clipPath>
</defs>
<rect width="{W}" height="{H}" rx="20" fill="{p['panel']}"/>
<rect width="{W}" height="{H}" rx="20" fill="url(#dots)"/>
<rect x="34" y="22" width="6" height="22" rx="3" fill="{p['stats'][1]}"/>
{months}
{''.join(cells)}
{''.join(legend)}
<line x1="1038" y1="38" x2="1038" y2="250" stroke="{p['divider']}"/>
{''.join(stat_parts)}
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="19.5" fill="none" stroke="{p['border']}"/>
"""
    style = f"""
.cell {{ animation: cellPulse 3.6s ease-in-out infinite; }}
.hot {{ filter: drop-shadow(0 0 5px {p['peak_glow']}); }}
.blink {{ animation: blink 1.8s ease-in-out infinite; }}
@keyframes cellPulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.42; }} }}
@keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.25; }} }}
{REDUCED_MOTION}
"""
    start = dt.date.fromisoformat(con["range"][0]).strftime("%d %b %Y").lstrip("0")
    end = dt.date.fromisoformat(con["range"][1]).strftime("%d %b %Y").lstrip("0")
    return svg_doc(
        W, H,
        f"Contribution pulse — last 12 months ({mode})",
        f"{con['total']} contributions across {con['active_days']} active days from {start} to {end}. "
        f"Longest streak {con['longest_streak']} days. Peak day {peak['count']} contributions on {peak_date.title()}.",
        body, style,
    )


# -------------------------------------------------------------------------- main


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    outputs: dict[str, str] = {}
    for mode in ("dark", "light"):
        outputs[f"hero-{mode}.svg"] = hero(mode)
        outputs[f"telemetry-{mode}.svg"] = telemetry(mode)
        outputs[f"contributions-{mode}.svg"] = contributions(mode)
    for index, title, c1, c2, c3, token in HEADERS:
        slug = title.lower().replace(" ", "-")
        outputs[f"hdr-{slug}.svg"] = header_svg(index, title, c1, c2, c3, token)

    for name, content in outputs.items():
        path = ASSETS / name
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
