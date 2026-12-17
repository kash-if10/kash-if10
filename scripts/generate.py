"""Draw the images of the profile README (assets/*.svg): a dark, cinematic theme with emerald glow.

All lettering is converted to vector paths (Pixelify Sans, VT323 and JetBrains Mono, all SIL OFL,
in scripts/fonts), so every image looks the same everywhere without web fonts. Animations are
plain SVG/CSS, which GitHub renders inside README images.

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
from datetime import date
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

CARD, FRAME = "#0A0E13", "#010409"
LINE, TEXT, MUTED = "#C9D1D9", "#E6EDF3", "#8B949E"
ACCENT, ACCENT2, GLOW = "#2EE6A8", "#14B8A6", "#39FF9F"
RED, AMBER = "#FF5C7A", "#FFC857"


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


PIXEL = Face("PixelifySans.ttf", 600)
TERM = Face("VT323.ttf")
MONO = Face("JetBrainsMono.ttf", 500)
MONO_B = Face("JetBrainsMono.ttf", 800)


def text(s, x, y, size, face=MONO, fill=TEXT, anchor="start", spacing=0.0, glow=False, cls=""):
    w = face.width(s, size, spacing)
    x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    d = face.path(s, x0, y, size, spacing)
    f = ' filter="url(#glow)"' if glow else ""
    c = f' class="{cls}"' if cls else ""
    return f'<path d="{d}" fill="{fill}"{f}{c}/>'


# --- shared pieces --------------------------------------------------------------------------

def defs(extra="") -> str:
    return f"""<defs>
  <filter id="glow" x="-30%" y="-60%" width="160%" height="220%">
    <feGaussianBlur stdDeviation="3" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  <filter id="softglow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="6"/></filter>
  <filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".9" numOctaves="2" seed="7"/>
    <feColorMatrix values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .55 0"/></filter>
  <pattern id="dots" width="6" height="6" patternUnits="userSpaceOnUse">
    <circle cx="3" cy="3" r="1.1" fill="{ACCENT}" opacity=".16"/></pattern>
  {extra}
</defs>"""


def frame(x, y, w, h, rx=10, stroke=LINE, fill=CARD, sw=1.6, opacity=.85) -> str:
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{sw}" stroke-opacity="{opacity}"/>')


def svg(w, h, body, title, style="", extra_defs="") -> str:
    title = escape(title, {'"': "&quot;"})
    st = f"<style>{style}</style>" if style else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{st}{defs(extra_defs)}{body}</svg>\n')


# --- banner ---------------------------------------------------------------------------------

ROLES = ["Data Engineer · ETL · SQL · Python", "SAP HANA · S/4HANA data migration", "Azure Data Factory · Synapse · BDC"]


def banner() -> str:
    H = 300
    rnd = random.Random(42)
    b = [f'<clipPath id="bc"><rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12"/></clipPath>',
         '<g clip-path="url(#bc)">',
         f'<rect width="{W}" height="{H}" fill="url(#sky)"/>',
         f'<ellipse cx="300" cy="120" rx="330" ry="170" fill="{ACCENT}" opacity=".10" filter="url(#softglow)"/>']
    # swirling sky
    sw = []
    for i in range(16):
        r = 24 + i * 15
        da = f"{rnd.randint(20, 90)} {rnd.randint(12, 50)}"
        col = rnd.choice([ACCENT, ACCENT2, "#9EF5D6", "#FFFFFF"])
        sw.append(f'<ellipse cx="0" cy="0" rx="{r * 1.5:.0f}" ry="{r * .62:.0f}" fill="none" stroke="{col}" '
                  f'stroke-width="{rnd.uniform(.8, 2.6):.1f}" stroke-dasharray="{da}" opacity="{rnd.uniform(.12, .38):.2f}" '
                  f'transform="rotate({rnd.uniform(-14, 14):.0f})"/>')
    b.append(f'<g transform="translate(250 96)"><g class="swirl">{"".join(sw)}</g></g>')
    b.append(f'<g transform="translate(560 40)"><g class="swirl2">{"".join(sw[:6])}</g></g>')
    # stars
    for _ in range(90):
        x, y = rnd.uniform(10, W - 10), rnd.uniform(8, 200)
        r = rnd.choice([.6, .8, 1, 1.2, 1.6])
        b.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" fill="#fff" class="tw" '
                 f'style="animation-delay:{rnd.uniform(0, 5):.1f}s;animation-duration:{rnd.uniform(2.5, 6):.1f}s"/>')
    # eclipse
    b.append(f'<circle cx="372" cy="52" r="34" fill="{GLOW}" opacity=".35" filter="url(#softglow)" class="pulse"/>'
             f'<circle cx="372" cy="52" r="25" fill="#020604" stroke="{GLOW}" stroke-width="2.2" filter="url(#glow)"/>'
             f'<circle cx="366" cy="48" r="21" fill="#020604"/>')
    # lightning
    pts, x, y = [], 300, 0
    while y < 150:
        pts.append(f"{x:.0f},{y:.0f}")
        x += rnd.uniform(-16, 16)
        y += rnd.uniform(12, 24)
    b.append(f'<g class="bolt"><rect width="{W}" height="{H}" fill="{GLOW}" opacity=".07"/>'
             f'<polyline points="{" ".join(pts)}" fill="none" stroke="{GLOW}" stroke-width="2.4" filter="url(#glow)"/></g>')
    # citadel skyline
    towers, x = [], 6
    while x < 470:
        w = rnd.randint(16, 40)
        h = rnd.randint(55, 150) if x < 330 else rnd.randint(35, 95)
        if 150 < x < 230:
            h += 50
        top = H - h
        towers.append(f'<rect x="{x}" y="{top}" width="{w}" height="{h}" fill="#010302"/>')
        if rnd.random() < .55:
            towers.append(f'<polygon points="{x - 2},{top} {x + w / 2:.1f},{top - rnd.randint(18, 52)} {x + w + 2},{top}" fill="#010302"/>')
        else:
            for k in range(0, w, 6):
                towers.append(f'<rect x="{x + k}" y="{top - 5}" width="3.5" height="5" fill="#010302"/>')
        towers.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{H}" stroke="{ACCENT}" stroke-opacity=".22" stroke-width="1"/>')
        for wy in range(top + 10, H - 8, 13):
            for wx in range(x + 4, x + w - 4, 7):
                if rnd.random() < .16:
                    blink = ' class="win"' if rnd.random() < .35 else ""
                    towers.append(f'<rect x="{wx}" y="{wy}" width="2.6" height="4" fill="{GLOW}" opacity=".75"{blink} '
                                  f'style="animation-delay:{rnd.uniform(0, 6):.1f}s"/>')
        x += w + rnd.randint(-4, 3)
    b.append("".join(towers))
    b.append(f'<rect y="{H - 90}" width="{W}" height="90" fill="url(#fog)"/>')
    b.append(f'<rect width="{W}" height="{H}" fill="url(#fade-right)"/>')
    # lettering
    b.append(text("Kashif Equbal", 440, 128, 52, face=PIXEL, fill="#FFFFFF", glow=True))
    for i, role in enumerate(ROLES):
        b.append(f'<g class="role r{i}">' + text(role, 442, 172, 26, face=TERM, fill=ACCENT, glow=True)
                 + f'<rect x="{442 + TERM.width(role, 26) + 6:.0f}" y="152" width="11" height="22" fill="{ACCENT}" class="cursor"/></g>')
    b.append(text("> Bengaluru, India · Data Engineer @ IBM", 442, 210, 23, face=TERM, fill="#D6E2EA"))
    b.append(text("messy legacy data in, clean load-ready pipelines out", 442, 240, 12.5, face=MONO, fill=MUTED))
    b.append(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity=".10"/>')
    b.append("</g>")
    b.append(f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12" fill="none" stroke="{LINE}" stroke-width="2" stroke-opacity=".8"/>')
    n = len(ROLES)
    role_css = "".join(f".r{i}{{animation-delay:{i * 4}s}}" for i in range(n))
    style = (".swirl{animation:spin 140s linear infinite}.swirl2{animation:spin 90s linear infinite reverse}"
             "@keyframes spin{to{transform:rotate(360deg)}}"
             ".tw{animation:tw 4s ease-in-out infinite;opacity:.3}@keyframes tw{50%{opacity:1}}"
             ".win{animation:win 6s steps(1) infinite}@keyframes win{40%{opacity:.08}55%{opacity:.75}}"
             ".pulse{animation:pulse 5s ease-in-out infinite}@keyframes pulse{50%{opacity:.6}}"
             ".bolt{opacity:0;animation:bolt 9s linear infinite}"
             "@keyframes bolt{0%,88%,100%{opacity:0}89%{opacity:1}90%{opacity:.2}91%{opacity:1}94%{opacity:0}}"
             f".role{{opacity:0;animation:role {n * 4}s infinite}}{role_css}"
             f"@keyframes role{{0%{{opacity:0}}3%,{100 / n - 3:.0f}%{{opacity:1}}{100 / n:.0f}%,100%{{opacity:0}}}}"
             ".cursor{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")
    grads = (f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#020806"/>'
             f'<stop offset=".7" stop-color="#05140F"/><stop offset="1" stop-color="#07251B"/></linearGradient>'
             f'<linearGradient id="fog" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACCENT}" stop-opacity="0"/>'
             f'<stop offset="1" stop-color="{ACCENT}" stop-opacity=".16"/></linearGradient>'
             f'<linearGradient id="fade-right" x1="0" x2="1"><stop offset=".45" stop-color="#000" stop-opacity="0"/>'
             f'<stop offset="1" stop-color="#000" stop-opacity=".55"/></linearGradient>')
    return svg(W, H, "".join(b), "Kashif Equbal - Data Engineer at IBM, Bengaluru. Turning messy legacy data into clean, "
               "load-ready pipelines.", style, grads)


# --- animated pipeline ---------------------------------------------------------------------

def pipeline() -> str:
    H = 220
    head_w = MONO_B.width("live_pipeline.etl", 15)
    b = [frame(2, 2, W - 4, H - 4, rx=12), f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12" fill="url(#dots)"/>',
         text("live_pipeline.etl", 22, 32, 15, face=MONO_B, fill=ACCENT),
         f'<circle cx="{22 + head_w + 16:.0f}" cy="27" r="5" fill="{GLOW}" class="blink" filter="url(#glow)"/>',
         text("RUNNING", 22 + head_w + 28, 32, 13, face=MONO, fill=GLOW),
         text("rows in → validated → loaded → reconciled", W - 22, 32, 12.5, face=MONO, fill=MUTED, anchor="end")]
    nodes = ["SOURCES", "EXTRACT", "CLEANSE", "TRANSFORM", "VALIDATE", "LOAD", "TARGET"]
    subs = ["legacy · csv · xls", "SQL · flowgraphs", "dedupe · fix", "map · rules", "quality checks", "DMC · ADF", "S/4HANA · DWH"]
    y, x0, x1 = 100, 70, W - 70
    step = (x1 - x0) / (len(nodes) - 1)
    xs = [x0 + i * step for i in range(len(nodes))]
    b.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{ACCENT}" stroke-opacity=".35" stroke-width="2" stroke-dasharray="4 5" class="flow"/>')
    vx = xs[4]
    b.append(f'<path d="M{vx} {y} V{y + 70} H{vx + 52}" fill="none" stroke="{RED}" stroke-opacity=".45" stroke-width="2" stroke-dasharray="4 5"/>')
    path = f"M{x0} {y} H{x1}"
    bad = f"M{x0} {y} H{vx} V{y + 70} H{vx + 52}"
    for k in range(9):
        b.append(f'<rect x="-5" y="-5" width="10" height="10" rx="2" fill="{ACCENT}" filter="url(#glow)">'
                 f'<animateMotion dur="7.2s" repeatCount="indefinite" begin="-{k * 0.8:.1f}s" path="{path}"/></rect>')
    for k in range(2):
        b.append(f'<rect x="-5" y="-5" width="10" height="10" rx="2" fill="{RED}" filter="url(#glow)">'
                 f'<animateMotion dur="7.2s" repeatCount="indefinite" begin="-{k * 3.6 + 1:.1f}s" path="{bad}"/></rect>')
    for i, (n, s, x) in enumerate(zip(nodes, subs, xs)):
        last = i == len(nodes) - 1
        col = GLOW if last else ACCENT
        bw = 96
        b.append(f'<rect x="{x - bw / 2:.0f}" y="{y - 20}" width="{bw}" height="40" rx="7" fill="#06120E" stroke="{col}" '
                 f'stroke-width="{2 if last else 1.4}"' + (' filter="url(#glow)"' if last else "") + "/>")
        b.append(text(n, x, y + 6, 15.5, face=PIXEL, fill="#fff" if last else TEXT, anchor="middle"))
        b.append(text(s, x, y + 40, 10.5, face=MONO, fill=MUTED, anchor="middle"))
    b.append(f'<rect x="{vx + 52}" y="{y + 56}" width="190" height="28" rx="6" fill="#1A0A0E" stroke="{RED}" stroke-width="1.3"/>')
    b.append(text("rejected → fix & reprocess", vx + 147, y + 74, 11, face=MONO, fill=RED, anchor="middle"))
    b.append('<g class="ok">' + text("[ok] pre-load report   [ok] post-load report   [ok] source = target", 22, H - 22, 12.5,
                                     face=MONO, fill=GLOW) + "</g>")
    style = (".blink{animation:blink 1.4s steps(1) infinite}@keyframes blink{50%{opacity:.15}}"
             ".flow{animation:flow 1.2s linear infinite}@keyframes flow{to{stroke-dashoffset:-18}}"
             ".ok{animation:ok 7.2s ease-in-out infinite}@keyframes ok{0%,60%{opacity:.25}75%,100%{opacity:1}}")
    return svg(W, H, "".join(b), "Animated ETL pipeline: sources, extract, cleanse, transform, validate, load, target. "
               "Rejected records are routed out to be fixed and reprocessed; pre-load and post-load reports reconcile "
               "source and target.", style)


# --- career timeline -------------------------------------------------------------------------

TIMELINE = [
    ("JUL 2025", "B.Tech CSE", "KIIT Bhubaneswar"),
    ("2025", "SAP Certified", "Data Engineer · HANA"),
    ("SEP 2025", "Joined IBM", "SAP EIM Consultant"),
    ("2026", "SAP Certified", "Business Data Cloud"),
    ("2026", "Claude Certified", "Developer"),
    ("JUL–NOV 2026", "S/4HANA data", "eHub · HANA · DMC"),
    ("DEC 2026", "Open source", "dmc-template-filler"),
    ("NEXT", "Cloud data", "platforms at scale"),
]


def timeline() -> str:
    H = 250
    b = [frame(2, 2, W - 4, H - 4, rx=12), text("career_timeline", 22, 32, 15, face=MONO_B, fill=ACCENT)]
    y, x0, x1 = 132, 84, W - 84
    step = (x1 - x0) / (len(TIMELINE) - 1)
    b.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="url(#tl)" stroke-width="3"/>')
    n = len(TIMELINE)
    for i, (when, what, detail) in enumerate(TIMELINE):
        x = x0 + i * step
        nxt = when == "NEXT"
        col = AMBER if nxt else ACCENT
        b.append(f'<circle cx="{x:.0f}" cy="{y}" r="15" fill="{col}" class="node n{i}"/>')
        b.append(f'<circle cx="{x:.0f}" cy="{y}" r="7" fill="#06120E" stroke="{col}" stroke-width="2.5"'
                 + (' class="next"' if nxt else "") + "/>")
        up = i % 2 == 0
        ty = y - 46 if up else y + 50
        b.append(f'<line x1="{x:.0f}" y1="{y + (-9 if up else 9)}" x2="{x:.0f}" y2="{y + (-24 if up else 24)}" stroke="{col}" stroke-opacity=".5"/>')
        b.append(text(when, x, ty - 18, 12, face=MONO_B, fill=col, anchor="middle"))
        b.append(text(what, x, ty, 15, face=PIXEL, fill=TEXT, anchor="middle"))
        b.append(text(detail, x, ty + 16, 10.5, face=MONO, fill=MUTED, anchor="middle"))
    css = "".join(f".n{i}{{animation-delay:{i * .5:.1f}s}}" for i in range(n))
    style = (f".node{{opacity:.08;animation:node {n * .5 + 2:.1f}s ease-in-out infinite}}{css}"
             "@keyframes node{0%,100%{opacity:.08}12%{opacity:.55}30%{opacity:.14}}"
             ".next{animation:next 1.6s ease-in-out infinite}@keyframes next{50%{stroke-opacity:.2}}")
    grad = (f'<linearGradient id="tl" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT2}"/>'
            f'<stop offset=".85" stop-color="{ACCENT}"/><stop offset="1" stop-color="{AMBER}"/></linearGradient>')
    return svg(W, H, "".join(b), "Career timeline: " + "; ".join(f"{a}: {b_} ({c})" for a, b_, c in TIMELINE), style, grad)


# --- tech stack -----------------------------------------------------------------------------

STACK = [
    ("data engineering", ["ETL", "Data Pipelines", "Data Migration", "Data Modeling", "Data Quality",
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
    size, ch, gap, lw = 13, 28, 8, 150
    rows, y = [], 52
    for cat, items in STACK:
        x, ly = 24 + lw, y
        rows.append(text(cat, 24, y + 19, 13, face=MONO_B, fill=ACCENT))
        for it in items:
            w = MONO.width(it, size) + 22
            if x + w > W - 24:
                x, ly = 24 + lw, ly + ch + gap
            rows.append(f'<rect x="{x:.0f}" y="{ly}" width="{w:.0f}" height="{ch}" rx="6" fill="#0F1A17" stroke="{ACCENT}" stroke-opacity=".45"/>'
                        + text(it, x + w / 2, ly + 18.5, size, face=MONO, fill=TEXT, anchor="middle"))
            x += w + gap
        y = ly + ch + 14
    H = y + 12
    head = text("tech_stack", 22, 32, 15, face=MONO_B, fill=ACCENT)
    return svg(W, H, frame(2, 2, W - 4, H - 4, rx=12) + head + "".join(rows),
               "Tech stack: " + "; ".join(f"{c}: {', '.join(i)}" for c, i in STACK))


# --- activity: radar + languages + stats --------------------------------------------------

LANG_COLORS = {"Jupyter Notebook": "#DA5B0B", "Python": "#3572A5", "HTML": "#E34C26", "PowerShell": "#5391FE",
               "SQL": "#E38C00", "JavaScript": "#F1E05A", "Java": "#B07219", "ABAP": "#E8274B"}


def activity(data: dict) -> str:
    H = 470
    b = [f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{FRAME}"/>']
    langs = [l for l in data["languages"] if l[1] >= 0.005][:6] or [("No data", 1.0, MUTED)]
    cw = (W - 3 * 16) / 2
    # radar card
    b.append(frame(16, 16, cw, 300, rx=10))
    b.append(text("Language radar", 34, 46, 15, face=MONO_B, fill=ACCENT))
    cx, cy, R = 16 + cw / 2, 172, 92
    axes = langs if len(langs) >= 3 else langs + [("", 0, MUTED)] * (3 - len(langs))
    n = len(axes)
    ang = [-math.pi / 2 + 2 * math.pi * i / n for i in range(n)]
    for k in (1, 2, 3, 4):
        r = R * k / 4
        pts = " ".join(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}" for a in ang)
        b.append(f'<polygon points="{pts}" fill="none" stroke="{LINE}" stroke-opacity=".18"/>')
    top = max(math.sqrt(s) for _, s, _ in axes) or 1
    vals = []
    for a, (name, share, _) in zip(ang, axes):
        b.append(f'<line x1="{cx}" y1="{cy}" x2="{cx + R * math.cos(a):.1f}" y2="{cy + R * math.sin(a):.1f}" stroke="{LINE}" stroke-opacity=".18"/>')
        v = R * max(math.sqrt(share) / top, .06)
        vals.append((cx + v * math.cos(a), cy + v * math.sin(a)))
        lx, ly = cx + (R + 14) * math.cos(a), cy + (R + 16) * math.sin(a) + 4
        anchor = "middle" if abs(math.cos(a)) < .3 else ("start" if math.cos(a) > 0 else "end")
        if name:
            b.append(text(name, lx, ly, 12, face=MONO, fill=TEXT, anchor=anchor))
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in vals)
    b.append(f'<polygon points="{poly}" fill="{ACCENT}" fill-opacity=".22" stroke="{ACCENT}" stroke-width="2" class="radar"/>')
    for x, y in vals:
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{ACCENT}" filter="url(#glow)"/>')
    b.append(text("share of code, square-root scale", 34, 300, 11, face=MONO, fill=MUTED))
    # languages card
    lx0 = 16 + cw + 16
    b.append(frame(lx0, 16, cw, 300, rx=10))
    b.append(text("Top languages", lx0 + 18, 46, 15, face=MONO_B, fill=ACCENT))
    bx, bw = lx0 + 18, cw - 36
    acc = 0
    b.append(f'<clipPath id="barclip"><rect x="{bx}" y="62" width="{bw}" height="10" rx="5"/></clipPath><g clip-path="url(#barclip)">')
    for name, share, color in langs:
        b.append(f'<rect x="{bx + acc * bw:.1f}" y="62" width="{share * bw + 1:.1f}" height="10" fill="{color}"/>')
        acc += share
    b.append("</g>")
    for i, (name, share, color) in enumerate(langs[:5]):
        y = 104 + i * 38
        b.append(f'<circle cx="{bx + 6}" cy="{y - 5}" r="5.5" fill="{color}"/>')
        b.append(text(name, bx + 20, y, 13.5, face=MONO, fill=TEXT))
        b.append(text(f"{share * 100:.1f}%", bx + bw, y, 13.5, face=MONO, fill=ACCENT, anchor="end"))
        b.append(f'<rect x="{bx}" y="{y + 9}" width="{bw}" height="3" rx="1.5" fill="{LINE}" fill-opacity=".12"/>')
        b.append(f'<rect x="{bx}" y="{y + 9}" width="{max(share * bw, 3):.1f}" height="3" rx="1.5" fill="{color}"/>')
    b.append(text(f"updated {data['updated']}", lx0 + 18, 300, 11, face=MONO, fill=MUTED))
    # stats row
    b.append(frame(16, 332, W - 32, 120, rx=10))
    cells = [("Repositories", data["repos"]), ("Commits", data["commits"]), ("Pull requests", data["prs"]),
             ("Stars earned", data["stars"]), ("Certifications", len(CERTS))]
    cwid = (W - 32) / len(cells)
    for i, (label, v) in enumerate(cells):
        x = 16 + i * cwid
        if i:
            b.append(f'<line x1="{x:.0f}" y1="352" x2="{x:.0f}" y2="432" stroke="{LINE}" stroke-opacity=".18"/>')
        b.append(text(label, x + 20, 364, 12.5, face=MONO, fill=MUTED))
        b.append(text(str(v), x + 20, 422, 40, face=PIXEL, fill=ACCENT))
    style = ".radar{animation:breathe 4s ease-in-out infinite}@keyframes breathe{50%{fill-opacity:.38}}"
    return svg(W, H, "".join(b),
               f"GitHub activity: {data['repos']} repositories, {data['commits']} commits, {data['prs']} pull requests, "
               f"{data['stars']} stars, {len(CERTS)} certifications. Languages: "
               + ", ".join(f"{n} {s * 100:.1f}%" for n, s, _ in langs), style)


# --- certifications -------------------------------------------------------------------------

CERTS = [("SAP CERTIFIED", "Data Engineer", "SAP HANA", "2025"),
         ("SAP CERTIFIED", "Business", "Data Cloud", "2026"),
         ("CLAUDE CERTIFIED", "Developer", "Foundations", "2026")]


def certs() -> str:
    H = 150
    cw = (W - 4 * 16) / 3
    b = []
    for i, (issuer, l1, l2, year) in enumerate(CERTS):
        x = 16 + i * (cw + 16)
        b.append(frame(x, 10, cw, H - 20, rx=10))
        hx, hy = x + 48, 74
        hexp = " ".join(f"{hx + 28 * math.cos(math.pi / 6 + k * math.pi / 3):.1f},"
                        f"{hy + 28 * math.sin(math.pi / 6 + k * math.pi / 3):.1f}" for k in range(6))
        b.append(f'<polygon points="{hexp}" fill="#06120E" stroke="{ACCENT}" stroke-width="2" filter="url(#glow)" class="hex h{i}"/>')
        b.append(f'<polyline points="{hx - 11},{hy} {hx - 3},{hy + 9} {hx + 13},{hy - 9}" fill="none" stroke="{GLOW}" '
                 f'stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>')
        tx = x + 92
        b.append(text(issuer, tx, 50, 11.5, face=MONO_B, fill=ACCENT))
        b.append(text(l1, tx, 76, 18, face=PIXEL, fill=TEXT))
        b.append(text(l2, tx, 98, 18, face=PIXEL, fill=TEXT))
        b.append(text(year, tx, 120, 12, face=MONO, fill=MUTED))
    style = (".hex{animation:hex 3s ease-in-out infinite}.h1{animation-delay:1s}.h2{animation-delay:2s}"
             "@keyframes hex{50%{stroke-opacity:.35}}")
    return svg(W, H, "".join(b), "Certifications: " + "; ".join(f"{a} {b_} {c} ({d})" for a, b_, c, d in CERTS), style)


# --- contact buttons ------------------------------------------------------------------------

def button(label: str, icon: str) -> str:
    size = 13
    w = int(MONO_B.width(label, size, 1.2) + 52)
    H = 34
    icons = {
        "mail": '<rect x="12" y="11" width="18" height="13" rx="2" fill="none" stroke="#fff" stroke-width="2"/>'
                '<polyline points="12,12 21,19 30,12" fill="none" stroke="#fff" stroke-width="2"/>',
        "in": '<rect x="12" y="9" width="17" height="17" rx="3" fill="#fff"/>'
              + text("in", 20.5, 22.5, 12, face=MONO_B, fill="#0F8B83", anchor="middle"),
        "code": text("</>", 21, 22.5, 12, face=MONO_B, fill="#fff", anchor="middle"),
    }
    body = (f'<rect width="{w}" height="{H}" rx="4" fill="#0F8B83"/>'
            f'<rect x="1" y="1" width="{w - 2}" height="{H - 2}" rx="3.5" fill="none" stroke="{GLOW}" stroke-opacity=".5"/>'
            + icons[icon] + text(label, 38, 22, size, face=MONO_B, fill="#fff", spacing=1.2))
    return svg(w, H, body, label)


# --- footer art -----------------------------------------------------------------------------

def footer() -> str:
    H = 280
    rnd = random.Random(7)
    cx, cy = W / 2, 112
    b = [f'<clipPath id="fc"><rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12"/></clipPath><g clip-path="url(#fc)">',
         f'<rect width="{W}" height="{H}" fill="#020504"/>', f'<rect width="{W}" height="{H}" fill="url(#dots)"/>',
         f'<circle cx="{cx}" cy="{cy}" r="150" fill="url(#core)"/>']
    for side in (-1, 1):
        for _ in range(9):
            sx, sy = cx + side * (W / 2 + 10), rnd.uniform(40, 250)
            c1x, c1y = cx + side * rnd.uniform(220, 330), rnd.uniform(0, 280)
            c2x, c2y = cx + side * rnd.uniform(60, 140), rnd.uniform(60, 180)
            col = rnd.choice([ACCENT, GLOW, ACCENT2])
            b.append(f'<path d="M{sx:.0f} {sy:.0f} C{c1x:.0f} {c1y:.0f} {c2x:.0f} {c2y:.0f} {cx + side * 34:.0f} {cy + rnd.uniform(-10, 10):.0f}" '
                     f'fill="none" stroke="{col}" stroke-width="{rnd.uniform(.8, 2.4):.1f}" stroke-opacity="{rnd.uniform(.25, .7):.2f}" '
                     f'stroke-dasharray="6 10" class="tendril" style="animation-duration:{rnd.uniform(1.2, 3):.1f}s" filter="url(#glow)"/>')
    for _ in range(40):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(40, 170)
        b.append(f'<circle cx="{cx + r * math.cos(a):.0f}" cy="{cy + r * math.sin(a) * .6:.0f}" r="{rnd.choice([1, 1.4, 2])}" '
                 f'fill="{GLOW}" class="tw" style="animation-delay:{rnd.uniform(0, 4):.1f}s"/>')
    b.append(f'<g transform="translate({cx} {cy})">'
             f'<g class="spin"><circle r="62" fill="none" stroke="{ACCENT}" stroke-width="2" stroke-dasharray="40 14 6 14" filter="url(#glow)"/></g>'
             f'<g class="spin-r"><circle r="48" fill="none" stroke="{GLOW}" stroke-width="1.5" stroke-dasharray="3 7"/></g>'
             f'<circle r="34" fill="#041A12" stroke="{GLOW}" stroke-width="2.5" filter="url(#glow)" class="beat"/>'
             '<ellipse cx="0" cy="-12" rx="15" ry="5" fill="none" stroke="#fff" stroke-width="2.2"/>'
             '<path d="M-15 -12 V12 A15 5 0 0 0 15 12 V-12" fill="none" stroke="#fff" stroke-width="2.2"/>'
             '<path d="M-15 0 A15 5 0 0 0 15 0" fill="none" stroke="#fff" stroke-width="2.2"/></g>')
    b.append(text("NEXT PIPELINE LOADING", cx, 216, 24, face=TERM, fill=ACCENT, anchor="middle", glow=True, spacing=2))
    b.append(f'<rect x="{cx - 160}" y="230" width="320" height="8" rx="4" fill="{LINE}" fill-opacity=".12"/>'
             f'<rect x="{cx - 160}" y="230" width="320" height="8" rx="4" fill="url(#bar)" class="load"/>')
    b.append(text("to be continued...", W - 26, H - 18, 18, face=TERM, fill=MUTED, anchor="end"))
    b.append(f'<rect width="{W}" height="{H}" filter="url(#grain)" opacity=".08"/></g>')
    b.append(f'<rect x="2" y="2" width="{W - 4}" height="{H - 4}" rx="12" fill="none" stroke="{LINE}" stroke-width="2" stroke-opacity=".8"/>')
    style = (".spin{animation:spin 14s linear infinite}.spin-r{animation:spin 9s linear infinite reverse}"
             "@keyframes spin{to{transform:rotate(360deg)}}"
             ".tendril{animation:dash 2s linear infinite}@keyframes dash{to{stroke-dashoffset:-32}}"
             ".tw{animation:tw 3s ease-in-out infinite;opacity:.2}@keyframes tw{50%{opacity:1}}"
             ".beat{animation:beat 2.4s ease-in-out infinite}@keyframes beat{50%{stroke-width:5}}"
             f".load{{transform-origin:{cx - 160}px 234px;animation:load 5s ease-in-out infinite}}"
             "@keyframes load{0%{transform:scaleX(0)}80%,100%{transform:scaleX(1)}}")
    grads = (f'<radialGradient id="core"><stop offset="0" stop-color="{GLOW}" stop-opacity=".35"/>'
             f'<stop offset=".5" stop-color="{ACCENT}" stop-opacity=".08"/><stop offset="1" stop-color="{ACCENT}" stop-opacity="0"/></radialGradient>'
             f'<linearGradient id="bar" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT2}"/><stop offset="1" stop-color="{GLOW}"/></linearGradient>')
    return svg(W, H, "".join(b), "Next pipeline loading... to be continued.", style, grads)


# --- GitHub data ------------------------------------------------------------------------------

ID_QUERY = """query($login: String!) { user(login: $login) { id } }"""

QUERY = """query($login: String!, $id: ID!) { user(login: $login) {
  repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
    totalCount nodes { stargazerCount languages(first: 10) { edges { size node { name color } } }
      defaultBranchRef { target { ... on Commit { history(author: {id: $id}) { totalCount } } } } } }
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
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = LANG_COLORS.get(name) or e["node"]["color"] or MUTED
    total = sum(sizes.values()) or 1
    langs = sorted(((n, s / total, colors[n]) for n, s in sizes.items()), key=lambda t: -t[1])
    return {"repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
            # commits authored on default branches of public repos (visible to the workflow token)
            "commits": sum(((r.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("totalCount", 0)
                           for r in u["repositories"]["nodes"]),
            "prs": u["pullRequests"]["totalCount"],
            "languages": langs, "updated": date.today().isoformat()}


def main():
    ASSETS.mkdir(exist_ok=True)
    files = {
        "banner.svg": banner(),
        "pipeline.svg": pipeline(),
        "timeline.svg": timeline(),
        "stack.svg": stack(),
        "activity.svg": activity(github_data()),
        "certs.svg": certs(),
        "btn-email.svg": button("GMAIL", "mail"),
        "btn-linkedin.svg": button("LINKEDIN", "in"),
        "btn-github.svg": button("GITHUB", "code"),
        "footer.svg": footer(),
    }
    for old in ASSETS.glob("*.svg"):
        if old.name not in files:
            old.unlink()
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content) // 1024, "KB")


if __name__ == "__main__":
    main()
