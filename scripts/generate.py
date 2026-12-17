"""Draw the images of the profile README (assets/*.svg). Minimal, black and white.

- banner.svg   name and role beside a grainy, liquid light form (generated, seeded, so it never changes)
- activity.svg live GitHub numbers and languages
- footer.svg   a closing strip of the same light form

Lettering is converted to vector paths (Inter Tight and JetBrains Mono, both SIL OFL, in
scripts/fonts), so the images look the same everywhere without web fonts. Runs daily in
.github/workflows/profile-art.yml.

    pip install fonttools numpy pillow
    GITHUB_TOKEN=... python scripts/generate.py
"""

import base64
import io
import json
import os
import urllib.request
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "scripts" / "fonts"
USER = "kash-if10"
W = 880

BLACK, LINE, WHITE, SOFT, MID = "#000000", "#2B2B2B", "#FFFFFF", "#D4D4D4", "#9A9A9A"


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


SANS_B = Face("InterTight.ttf", 600)
SANS = Face("InterTight.ttf", 400)
MONO = Face("JetBrainsMono.ttf", 500)


def text(s, x, y, size, face=SANS, fill=WHITE, anchor="start", spacing=0.0):
    w = face.width(s, size, spacing)
    x0 = x - w / 2 if anchor == "middle" else x - w if anchor == "end" else x
    return f'<path d="{face.path(s, x0, y, size, spacing)}" fill="{fill}"/>'


def svg(w, h, body, title) -> str:
    title = escape(title, {'"': "&quot;"})
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title>{body}</svg>\n')


def frame(w, h) -> str:
    return (f'<rect width="{w}" height="{h}" rx="12" fill="{BLACK}"/>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="none" stroke="{LINE}"/>')


# --- the light form -------------------------------------------------------------------------

def _noise(h, w, cell, rng):
    g = rng.random((h // cell + 2, w // cell + 2))
    y, x = np.mgrid[0:h, 0:w] / cell
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = y - y0, x - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    top = g[y0, x0] * (1 - fx) + g[y0, x0 + 1] * fx
    bot = g[y0 + 1, x0] * (1 - fx) + g[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bot * fy


def _fbm(h, w, cell, rng, octaves=4):
    v, amp, tot = 0, 1, 0
    for _ in range(octaves):
        v = v + amp * _noise(h, w, max(cell, 2), rng)
        tot += amp
        amp, cell = amp * .5, cell // 2
    return v / tot


def light_form(w, h, seed, fade_from=None, fade_to=None) -> str:
    """Domain-warped noise shaped into soft liquid light with bright rims and film grain,
    returned as a PNG data URI (greyscale)."""
    rng = np.random.default_rng(seed)
    qx, qy = _fbm(h, w, 300, rng, 2), _fbm(h, w, 300, rng, 2)
    yy, xx = np.mgrid[0:h, 0:w]
    wx = np.clip(xx + (qx - .5) * 700, 0, w - 1).astype(int)
    wy = np.clip(yy + (qy - .5) * 420, 0, h - 1).astype(int)
    base = _fbm(h, w, 320, rng, 2)
    v = base[wy, wx]
    lo, hi = np.percentile(v, 50), np.percentile(v, 99)
    v = np.clip((v - lo) / (hi - lo), 0, 1)
    body = np.clip((v - .45) / .45, 0, 1) ** 2.2 * .55     # soft glowing mass
    rim = np.exp(-((v - .5) / .06) ** 2)                   # bright ribbon where the light meets the dark
    lum = body + .85 * rim
    halo = np.exp(-((v - .5) / .2) ** 2) * .22             # haze around the ribbon
    lum = np.maximum(lum, halo)
    if fade_from is not None:                              # keep space for lettering
        lum *= np.clip((xx - fade_from) / (fade_to - fade_from), 0, 1) ** 1.4
    lum += rng.normal(0, .06, lum.shape) * (.3 + lum)     # film grain, stronger in the light
    img = Image.fromarray((np.clip(lum, 0, 1) * 255).astype(np.uint8), "L").quantize(48)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


ART = ROOT / "scripts" / "art" / "forest.jpg"   # pixel-art forest supplied by the profile owner (see README credit)


def art_crop(top: int, aspect: float) -> str:
    """A band of the pixel-art forest, in greyscale, as a PNG data URI at its native pixel size."""
    im = Image.open(ART).convert("L")
    w = im.width
    band = im.crop((0, top, w, top + round(w / aspect)))
    band = ImageOps.autocontrast(band, cutoff=1)
    buf = io.BytesIO()
    band.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def shade(w, h) -> str:
    """Dark wash from the left so the lettering stays readable over the art."""
    return ('<linearGradient id="wash" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".88"/>'
            '<stop offset=".45" stop-color="#000" stop-opacity=".6"/><stop offset=".8" stop-color="#000" stop-opacity="0"/>'
            f'</linearGradient><rect width="{w}" height="{h}" fill="url(#wash)"/>')


def picture(uri, w, h) -> str:
    return (f'<clipPath id="c"><rect width="{w}" height="{h}" rx="12"/></clipPath>'
            f'<image width="{w}" height="{h}" href="{uri}" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice" '
            f'style="image-rendering:crisp-edges;image-rendering:pixelated"/>')


# --- images ---------------------------------------------------------------------------------

def banner() -> str:
    H = 300
    b = [frame(W, H), picture(art_crop(30, W / H), W, H), shade(W, H),
         f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="none" stroke="{LINE}"/>',
         text("DATA ENGINEER", 48, 74, 13, face=MONO, fill=SOFT, spacing=3),
         text("Kashif Equbal", 46, 150, 62, face=SANS_B, spacing=-1.5),
         text("ETL, SQL and Python for clean, load-ready data.", 48, 188, 18, face=SANS, fill=SOFT),
         f'<line x1="48" y1="232" x2="96" y2="232" stroke="{WHITE}"/>',
         text("IBM  ·  Bengaluru, India", 48, 260, 13, face=MONO, fill=SOFT, spacing=.5)]
    return svg(W, H, "".join(b), "Kashif Equbal - Data Engineer. ETL, SQL and Python for clean, load-ready data. "
               "IBM, Bengaluru, India.")


def activity(data: dict) -> str:
    H = 236
    b = [frame(W, H)]
    cells = [("REPOSITORIES", data["repos"]), ("COMMITS", data["commits"]), ("PULL REQUESTS", data["prs"]),
             ("STARS", data["stars"])]
    cw = (W - 96) / len(cells)
    for i, (label, v) in enumerate(cells):
        x = 48 + i * cw
        b.append(text(str(v), x, 90, 46, face=SANS_B, spacing=-1))
        b.append(text(label, x, 118, 12, face=MONO, fill=MID, spacing=2))
    b.append(f'<line x1="48" y1="146" x2="{W - 48}" y2="146" stroke="{LINE}"/>')
    langs = [l for l in data["languages"] if l[1] >= 0.005][:4] or [("No data", 1.0)]
    shades = [WHITE, "#A8A8A8", "#6A6A6A", "#3F3F3F"]
    bx, bw, acc = 48, W - 96, 0
    b.append(f'<clipPath id="bar"><rect x="{bx}" y="168" width="{bw}" height="6" rx="3"/></clipPath><g clip-path="url(#bar)">')
    for (name, share), col in zip(langs, shades):
        b.append(f'<rect x="{bx + acc * bw:.1f}" y="168" width="{share * bw + 1:.1f}" height="6" fill="{col}"/>')
        acc += share
    b.append("</g>")
    x = bx
    for (name, share), col in zip(langs, shades):
        b.append(f'<circle cx="{x + 5}" cy="{203}" r="4.5" fill="{col}" stroke="{MID}" stroke-width=".8"/>')
        label = f"{name}  {share * 100:.0f}%"
        b.append(text(label, x + 16, 208, 14, face=SANS, fill=SOFT))
        x += SANS.width(label, 14) + 44
    b.append(text(f"updated {data['updated']}", W - 48, 208, 12, face=MONO, fill=MID, anchor="end"))
    return svg(W, H, "".join(b),
               f"GitHub activity: {data['repos']} repositories, {data['commits']} commits, {data['prs']} pull requests, "
               f"{data['stars']} stars. Languages: " + ", ".join(f"{n} {s * 100:.0f}%" for n, s in langs))


def footer() -> str:
    H = 150
    b = [frame(W, H), picture(art_crop(330, W / H), W, H),
         f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="none" stroke="{LINE}"/>']
    return svg(W, H, "".join(b), "Black and white pixel-art forest floor")


# --- GitHub data ------------------------------------------------------------------------------

ID_QUERY = """query($login: String!) { user(login: $login) { id } }"""

QUERY = """query($login: String!, $id: ID!) { user(login: $login) {
  repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
    totalCount nodes { stargazerCount languages(first: 10) { edges { size node { name } } }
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
    sizes = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values()) or 1
    return {"repos": u["repositories"]["totalCount"],
            "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
            # commits authored on default branches of public repos (visible to the workflow token)
            "commits": sum(((r.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("totalCount", 0)
                           for r in u["repositories"]["nodes"]),
            "prs": u["pullRequests"]["totalCount"],
            "languages": sorted(((n, s / total) for n, s in sizes.items()), key=lambda t: -t[1]),
            "updated": date.today().isoformat()}


def main():
    ASSETS.mkdir(exist_ok=True)
    files = {"banner.svg": banner(), "activity.svg": activity(github_data()), "footer.svg": footer()}
    for old in ASSETS.glob("*.svg"):
        if old.name not in files:
            old.unlink()
    for name, content in files.items():
        (ASSETS / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content) // 1024, "KB")


if __name__ == "__main__":
    main()
