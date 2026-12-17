"""Pixel-art pieces of the profile: the banner (a data refinery under a swirling sky) and the
closing art (a runner heading into a tunnel of streaming data).

Each piece is drawn at low resolution with ordered dithering and a small palette, then wrapped in
an SVG that scales it up with crisp pixels and plays the frames as an animation.

    pip install numpy pillow
    python scripts/art.py
"""

import base64
import io
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONTS = ROOT / "scripts" / "fonts"
FRAMES = 16
FRAME_S = 0.11

# palette: 0-7 greys from ink to paper, then teal, cyan and an iridescent magenta
PALETTE = ["#050607", "#101315", "#1f2427", "#373e41", "#5b6466", "#8e9898", "#c9d0ce", "#f3f6f4",
           "#0b3d37", "#14b8a6", "#5eead4", "#67e8f9", "#d16ff0", "#ff5d73"]
INK, P1, P2, P3, P4, P5, P6, PAPER, TEAL_D, TEAL, TEAL_L, CYAN, MAGENTA, RED = range(14)
GREYS = 8

BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16


def dither(v: np.ndarray, lo=0, hi=GREYS - 1) -> np.ndarray:
    """Map values in 0..1 to grey indices lo..hi with a 4x4 Bayer matrix."""
    h, w = v.shape
    t = np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w]
    levels = hi - lo
    q = np.floor(np.clip(v, 0, 1) * levels + t)
    return (lo + np.clip(q, 0, levels)).astype(np.uint8)


def value_noise(h, w, cell, seed):
    rng = np.random.default_rng(seed)
    gh, gw = h // cell + 2, w // cell + 2
    g = rng.random((gh, gw))
    y, x = np.mgrid[0:h, 0:w] / cell
    y0, x0 = y.astype(int), x.astype(int)
    fy, fx = y - y0, x - x0
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = g[y0, x0], g[y0, x0 + 1]
    c, d = g[y0 + 1, x0], g[y0 + 1, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def to_image(idx: np.ndarray) -> Image.Image:
    im = Image.fromarray(idx, "P")
    pal = []
    for c in PALETTE:
        pal += [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    im.putpalette(pal)
    return im


def font(name, size):
    f = ImageFont.truetype(str(FONTS / name), size)
    return f


def pixel_text(img: Image.Image, xy, s, f, fill, outline=INK, anchor="la"):
    d = ImageDraw.Draw(img)
    d.fontmode = "1"
    d.text(xy, s, font=f, fill=fill, stroke_width=1, stroke_fill=outline, anchor=anchor)


def wrap_svg(frames: list[Image.Image], scale: int, title: str) -> str:
    w, h = frames[0].size
    uris = []
    for im in frames:
        buf = io.BytesIO()
        im.save(buf, "PNG", optimize=True)
        uris.append("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    T = len(frames) * FRAME_S
    pct = 100 / len(frames)
    imgs = [f'<image width="{w}" height="{h}" href="{uris[0]}"/>']
    for i, u in enumerate(uris):
        delay = -(T - i * FRAME_S) % T
        imgs.append(f'<image class="f" style="animation-delay:-{T - i * FRAME_S:.2f}s" width="{w}" height="{h}" href="{u}"/>')
    style = ("image{image-rendering:crisp-edges;image-rendering:pixelated}"
             f".f{{opacity:0;animation:fr {T:.2f}s steps(1) infinite}}"
             f"@keyframes fr{{0%{{opacity:1}}{pct:.3f}%,100%{{opacity:0}}}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * scale}" height="{h * scale}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{title}"><title>{title}</title><style>{style}</style>{"".join(imgs)}</svg>\n')


# --- banner ---------------------------------------------------------------------------------

BW, BH = 440, 150


def sky(f: int) -> np.ndarray:
    ph = 2 * math.pi * f / FRAMES
    y, x = np.mgrid[0:BH, 0:BW].astype(float)
    n1 = value_noise(BH, BW, 9, 1)
    n2 = value_noise(BH, BW, 3, 2)
    # brushy horizontal currents, like a painted night sky
    v = .42 + .2 * np.sin(.055 * x + 2.2 * np.sin(.05 * y + 1.3 * n1) + ph) \
        + .1 * np.sin(.6 * x + .35 * y + 6 * n1)
    # swirls
    for cx, cy, R, arms, spin, amp in [(118, 44, 46, 3, 1, .5), (40, 70, 30, 2, -1, .42), (205, 60, 26, 2, 1, .4)]:
        dx, dy = x - cx, (y - cy) * 1.25
        r = np.hypot(dx, dy)
        th = np.arctan2(dy, dx)
        wgt = np.exp(-(r / R) ** 2 * 1.4)
        spiral = .5 + .45 * np.sin(arms * th + .32 * r - spin * ph * arms + 3 * n1)
        v = v * (1 - wgt) + spiral * wgt * (.8 + amp * .4)
    # moon with halo rings
    mx, my = 300, 30
    r = np.hypot(x - mx, (y - my) * 1.1)
    v = np.where(r < 10, 1.2, v + .55 * np.exp(-r / 22) * (.6 + .4 * np.sin(r * .8 - ph * 2)))
    v += .16 * (n2 - .5)
    # fade toward the ground and darken the right side for the lettering
    v *= .95 - .35 * (y / BH)
    v *= np.clip(1 - np.clip((x - 210) / 120, 0, 1) * .62, 0, 1)
    idx = dither(v, 1, 7)
    # stars
    rng = np.random.default_rng(7)
    for sx, sy, k in zip(rng.integers(0, BW, 70), rng.integers(0, 95, 70), rng.integers(0, FRAMES, 70)):
        if (f + k) % 6 < 4:
            idx[sy, sx] = PAPER
        if (f + k) % 6 == 0 and 0 < sx < BW - 1:
            idx[sy, sx - 1] = idx[sy, sx + 1] = P6
    return idx


def refinery(img: Image.Image, f: int):
    """Silhouette skyline of a data refinery: database stacks, server towers, pipes."""
    d = ImageDraw.Draw(img)
    ground = BH - 6
    d.rectangle([0, ground, BW, BH], fill=INK)
    # (x, width, height, kind)
    parts = [(4, 18, 44, "rack"), (24, 26, 30, "db"), (52, 14, 70, "tower"), (68, 30, 52, "db"),
             (100, 20, 88, "spire"), (122, 34, 40, "db"), (158, 16, 62, "rack"), (176, 24, 34, "db"),
             (202, 12, 50, "rack"), (216, 20, 26, "db"), (238, 10, 40, "tower"), (250, 24, 20, "db")]
    tops = {}
    for x, w, h, kind in parts:
        top = ground - h
        tops[x] = (top, w)
        if kind == "db":
            e = max(3, w // 5)
            d.rectangle([x, top + e // 2, x + w, ground], fill=INK)
            d.ellipse([x, top, x + w, top + e], fill=INK)
            for k in range(1, 4):                       # disk bands, lit from the moon
                yy = top + e // 2 + k * (h - e) // 4
                d.arc([x, yy - e // 2, x + w, yy + e // 2], 20, 160, fill=P3)
            d.arc([x, top, x + w, top + e], 180, 360, fill=P4)
        else:
            d.rectangle([x, top, x + w, ground], fill=INK)
            d.line([x + w, top, x + w, ground], fill=P2)
            if kind in ("tower", "spire"):
                peak = top - (26 if kind == "spire" else 12)
                d.polygon([(x - 1, top), (x + w / 2, peak), (x + w + 1, top)], fill=INK)
                d.line([(x + w / 2, peak), (x + w / 2, peak - 8)], fill=INK)
                if (f // 4) % 2 == 0:
                    d.point((x + w // 2, peak - 9), fill=RED)
            # server LEDs
            for yy in range(top + 4, ground - 2, 4):
                for xx in range(x + 2, x + w - 2, 3):
                    h_ = (xx * 7 + yy * 13) % 11
                    if h_ < 3 and (f + h_ * 3 + xx) % 8 < 5:
                        d.point((xx, yy), fill=TEAL if h_ else TEAL_L)
    # pipes between buildings, with data packets moving along them
    pipes = [(22, 52, 116), (66, 100, 120), (120, 158, 112), (174, 202, 126), (214, 238, 130)]
    for x0, x1, yy in pipes:
        d.line([x0, yy, x1, yy], fill=INK, width=3)
        d.line([x0, yy - 1, x1, yy - 1], fill=P3)
        L = x1 - x0
        for k in range(2):
            px = x0 + int(((f / FRAMES + k / 2) % 1) * L)
            d.line([px, yy, px + 1, yy], fill=TEAL_L)
    # data rising from the spire like steam: bits that loop over the frames
    for k in range(10):
        t = ((f / FRAMES) + k / 10) % 1
        px = 110 + int(4 * math.sin(k * 1.7 + t * 6))
        py = int(ground - 116 - t * 40)
        if py > 0:
            d.point((px, py), fill=TEAL_L if k % 3 else CYAN)


def banner() -> str:
    big = font("PixelifySans.ttf", 26)
    big.set_variation_by_axes([700])
    sub = font("VT323.ttf", 17)
    lines = [("Kashif Equbal", big, PAPER, 34), ("Data Engineer · ETL · SQL", sub, TEAL_L, 72),
             ("SAP HANA · Azure · Python", sub, TEAL_L, 88), ("Bengaluru, India", sub, PAPER, 110)]
    probe = ImageDraw.Draw(Image.new("P", (1, 1)))
    x0 = BW - 14 - max(probe.textlength(t, font=f) for t, f, _, _ in lines)
    frames = []
    for f in range(FRAMES):
        img = to_image(sky(f))
        refinery(img, f)
        for t, fnt, col, y in lines:
            pixel_text(img, (x0, y), t, fnt, col)
        if (f // 4) % 2 == 0:
            pixel_text(img, (x0 + probe.textlength("Bengaluru, India", font=sub) + 3, 110), "_", sub, TEAL_L)
        frames.append(img)
    return wrap_svg(frames, 2, "Kashif Equbal - Data Engineer: ETL, SQL, SAP HANA, Azure, Python. Bengaluru, India. "
                    "Pixel art of a data refinery under a swirling night sky.")


# --- closing art: the data tunnel -----------------------------------------------------------

TW, TH = 440, 190
RUN = [  # (left arm, right arm, left thigh, left shin, right thigh, right shin) angles in degrees from straight down
    (150, -40, -35, 60, 30, 5),
    (110, -10, -10, 70, 15, 20),
    (-40, 150, 30, 5, -35, 60),
    (-10, 110, 15, 20, -10, 70),
]


def tunnel(f: int) -> np.ndarray:
    ph = 2 * math.pi * f / FRAMES
    cx, cy = TW / 2, 62
    y, x = np.mgrid[0:TH, 0:TW].astype(float)
    dx, dy = (x - cx) / 1.25, (y - cy)
    r = np.hypot(dx, dy) + .01
    th = np.arctan2(dy, dx)
    u = np.log(r)
    band = np.sin(2 * th + 5.2 * u - ph)                    # two spiral arms flowing inward
    light = np.clip(band * 1.8 + .2, 0, 1)
    # "data" texture inside the light bands: radial streaks that stream toward the centre
    n = value_noise(64, 512, 3, 5)
    ti = ((th + math.pi) / (2 * math.pi) * 511).astype(int)
    ui = ((u * 14 - f * 64 / FRAMES) % 64).astype(int)
    tex = n[ui, ti]
    streak = .5 + .5 * np.sin(th * 90 + 4 * tex)
    v = light * (.35 + .5 * tex + .25 * streak)
    v *= np.clip(1.25 - r / 230, 0, 1) * np.clip((r - 6) / 40, 0, 1) ** .6   # dark core and dark edges
    v += .05 * (value_noise(TH, TW, 2, 9) - .5)
    idx = dither(v, 1, 7)
    # iridescent speckles on the brightest parts, like a worn print
    sp = (np.random.default_rng(f).random((TH, TW)) < .012) & (light > .6)
    idx[sp & (tex > .55)] = CYAN
    idx[sp & (tex < .3)] = MAGENTA
    # glowing core
    core = (r > 4) & (r < 7)
    idx[core & ((np.floor(th * 6 + f) % 2) == 0)] = TEAL_L
    idx[r <= 2.5] = PAPER
    return idx


def runner(img: Image.Image, f: int):
    """A figure seen from behind, running into the tunnel (4-pose stride, 2 frames per pose)."""
    mask = Image.new("1", img.size, 0)
    d = ImageDraw.Draw(mask)
    k = (f // 2) % 4
    bob = (0, -2, 0, -2)[k]
    side = 1 if k < 2 else -1                          # which leg is lifted
    lift = (1.0, .6, 1.0, .6)[k]
    cx, foot = TW // 2, TH - 8 + bob
    hip, sh = foot - 46, foot - 78
    # legs: planted leg long and straight; lifted leg shows a raised calf (short)
    d.line([cx - side * 6, hip, cx - side * 13, foot], fill=1, width=9)
    d.line([cx - side * 13, foot, cx - side * 16, foot], fill=1, width=5)
    kx, ky = cx + side * 14, hip + 19
    d.line([cx + side * 5, hip, kx, ky], fill=1, width=9)
    d.line([kx, ky, kx + side * 3, ky + 20 * (1 - lift) + 2], fill=1, width=8)
    # torso leaning in, shoulders wide
    d.polygon([(cx - 15, sh), (cx + 15, sh), (cx + 9, hip + 3), (cx - 9, hip + 3)], fill=1)
    d.ellipse([cx - 8, sh - 21, cx + 8, sh - 1], fill=1)
    d.line([cx - 3, sh - 3, cx + 3, sh - 3], fill=1, width=5)
    # arms: one swung forward (elbow up and out), one back (hanging long)
    ex, ey = cx + side * 21, sh + 10
    d.line([cx + side * 13, sh + 3, ex, ey], fill=1, width=7)
    d.line([ex, ey, ex - side * 4, ey - 12 * lift], fill=1, width=6)
    bx, by = cx - side * 19, sh + 18
    d.line([cx - side * 13, sh + 3, bx, by], fill=1, width=7)
    d.line([bx, by, bx - side * 2, by + 16], fill=1, width=6)
    fig = np.array(mask, dtype=bool)
    arr = np.array(img)
    arr[fig] = INK
    top = fig & ~np.roll(fig, 1, axis=0)
    arr[top] = TEAL
    arr[fig & ~np.roll(fig, 1, axis=0) & (np.arange(TH) < sh)[:, None]] = TEAL_L
    img.paste(Image.fromarray(arr, "P"))


def footer() -> str:
    sub = font("VT323.ttf", 16)
    frames = []
    for f in range(FRAMES):
        img = to_image(tunnel(f))
        runner(img, f)
        pixel_text(img, (10, TH - 20), "> next load: in progress", sub, TEAL_L)
        frames.append(img)
    return wrap_svg(frames, 2, "Pixel art: a runner heading into a spiral tunnel of streaming data. Next load: in progress.")


def main():
    ASSETS.mkdir(exist_ok=True)
    for name, content in (("banner.svg", banner()), ("footer.svg", footer())):
        (ASSETS / name).write_text(content, encoding="utf-8")
        print("wrote", name, len(content) // 1024, "KB")


if __name__ == "__main__":
    main()
