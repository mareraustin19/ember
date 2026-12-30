#!/usr/bin/env python3
"""Draw Austin, from the pixel version of him on his website: curly auburn hair,
black tee, jeans, white sneakers and a burgundy backpack. Needs Pillow and numpy.

    python3 tools/make_austin.py
"""
import math

from pixels import *

LINE, INK, WHITE = "#24130f", "#1a0d08", "#ffffff"
HAIR = ["#d98a52", "#b5683d", "#8a4b2a", "#5e301b", "#3d1d10"]
SKIN = ["#ffdfc4", "#f2c7a5", "#dda684", "#b97c5e"]
JEANS = ["#6d8fc2", "#41608f", "#2e4670", "#1e3152"]
SHOE = ["#ffffff", "#e4e9f0", "#b9c2cf"]
BAG = ["#a83546", "#7a1f2b", "#55141e", "#360b13"]
TEE = ["#3f3f4d", "#2a2a34", "#1c1c22", "#101014"]
STEEL = ["#c3cbd8", "#8d97a8", "#4c5464", "#2b303c"]
CX, WIDE, SHOULDER, HIP = 48, 11.5, 60, 78
# Loose curls, back to front: place on the crown (-1..1 across, 0 top .. 1 hairline) and size.
CURLS = [(-.93, .80, .8), (.93, .78, .8), (-.94, .48, .95), (.94, .44, 1), (-.80, .14, 1.05), (.82, .12, 1), (-.48, -.14, 1.1),
         (.50, -.12, 1.05), (.02, -.28, 1.2), (-.30, .16, 1.05), (.28, .14, 1.1), (-.62, .48, 1.05), (.64, .46, 1.05), (-.02, .46, 1),
         (-.86, .76, .75), (.84, .74, .75), (-.40, .72, 1.0), (.36, .70, 1.05), (.02, .80, .8), (-.60, .98, .62), (.66, .92, .7),
         (.22, 1.0, .62), (-.14, .98, .5)]


def limb(l, points, w, cols):
    p, light = layer(), layer()
    for i in range(61):
        x, y = curve(points, i / 60)
        ellipse(p, x, y, w, w, cols[2])
        ellipse(light, x - w * 0.25, y - w * 0.1, w * 0.62, w * 0.7, cols[1])
    light[p[:, :, 3] == 0] = 0
    over(l, outlined(over(p, light), LINE))


def curls(h, cx, top, rx, ry, r):
    spots = [(cx + x * rx, top + y * ry, r * k) for x, y, k in CURLS]
    base = ellipse(layer(), cx, top + ry * 0.45, rx * 0.85, ry * 0.4, HAIR[3])
    for x, y, q in spots:
        ellipse(base, x, y, q, q, HAIR[3])
    over(h, outlined(base, LINE))
    for i, (x, y, q) in enumerate(spots):
        u, v = (x - cx) / rx, (y - top) / ry
        dark = u * 0.6 + v * 0.7 > 0.62
        ellipse(h, x, y, q - 0.6, q - 0.6, HAIR[2 + dark])
        for a in range(0, 300, 7):  # each curl is a lock that winds inwards
            t = a / 300
            rr, an = (q - 1.1) * (1 - 0.62 * t), math.radians(200 + (a if i % 3 else -a))
            bright = 0 if t < 0.3 and v < 0.5 and u < 0.5 else 1
            put(h, x + math.cos(an) * rr, y + math.sin(an) * rr, HAIR[(bright if t < 0.62 else 3) + dark])


def mouth(h, cx, y, kind):
    if kind in ("smile", "grin"):
        for i in range(-4, 5):
            put(h, cx + i, y - (abs(i) == 4), LINE)
        for i in range(-3, 4):
            put(h, cx + i, y + 1, WHITE if abs(i) < 3 else "#b8574a")
        for i in range(-2, 3):
            put(h, cx + i, y + 2, "#b8574a")
            if kind == "grin":
                put(h, cx + i, y + 2, "#7a2630")
                put(h, cx + i, y + 3, "#d8717a" if abs(i) < 2 else LINE)
    elif kind == "open":
        ellipse(h, cx, y + 1, 3.6, 3, LINE)
        ellipse(h, cx, y + 1.6, 2.6, 1.8, "#c25560")
    elif kind == "grit":
        for i in range(-4, 5):
            for j in range(4):
                put(h, cx + i, y - 1 + j, LINE if abs(i) == 4 or j in (0, 3) else "#c9ced6" if i % 2 else WHITE)
    elif kind == "sad":
        for i in range(-3, 4):
            put(h, cx + i, y + 1 + (abs(i) > 1) + (abs(i) > 2) * 0.6, LINE)
    else:  # small, or chewing on one side
        for i in range(-2, 3):
            put(h, cx + i + (kind == "chew"), y + (i == -2), LINE)
        if kind == "chew":
            for i in range(3):
                put(h, cx + 8 + (i % 2), y - 2 + i, SKIN[2])


def head(cx, cy, mode="open", look=(0, 0), says="smile", brow=0):
    h = layer()
    rx, ry = 18.3, 15.6
    for s in (-1, 1):
        e = ellipse(layer(), cx + s * (rx + 0.2), cy + 2, 2.7, 3.8, SKIN[1] if s < 0 else SKIN[2])
        put(e, cx + s * (rx + 0.4), cy + 2, SKIN[3])
        put(e, cx + s * (rx + 0.4), cy + 3, SKIN[3])
        over(h, outlined(e, LINE))
    f = ellipse(layer(), cx, cy, rx, ry, lambda u, v: SKIN[1] if u < 0.72 and v < 0.8 else SKIN[2])
    ellipse(f, cx, cy + ry * 0.36, rx * 0.84, ry * 0.72, lambda u, v: SKIN[1] if v < 0.78 and u < 0.8 else SKIN[2])
    ellipse(f, cx - 1, cy + ry * 0.2, rx * 0.6, ry * 0.5, SKIN[0])
    ellipse(f, cx - rx * 0.25, cy - 1, rx * 0.55, ry * 0.55, SKIN[0])
    over(h, outlined(f, LINE))
    for s in (-1, 1):  # the short sides
        for y in range(int(cy - 11), int(cy + 1)):
            for i in range(3 if y < cy - 2 else 2):
                put(h, cx + s * (rx - i - 0.3), y, HAIR[2 + (i == 0)])
    curls(h, cx, cy - ry - 3, rx * 0.88, ry * 0.64, 5.3)
    ey = cy + 2
    for s in (-1, 1):
        x = round(cx + s * rx * 0.45)
        if mode in ("shut", "happy", "squeeze"):
            for i in range(-3, 4):
                y = {"shut": 1.6 * (1 - (i / 3) ** 2), "happy": -2.6 * (1 - (i / 3) ** 2) + 1.5, "squeeze": abs(i * s + 3) * 0.6 - 2 if i * s < 0 else 0}[mode]
                put(h, x + i, ey + y, LINE)
                put(h, x + i, ey + y + 1, LINE if mode != "shut" else SKIN[2])
        else:
            ellipse(h, x, ey, 3.2, 3.7, LINE)
            ellipse(h, x, ey + 0.6, 2.3, 2.8, WHITE)
            px, py = x + look[0], ey + look[1]
            ellipse(h, px, py + 0.3, 2.1, 2.7, "#5b3219")
            ellipse(h, px, py, 1.2, 1.9, INK)
            put(h, px + 1, py + 2, "#a5683c")
            put(h, px, py + 2, "#a5683c")
            put(h, px - 1, py - 1, WHITE)
            put(h, px - 1, py - 2, WHITE)
            if mode == "half":
                for i in range(-3, 4):
                    for y in range(-4, 0):
                        put(h, x + i, ey + y, LINE if y == -1 else SKIN[1])
        for i in range(-3, 4):
            put(h, x + i, ey - 6 + (abs(i) == 3) - brow * i * s * 0.35, HAIR[3])
        for i in range(3):
            put(h, x + s * (1 + i), ey + 5.4, "#f0a08a")
    put(h, cx, ey + 4.6, SKIN[2])
    put(h, cx + 1, ey + 4.6, SKIN[2])
    put(h, cx + 1, ey + 3.6, SKIN[2])
    mouth(h, cx, ey + 8, says)
    return h


def arm(l, s, y, hand, bend=4.4):
    """From the shoulder on side `s` to a hand, with the elbow pushed out by `bend`."""
    x0, y0 = CX + s * (WIDE - 1), y + 3
    mid = ((x0 + hand[0]) / 2 + s * bend, (y0 + hand[1]) / 2 + (1 if hand[1] > y0 else 2))
    limb(l, [(x0, y0), mid, hand], 3, SKIN)
    sleeve = [curve([(x0, y0), mid, hand], t) for t in (0, 0.12, 0.27)]
    limb(l, sleeve, 3.8, TEE)
    put(l, hand[0] - s, hand[1] + 1, SKIN[3])


def shoe(l, x, y, s, sole=False):
    f = ellipse(layer(), x, y, 5.6, 4.4 if sole else 3.3, lambda u, v: SHOE[(v >= -0.2) + (v >= 0.4)])
    f[max(0, int(y) + (5 if sole else 3)) :] = 0
    over(l, outlined(f, LINE))
    for i in (-1, 1):
        put(l, x + i, y - 1.4, SHOE[2])
    if sole:
        ellipse(l, x, y + 0.6, 3.2, 2, SHOE[2])


def person(bob=0, breath=0, squash=0, mode="open", look=(0, 0), says="smile", brow=0, nod=(0, 0), tilt=0, left=None, right=None,
           bends=(4.4, 4.4), feet=((0, 0), (0, 0)), sit=0, back=(), held=(), front=()):
    """One frame. `left` and `right` are hands that are up to something, drawn in
    front, or None at his sides. `held` is drawn just behind those hands."""
    b = layer()
    sh, hip = SHOULDER + breath + squash + sit, HIP + squash + sit
    pack = ellipse(layer(), CX, (sh + hip) / 2, WIDE + 4, (hip - sh) / 2 + 5, round_shade(BAG))
    pack[int(hip) + 1 :] = 0
    over(b, outlined(pack, LINE))
    for s, (dx, up) in zip((-1, 1), feet):
        fx, fy = CX + s * 7.4 + dx, 96.4 - up
        if sit:
            limb(b, [(CX + s * 5, hip - 1), (CX + s * 9, hip - 1), (CX + s * 10, fy - 4)], 4, JEANS)
            shoe(b, CX + s * 11, fy - 1.5, s, sole=True)
        else:
            limb(b, [(CX + s * 5, hip - 1), (CX + s * 5.6 + dx * 0.6, (hip + fy) / 2 - up * 0.2), (fx - s * 1.4, fy - 3.4)], 3.9, JEANS)
            shoe(b, fx, fy, s)
    neck = ellipse(layer(), CX, sh - 2, 4.2, 5, SKIN[2])
    over(b, outlined(neck, LINE))
    hands = left, right
    for s, hand in zip((-1, 1), hands):
        if hand is None:
            arm(b, s, sh, (CX + s * (WIDE + 3), hip + 1 if not sit else hip - 1))
    t = layer()
    for y in range(int(sh), int(hip) + 2):
        k = (y - sh) / (hip - sh)
        half = WIDE - 1.2 * k if y > sh + 2 else WIDE - 3 + (y - sh) * 1.4
        for x in range(-int(half), int(half) + 1):
            u = x / half
            put(t, CX + x, y, TEE[0 if u < -0.55 and k < 0.5 else 1 if u < 0.25 else 2])
    for x, k in ((3, 0.55), (4, 0.6), (5, 0.62), (-6, 0.75), (-5, 0.8), (6, 0.8)):  # folds
        put(t, CX + x, sh + k * (hip - sh), TEE[3])
    for x in range(-4, 5):
        put(t, CX + x, sh + 2.1 - 1.6 * (x / 4.5) ** 2, TEE[3])
    ellipse(t, CX, sh - 1, 3.6, 2.4, SKIN[2])
    over(b, outlined(t, LINE))
    for s in (-1, 1):  # the straps
        for y in range(int(sh) + 1, int(hip) - 6):
            x = CX + s * (WIDE - 4 + (y - sh) * 0.12)
            for i in range(3):
                put(b, x + s * i - s, y, BAG[0 if i == 0 and s < 0 else 1 if i < 2 else 2])
            put(b, x - 2 * s, y, BAG[3])
        put(b, x, int(hip) - 8, "#d9b36a")
    hx, hy = CX + nod[0], 38 + breath + squash + sit + nod[1]
    over(b, rotated(head(hx, hy, mode, look, says, brow), tilt, hx, hy + 14))
    over(b, *held)
    for s, hand, bend in zip((-1, 1), hands, bends):
        if hand is not None:
            arm(b, s, sh, hand, bend)
    return over(over(layer(), *back), moved(b, 0, bob), *front)


def round_shade(cols):
    return lambda u, v: cols[min(len(cols) - 1, int(max(0, math.hypot(u + 0.35, v + 0.45) - 0.35) * 2.5))]


# ---- Things he holds -----------------------------------------------------

PRICES = (3, 4, 2, 5, 4, 7, 6, 9, 8, 12)


def chart(i):
    """What is on his phone, big enough to read: a line that goes up."""
    l = layer()
    for y in range(24, 43):
        for x in range(72, 94):
            put(l, x, y, "#10203a" if (y - 26) % 5 or x % 2 else "#24395c")
    l = outlined(l, "#c9d6ea")
    n = 2 + i * 1.6
    for k in range(int(min(n, len(PRICES) - 1) * 4) + 1):
        a, f = divmod(k / 4, 1)
        a = int(a)
        p = PRICES[a] + (PRICES[min(a + 1, 9)] - PRICES[a]) * f
        put(l, 73 + (a + f) * 2.1, 40 - p, "#3ee58a")
        put(l, 73 + (a + f) * 2.1, 41 - p, "#1c9a58")
    if i >= 5:  # an arrow that says it all
        text(l, 74, 26, ["..#..", ".###.", "#####"], "#3ee58a")
    return l


def phone(x, y):
    """Its back, with the thumb and fingers round it."""
    l = layer()
    for j in range(13):
        for k in range(9):
            put(l, x - 4 + k, y - 9 + j, STEEL[0] if k < 2 else STEEL[1])
    ellipse(l, x - 1, y - 6, 1.6, 1.6, STEEL[3])
    l = outlined(l, INK)
    for j in (-2, 0, 2):
        for k in range(3):
            put(l, x + 3 + k, y + j, SKIN[1])
            put(l, x + 3 + k, y + j + 1, SKIN[3])
    return l


def dumbbell(x, y):
    l = layer()
    for i in range(-5, 6):
        for j in (0, 1):
            put(l, x + i, y + j, STEEL[1 + j])
    for s in (-1, 1):
        for k, r in ((5, 5), (7, 4)):
            for i in range(2):
                for j in range(-r, r + 1):
                    put(l, x + s * (k + i), y + j, STEEL[1 if j < -r * 0.4 else 2 if j < r * 0.5 else 3])
        put(l, x + s * 5, y - 3, STEEL[0])
    return outlined(l, INK)


def sweat(i):
    l = layer()
    for k, (x, y, d) in enumerate(((25, 22, -1), (71, 24, 1), (28, 14, -1))):
        p = (i / 4 + k * 0.4) % 1
        for j in range(3):
            put(l, x + d * p * 8, y - p * 6 + j, "#bfe6ff" if j else WHITE)
    return l


def parm(x, y, bites):
    """Chicken parmesan on a plate: crumb crust, red sauce, melted cheese, basil."""
    l = ellipse(layer(), x, y + 2, 14, 4, lambda u, v: "#f7f7fb" if v < 0.3 else "#c9cedb")
    l = outlined(l, "#59617a")
    if bites < 4:
        food = ellipse(layer(), x, y - 1, 10.5, 4.4, lambda u, v: "#d9913a" if v < 0.4 else "#a8621f")
        ellipse(food, x - 0.5, y - 2, 8.2, 2.8, lambda u, v: "#cf3a26" if v < 0.3 else "#a32617")
        for dx, w in ((-4, 2.6), (1, 3.4), (5, 2)):
            ellipse(food, x + dx, y - 2.6, w, 1.7, lambda u, v: "#fff3cf" if v < 0.2 else "#f3d27a")
        for dx in (-3, 2):
            put(food, x + dx, y - 3, "#3f8f3a")
            put(food, x + dx + 1, y - 3, "#2c6e2c")
        food[:, int(x + 11 - bites * 5.5) :] = 0
        over(l, outlined(food, "#5a2a10"))
    return l


def fork(x, y, food):
    l = layer()
    for j in range(9):
        put(l, x, y - j, STEEL[0] if j % 3 else STEEL[1])
    for k in (-1, 0, 1):
        for j in range(3):
            put(l, x + k, y - 9 - j, STEEL[0])
    l = outlined(l, STEEL[3])
    if food:
        over(l, outlined(ellipse(layer(), x, y - 12, 2.8, 2.2, lambda u, v: "#f3d27a" if v < -0.2 else "#cf3a26" if v < 0.4 else "#d9913a"), "#5a2a10"))
    return l


def heart(l, x, y):
    text(l, x, y, ["##.##", "#####", "#####", ".###.", "..#.."], "#e8485e")
    put(l, x + 1, y + 1, "#ffc2cb")
    return l


def hearts(i):
    l = layer()
    for k, x in enumerate((13, 78)):
        p = (i / 6 + k * 0.5) % 1
        heart(l, x + round(2 * math.sin(p * 6)), 34 - round(p * 22))
    return outlined(l, "#5a1420")


def spawned(l, i):
    """He is drawn in from the feet up, like a player entering a game."""
    edge = 104 - i * 17
    out = l.copy()
    out[: max(0, edge)] = 0
    if 0 < edge < 104:
        glow = layer()
        for y, c in ((edge, WHITE), (edge + 1, "#9ff0ff"), (edge - 1, "#9ff0ff"), (edge + 2, "#44b8f0")):
            for x in range(22, 75):
                if 0 <= y < 104:
                    put(glow, x, y, c)
        for k in range(14):  # pixels on their way to him
            x, y = 24 + (k * 37 + i * 11) % 48, edge - 3 - (k * 23 + i * 7) % 26
            for d in (0, 1):
                put(glow, x + d, y, "#9ff0ff" if k % 2 else "#44b8f0")
                put(glow, x + d, y + 1, "#44b8f0")
        over(out, glow)
    return out


def rows():
    r = []
    r.append([person(breath=b, mode="shut" if i == 1 else "open") for i, b in enumerate((0, 0, 0, 1, 1, 1))])
    # Dragged: he hangs on to the cursor and his legs swing.
    drag = []
    for i in range(8):
        s = math.sin(i * math.tau / 8)
        one = person(bob=-4, mode="open", look=(1, -1), says="open", left=(CX - 23, 40), right=(CX + 23, 38), bends=(3, 3),
                     feet=((-1 + 2 * s, 1 + s), (1 + 2 * s, 1 - s)))
        drag.append(sheared(one, lambda y: (62 - y) / 9 + s * max(0, y - 74) / 9))
    r += [drag, [flipped(l) for l in drag]]
    r.append([person(right=(CX + x, y), bends=(4, 6), mode="happy" if i in (1, 2) else "open", says="grin", tilt=-3) for i, (x, y) in enumerate(((25, 47), (29, 41), (23, 40), (29, 42)))])
    r.append([person(squash=5, mode="shut"), person(bob=-6, mode="happy", says="grin", left=(CX - 24, 66), right=(CX + 24, 66)),
              person(bob=-10, mode="happy", says="grin", left=(CX - 25, 47), right=(CX + 25, 47), feet=((-2, 3), (2, 3))),
              person(bob=-6, mode="happy", says="grin", left=(CX - 25, 58), right=(CX + 25, 58)), person(squash=5)])
    # It went wrong: a hand to his forehead.
    r.append([person(breath=1, mode="shut" if 2 <= i <= 6 else "half", look=(0, 1), says="sad", brow=-1, nod=((-1, 0, 1, 0)[i % 4] if 2 <= i <= 5 else 0, 2),
                     right=(CX + 9, 35), bends=(4, 13)) for i in range(8)])
    # Listening: a hand behind his ear.
    r.append([person(tilt=(3, 5, 6, 6, 5, 3)[i], look=(1, 0), mode="shut" if i == 5 else "open", says="small", right=(CX + 23, 44), bends=(4, 8)) for i in range(6)])
    r.append([person(breath=(0, 0, 1, 1, 0, 0)[i], look=(1, -1), says="small", brow=0.6, right=(CX + 8, 54 - (i % 2)), bends=(4, 9),
                     front=[thinking(layer(), i, 76, 18)]) for i in range(6)])
    r.append([person(bob=(0, -4, -7, -7, -4, 0)[i], mode="happy", says="grin", left=(CX - 26, 41 + (i % 2) * 4), right=(CX + 26, 45 - (i % 2) * 4),
                     feet=((-1, 2 * (0 < i < 5)), (1, 2 * (0 < i < 5))),
                     front=[spark(spark(layer(), 9, 18, big=i % 2 == 0), 86, 22, big=i % 2 == 1)]) for i in range(6)])
    looks = []
    for n in range(16):
        a = math.radians(n * 22.5)
        looks.append(person(look=(round(math.sin(a)), round(-math.cos(a))), nod=(round(2 * math.sin(a)), round(-1.4 * math.cos(a)))))
    r += [looks[:8], looks[8:]]
    r.append([spawned(person(mode="shut" if i < 6 else "happy" if i == 6 else "open", says="small" if i < 6 else "grin", right=(CX + 25, 44) if i == 6 else None), i + 1)
              for i in range(8)])
    r.append([person(sit=11, breath=1 + (2 <= i <= 5), mode="shut", says="small", nod=(1, 3), tilt=4, front=[sleepy(layer(), i, 74, 34)]) for i in range(8)])
    # preen: checks a stock on his phone.
    r.append([person(look=(1, 1) if i < 6 else (0, 0), mode="shut" if i == 3 else "happy" if i >= 6 else "open", says="small" if i < 5 else "grin", nod=(0, 1 if i < 6 else 0),
                     right=(CX + 10, 73), bends=(4, 5), front=[phone(CX + 6, 71), chart(i)]) for i in range(8)])
    # special: two dumbbells, pressed up twice.
    lift = []
    for i in range(8):
        up = (0, 0.4, 1, 1, 0.4, 0, 0.6, 1)[i]
        x, y = 23 + 6 * up, 61 - 27 * up
        lift.append(person(squash=(3, 1, 0, 0, 1, 3, 1, 0)[i], mode="squeeze" if 0 < up < 1 else "happy" if i == 7 else "open", says="grit" if i < 7 else "grin", brow=1,
                           left=(CX - x, y), right=(CX + x, y), bends=(5, 5), feet=((-3, 0), (3, 0)),
                           held=[dumbbell(CX - x, y - 1), dumbbell(CX + x, y - 1)], front=[sweat(i)] if 0 < i < 7 else []))
    r.append(lift)
    # deliver: runs off with the letter.
    run = []
    for i in range(8):
        dx = (0, -3, 6, 20, 38, 58, 80, 104)[i]
        step = 1 if i % 2 else -1
        one = person(bob=-2 * (i % 2) if i > 1 else 0, squash=3 if i == 1 else 0, look=(1, 0), says="grin", right=(CX + 19, 66), left=(CX - 17, 66 + 5 * step) if i > 1 else None,
                     feet=((step * 5, 3 + 3 * step), (step * 5, 3 - 3 * step)) if i > 1 else ((0, 0), (0, 0)), front=[letter(layer(), CX + 14, 59)])
        run.append(moved(sheared(one, lambda y: (70 - y) / 12) if i > 1 else one, dx))
    r.append(run)
    # snack: chicken parm, his favourite.
    snack = []
    for i in range(8):
        bite = i in (2, 5)
        snack.append(person(mode="happy" if i in (3, 6, 7) else "open", look=(0, 1) if i in (0, 1, 4) else (0, 0), says=("small", "smile", "open", "chew", "small", "open", "chew", "grin")[i],
                            left=(CX - 15, 76), right=(CX + 6, 64) if bite else (CX + 20, 72), bends=(3, 8),
                            front=[parm(CX - 5, 74, (0, 1, 1, 1, 2, 2, 2, 4)[i]), fork(CX + (5 if bite else 20), 64 if bite else 72, i in (1, 2, 4, 5)),
                                   *([hearts(i)] if i in (3, 6, 7) else [])]))
    r.append(snack)
    return r


if __name__ == "__main__":
    save("austin", rows(), EXTRA_ROWS + ["snack"])
