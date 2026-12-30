#!/usr/bin/env python3
"""Draw Ziz and the app icons. Needs Pillow and numpy.

    python3 tools/make_ziz.py

His face, chest and folded wings are the avatar itself (ziz_avatar.png, cut out
and shrunk to its true pixels). The rest of him, his open wings, tail, legs,
moving eyes and fire, is drawn here in the avatar's colours.
"""
import io
import math
import struct

from pixels import *

DARK, DEEP, RED, HOT, ORANGE, AMBER, GOLD, PALE = (
    "#14060e", "#5a0612", "#a80d14", "#e02a08", "#ff6a00", "#ff9a10", "#ffcc22", "#fff0a0")
FLAME = [RED, HOT, ORANGE, AMBER, GOLD, PALE]
SKIN = "#ff6e04"
ASH = ["#2c2a33", "#4a4752", "#6d6873", "#9a949c"]
# Where the avatar goes on the grid. (x, y) below are places in the avatar.
OX, OY = 23, 21
NEAR = [(18, 44), (21, 51), (21, 56), (19.5, 60), (13, 67)]  # the edge of his left wing
FAR = [(42.4, 46), (44.3, 50), (44.3, 57), (42.8, 61.7), (39.7, 67)]
NECK = 44


def edge_at(line, y):
    pts = sorted((q, p) for p, q in line)
    return float(np.interp(y, [q for q, _ in pts], [p for _, p in pts]))


def load():
    im = np.asarray(Image.open(ROOT / "tools/ziz_avatar.png").convert("RGBA"))
    head, near, far, chest = layer(), layer(), layer(), layer()
    for y in range(im.shape[0]):
        for x in range(im.shape[1]):
            if im[y, x, 3] < 128:
                continue
            part = head if y <= NECK else near if x < edge_at(NEAR, y) else far if x > edge_at(FAR, y) else chest
            part[y + OY, x + OX] = (*im[y, x, :3], 255)
    return head, near, far, chest


HEAD, NEAR_WING, FAR_WING, CHEST = load()

# The cells of each eyeball in the avatar: row -> first and last column.
EYES = [
    ({29: (21, 25), 30: (21, 26), 31: (21, 28), 32: (21, 28), 33: (21, 28), 34: (22, 27), 35: (23, 26)}, 24.6, 32.2),
    ({29: (40, 42), 30: (39, 42), 31: (38, 42), 32: (38, 42), 33: (38, 42), 34: (39, 41), 35: (39, 40)}, 39.6, 32.0),
]


def eyes(l, mode, look):
    """Repaints the eyes on a head layer. `open` with no look is the avatar's own."""
    if mode == "open" and look == (0, 0):
        return
    at = lambda x, y, c: put(l, x + OX, y + OY, c)
    for n, (rows, cx, cy) in enumerate(EYES):
        if mode in ("open", "wide", "half"):
            for y, (a, b) in rows.items():
                for x in range(a, b + 1):
                    at(x, y, "#fff4e4")
            px, py = cx + look[0], cy + look[1]
            for y, (a, b) in rows.items():
                for x in range(a, b + 1):
                    d = math.hypot((x - px) / (2.7 if n == 0 else 2.0), (y - py) / 2.9)
                    if d <= 1:
                        at(x, y, "#0a0408" if d < 0.62 or y < py - 1 else "#ff9a10" if y > py + 0.5 else "#7a2408")
            at(px + 1, py - 1.4, "#ffffff")
            if mode == "half":
                for y in (28, 29, 30, 31):
                    a, b = rows.get(y, (rows[29][0], rows[29][1]))
                    for x in range(a - (n == 0), b + 1):
                        at(x, y, "#c21c08" if y < 31 else DARK)
        else:
            for y in range(28, 36):
                a, b = rows.get(y, rows[29])
                for x in range(a - 1 if n == 0 else a, b + 1):
                    at(x, y, SKIN)
            a, b = (21, 28) if n == 0 else (38, 42)
            for x in range(a, b + 1):
                u = (x - (a + b) / 2) / ((b - a) / 2)
                lift = {"shut": 1.6 * (1 - u * u), "happy": -2.4 * (1 - u * u) + 1}[mode]
                at(x, 32 + lift, DARK)
                at(x, 33 + lift, "#7a1408" if mode == "shut" else DARK)


def beak(l, gap):
    """Opens the beak: the lower half moves down and shows the mouth."""
    if not gap:
        return
    low = [(x, y, l[y + OY, x + OX].copy()) for y in (40, 41, 42) for x in range(29, 37)]
    for y in range(39, 42 + gap):
        for x in range(28 + (y > 40), 36 - (y > 41)):
            put(l, x + OX, y + OY, "#4a0410" if y < 41 else "#c2182a")
    for x, y, c in low:
        if c[0] > 90 and c[1] > 40:
            put(l, x + OX, y + OY + gap, c[:3])


def head(mode="open", look=(0, 0), gap=0, fire=0.0, turn=False, wild=1.0):
    l = HEAD.copy()
    eyes(l, mode, look)
    beak(l, gap)
    # The crest burns: the higher the row, the more it sways.
    top = OY + 20
    sway = lambda y: wild * max(0, top - y) / 14 * math.sin(fire * math.tau / 8 + y / 4.5)
    l = sheared(l, sway)
    return flipped(l, OX + 26) if turn else l


def torso():
    l = layer()

    def shade(u, v):
        d = math.hypot(u + 0.25, v + 0.45)
        return RED if d < 0.62 else "#840a14" if d < 1.0 else DEEP

    ellipse(l, OX + 26.5, OY + 57, 18.5, 14, shade)
    # Small feathers, in rows like scales.
    for j in range(5):
        for i in range(-3, 4):
            x, y = OX + 26 + i * 5 + (j % 2) * 2.5, OY + 53 + j * 4
            if l[int(y), int(x), 3] and l[int(y) + 1, int(x), 3]:
                put(l, x, y, "#c8180c")
                put(l, x + 1, y + 1, "#c8180c")
    l = outlined(l, DARK)
    return over(l, CHEST)


TORSO = torso()


def tail(fire):
    """Three short fire feathers that hang straight down behind him, drawn like
    his crest. The tips sway a little."""
    l = layer()
    x, y = OX + 15, OY + 62
    for k, (dx, length, w) in enumerate(((-3.5, 13, 2.8), (3.5, 13, 2.8), (0, 16, 3.4))):
        sway = math.sin(fire * math.tau / 8 + k * 0.9)
        points = [(x + dx * 0.4, y - 4), (x + dx, y + length * 0.5), (x + dx + 0.8 * sway, y + length)]
        one = streak(layer(), points, w, [HOT, ORANGE, AMBER, GOLD, GOLD, AMBER], HOT if k < 2 else ORANGE, RED)
        over(l, outlined(one, DEEP))
    return outlined(l, DARK)


def legs(near=0, far=0, tuck=False):
    l = layer()
    for x, up in ((OX + 21, near), (OX + 33, far)):
        foot = 99 - up
        for y in range(OY + 68, foot):
            for dx in (0, 1, 2):
                put(l, x + dx, y, AMBER if dx < 2 else "#c96a08")
        for toe in (-3, 1, 5):
            for i in range(3):
                c = DARK if i == 2 else AMBER
                put(l, x + 1 + (toe - 1) * (0.5 + i / 4), foot + (0 if not tuck else i) + (i > 0), c)
        put(l, x + 1, foot, GOLD)
    return outlined(l, DARK)


def wing(angle, side=1, spread=1.0, n=6):
    """An open wing. `angle` is where the first feather points, in degrees above
    straight out. Drawn for the near side (left); `side` -1 is the other."""
    l = layer()
    x, y = OX + 17, OY + 51
    for k in reversed(range(n)):
        a = math.radians(angle - k * 19 * spread)
        size = [35, 36, 33, 28, 23, 18][k]
        ex, ey = x - math.cos(a) * size, y - math.sin(a) * size
        bend = (x - math.cos(a + 0.25) * size * 0.6, y - math.sin(a + 0.25) * size * 0.6)
        one = streak(layer(), [(x, y), bend, (max(1, ex), max(1, ey))], 5.4, [RED, HOT, ORANGE, AMBER, GOLD], HOT if k % 2 else "#c8180c", RED)
        l = over(l, outlined(one, DEEP))
    l = outlined(l, DARK)
    # Short feathers over the roots.
    for k in range(4):
        a = math.radians(angle - 8 - k * 24 * spread)
        one = streak(layer(), [(x + 5, y + 1), (x - math.cos(a) * 9, y - math.sin(a) * 9), (x - math.cos(a) * 19, y - math.sin(a) * 19)],
                     5.0, [HOT, ORANGE, AMBER], HOT, "#c8180c")
        l = over(l, outlined(one, DEEP))
    return l if side > 0 else flipped(l, OX + 26.5)


def ziz(bob=0, breath=0, mode="open", look=(0, 0), gap=0, fire=0.0, turn=False, near=None, far=None, feet=(0, 0),
        nod=(0, 0), wild=1.0, tuck=False, back=(), front=()):
    """One frame. `near` and `far` are wing angles, or None for folded wings."""
    l = layer()
    over(l, *back)
    body = layer()
    over(body, tail(fire))
    if far is not None:
        over(body, wing(far, -1))
    over(body, legs(*feet, tuck=tuck), TORSO)
    if far is None:
        over(body, moved(FAR_WING, 0, breath))
    if near is not None:
        over(body, wing(near))
    else:
        over(body, moved(NEAR_WING, 0, breath))
    top = head(mode, look, gap, fire, turn, wild)
    if nod[1] < 0:  # his neck stretches
        over(body, moved(HEAD, nod[0], breath))
    elif nod[1] > 1:  # his neck feathers fall over his chest, not a straight edge
        for x in range(W):
            top[OY + NECK - (0, 2, 3, 1)[x % 4] :, x] = 0
    over(body, moved(top, nod[0], breath + nod[1]))
    return over(l, moved(body, 0, bob), *front)


def embers(i, n=5, seed=0):
    """Sparks that drift up around him, like the ones in the avatar."""
    l = layer()
    for k in range(n):
        p = ((i / 8) + (k * 0.37 + seed)) % 1
        x = 10 + (k * 31 + seed * 17) % 78 + 2 * math.sin(p * 6 + k)
        put(l, x, 92 - p * 84, ORANGE if (k + i) % 2 else HOT)
    return l


def smoke(i, x, y, n=4):
    l = layer()
    for k in range(n):
        p = (i / 8 + k / n) % 1
        r = 1 + p * 3
        ellipse(l, x + math.sin(p * 7 + k) * 4, y - p * 26, r, r, ASH[min(3, 1 + int(p * 3))])
    return l


def blaze(i, x, y, size, width=18):
    """A fire that stands on (x, y)."""
    l = layer()
    for k in range(7):
        u = (k - 3) / 3
        h = size * (1 - abs(u) * 0.55) * (0.85 + 0.2 * math.sin(i * 2.1 + k * 1.7))
        if h > 2:
            sway = 3 * math.sin(i * 1.3 + k)
            plume(l, [(x + u * width, y), (x + u * width * 1.1, y - h * 0.5), (x + u * width * 0.6 + sway, y - h)],
                  max(1.5, size / 11), [HOT, ORANGE, AMBER, GOLD] if abs(u) > 0.5 else [ORANGE, AMBER, GOLD, PALE], tip=0.6)
    return outlined(l, RED)


def breath_of_fire(i, reach):
    """Fire from the open beak, to the right."""
    l = layer()
    x, y = OX + 37, OY + 42
    for k in range(5):
        a = (k - 2) * 0.2 + 0.05 * math.sin(i * 2 + k)
        e = reach * (1 - abs(k - 2) * 0.12)
        plume(l, [(x, y), (x + e * 0.5, y + a * e * 0.6), (min(94, x + e), y + a * e * 1.1 - 2 * math.sin(i + k))], 2.4 + reach / 14,
              [PALE, GOLD, AMBER, ORANGE, HOT])
    return l


def rows():
    r = []
    wave8 = [math.sin(i * math.tau / 8) for i in range(8)]
    # 0 idle: he breathes, his crest and tail burn, and he blinks.
    r.append([ziz(breath=b, fire=i * 8 / 6, mode="shut" if i == 1 else "open", front=[embers(i, 3)])
              for i, b in enumerate((0, 0, 0, 1, 1, 1))])
    # 1 and 2 dragged: he flies.
    fly = [ziz(bob=-6 - round(3 * wave8[(i + 2) % 8]), near=15 + 55 * math.cos(i * math.tau / 8), far=15 + 55 * math.cos(i * math.tau / 8),
               fire=i * 2, look=(1, 0), feet=(5, 5), tuck=True, wild=1.6, front=[embers(i, 4)]) for i in range(8)]
    r.append(fly)
    r.append([flipped(l) for l in fly])
    # 3 a salute with one wing. 4 a hop.
    r.append([ziz(near=a, fire=i * 2, mode="happy" if i in (1, 2) else "open", nod=(0, 0)) for i, a in enumerate((25, 85, 66, 88))])
    r.append([ziz(breath=2, fire=0, mode="shut"), ziz(bob=-7, near=55, far=55, fire=2, mode="happy", feet=(2, 2), tuck=True),
              ziz(bob=-13, near=85, far=85, fire=4, mode="happy", gap=2, feet=(3, 3), tuck=True, front=[embers(3, 6)]),
              ziz(bob=-6, near=15, far=15, fire=6, mode="happy", feet=(2, 2), tuck=True), ziz(breath=2, fire=7)])
    # 5 it went wrong: smoke from the crest, half-shut eyes, a cough.
    r.append([ziz(breath=2, mode="half", fire=0.5 * i, wild=0.4, look=(0, 1), nod=(1 if i % 4 == 1 else 0, 0), gap=2 if i in (4, 5) else 0,
                  front=[smoke(i, OX + 20, OY + 8)] + ([smoke(2, OX + 42, OY + 44, 1)] if i in (4, 5) else [])) for i in range(8)])
    # 6 listening while the box is open: head up, eyes on it.
    r.append([ziz(breath=0 if i < 3 else 1, look=(0, -1), nod=(0, -1 if i in (1, 2) else 0), fire=i * 8 / 6, wild=1.3,
                  mode="shut" if i == 5 else "open") for i in range(6)])
    # 7 thinking.
    r.append([ziz(look=(1, -1), breath=[0, 0, 1, 1, 0, 0][i], fire=i * 8 / 6, wild=1.5, front=[thinking(layer(), i, 74, 20)]) for i in range(6)])
    # 8 the answer is here: both wings open.
    r.append([ziz(bob=[0, -2, -3, -3, -2, 0][i], near=[20, 60, 82, 74, 82, 45][i], far=[20, 60, 82, 74, 82, 45][i], fire=i * 2, wild=1.8,
                  gap=2 if i in (2, 3, 4) else 0, front=[embers(i, 9, 0.2), spark(spark(layer(), 10, 14, big=i % 2 == 0), 86, 18, big=i % 2 == 1)])
              for i in range(6)])
    # 9 and 10: looks at the cursor, clockwise from up. He turns his head for the left side.
    looks = []
    for n in range(16):
        a = math.radians(n * 22.5)
        left = math.sin(a) < -0.3
        looks.append(ziz(look=(round(1.4 * abs(math.sin(a))), round(-1.3 * math.cos(a))) if abs(math.sin(a)) > 0.3 or abs(math.cos(a)) > 0.3 else (0, 0),
                         turn=left, nod=(0, round(-1.2 * math.cos(a)))))
    r += [looks[:8], looks[8:]]
    # rise: from ash, through fire, back to life. Plays when the app starts.
    ash = layer()
    ellipse(ash, OX + 26, 99, 22, 5, lambda u, v: ASH[0] if v > 0.2 else ASH[1] if (int(u * 9) + int(v * 5)) % 2 else ASH[2])
    ash[100:] = 0
    rise = []
    for i in range(8):
        l = layer()
        if i < 3:
            over(l, ash, blaze(i, OX + 26, 97, (6, 22, 48)[i], (8, 14, 18)[i]), embers(i, 4 + 3 * i))
        else:
            up = (34, 14, -4, 0, 0)[i - 3]
            him = moved(ziz(near=(85, 88, 75, 35, None)[i - 3], far=(85, 88, 75, 35, None)[i - 3], fire=i * 2, wild=2, gap=2 if i in (5, 6) else 0), 0, up)
            him[100:] = 0
            over(l, blaze(i, OX + 26, 98, (74, 62, 34, 14, 0)[i - 3], 24), him)
            if i < 6:
                over(l, blaze(i + 1, OX + 26, 99, (44, 28, 16)[i - 3], 22))
            over(l, embers(i, 10, 0.3))
        rise.append(l)
    r.append(rise)
    # sleep: head tucked down, the fire burns low.
    r.append([ziz(breath=3 + (1 if 2 <= i <= 5 else 0), nod=(-2, 3), mode="shut", fire=i, wild=0.4, front=[sleepy(layer(), i, 74, 34)])
              for i in range(8)])
    # preen: he turns and tidies a wing.
    r.append([ziz(turn=i in range(1, 7), nod=[(0, 0), (-1, 2), (-3, 6), (-4, 8), (-3, 6), (-4, 8), (-1, 2), (0, 0)][i], mode="shut" if 2 <= i <= 5 else "open",
                  fire=i, near=None, gap=1 if i in (3, 5) else 0) for i in range(8)])
    # special: he breathes in, then fire.
    r.append([ziz(nod=[(0, 0), (-2, -1), (-3, -2), (1, 0), (2, 0), (2, 0), (1, 0), (0, 0)][i], gap=[0, 1, 1, 3, 3, 3, 2, 0][i], fire=i * 2,
                  wild=[1, 1.5, 2, 2, 2, 2, 1.4, 1][i], mode="open", near=None,
                  front=[breath_of_fire(i, (0, 0, 0, 18, 30, 32, 16, 0)[i])] if 3 <= i <= 6 else ([smoke(3, OX + 42, OY + 40, 2)] if i == 7 else []))
              for i in range(8)])
    # deliver: takes off with a letter.
    r.append([])
    for i in range(8):
        up = (0, 2, -4, -12, -26, -46, -70, -96)[i]
        a = (None, 80, -25, 75, -25, 75, -25, 75)[i]
        him = ziz(breath=2 if i == 1 else 0, near=a, far=a, fire=i * 2, feet=(0, 0) if i < 2 else (3, 3), tuck=i > 1,
                  mode="open", look=(0, -1), wild=1.8, front=[letter(layer(), OX + 34, OY + 43)])
        r[-1].append(over(moved(him, 0, up), embers(i, 3 + i, 0.1)))
    return r


def icon(size):
    """The avatar as an app icon: Ziz on his navy, in Apple's rounded square."""
    big = Image.new("RGBA", (1024, 1024))
    from PIL import ImageDraw

    d = ImageDraw.Draw(big)
    d.rounded_rectangle((100, 100, 924, 924), 184, fill="#000d2b")
    for x, y, c in ((230, 300, ORANGE), (212, 318, HOT), (800, 260, ORANGE), (818, 278, HOT), (838, 520, ORANGE), (180, 560, ORANGE)):
        d.rectangle((x, y, x + 17, y + 17), fill=c)
    bird = over(layer(), TORSO, FAR_WING, NEAR_WING, HEAD)
    im = Image.fromarray(bird, "RGBA")
    im = im.crop(im.getbbox()).resize([n * 12 for n in im.crop(im.getbbox()).size], Image.NEAREST)
    mask = Image.new("L", big.size)
    ImageDraw.Draw(mask).rounded_rectangle((100, 100, 924, 924), 184, fill=255)
    on = big.copy()
    on.alpha_composite(im, ((1024 - im.width) // 2 - 6, 170))
    big.paste(on, (0, 0), mask)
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


if __name__ == "__main__":
    save("ziz", rows())
    icons = ROOT / "app/src-tauri/icons"
    for name, size in {"icon.png": 512, "32x32.png": 32, "64x64.png": 64, "128x128.png": 128, "128x128@2x.png": 256}.items():
        icon(size).save(icons / name)
    icns(icons / "icon.icns")
