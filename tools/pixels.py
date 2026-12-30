"""A small pixel-art kit: layers, feathers, flames and sprite sheets.

Pets are drawn on a 96 x 104 grid and saved at twice that, 192 x 208 a cell.
A layer is a (104, 96, 4) array of RGBA bytes with hard edges, so the pixels
stay sharp at any size.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
W, H, S = 96, 104, 2
COLUMNS = 8
# The rows after the 11 of the Codex pet format, in order: `extraRows` in pet.json.
# A pet may add a third pastime after these, "snack".
EXTRA_ROWS = ["rise", "sleep", "preen", "special", "deliver"]


def rgb(c):
    return tuple(int(c[i : i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else tuple(c)


def ramp(colors, t):
    """The colour at `t` (0 to 1) of a list, in hard steps: no blends in pixel art."""
    return rgb(colors[min(len(colors) - 1, max(0, int(t * len(colors))))])


def layer():
    return np.zeros((H, W, 4), np.uint8)


def put(l, x, y, c):
    x, y = int(round(x)), int(round(y))
    if 0 <= x < W and 0 <= y < H:
        l[y, x] = (*rgb(c), 255)


def over(base, *layers):
    for l in layers:
        m = l[:, :, 3] > 0
        base[m] = l[m]
    return base


def moved(l, dx=0, dy=0):
    dx, dy = int(round(dx)), int(round(dy))
    out = layer()
    if abs(dx) >= W or abs(dy) >= H:
        return out
    src = l[max(0, -dy) : H - max(0, dy), max(0, -dx) : W - max(0, dx)]
    out[max(0, dy) : max(0, dy) + src.shape[0], max(0, dx) : max(0, dx) + src.shape[1]] = src
    return out


def flipped(l, axis=47.5):
    """Mirrored left to right around column `axis`."""
    return moved(l[:, ::-1].copy(), 2 * axis - (W - 1))


def sheared(l, shift):
    """Every row moved sideways by `shift(y)`: flicker, sway and lean."""
    out = layer()
    for y in range(H):
        d = int(round(shift(y)))
        if d >= 0:
            out[y, d:] = l[y, : W - d]
        else:
            out[y, :d] = l[y, -d:]
    return out


def rotated(l, degrees, cx, cy):
    """Turned clockwise around a point, without blending."""
    if not degrees:
        return l
    return np.array(Image.fromarray(l, "RGBA").rotate(-degrees, Image.NEAREST, center=(cx, cy)))


def outlined(l, c):
    m = l[:, :, 3] > 0
    p = np.pad(m, 1)
    edge = (p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]) & ~m
    out = l.copy()
    out[edge] = (*rgb(c), 255)
    return out


def ellipse(l, cx, cy, rx, ry, c):
    """`c` is a colour, or a function of the place in the ellipse, (-1..1, -1..1)."""
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            u, v = (x - cx) / rx, (y - cy) / ry
            if u * u + v * v <= 1:
                put(l, x, y, c(u, v) if callable(c) else c)
    return l


def curve(points, t):
    """A Bezier curve through any number of control points."""
    p = [np.array(q, float) for q in points]
    while len(p) > 1:
        p = [a + (b - a) * t for a, b in zip(p, p[1:])]
    return p[0]


def plume(l, points, width, colors, edge=None, tip=0.0, steps=None):
    """A feather or tongue of fire along a curve. `width` is the thickest
    half-width, `colors` run from root to tip, `edge` is its shaded side."""
    n = steps or int(sum(math.dist(a, b) for a, b in zip(points, points[1:])) * 2.5)
    for i in range(n + 1):
        t = i / n
        x, y = curve(points, t)
        x2, y2 = curve(points, min(1, t + 0.02))
        x1, y1 = curve(points, max(0, t - 0.02))
        d = math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = -(y2 - y1) / d, (x2 - x1) / d
        half = width * (math.sin(math.pi * min(1, t * 0.9 + 0.18)) ** 0.7) * (1 - tip * t)
        k = -half
        while k <= half:
            put(l, x + nx * k, y + ny * k, ramp(edge, t) if edge and k > half * 0.35 else ramp(colors, t))
            k += 0.5
    return l


def streak(l, points, width, core, mid, edge):
    """A pointed feather that is bright along its middle, like real plumage and
    fire: the colours run along it, not across it. `core` runs from root to tip."""
    n = int(sum(math.dist(a, b) for a, b in zip(points, points[1:])) * 2.5)
    for i in range(n + 1):
        t = i / n
        x, y = curve(points, t)
        (x1, y1), (x2, y2) = curve(points, max(0, t - 0.02)), curve(points, min(1, t + 0.02))
        d = math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = -(y2 - y1) / d, (x2 - x1) / d
        half = width * min(1, 0.6 + t * 2) * (1 - t) ** 0.95
        k = -half
        while k <= half:
            u = abs(k + half * 0.15) / (half or 1)
            put(l, x + nx * k, y + ny * k, ramp(core, t) if u < 0.34 and t < 0.86 else mid if u < 0.72 else edge)
            k += 0.5
    return l


def spark(l, x, y, c="#ffcd46", hot="#fff3b8", big=False):
    for r in range(1, 3 if big else 2):
        for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
            put(l, x + dx, y + dy, c)
    put(l, x, y, hot)
    return l


def text(l, x, y, rows, c):
    """Tiny letters and signs from rows of characters."""
    for j, row in enumerate(rows):
        for i, ch in enumerate(row):
            if ch == "#":
                put(l, x + i, y + j, c)
    return l


def sleepy(l, i, x, y):
    """Three Zs that rise and fade out in turn."""
    sizes = ["####", "..#.", ".#..", "####"], ["######", "...##.", "..##..", ".##...", "######"]
    for k in range(2):
        p = (i / 8 + k / 2) % 1
        if p < 0.9:
            text(l, round(x + p * 9), round(y - p * 24), sizes[p > 0.4], "#eaf1ff")
    return outlined(l, "#0b1433")


def thinking(l, i, x, y):
    for k in range(3):
        on = i % 6 // 2 == k
        r = 2 if on else 1.4
        ellipse(l, x + k * 6, y - k * 2.5 - (2 if on else 0), r, r, "#ffe9a0" if on else "#ffb12e")
    return outlined(l, "#3a1206")


def letter(l, x, y):
    """An envelope, for something handed over."""
    for j in range(9):
        for i in range(13):
            fold = abs(i - 6) * 5 // 6 + j == 5 and j <= 5
            put(l, x + i, y + j, "#8d9cc4" if fold or i in (0, 12) or j in (0, 8) else "#f7f4ea")
    for i, j in ((6, 5), (5, 5), (7, 5), (6, 6)):
        put(l, x + i, y + j, "#d03818")
    return outlined(l, "#10183a")


def cell(l):
    return Image.fromarray(l, "RGBA").resize((W * S, H * S), Image.NEAREST)


def save(pet, rows, extra=EXTRA_ROWS):
    """Writes the sprite sheet. `rows` is 11 lists of layers and then the `extra` ones."""
    assert len(rows) == 11 + len(extra), len(rows)
    sheet = Image.new("RGBA", (COLUMNS * W * S, len(rows) * H * S))
    for y, row in enumerate(rows):
        assert 0 < len(row) <= COLUMNS, f"row {y} has {len(row)} cells"
        for x, l in enumerate(row):
            sheet.paste(cell(l), (x * W * S, y * H * S))
    folder = ROOT / "pets" / pet
    folder.mkdir(parents=True, exist_ok=True)
    sheet.save(folder / "spritesheet.webp", lossless=True, quality=100, method=6)
