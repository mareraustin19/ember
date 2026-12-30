#!/usr/bin/env python3
"""Draw Ember, a small phoenix, and the app icons. Needs only Pillow.

    python3 tools/make_ember.py

Writes pets/ember/spritesheet.webp (8 x 11 cells of 192 x 208, version 2 of the
Codex pet format) and the files in app/src-tauri/icons. Every frame is drawn on
a 48 x 52 grid and scaled by 4, so the pixels stay sharp.
"""
import io, math, struct
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
W, H, S = 48, 52, 4
C = dict(line="#5a1a14", body="#f47a28", light="#ffa947", shade="#d3501f", belly="#ffd98a", gold="#ffc83d",
         hot="#fff1b0", red="#d9342b", beak="#ffcf4a", beak2="#c98a1c", eye="#2b1014", white="#ffffff",
         foot="#c9741c", ash="#a89a96", ash2="#d8cdc8", cheek="#ff9a76")
RGB = {k: tuple(int(v[i : i + 2], 16) for i in (1, 3, 5)) + (255,) for k, v in C.items()}
GROUND = 48


class Grid:
    def __init__(self):
        self.p = {}

    def put(self, x, y, c):
        self.p[(int(x), int(y))] = c

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    self.put(x, y, c(x, y) if callable(c) else c)

    def flame(self, x, y, h, w, lean, cols):
        """A tongue of fire that stands on (x, y) and tapers to its tip."""
        for i in range(h):
            t = i / max(1, h - 1)
            half = w / 2 * (1 - t) ** 0.75
            mid = x + lean * t * t
            for k in range(math.ceil(mid - half - 0.5), math.floor(mid + half + 0.5) + 1):
                core = abs(k - mid) < half * 0.5 and t < 0.6
                self.put(k, y - i, cols[1] if core else cols[0])

    def outline(self, c="line"):
        edge = {(x + dx, y + dy) for x, y in self.p for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))} - set(self.p)
        for e in edge:
            self.p[e] = c

    def over(self, g):
        self.p.update(g.p)

    def moved(self, dx, dy):
        g = Grid()
        g.p = {(x + dx, y + dy): c for (x, y), c in self.p.items()}
        return g

    def flipped(self):
        g = Grid()
        g.p = {(W - 1 - x, y): c for (x, y), c in self.p.items()}
        return g


def wing(side, lift, spread=0):
    """`lift` 0 folded at the side, 1 out, 2 up. Drawn for the right side."""
    g = Grid()
    tips = {0: [(35.5, 35, 2.7, 6)], 1: [(36, 31, 5, 3.6), (40, 30, 3.4, 2.4)], 2: [(36, 27, 4, 5), (39, 22, 3, 4.4)]}[lift]
    for i, (x, y, rx, ry) in enumerate(tips):
        g.ellipse(x + spread, y, rx, ry, "shade" if i == 0 else "gold")
    if lift == 0:
        for x in (34, 36):
            g.put(x + spread, 40, "gold")
            g.put(x + spread, 39, "gold")
    g.outline()
    return g if side > 0 else g.flipped()


def frame(bob=0, squash=0, wings=(0, 0), eyes="open", look=(0, 0), fire=0, lean=0, beak=0, feet=(0, 0), dim=False,
          extra=(), head=0):
    g = Grid()
    cy = 32 + bob + squash
    lit = ("red", "gold") if not dim else ("ash", "ash2")
    # Tail: three tongues of fire that show at the sides, behind everything.
    tail = Grid()
    f = [0, 1, 2, 1][fire % 4]
    for x, h, l in ((13, 9, -5), (34, 9, 5)):
        tail.flame(x, cy + 11, h + f, 5, l + (f - 1 if x < 24 else 1 - f), ("shade", "gold") if not dim else lit)
    tail.outline()
    g.over(tail)
    legs = Grid()
    for x, up in ((20, feet[0]), (27, feet[1])):
        for y in range(cy + 11, GROUND - up):
            legs.put(x, y, "foot")
        for dx in (-1, 0, 1):
            legs.put(x + dx, GROUND - up - 1, "foot")
    legs.outline()
    g.over(legs)
    # Crest: the flame on its head.
    crest = Grid()
    top = cy - 11 + head
    hs = [(19, 6, -3), (24, 11, 0), (28, 7, 3)]
    for i, (x, h, l) in enumerate(hs):
        k = [0, 2, 1, -1][(fire + i) % 4] if not dim else -3
        crest.flame(x, top + 3, h + k, 6 if i == 1 else 5, l + lean + [0, 1, 0, -1][(fire + i) % 4], lit)
    crest.outline()
    g.over(crest)
    body = Grid()

    def shade(x, y):
        d = (x - 20) * 0.5 + (y - (cy - 5))
        return "light" if d < -3 else "shade" if d > 13 else "body"

    body.ellipse(23.5, cy, 12.4 + squash * 0.5, 12.2 - squash, shade)
    body.outline()
    body.ellipse(23.5, cy + 7 - squash, 6.6, 4.2, "belly")
    for x, y in ((20, 6), (24, 6), (27, 7), (22, 9), (25, 9)):
        body.put(x, cy + y, "light")
    g.over(body)
    for side, lift in ((-1, wings[0]), (1, wings[1])):
        g.over(wing(side, lift).moved(0, bob + squash))
    # Face.
    lx, ly = look
    ey = cy - 4 + head
    for x in (17, 27):
        ex = x + lx
        if eyes == "open" or eyes == "up":
            up = -1 if eyes == "up" else 0
            for dy in range(4):
                for dx in range(3):
                    g.put(ex + dx, ey + ly + dy - 1 + up, "eye")
            g.put(ex + (0 if lx < 1 else 1), ey + ly - 1 + up, "white")
        elif eyes == "blink":
            for dx in range(3):
                g.put(ex + dx, ey + ly + 1, "eye")
        elif eyes == "happy":
            for dx, dy in ((-1, 1), (0, 0), (1, -0), (2, 0), (3, 1)):
                g.put(ex + dx, ey + dy, "eye")
        elif eyes == "sad":
            inner = 1 if x < 24 else -1
            for dx in range(3):
                g.put(ex + dx, ey + 1, "eye")
                g.put(ex + dx, ey + 2, "eye")
            g.put(ex + 1 + inner, ey, "eye")
        for dx in (0, 1):
            g.put(x + dx + (0 if x > 24 else 1) - (1 if x < 24 else -1), ey + 4, "cheek")
    bill = Grid()
    bx, by = 23 + (1 if lx > 0 else -1 if lx < 0 else 0), ey + 2 + (1 if ly > 0 else -1 if ly < 0 else 0)
    for dx in range(-1, 3):
        bill.put(bx + dx, by, "beak")
        bill.put(bx + dx, by + 1, "beak" if not beak else "red")
    for dx in (0, 1):
        bill.put(bx + dx, by + 2, "beak2")
    bill.outline("shade")
    g.over(bill)
    for x, y, c in extra:
        g.put(x, y, c)
    return g


def dots(n):
    """Thinking dots, above and to the right of the head."""
    return [(x + dx, y + dy, "hot" if i < n else "gold") for i, (x, y) in enumerate(((36, 16), (40, 13), (44, 10)))
            if i <= n for dx in (0, 1) for dy in (0, 1)]


def spark(x, y, big):
    arm = [(0, 0, "hot")] + [(d * i, e * i, "gold") for i in range(1, 3 if big else 2) for d, e in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return [(x + dx, y + dy, c) for dx, dy, c in arm]


def puff(x, y, r):
    return [(x + dx, y + dy, "ash2") for dx in range(-r, r + 1) for dy in range(-r, r + 1) if dx * dx + dy * dy <= r * r + 0.5]


def ask(up):
    pts = [(40, 8), (41, 7), (42, 7), (43, 8), (43, 9), (42, 10), (41, 11), (41, 12), (41, 14)]
    return [(x, y - up, "gold") for x, y in pts]


def rows():
    r = [[] for _ in range(11)]
    r[0] = [frame(fire=0), frame(fire=1, eyes="blink"), frame(fire=2), frame(fire=3, bob=1), frame(fire=0, bob=1),
            frame(fire=1)]
    for i in range(8):
        up = [0, -1, -2, -1][i % 4]
        r[1].append(frame(bob=up, lean=-4, look=(2, 0), wings=(2, 2) if i % 4 < 2 else (1, 1), fire=i,
                          feet=((2, 0) if i % 4 < 2 else (0, 2))))
    r[2] = [g.flipped() for g in r[1]]
    r[3] = [frame(wings=(0, w), eyes="happy", beak=1, fire=i) for i, w in enumerate((1, 2, 1, 2))]
    r[4] = [frame(squash=2, fire=0), frame(bob=-5, wings=(2, 2), eyes="happy", fire=1, feet=(4, 4)),
            frame(bob=-8, wings=(1, 1), eyes="happy", beak=1, fire=2, feet=(7, 7)),
            frame(bob=-4, wings=(2, 2), eyes="happy", fire=3, feet=(3, 3)), frame(squash=2, eyes="happy", fire=0)]
    for i in range(8):
        r[5].append(frame(squash=1 if i % 4 < 2 else 2, eyes="sad", dim=True, fire=0,
                          extra=puff(24 + [0, 1, 2, 1][i % 4], 16 - i, 1 if i < 5 else 0)))
    r[6] = [frame(head=0, look=(1, -1), fire=i, extra=ask([0, 1, 1, 0, 0, 1][i])) for i in range(6)]
    r[7] = [frame(eyes="up", look=(1, -1), bob=[0, 0, 1, 1, 0, 0][i], fire=i, extra=dots(i // 2)) for i in range(6)]
    r[8] = [frame(bob=[0, -1, -2, -2, -1, 0][i], wings=((1, 1) if i in (1, 2, 3, 4) else (0, 0)), eyes="happy",
                  fire=i, beak=1 if i in (2, 3) else 0, feet=[(0, 0), (1, 1), (2, 2), (2, 2), (1, 1), (0, 0)][i],
                  extra=spark(6, 14, i % 2) + spark(42, 11, (i + 1) % 2)) for i in range(6)]
    for n in range(16):
        a = math.radians(n * 22.5)
        g = frame(look=(round(2 * math.sin(a)), round(-1.6 * math.cos(a))), fire=0)
        r[9 + n // 8].append(g)
    return r


def picture(g, scale=S):
    im = Image.new("RGBA", (W, H))
    for (x, y), c in g.p.items():
        assert 0 <= x < W and 0 <= y < H, f"pixel {x},{y} is outside the cell"
        im.putpixel((x, y), RGB[c])
    return im.resize((W * scale, H * scale), Image.NEAREST)


def icon(size):
    big = Image.new("RGBA", (1024, 1024))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle((100, 100, 924, 924), 184, fill="#2a1712")
    bird = picture(frame(eyes="open", fire=1), 18)
    box = bird.getbbox()
    bird = bird.crop(box)
    big.alpha_composite(bird, ((1024 - bird.width) // 2, 512 - bird.height // 2 + 4))
    return big.resize((size, size), Image.LANCZOS)


def icns(path):
    """Apple's icon container: a type code, a length and a PNG for each size."""
    parts = b""
    for code, size in ((b"icp4", 16), (b"icp5", 32), (b"ic07", 128), (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024),
                       (b"ic11", 32), (b"ic12", 64), (b"ic13", 256), (b"ic14", 512)):
        buf = io.BytesIO()
        icon(size).save(buf, "PNG")
        parts += code + struct.pack(">I", len(buf.getvalue()) + 8) + buf.getvalue()
    path.write_bytes(b"icns" + struct.pack(">I", len(parts) + 8) + parts)


def tray():
    """The menu bar shape: a flame, black on transparent, 22 points at 2x."""
    g = Grid()
    g.ellipse(10.5, 13.5, 6.2, 6.2, "eye")
    g.flame(10, 12, 11, 9, 1, ("eye", "eye"))
    g.flame(6, 12, 6, 5, -1, ("eye", "eye"))
    for x, y in ((8, 13), (8, 14), (13, 13), (13, 14), (10, 16), (11, 16)):
        g.p.pop((x, y), None)
    im = Image.new("RGBA", (22, 22))
    for x, y in g.p:
        if 0 <= x < 22 and 0 <= y < 22:
            im.putpixel((x, y), (0, 0, 0, 255))
    return im.resize((44, 44), Image.NEAREST)


def main():
    sheet = Image.new("RGBA", (8 * W * S, 11 * H * S))
    for y, row in enumerate(rows()):
        for x, g in enumerate(row):
            sheet.paste(picture(g), (x * W * S, y * H * S))
    pet = ROOT / "pets/ember"
    pet.mkdir(parents=True, exist_ok=True)
    sheet.save(pet / "spritesheet.webp", lossless=True, exact=False)
    icons = ROOT / "app/src-tauri/icons"
    for name, size in {"icon.png": 512, "32x32.png": 32, "64x64.png": 64, "128x128.png": 128, "128x128@2x.png": 256}.items():
        icon(size).save(icons / name)
    icon(256).save(icons / "icon.ico", sizes=[(n, n) for n in (16, 32, 48, 64, 256)])
    icns(icons / "icon.icns")
    tray().save(icons / "tray-template.png")


main()
