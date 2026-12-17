"""Draw the images of the profile README (assets/*.svg): electric-blue "signal" art on pure black.

Glowing wave fields of scan lines, like a hologram or a depth scan. All lettering is converted to
vector paths (Unbounded and JetBrains Mono, both SIL OFL, in scripts/fonts), so every image looks
the same everywhere without web fonts. Text is never smaller than 13px and never animated, so it
stays readable; only the artwork moves.

The activity panel reads live numbers from the GitHub API; .github/workflows/profile-art.yml
re-runs this daily.

    pip install fonttools
    GITHUB_TOKEN=... python scripts/generate.py
"""

import json
import math
import os
import random
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "scripts" / "fonts"
USER = "kash-if10"
W = 880

BLACK, CARD, EDGE = "#000000", "#040A18", "#2A5BD7"
BLUE, BRIGHT, ICE, WHITE = "#2F6BFF", "#5AA2FF", "#C4DCFF", "#F5F9FF"
DEEP = "#0B1F55"
WARN = "#FF6B8B"


# --- lettering ------------------------------------------------------------------------------

class Face:
    def __init__(self, file: str, wght: int | None = None):
        font = TTFont(FONTS / file)
        self.glyphs = font.getGlyphSet(location={"wght": wght} if wght else None)
        self.cmap = font.getBestCmap()
        self.upm = font["head"].unitsPerEm

    def _g(self, c):
        return self.glyphs[self.cmap.get(ord(c), self.cmap[ord("?")])]

    def width(self, s, size, spacing=0.0):
        return sum(self._g(c).width for c in s) * size / self.upm + spacing * max(len(s) - 1, 0)

    def path(self, s, x, y, size, spacing=0.0):
        scale = size / self.upm
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        cx = x
        for c in s:
            g = self._g(c)
            g.draw(TransformPen(pen, (scale, 0, 0, -scale, cx, y)))
            cx += g.width * scale + spacing
        return pen.getCommands()


DISPLAY = Face("Unbounded.ttf", 800)
HEAD = Face("Unbounded.ttf", 600)
MONO = Face("JetBrainsMono.ttf", 500)
MONO_B = Face("JetBrainsMono.ttf", 800)


def text(s, x, y, size, face=MONO, fill=WHITE, anchor="start", spacing=0.0, glow=None):
    w = face.width(s, size, spacing)
    x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    d = face.path(s, x0, y, size, spacing)
    f = f' filter="url(#{glow})"' if glow else ""
    return f'<path d="{d}" fill="{fill}"{f}/>'


# --- shared pieces --------------------------------------------------------------------------

def defs(extra="") -> str:
    return f"""<defs>
  <filter id="bloom" x="-20%" y="-40%" width="140%" height="180%">
    <feGaussianBlur stdDeviation="2.2" result="b1"/><feGaussianBlur stdDeviation="7" result="b2"/>
    <feMerge><feMergeNode in="b2"/><feMergeNode in="b1"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="halo" x="-10%" y="-40%" width="120%" height="180%">
    <feGaussianBlur in="SourceAlpha" stdDeviation="9" result="b"/>
    <feFlood flood-color="{BLUE}" flood-opacity=".85"/><feComposite in2="b" operator="in" result="g"/>
    <feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="soft"><feGaussianBlur stdDeviation="18"/></filter>
  <pattern id="scan" width="4" height="4" patternUnits="userSpaceOnUse">
    <rect width="4" height="1.4" fill="#000" opacity=".35"/></pattern>
  {extra}
</defs>"""


def card(x, y, w, h, rx=14) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{CARD}"/>'
            f'<rect x="{x + .75}" y="{y + .75}" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}" fill="none" '
            f'stroke="{EDGE}" stroke-width="1.5" stroke-opacity=".9"/>')


def svg(w, h, body, title, style="", extra_defs="") -> str:
    title = escape(title, {'"': "&quot;"})
    st = f"<style>{style}</style>" if style else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{st}{defs(extra_defs)}{body}</svg>\n')


def wavefield(top, bottom, lines, seed, amp=60, width=W, peak_x=None, step=5) -> str:
    """Ridgeline field of glowing scan lines, periodic over ``width`` so it can scroll forever.

    Each line is drawn twice side by side (0..2*width); the group slides by -width and loops.
    Lines are drawn back to front with a black fill under them, so nearer ridges hide farther ones.
    """
    rnd = random.Random(seed)
    waves = [(k, rnd.uniform(.4, 1), rnd.uniform(0, 2 * math.pi)) for k in (1, 2, 3, 5, 7)]
    norm = sum(c for _, c, _ in waves)
    out = []
    for i in range(lines):
        t = i / (lines - 1)                     # 0 = far, 1 = near
        base = top + (bottom - top) * t ** 1.35
        a = amp * (.25 + .9 * t)
        shift = i * .35
        pts = []
        for x in range(0, 2 * width + step, step):
            u = 2 * math.pi * x / width
            v = sum(c * math.sin(k * u + p + shift * k * .3) for k, c, p in waves)
            v = (abs(v) / norm) ** 1.5                                  # 0..1
            if peak_x is not None:
                d = min(abs(x - peak_x), abs(x - peak_x - width), abs(x - peak_x + width))
                v = .55 * v + .9 * math.exp(-(d / 150) ** 2)
            wiggle = (.6 + 1.2 * t) * math.sin(2 * math.pi * x / 9 + i)       # fine "scan" texture of the pin
            pts.append((x, base - a * v + wiggle))
        d = "M" + " L".join(f"{x},{y:.1f}" for x, y in pts)
        fill_d = d + f" L{2 * width},{bottom + 40} L0,{bottom + 40} Z"
        col = WHITE if i % 6 == 5 else (BRIGHT if t > .55 else BLUE)
        op = .25 + .75 * t
        out.append(f'<path d="{fill_d}" fill="{BLACK}"/>'
                   f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{.7 + 1.0 * t:.2f}" stroke-opacity="{op:.2f}"/>')
    return "".join(out)


# --- banner ---------------------------------------------------------------------------------

def banner() -> str:
    H = 360
    b = [f'<clipPath id="bc"><rect width="{W}" height="{H}" rx="16"/></clipPath><g clip-path="url(#bc)">',
         f'<rect width="{W}" height="{H}" fill="{BLACK}"/>',
         f'<ellipse cx="640" cy="250" rx="300" ry="120" fill="{BLUE}" opacity=".35" filter="url(#soft)"/>',
         f'<g filter="url(#bloom)"><g class="drift">{wavefield(185, H + 30, 42, 11, amp=120, peak_x=650)}</g></g>',
         f'<rect width="{W}" height="{H}" fill="url(#shade)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#scan)"/>',
         f'<rect class="sweep" x="0" y="0" width="{W}" height="2" fill="{ICE}" opacity=".55" filter="url(#bloom)"/>']
    # lettering: static, bright, large
    b.append(text("KASHIF EQUBAL", 44, 96, 50, face=DISPLAY, fill=WHITE, spacing=1, glow="halo"))
    b.append(f'<rect x="46" y="118" width="40" height="4" rx="2" fill="{BRIGHT}"/>')
    b.append(text("DATA ENGINEER", 98, 126, 21, face=HEAD, fill=BRIGHT, spacing=5))
    b.append(text("SQL · Python · SAP HANA · Azure Data Factory", 46, 166, 17, face=MONO_B, fill=ICE))
    b.append(text("IBM  /  Bengaluru, India", 46, 194, 17, face=MONO, fill=ICE))
    b.append(f'<g transform="translate(46 216)"><rect width="246" height="34" rx="17" fill="{DEEP}" stroke="{BRIGHT}" stroke-width="1.5"/>'
             f'<circle cx="20" cy="17" r="5" fill="{BRIGHT}" class="ping"/>'
             + text("TRANSMITTING DATA", 36, 23, 14, face=MONO_B, fill=WHITE, spacing=1) + "</g>")
    b.append("</g>")
    b.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="none" stroke="{EDGE}" stroke-width="2"/>')
    style = (f".drift{{animation:drift 40s linear infinite}}@keyframes drift{{to{{transform:translateX(-{W}px)}}}}"
             f".sweep{{animation:sweep 6s ease-in-out infinite}}@keyframes sweep{{0%{{transform:translateY(0)}}100%{{transform:translateY({H}px)}}}}"
             ".ping{animation:ping 1.6s ease-in-out infinite}@keyframes ping{50%{opacity:.25}}")
    shade = (f'<linearGradient id="shade" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".92"/>'
             f'<stop offset=".42" stop-color="#000" stop-opacity=".55"/><stop offset=".62" stop-color="#000" stop-opacity="0"/></linearGradient>')
    return svg(W, H, "".join(b), "Kashif Equbal - Data Engineer. SQL, Python, SAP HANA, Azure Data Factory. IBM, Bengaluru, India.",
               style, shade)


# --- status strip and section headers -------------------------------------------------------

STATUS = [("OPEN TO", "data engineering collabs"), ("BASED IN", "Bengaluru, India"), ("BUILDING", "ETL at IBM")]


def status() -> str:
    H = 64
    gap = 14
    cw = (W - 2 * gap) / 3
    b = []
    for i, (k, v) in enumerate(STATUS):
        x = i * (cw + gap)
        b.append(card(x + 1, 6, cw - 2, H - 12, rx=26))
        b.append(f'<circle cx="{x + 28:.0f}" cy="32" r="6" fill="{BRIGHT}" filter="url(#bloom)"/>')
        b.append(text(k, x + 46, 30, 12.5, face=MONO_B, fill=BRIGHT, spacing=1.5))
        b.append(text(v, x + 46, 48, 15, face=MONO_B, fill=WHITE))
    return svg(W, H, "".join(b), "; ".join(f"{k.title()}: {v}" for k, v in STATUS))


def header(num: str, title: str) -> str:
    H = 72
    tw = HEAD.width(title, 26, 2)
    x1 = 70 + tw + 22
    rnd = random.Random(title)
    pts = []
    for x in range(int(x1), W - 6, 4):
        pts.append(f"{x},{40 + 5 * math.sin(x / 14 + rnd.uniform(0, 1)) * math.sin(x / 61):.1f}")
    b = [text(num, 4, 47, 16, face=MONO_B, fill=BRIGHT),
         f'<rect x="38" y="24" width="2" height="30" fill="{BRIGHT}"/>',
         text(title, 56, 50, 26, face=HEAD, fill=WHITE, spacing=2, glow="halo"),
         f'<polyline points="{" ".join(pts)}" fill="none" stroke="{BRIGHT}" stroke-width="2" stroke-dasharray="3 5" class="flow" filter="url(#bloom)"/>']
    style = ".flow{animation:flow 1.4s linear infinite}@keyframes flow{to{stroke-dashoffset:-16}}"
    return svg(W, H, "".join(b), title.title(), style)


# --- animated pipeline ---------------------------------------------------------------------

def pipeline() -> str:
    H = 236
    b = [card(1, 1, W - 2, H - 2),
         text("live_pipeline.etl", 26, 38, 16, face=MONO_B, fill=BRIGHT),
         f'<circle cx="{26 + MONO_B.width("live_pipeline.etl", 16) + 18:.0f}" cy="32" r="5" fill="{BRIGHT}" class="ping" filter="url(#bloom)"/>',
         text("RUNNING", 26 + MONO_B.width("live_pipeline.etl", 16) + 30, 38, 14, face=MONO_B, fill=WHITE),
         text("validated · loaded · reconciled", W - 26, 38, 14, face=MONO, fill=ICE, anchor="end")]
    nodes = ["SOURCES", "EXTRACT", "CLEANSE", "TRANSFORM", "VALIDATE", "LOAD", "TARGET"]
    subs = ["legacy files", "SQL · eHub", "dedupe · fix", "map · rules", "DQ checks", "DMC · ADF", "S/4HANA · DWH"]
    y, x0, x1 = 104, 76, W - 76
    step = (x1 - x0) / (len(nodes) - 1)
    xs = [x0 + i * step for i in range(len(nodes))]
    b.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{BLUE}" stroke-width="2" stroke-dasharray="4 5" class="flow"/>')
    vx = xs[4]
    b.append(f'<path d="M{vx} {y} V{y + 74} H{vx + 50}" fill="none" stroke="{WARN}" stroke-opacity=".7" stroke-width="2" stroke-dasharray="4 5"/>')
    for k in range(9):
        b.append(f'<rect x="-5" y="-5" width="10" height="10" rx="2" fill="{WHITE}" filter="url(#bloom)">'
                 f'<animateMotion dur="7.2s" repeatCount="indefinite" begin="-{k * .8:.1f}s" path="M{x0} {y} H{x1}"/></rect>')
    for k in range(2):
        b.append(f'<rect x="-5" y="-5" width="10" height="10" rx="2" fill="{WARN}" filter="url(#bloom)">'
                 f'<animateMotion dur="7.2s" repeatCount="indefinite" begin="-{k * 3.6 + 1:.1f}s" path="M{x0} {y} H{vx} V{y + 74} H{vx + 50}"/></rect>')
    for i, (n, s, x) in enumerate(zip(nodes, subs, xs)):
        last = i == len(nodes) - 1
        bw = 110
        b.append(f'<rect x="{x - bw / 2:.0f}" y="{y - 21}" width="{bw}" height="42" rx="9" fill="{DEEP if last else "#06102A"}" '
                 f'stroke="{BRIGHT}" stroke-width="{2.2 if last else 1.5}"' + (' filter="url(#bloom)"' if last else "") + "/>")
        b.append(text(n, x, y + 6, 14, face=MONO_B, fill=WHITE, anchor="middle"))
        b.append(text(s, x, y + 44, 13, face=MONO, fill=ICE, anchor="middle"))
    b.append(f'<rect x="{vx + 50}" y="{y + 60}" width="214" height="30" rx="8" fill="#2A0A14" stroke="{WARN}" stroke-width="1.5"/>')
    b.append(text("rejected → fix & reprocess", vx + 157, y + 80, 13, face=MONO_B, fill="#FFD3DD", anchor="middle"))
    b.append(text("pre-load report · post-load report · source = target", 26, H - 26, 13.5, face=MONO, fill=ICE))
    style = (".ping{animation:ping 1.4s ease-in-out infinite}@keyframes ping{50%{opacity:.25}}"
             ".flow{animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-18}}")
    return svg(W, H, "".join(b), "Animated ETL pipeline: sources, extract, cleanse, transform, validate, load, target. "
               "Rejected records are routed out to be fixed and reprocessed; pre-load and post-load reports reconcile "
               "source and target.", style)


# --- career timeline -------------------------------------------------------------------------

TIMELINE = [
    ("JUL 2025", "B.Tech CSE", "KIIT University"),
    ("2025", "SAP Certified", "Data Engineer"),
    ("SEP 2025", "Joined IBM", "SAP EIM Consultant"),
    ("2026", "SAP Certified", "Business Data Cloud"),
    ("2026", "Claude Certified", "Developer"),
    ("JUL–NOV 2026", "S/4HANA data", "eHub · HANA · DMC"),
    ("DEC 2026", "Open source", "dmc-template-filler"),
    ("NEXT", "Cloud data", "platforms at scale"),
]


def timeline() -> str:
    H = 268
    b = [card(1, 1, W - 2, H - 2), text("career_timeline", 26, 38, 16, face=MONO_B, fill=BRIGHT)]
    y, x0, x1 = 146, 92, W - 92
    step = (x1 - x0) / (len(TIMELINE) - 1)
    b.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="url(#tl)" stroke-width="3" filter="url(#bloom)"/>')
    n = len(TIMELINE)
    for i, (when, what, detail) in enumerate(TIMELINE):
        x = x0 + i * step
        nxt = when == "NEXT"
        b.append(f'<circle cx="{x:.0f}" cy="{y}" r="16" fill="{BRIGHT}" class="node n{i}"/>')
        b.append(f'<circle cx="{x:.0f}" cy="{y}" r="7" fill="{WHITE if nxt else BLACK}" stroke="{BRIGHT}" stroke-width="3"/>')
        up = i % 2 == 0
        ty = y - 52 if up else y + 60
        b.append(f'<line x1="{x:.0f}" y1="{y + (-10 if up else 10)}" x2="{x:.0f}" y2="{y + (-26 if up else 26)}" stroke="{BRIGHT}"/>')
        b.append(text(when, x, ty - 20, 13, face=MONO_B, fill=BRIGHT, anchor="middle"))
        b.append(text(what, x, ty, 15, face=MONO_B, fill=WHITE, anchor="middle"))
        b.append(text(detail, x, ty + 18, 13, face=MONO, fill=ICE, anchor="middle"))
    css = "".join(f".n{i}{{animation-delay:{i * .5:.1f}s}}" for i in range(n))
    style = (f".node{{opacity:.1;animation:node {n * .5 + 2:.1f}s ease-in-out infinite}}{css}"
             "@keyframes node{0%,100%{opacity:.1}12%{opacity:.7}30%{opacity:.18}}")
    grad = (f'<linearGradient id="tl" x1="0" x2="1"><stop offset="0" stop-color="{BLUE}"/>'
            f'<stop offset="1" stop-color="{WHITE}"/></linearGradient>')
    return svg(W, H, "".join(b), "Career timeline: " + "; ".join(f"{a}: {b_} ({c})" for a, b_, c in TIMELINE), style, grad)


# --- tech stack -----------------------------------------------------------------------------

STACK = [
    ("data eng", ["ETL", "Data Pipelines", "Data Migration", "Data Modeling", "Data Quality",
                  "Validation", "Reconciliation", "Source-to-Target Mapping"]),
    ("languages", ["SQL", "Python", "ABAP", "Java"]),
    ("sap", ["SAP HANA", "Flowgraphs", "Calculation Views", "SAP eHub", "Fiori Migration Cockpit",
             "SAP BTP", "SAP Business Data Cloud", "LSMW"]),
    ("cloud", ["Azure Data Factory", "Azure Synapse", "Azure SQL", "Blob Storage", "AWS"]),
    ("databases", ["SAP HANA", "SQL Server", "Azure SQL"]),
    ("analytics", ["pandas", "Matplotlib", "seaborn", "Plotly", "Power BI"]),
    ("tooling", ["Git", "GitHub", "GitHub Actions", "VS Code"]),
]


def stack() -> str:
    size, ch, gap, lw = 14, 32, 9, 132
    rows, y = [], 26
    for cat, items in STACK:
        x, ly = 26 + lw, y
        rows.append(text(cat.upper(), 26, y + 21, 13, face=MONO_B, fill=BRIGHT, spacing=1))
        for it in items:
            w = MONO_B.width(it, size) + 26
            if x + w > W - 26:
                x, ly = 26 + lw, ly + ch + gap
            rows.append(f'<rect x="{x:.0f}" y="{ly}" width="{w:.0f}" height="{ch}" rx="16" fill="#071640" stroke="{BRIGHT}" stroke-opacity=".7"/>'
                        + text(it, x + w / 2, ly + 21, size, face=MONO_B, fill=WHITE, anchor="middle"))
            x += w + gap
        y = ly + ch + 16
    H = y + 12
    return svg(W, H, card(1, 1, W - 2, H - 2) + "".join(rows),
               "Tech stack: " + "; ".join(f"{c}: {', '.join(i)}" for c, i in STACK))


# --- activity: commit rhythm radar + languages + stats -----------------------------------

LANG_COLORS = {"Jupyter Notebook": "#FF8A3D", "Python": "#5AA2FF", "HTML": "#FF6B8B", "PowerShell": "#9DB8FF",
               "SQL": "#FFC857", "JavaScript": "#F1E05A", "Java": "#E0A060", "ABAP": "#E8274B"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def activity(data: dict) -> str:
    H = 500
    b = [card(1, 1, W - 2, H - 2)]
    cw = (W - 3 * 20) / 2
    # radar: commits by weekday (IST)
    b.append(card(20, 20, cw, 316, rx=12))
    b.append(text("Commit rhythm", 40, 54, 16, face=MONO_B, fill=BRIGHT))
    b.append(text("by weekday", 40 + MONO_B.width("Commit rhythm ", 16), 54, 14, face=MONO, fill=ICE))
    cx, cy, R = 20 + cw / 2, 190, 100
    ang = [-math.pi / 2 + 2 * math.pi * i / 7 for i in range(7)]
    for k in (1, 2, 3, 4):
        r = R * k / 4
        b.append(f'<polygon points="{" ".join(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}" for a in ang)}" '
                 f'fill="none" stroke="{EDGE}" stroke-opacity=".6"/>')
    days = data["weekdays"]
    top = max(days) or 1
    vals = []
    for a, day, n in zip(ang, DAYS, days):
        b.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(a):.1f}" y2="{cy + R * math.sin(a):.1f}" stroke="{EDGE}" stroke-opacity=".6"/>')
        v = R * max(n / top, .05)
        vals.append((cx + v * math.cos(a), cy + v * math.sin(a)))
        lx, ly = cx + (R + 20) * math.cos(a), cy + (R + 20) * math.sin(a) + 5
        b.append(text(day, lx, ly, 14, face=MONO_B, fill=WHITE, anchor="middle"))
    b.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in vals)}" fill="{BRIGHT}" fill-opacity=".3" '
             f'stroke="{BRIGHT}" stroke-width="2.5" filter="url(#bloom)" class="breathe"/>')
    for x, y in vals:
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{WHITE}"/>')
    # languages
    lx0 = 20 + cw + 20
    b.append(card(lx0, 20, cw, 316, rx=12))
    b.append(text("Top languages", lx0 + 20, 54, 16, face=MONO_B, fill=BRIGHT))
    langs = [l for l in data["languages"] if l[1] >= 0.005][:5] or [("No data", 1.0, ICE)]
    bx, bw = lx0 + 20, cw - 40
    acc = 0
    b.append(f'<clipPath id="barclip"><rect x="{bx}" y="72" width="{bw}" height="12" rx="6"/></clipPath><g clip-path="url(#barclip)">')
    for _, share, color in langs:
        b.append(f'<rect x="{bx + acc * bw:.1f}" y="72" width="{share * bw + 1:.1f}" height="12" fill="{color}"/>')
        acc += share
    b.append("</g>")
    for i, (name, share, color) in enumerate(langs):
        y = 124 + i * 42
        b.append(f'<circle cx="{bx + 7}" cy="{y - 5}" r="6" fill="{color}"/>')
        b.append(text(name, bx + 22, y, 15, face=MONO_B, fill=WHITE))
        b.append(text(f"{share * 100:.1f}%", bx + bw, y, 15, face=MONO_B, fill=BRIGHT, anchor="end"))
        b.append(f'<rect x="{bx}" y="{y + 10}" width="{bw}" height="4" rx="2" fill="{DEEP}"/>')
        b.append(f'<rect x="{bx}" y="{y + 10}" width="{max(share * bw, 4):.1f}" height="4" rx="2" fill="{color}"/>')
    b.append(text(f"updated {data['updated']}", lx0 + 20, 318, 13, face=MONO, fill=ICE))
    # stats row
    b.append(card(20, 354, W - 40, 126, rx=12))
    cells = [("REPOS", data["repos"]), ("COMMITS", data["commits"]), ("PULL REQS", data["prs"]),
             ("STARS", data["stars"]), ("CERTS", len(CERTS))]
    cwid = (W - 40) / len(cells)
    for i, (label, v) in enumerate(cells):
        x = 20 + i * cwid
        if i:
            b.append(f'<line x1="{x:.0f}" y1="376" x2="{x:.0f}" y2="458" stroke="{EDGE}" stroke-opacity=".6"/>')
        b.append(text(str(v), x + cwid / 2, 436, 40, face=DISPLAY, fill=WHITE, anchor="middle", glow="halo"))
        b.append(text(label, x + cwid / 2, 464, 13, face=MONO_B, fill=BRIGHT, anchor="middle", spacing=1.5))
    style = ".breathe{animation:breathe 4s ease-in-out infinite}@keyframes breathe{50%{fill-opacity:.5}}"
    return svg(W, H, "".join(b),
               f"GitHub activity: {data['repos']} repositories, {data['commits']} commits, {data['prs']} pull requests, "
               f"{data['stars']} stars, {len(CERTS)} certifications. Commits by weekday: "
               + ", ".join(f"{d} {n}" for d, n in zip(DAYS, days)) + ". Languages: "
               + ", ".join(f"{n} {s * 100:.1f}%" for n, s, _ in langs), style)


# --- certifications -------------------------------------------------------------------------

CERTS = [("SAP CERTIFIED", "Data Engineer", "SAP HANA", "2025"),
         ("SAP CERTIFIED", "Business", "Data Cloud", "2026"),
         ("CLAUDE CERTIFIED", "Developer", "Foundations", "2026")]


def certs() -> str:
    H = 156
    cw = (W - 2 * 16) / 3
    b = []
    for i, (issuer, l1, l2, year) in enumerate(CERTS):
        x = i * (cw + 16)
        b.append(card(x + 1, 6, cw - 2, H - 12, rx=14))
        hx, hy = x + 50, 78
        hexp = " ".join(f"{hx + 28 * math.cos(math.pi / 6 + k * math.pi / 3):.1f},"
                        f"{hy + 28 * math.sin(math.pi / 6 + k * math.pi / 3):.1f}" for k in range(6))
        b.append(f'<polygon points="{hexp}" fill="{DEEP}" stroke="{BRIGHT}" stroke-width="2.5" filter="url(#bloom)" class="hex h{i}"/>')
        b.append(f'<polyline points="{hx - 11},{hy} {hx - 3},{hy + 9} {hx + 13},{hy - 9}" fill="none" stroke="{WHITE}" '
                 f'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
        tx = x + 94
        b.append(text(issuer, tx, 50, 13, face=MONO_B, fill=BRIGHT, spacing=.5))
        b.append(text(l1, tx, 78, 16, face=HEAD, fill=WHITE))
        b.append(text(l2, tx, 100, 16, face=HEAD, fill=WHITE))
        b.append(text(year, tx, 126, 14, face=MONO_B, fill=ICE))
    style = (".hex{animation:hex 3s ease-in-out infinite}.h1{animation-delay:1s}.h2{animation-delay:2s}"
             "@keyframes hex{50%{stroke-opacity:.35}}")
    return svg(W, H, "".join(b), "Certifications: " + "; ".join(f"{a} {b_} {c} ({d})" for a, b_, c, d in CERTS), style)


# --- contact buttons ------------------------------------------------------------------------

def button(label: str, icon: str) -> str:
    size = 13
    w = int(HEAD.width(label, size, 1.5) + 60)
    H = 44
    icons = {
        "mail": '<rect x="16" y="15" width="20" height="14" rx="2" fill="none" stroke="#fff" stroke-width="2"/>'
                '<polyline points="16,16 26,23 36,16" fill="none" stroke="#fff" stroke-width="2"/>',
        "in": '<rect x="16" y="12" width="20" height="20" rx="4" fill="#fff"/>'
              + text("in", 26, 27, 13, face=MONO_B, fill=BLUE, anchor="middle"),
        "code": text("</>", 26, 27, 13, face=MONO_B, fill="#fff", anchor="middle"),
    }
    body = (f'<rect width="{w}" height="{H}" rx="22" fill="{BLUE}"/>'
            f'<rect x="1" y="1" width="{w - 2}" height="{H - 2}" rx="21" fill="none" stroke="{ICE}" stroke-opacity=".6"/>'
            + icons[icon] + text(label, 46, 27.5, size, face=HEAD, fill="#fff", spacing=1.5))
    return svg(w, H, body, label)


# --- footer art -----------------------------------------------------------------------------

def footer() -> str:
    H = 300
    b = [f'<clipPath id="fc"><rect width="{W}" height="{H}" rx="16"/></clipPath><g clip-path="url(#fc)">',
         f'<rect width="{W}" height="{H}" fill="{BLACK}"/>',
         f'<ellipse cx="{W / 2}" cy="200" rx="340" ry="110" fill="{BLUE}" opacity=".35" filter="url(#soft)"/>',
         f'<g filter="url(#bloom)"><g class="drift">{wavefield(175, H + 30, 34, 5, amp=95, peak_x=W / 2)}</g></g>',
         f'<rect width="{W}" height="{H}" fill="url(#vshade)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#scan)"/>']
    b.append(text("END OF TRANSMISSION", W / 2, 70, 30, face=DISPLAY, fill=WHITE, anchor="middle", spacing=2, glow="halo"))
    b.append(text("next pipeline loading...", W / 2, 106, 16, face=MONO_B, fill=ICE, anchor="middle"))
    b.append(f'<rect x="{W / 2 - 160}" y="122" width="320" height="6" rx="3" fill="{DEEP}"/>'
             f'<rect x="{W / 2 - 160}" y="122" width="320" height="6" rx="3" fill="{BRIGHT}" class="load" filter="url(#bloom)"/>')
    b.append("</g>")
    b.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="none" stroke="{EDGE}" stroke-width="2"/>')
    style = (f".drift{{animation:drift 50s linear infinite}}@keyframes drift{{to{{transform:translateX(-{W}px)}}}}"
             f".load{{transform-origin:{W / 2 - 160}px 125px;animation:load 5s ease-in-out infinite}}"
             "@keyframes load{0%{transform:scaleX(0)}80%,100%{transform:scaleX(1)}}")
    vshade = ('<linearGradient id="vshade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".85"/>'
              '<stop offset=".5" stop-color="#000" stop-opacity="0"/></linearGradient>')
    return svg(W, H, "".join(b), "End of transmission. Next pipeline loading...", style, vshade)


# --- GitHub data ------------------------------------------------------------------------------

ID_QUERY = """query($login: String!) { user(login: $login) { id } }"""

QUERY = """query($login: String!, $id: ID!) { user(login: $login) {
  repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
    totalCount nodes { stargazerCount languages(first: 10) { edges { size node { name color } } }
      defaultBranchRef { target { ... on Commit { history(author: {id: $id}, first: 100) {
        totalCount nodes { committedDate } } } } } } }
  pullRequests { totalCount } } }"""


def _graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN to read the stats")
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "profile-art"})
    return json.load(urllib.request.urlopen(req))["data"]["user"]


def github_data() -> dict:
    uid = _graphql(ID_QUERY, {"login": USER})["id"]
    u = _graphql(QUERY, {"login": USER, "id": uid})
    sizes, colors = {}, {}
    weekdays = [0] * 7
    commits = 0
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = LANG_COLORS.get(name) or e["node"]["color"] or ICE
        hist = ((repo.get("defaultBranchRef") or {}).get("target") or {}).get("history")
        if hist:
            commits += hist["totalCount"]
            for c in hist["nodes"]:
                t = datetime.fromisoformat(c["committedDate"].replace("Z", "+00:00")) + timedelta(hours=5, minutes=30)
                weekdays[t.weekday()] += 1
    total = sum(sizes.values()) or 1
    langs = sorted(((n, s / total, colors[n]) for n, s in sizes.items()), key=lambda t: -t[1])
    return {"repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
            "commits": commits, "weekdays": weekdays,
            "prs": u["pullRequests"]["totalCount"],
            "languages": langs, "updated": date.today().isoformat()}


def main():
    ASSETS.mkdir(exist_ok=True)
    files = {
        "banner.svg": banner(),
        "status.svg": status(),
        "pipeline.svg": pipeline(),
        "timeline.svg": timeline(),
        "stack.svg": stack(),
        "activity.svg": activity(github_data()),
        "certs.svg": certs(),
        "btn-email.svg": button("EMAIL", "mail"),
        "btn-linkedin.svg": button("LINKEDIN", "in"),
        "btn-github.svg": button("REPOS", "code"),
        "footer.svg": footer(),
    }
    for i, title in enumerate(["ABOUT", "HOW I WORK", "TIMELINE", "TECH STACK", "PROJECTS", "ACTIVITY",
                               "CERTIFIED", "CONTACT"], 1):
        files[f"h-{i:02d}.svg"] = header(f"{i:02d}", title)
    for old in ASSETS.glob("*.svg"):
        if old.name not in files:
            old.unlink()
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content) // 1024, "KB")


if __name__ == "__main__":
    main()
