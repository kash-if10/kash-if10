"""Draw the comic-book style images of the profile README (assets/*.svg).

Lettering is converted to vector paths with the Bangers font (SIL OFL, scripts/fonts), so the
images look identical everywhere and need no web fonts. The stats panel reads live numbers from
the GitHub API; run daily by .github/workflows/comic-stats.yml.

    pip install fonttools
    GITHUB_TOKEN=... python scripts/generate.py
"""

import json
import math
import os
import urllib.request
from xml.sax.saxutils import escape
from datetime import date
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
USER = "kash-if10"
W = 880

INK, PAPER = "#111111", "#FFF8E7"
YELLOW, RED, CYAN, BLUE, PURPLE, GREEN, ORANGE = (
    "#FFD23F", "#EE4266", "#4CC9F0", "#3A86FF", "#8338EC", "#2EC4B6", "#FB8500")

_font = TTFont(ROOT / "scripts" / "fonts" / "Bangers-Regular.ttf")
_glyphs = _font.getGlyphSet()
_cmap = _font.getBestCmap()
_upm = _font["head"].unitsPerEm
_ids = 0


# --- lettering ------------------------------------------------------------------------------

def text_width(s: str, size: float, spacing: float = 0.0) -> float:
    adv = sum(_glyphs[_cmap.get(ord(c), _cmap[ord("?")])].width for c in s)
    return adv * size / _upm + spacing * max(len(s) - 1, 0)


def _path(s: str, x: float, y: float, size: float, spacing: float = 0.0) -> str:
    scale = size / _upm
    pen = SVGPathPen(_glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    cx = x
    for c in s:
        name = _cmap.get(ord(c), _cmap[ord("?")])
        g = _glyphs[name]
        g.draw(TransformPen(pen, (scale, 0, 0, -scale, cx, y)))
        cx += g.width * scale + spacing
    return pen.getCommands()


def text(s, x, y, size, fill=INK, anchor="start", stroke=None, sw=0.0, shadow=None, dx=4, dy=4,
         spacing=0.0, rotate=0.0):
    """Lettering as paths. ``stroke`` draws an outline behind the fill; ``shadow`` an offset copy."""
    w = text_width(s, size, spacing)
    x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    d = _path(s, x0, y, size, spacing)
    global _ids
    _ids += 1
    pid = f"t{_ids}"
    parts = [f'<defs><path id="{pid}" d="{d}"/></defs>']
    if shadow:
        parts.append(f'<use href="#{pid}" transform="translate({dx} {dy})" fill="{shadow}"'
                     + (f' stroke="{shadow}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else "") + "/>")
    if stroke:
        parts.append(f'<use href="#{pid}" fill="{stroke}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"/>')
    parts.append(f'<use href="#{pid}" fill="{fill}"/>')
    rot = f' transform="rotate({rotate} {x} {y})"' if rotate else ""
    return f"<g{rot}>" + "".join(parts) + "</g>"


def wrap(s: str, size: float, max_w: float) -> list[str]:
    lines, cur = [], ""
    for word in s.split():
        trial = f"{cur} {word}".strip()
        if text_width(trial, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + [cur] if cur else lines


# --- comic building blocks -----------------------------------------------------------------

def defs() -> str:
    return f"""<defs>
  <pattern id="dots-red" width="10" height="10" patternUnits="userSpaceOnUse">
    <circle cx="5" cy="5" r="2.6" fill="{RED}" opacity=".35"/></pattern>
  <pattern id="dots-ink" width="9" height="9" patternUnits="userSpaceOnUse">
    <circle cx="4.5" cy="4.5" r="1.6" fill="{INK}" opacity=".16"/></pattern>
  <pattern id="dots-cyan" width="10" height="10" patternUnits="userSpaceOnUse">
    <circle cx="5" cy="5" r="2.4" fill="{BLUE}" opacity=".28"/></pattern>
  <linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>
  <mask id="fade-mask"><rect width="100%" height="100%" fill="url(#fade)"/></mask>
</defs>"""


def panel(x, y, w, h, fill=PAPER, pattern=None, sw=4, shadow=6, rx=4) -> str:
    out = [f'<rect x="{x + shadow}" y="{y + shadow}" width="{w}" height="{h}" rx="{rx}" fill="{INK}"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"/>']
    if pattern:
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="url(#{pattern})"/>')
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="none" stroke="{INK}" stroke-width="{sw}"/>')
    return "".join(out)


def burst(cx, cy, rx, ry, points=14, inner=0.72, fill=RED, sw=4, rotate=0.0) -> str:
    pts = []
    for i in range(points * 2):
        a = math.pi * i / points + math.radians(rotate)
        k = 1 if i % 2 == 0 else inner
        pts.append(f"{cx + rx * k * math.cos(a):.1f},{cy + ry * k * math.sin(a):.1f}")
    p = " ".join(pts)
    return (f'<polygon points="{p}" transform="translate(6 6)" fill="{INK}"/>'
            f'<polygon points="{p}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round"/>')


def rays(cx, cy, r, n=24, color="#fff", opacity=0.35) -> str:
    out = []
    for i in range(n):
        if i % 2:
            continue
        a1, a2 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        out.append(f'<polygon points="{cx},{cy} {cx + r * math.cos(a1):.1f},{cy + r * math.sin(a1):.1f} '
                   f'{cx + r * math.cos(a2):.1f},{cy + r * math.sin(a2):.1f}" fill="{color}" opacity="{opacity}"/>')
    return "".join(out)


def bubble(x, y, w, h, tail_x, tail_y, fill="#fff") -> str:
    """Speech bubble: rounded box with a tail pointing at (tail_x, tail_y)."""
    bx = min(max(tail_x, x + 40), x + w - 70)
    up = tail_y < y
    edge = y + 2 if up else y + h - 2
    tail = f"{bx},{edge} {tail_x},{tail_y} {bx + 34},{edge}"
    patch_y = y - 2 if up else y + h - 6
    return (f'<rect x="{x + 5}" y="{y + 5}" width="{w}" height="{h}" rx="22" fill="{INK}"/>'
            f'<polygon points="{tail}" transform="translate(5 5)" fill="{INK}"/>'
            f'<polygon points="{tail}" fill="{fill}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="{fill}" stroke="{INK}" stroke-width="4"/>'
            f'<rect x="{bx + 3}" y="{patch_y}" width="28" height="8" fill="{fill}"/>')


def caption(x, y, s, size=20, fill=YELLOW, pad=12) -> str:
    w = text_width(s, size) + 2 * pad
    h = size + 2 * pad - 4
    return panel(x, y, w, h, fill=fill, sw=3, shadow=4, rx=2) + text(s, x + pad, y + pad + size * 0.82, size)


def svg(w, h, body, title) -> str:
    title = escape(title, {'"': "&quot;"})
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{defs()}{body}</svg>\n')


# --- images ---------------------------------------------------------------------------------

def banner() -> str:
    H = 372
    b = [panel(8, 8, W - 22, H - 24, fill=YELLOW)]
    b.append(f'<clipPath id="clip-banner"><rect x="8" y="8" width="{W - 22}" height="{H - 24}" rx="4"/></clipPath>'
             f'<g clip-path="url(#clip-banner)">{rays(690, 150, 520, n=36, color="#fff", opacity=.45)}'
             f'<rect x="8" y="8" width="{W - 22}" height="{H - 24}" fill="url(#dots-red)" mask="url(#fade-mask)"/></g>')
    b.append(f'<rect x="8" y="8" width="{W - 22}" height="{H - 24}" rx="4" fill="none" stroke="{INK}" stroke-width="5"/>')
    b.append(caption(30, 28, "MEANWHILE, IN BENGALURU...", 20, fill=CYAN))
    b.append(text("KASHIF EQUBAL", 34, 150, 84, fill="#fff", stroke=INK, sw=10, shadow=RED, dx=7, dy=7, spacing=2))
    b.append(bubble(34, 182, 520, 76, 150, 160))
    for i, line in enumerate(["I TURN MESSY LEGACY DATA INTO CLEAN,", "VALIDATED, LOAD-READY PIPELINES!"]):
        b.append(text(line, 294, 214 + i * 30, 25, anchor="middle"))
    b.append(burst(705, 148, 136, 92, points=16, inner=.8, fill=RED, rotate=4))
    b.append(text("DATA", 705, 138, 44, fill=YELLOW, anchor="middle", stroke=INK, sw=7, rotate=-7))
    b.append(text("ENGINEER!", 705, 184, 44, fill="#fff", anchor="middle", stroke=INK, sw=7, rotate=-7))
    # ETL strip
    y0 = 274
    b.append(panel(30, y0, W - 66, 62, fill="#fff", pattern="dots-ink", sw=3, shadow=4))
    steps = [("LEGACY DATA", PURPLE), ("EXTRACT", BLUE), ("TRANSFORM", ORANGE), ("VALIDATE", GREEN), ("LOAD!", RED)]
    sx, gap = 48, 22
    widths = [text_width(s, 21) + 28 for s, _ in steps]
    total = sum(widths) + gap * (len(steps) - 1) + 30 * (len(steps) - 1)
    sx = 30 + (W - 66 - total) / 2
    for i, ((label, color), w) in enumerate(zip(steps, widths)):
        b.append(panel(sx, y0 + 14, w, 34, fill=color, sw=3, shadow=3, rx=6))
        b.append(text(label, sx + w / 2, y0 + 39, 21, fill="#fff", anchor="middle", stroke=INK, sw=4))
        sx += w
        if i < len(steps) - 1:
            ax = sx + gap / 2 + 4
            b.append(f'<polygon points="{ax},{y0 + 22} {ax + 22},{y0 + 31} {ax},{y0 + 40}" fill="{INK}"/>')
            sx += gap + 30
    return svg(W, H, "".join(b), "Kashif Equbal - Data Engineer. I turn messy legacy data into clean, validated, load-ready pipelines.")


def header(label: str, color: str, icon_word: str) -> str:
    H = 74
    w = text_width(label, 38) + 60
    b = [panel(8, 10, w, 50, fill=color, pattern="dots-ink", sw=4, shadow=5),
         text(label, 8 + 30, 50, 38, fill="#fff", stroke=INK, sw=7, spacing=1.5)]
    bx = 8 + w + 70
    b.append(burst(bx, 36, 52, 30, points=10, inner=.7, fill=YELLOW, sw=3, rotate=10))
    b.append(text(icon_word, bx, 44, 22, anchor="middle", rotate=-6))
    return svg(W, H, "".join(b), label)


SKILLS = [
    ("DATA ENGINEERING", RED, ["ETL", "DATA PIPELINES", "DATA MIGRATION", "DATA MODELING", "DATA QUALITY",
                              "VALIDATION", "RECONCILIATION", "SOURCE-TO-TARGET MAPPING"]),
    ("LANGUAGES", BLUE, ["SQL", "PYTHON", "ABAP", "JAVA"]),
    ("CLOUD & PLATFORMS", PURPLE, ["SAP HANA", "FLOWGRAPHS", "CALCULATION VIEWS", "SAP EHUB", "FIORI MIGRATION COCKPIT",
                                   "SAP BTP", "SAP BUSINESS DATA CLOUD", "AZURE DATA FACTORY", "AZURE SYNAPSE", "AWS"]),
    ("DATABASES", GREEN, ["SAP HANA", "SQL SERVER", "AZURE SQL"]),
    ("ANALYTICS", ORANGE, ["PANDAS", "MATPLOTLIB", "SEABORN", "PLOTLY", "POWER BI"]),
    ("TOOLING", "#555555", ["GIT", "GITHUB", "GITHUB ACTIONS", "VS CODE"]),
]


def stack() -> str:
    size, chip_h, gap, label_w = 18, 32, 10, 190
    rows, y = [], 34
    for title, color, items in SKILLS:
        x, line_y, chips = 30 + label_w, y, []
        for it in items:
            w = text_width(it, size) + 24
            if x + w > W - 40:
                x, line_y = 30 + label_w, line_y + chip_h + gap
            chips.append(panel(x, line_y, w, chip_h, fill="#fff", sw=3, shadow=3, rx=8)
                         + f'<rect x="{x + 3}" y="{line_y + chip_h - 9}" width="{w - 6}" height="5" rx="2" fill="{color}"/>'
                         + text(it, x + w / 2, line_y + 22, size, anchor="middle"))
            x += w + gap
        tag_w = text_width(title, 19) + 20
        rows.append(panel(30, y, tag_w, chip_h, fill=color, sw=3, shadow=3, rx=3)
                    + text(title, 30 + tag_w / 2, y + 23, 19, fill="#fff", anchor="middle", stroke=INK, sw=4))
        rows.extend(chips)
        y = line_y + chip_h + 22
    H = y + 18
    body = panel(8, 8, W - 22, H - 24, fill=PAPER, pattern="dots-cyan") + "".join(rows)
    return svg(W, H, body, "Tech arsenal: " + "; ".join(f"{t}: {', '.join(i)}" for t, _, i in SKILLS))


CERTS = [("SAP CERTIFIED", "DATA ENGINEER", "SAP HANA", "2025", BLUE),
         ("SAP CERTIFIED", "BUSINESS", "DATA CLOUD", "2026", PURPLE),
         ("CLAUDE CERTIFIED", "DEVELOPER", "FOUNDATIONS", "2026", ORANGE)]


def certs() -> str:
    H, pw = 236, (W - 22 - 2 * 22) / 3
    b = []
    for i, (top, l1, l2, year, color) in enumerate(CERTS):
        x = 8 + i * (pw + 22)
        b.append(panel(x, 8, pw, H - 24, fill=PAPER, pattern="dots-ink"))
        cx = x + pw / 2
        b.append(burst(cx, 70, 46, 46, points=12, inner=.78, fill=color, sw=3))
        b.append(text("★", cx, 84, 40, fill=YELLOW, anchor="middle", stroke=INK, sw=4)
                 if ord("★") in _cmap else
                 f'<polygon points="{star(cx, 70, 22, 10)}" fill="{YELLOW}" stroke="{INK}" stroke-width="3"/>')
        b.append(text(top, cx, 146, 20, anchor="middle", fill=color))
        b.append(text(l1, cx, 172, 26, anchor="middle"))
        b.append(text(l2, cx, 198, 26, anchor="middle"))
        b.append(caption(x + pw - 70, H - 46, year, 18, fill=YELLOW, pad=8))
    return svg(W, H, "".join(b), "Certifications: " + "; ".join(f"{a} {b} {c} ({d})" for a, b, c, d, _ in CERTS))


def star(cx, cy, r, ri, n=5) -> str:
    pts = []
    for i in range(n * 2):
        a = -math.pi / 2 + math.pi * i / n
        k = r if i % 2 == 0 else ri
        pts.append(f"{cx + k * math.cos(a):.1f},{cy + k * math.sin(a):.1f}")
    return " ".join(pts)


def stats(data: dict) -> str:
    H = 306
    lw = 430
    b = [panel(8, 8, lw, H - 24, fill=PAPER, pattern="dots-ink"),
         text("POWER LEVELS", 30, 52, 32, fill=YELLOW, stroke=INK, sw=6, spacing=1),
         text("LANGUAGES IN MY PUBLIC REPOS", 30, 76, 16, fill="#555")]
    colors = [RED, BLUE, YELLOW, GREEN, PURPLE]
    langs = [l for l in data["languages"] if l[1] >= 0.01][:5] or [("NO DATA YET", 1.0)]
    for i, (name, share) in enumerate(langs):
        y = 100 + i * 32
        b.append(text(name.upper(), 30, y + 19, 19))
        bx, bw = 200, 170
        b.append(f'<rect x="{bx}" y="{y}" width="{bw}" height="22" rx="4" fill="#fff" stroke="{INK}" stroke-width="3"/>')
        b.append(f'<rect x="{bx}" y="{y}" width="{max(bw * share, 6):.1f}" height="22" rx="4" fill="{colors[i % 5]}" stroke="{INK}" stroke-width="3"/>')
        b.append(text(f"{share * 100:.0f}%", bx + bw + 12, y + 19, 19))
    rx = 8 + lw + 20
    rw = W - 22 - lw - 20
    b.append(panel(rx, 8, rw, H - 24, fill=YELLOW))
    b.append(f'<rect x="{rx}" y="8" width="{rw}" height="{H - 24}" rx="4" fill="url(#dots-red)"/>')
    b.append(f'<rect x="{rx}" y="8" width="{rw}" height="{H - 24}" rx="4" fill="none" stroke="{INK}" stroke-width="4"/>')
    b.append(text("STATS!", rx + 22, 52, 32, fill="#fff", stroke=INK, sw=6, spacing=1))
    cells = [("REPOS", data["repos"], CYAN), ("COMMITS", data["commits"], GREEN),
             ("STARS", data["stars"], ORANGE), ("PULL REQUESTS", data["prs"], PURPLE)]
    cw, ch = (rw - 22 * 3) / 2, 82
    for i, (label, n, color) in enumerate(cells):
        cx = rx + 22 + (i % 2) * (cw + 22)
        cy = 70 + (i // 2) * (ch + 18)
        b.append(panel(cx, cy, cw, ch, fill="#fff", sw=3, shadow=4, rx=6))
        b.append(text(str(n), cx + cw / 2, cy + 52, 46, fill=color, anchor="middle", stroke=INK, sw=6))
        b.append(text(label, cx + cw / 2, cy + 74, 15, anchor="middle"))
    b.append(text(f"UPDATED {data['updated']}", rx + rw - 16, H - 28, 14, fill=INK, anchor="end"))
    return svg(W, H, "".join(b),
               f"GitHub stats: {data['repos']} public repos, {data['commits']} commits, "
               f"{data['stars']} stars, {data['prs']} pull requests. Languages: "
               + ", ".join(f"{n} {s * 100:.0f}%" for n, s in data["languages"][:5]))


def footer() -> str:
    H = 210
    b = [panel(8, 8, W - 22, H - 24, fill=CYAN)]
    b.append(f'<clipPath id="clip-f"><rect x="8" y="8" width="{W - 22}" height="{H - 24}" rx="4"/></clipPath>'
             f'<g clip-path="url(#clip-f)">{rays(150, 110, 600, n=40, color="#fff", opacity=.3)}'
             f'<rect x="8" y="8" width="{W - 22}" height="{H - 24}" fill="url(#dots-cyan)"/></g>'
             f'<rect x="8" y="8" width="{W - 22}" height="{H - 24}" rx="4" fill="none" stroke="{INK}" stroke-width="5"/>')
    b.append(bubble(40, 30, 560, 84, 150, 150))
    b.append(text("NEXT ISSUE: MORE PIPELINES, MORE DATA,", 320, 64, 24, anchor="middle"))
    b.append(text("AND ZERO FAILED LOADS!", 320, 94, 24, anchor="middle"))
    b.append(burst(745, 88, 92, 58, points=14, inner=.74, fill=YELLOW, rotate=8))
    b.append(text("THANKS FOR", 745, 84, 24, anchor="middle", rotate=-6))
    b.append(text("READING!", 745, 110, 24, fill=RED, anchor="middle", rotate=-6))
    b.append(caption(W - 330, H - 66, "TO BE CONTINUED...", 24, fill=YELLOW))
    return svg(W, H, "".join(b), "Next issue: more pipelines, more data, and zero failed loads! To be continued...")


# --- GitHub data ------------------------------------------------------------------------------

ID_QUERY = """query($login: String!) { user(login: $login) { id } }"""

QUERY = """query($login: String!, $id: ID!) { user(login: $login) {
  repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
    totalCount nodes { stargazerCount languages(first: 10) { edges { size node { name } } }
      defaultBranchRef { target { ... on Commit { history(author: {id: $id}) { totalCount } } } } } }
  contributionsCollection { totalCommitContributions }
  pullRequests { totalCount } } }"""


def _graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("Set GITHUB_TOKEN to read the stats")
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"bearer {token}", "User-Agent": "comic-profile"})
    return json.load(urllib.request.urlopen(req))["data"]["user"]


def github_data() -> dict:
    uid = _graphql(ID_QUERY, {"login": USER})["id"]
    u = _graphql(QUERY, {"login": USER, "id": uid})
    sizes: dict[str, int] = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values()) or 1
    langs = sorted(((n, s / total) for n, s in sizes.items()), key=lambda t: -t[1])
    return {"repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
            # Commits authored on the default branches of public repos: unlike the contribution
            # calendar, this is visible to the workflow's own token.
            "commits": sum(((r.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("totalCount", 0)
                           for r in u["repositories"]["nodes"]),
            "prs": u["pullRequests"]["totalCount"],
            "languages": langs, "updated": date.today().isoformat()}


def main():
    ASSETS.mkdir(exist_ok=True)
    files = {
        "banner.svg": banner(),
        "h-about.svg": header("ABOUT ME", RED, "HI!"),
        "h-missions.svg": header("MISSION LOG", BLUE, "ETL!"),
        "h-projects.svg": header("FEATURED ISSUES", PURPLE, "NEW!"),
        "h-arsenal.svg": header("TECH ARSENAL", ORANGE, "POW!"),
        "h-stats.svg": header("STATS & POWER LEVELS", GREEN, "ZAP!"),
        "h-certs.svg": header("CERTIFIED!", RED, "WOW!"),
        "h-contact.svg": header("SEND A SIGNAL", BLUE, "PING!"),
        "stack.svg": stack(),
        "certs.svg": certs(),
        "footer.svg": footer(),
        "stats.svg": stats(github_data()),
    }
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
