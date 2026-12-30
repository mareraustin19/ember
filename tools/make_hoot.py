#!/usr/bin/env python3
"""Draw Hoot, a great horned owl. Needs Pillow and numpy.

    python3 tools/make_hoot.py
"""
import math

from pixels import *

LINE = "#1c0f0a"
FUR = ["#e0a868", "#b97a42", "#8f5730", "#673a22", "#452517"]
BELLY = ["#f6e2bd", "#e6c595", "#c99a66"]
DISC = ["#d98f4e", "#b86c34", "#8a4a25"]
BAR, RIM, PUPIL, SHINE = "#6b3d22", "#2c160d", "#120a0a", "#ffffff"
AMBER, GLOW, CLAW, CLAW2 = "#ffb51f", "#ff8a12", "#f2b13a", "#c98523"
CX = 48


def round_shade(colors, first, step):
    """Light from the upper left, in hard steps."""
    return lambda u, v: colors[min(len(colors) - 1, int(max(0, math.hypot(u + 0.3, v + 0.45) - first) * step))]


def folded(s, y, out=0):
    """A wing at rest: a leaf shape with rows of feather tips."""
    w = plume(layer(), [(CX + s * 13, y), (CX + s * (30 + out), y + 11), (CX + s * (23 + out), y + 31), (CX + s * 13, y + 42)],
              8.2, [FUR[1], FUR[1], FUR[2]], tip=0.45)
    tips = layer()
    for r in range(7):
        for i in range(-1, 7):
            x, ty = CX + s * (9 + i * 4.4 + (r % 2) * 2.2), y + 7 + r * 5.2
            c = FUR[min(4, 2 + (r > 2) + (s > 0 and r > 4))]
            for q in range(-2, 3):
                put(tips, x + q, ty - abs(q) * 0.8, c)
            put(tips, x, ty - 1, c)
            put(tips, x - 1, ty - 3, FUR[0] if s < 0 or r < 2 else FUR[1])
    tips[w[:, :, 3] == 0] = 0
    return outlined(over(w, tips), LINE)


def spread(s, y, angle):
    """An open wing. `angle` is 0 straight out, 60 up, -50 down."""
    l = layer()
    x0 = CX + s * 13
    for i in range(7):
        a = math.radians(angle + 22 - i * 15 * (1 - abs(angle) / 220))
        n = (30, 31, 31, 29, 26, 22, 18)[i]
        x, ty = x0 + s * math.cos(a) * n, y - math.sin(a) * n
        f = plume(layer(), [(x0 + s * 2, y + i * 1.2), ((x0 + x) / 2, (y + ty) / 2 + i * 0.6 - 1), (x, ty)], 3.6,
                  [FUR[2], FUR[1], FUR[3], FUR[1], FUR[3], FUR[1], FUR[4]], [FUR[3], FUR[2], FUR[4]])
        over(l, outlined(f, LINE))
    arm = math.radians(angle + 8)
    top = plume(layer(), [(x0 - s * 3, y + 4), (x0 + s * math.cos(arm) * 9, y + 1 - math.sin(arm) * 9),
                          (x0 + s * math.cos(arm) * 19, y - math.sin(arm) * 19)], 5.4, [FUR[1], FUR[0], FUR[1]], [FUR[2]], tip=0.3)
    return over(l, outlined(top, LINE))


def foot(l, x, y, curl=False):
    f = ellipse(layer(), x, y - 3, 4.6, 3.6, round_shade(FUR, 0.1, 2.2))
    for i in (-1, 0, 1):
        for d in range(2 if curl else 4):
            c, c2 = (CLAW, CLAW2) if d < 3 else (BAR, BAR)
            put(f, x + i * 3, y - 2 + d, c)
            put(f, x + i * 3 + 1, y - 2 + d, c2)
    over(l, outlined(f, LINE))


def eye(h, ex, ey, s, mode, look, wide):
    if mode in ("shut", "happy"):
        for i in range(-5, 6):
            y = ey + (2.4 * (1 - (i / 5) ** 2) if mode == "shut" else -3 * (1 - (i / 5) ** 2) + 1)
            put(h, ex + i, y, PUPIL)
            put(h, ex + i, y + 1, PUPIL)
            put(h, ex + i, y - 1, DISC[0])
        return
    ellipse(h, ex, ey, 6.6 + wide, 6.6 + wide, LINE)
    ellipse(h, ex, ey, 5.6 + wide, 5.6 + wide, lambda u, v: AMBER if v < 0.3 else GLOW)
    px, py = ex + look[0], ey + look[1]
    ellipse(h, px, py, 3.1, 3.4, PUPIL)
    for x, y in ((-2, -2), (-1, -2), (-2, -1), (-1, -1), (1, 2)):
        put(h, px + x, py + y, SHINE)
    lid = {"open": 0, "half": 4.5, "sad": 3}[mode]
    slope = -0.32 if mode != "sad" else 0.4
    for i in range(-6, 7):  # the stern lids, lower when it is tired
        edge = ey - 5.5 + s * slope * i + lid + 1 - wide
        for y in range(int(ey - 8), int(round(edge)) + 1):
            if (i / 7) ** 2 + ((y - ey) / 7.4) ** 2 <= 1:
                put(h, ex + i, y, LINE if y == int(round(edge)) else FUR[3])


def head(cx, cy, mode="open", look=(0, 0), beak=0, ears=0, turn=0, wide=0):
    """`turn` is -1..1 for a face that slides round the side, 2 for the back of the head."""
    h = layer()
    for s in (-1, 1):
        for x0, x1, x2, top, w in ((10, 17, 21, 15, 6.5), (15, 20, 24, 10, 4)):
            t = top * (1 - 0.35 * ears)
            streak(h, [(cx + s * x0, cy - 7), (cx + s * (x1 + ears), cy - 11 - t * 0.5), (cx + s * (x2 + 2 * ears), cy - 10 - t * 1.25)],
                   w, [FUR[1], FUR[0]], FUR[2], FUR[3])
    ellipse(h, cx, cy, 22.3, 17.7, round_shade(FUR[:4], 0.35, 2.6))
    skull = h[:, :, 3] > 0
    rows = range(8) if turn == 2 else range(2)
    for r in rows:  # speckles
        for k in range(-4, 5):
            x, y = cx + k * 4 + (r % 2) * 2, cy - 14 + r * 4 + abs(k) * 0.9
            if ((x - cx) / 20) ** 2 + ((y - cy) / 16) ** 2 < 1:
                put(h, x, y, FUR[4])
                put(h, x, y + 1, FUR[3])
    h = outlined(h, LINE)
    if turn == 2:
        return h
    f = layer()
    fx = cx + turn * 15
    for s in (-1, 1):
        k = 1 - 0.35 * abs(turn) * (s == (1 if turn > 0 else -1))
        d = ellipse(layer(), fx + s * 9 * k, cy + 1, 10.8 * k, 11.5,
                    lambda u, v: DISC[(math.hypot(u, v) > 0.62) + (math.hypot(u, v) > 0.86)])
        over(f, d)
    f = outlined(f, RIM)
    for s in (-1, 1):  # pale brows in a V
        for i in range(12):
            for q in range(3 - (i > 7)):
                put(f, fx + s * (1.5 + i), cy - 4.5 - i * (0.72 if mode != "sad" else 0.2) + q, BELLY[0] if q < 2 else BELLY[1])
        eye(f, fx + s * 9, cy + 1, s, mode, look, wide)
    b = layer()
    if beak:
        ellipse(b, fx, cy + 10, 2.4, 1.5 + beak, "#7a1c22")
        ellipse(b, fx, cy + 11 + beak, 2, 1.2, CLAW2)
    for y in range(7 - (beak > 0)):
        for x in range(-3, 4):
            if abs(x) <= (2.6, 2.8, 2.6, 2.2, 1.6, 1, 0.4)[y]:
                put(b, fx + x, cy + 5 + y - (beak > 0), "#e8b04a" if x < 1 else "#b87a28")
    over(f, outlined(b, LINE))
    if turn:
        f[~skull] = 0
    return over(h, f)


def owl(bob=0, breath=0, squash=0, mode="open", look=(0, 0), beak=0, ears=0, turn=0, wide=0, nod=(0, 0), tilt=0, wings=None,
        puff=0, feet=(0, 0), curl=False, back=(), front=()):
    """One frame. `wings` is None at rest, or the angles of the left and right wing."""
    b = layer()
    tail = layer()
    for dx in (-5, 0, 5):
        plume(tail, [(CX + dx, 84), (CX + dx * 1.1, 92), (CX + dx * 1.2, 99)], 3.4, FUR[2:4], [FUR[4]])
    over(b, outlined(tail, LINE))
    y = 53 + breath + squash
    if wings:
        for s, a in zip((-1, 1), wings):
            over(b, spread(s, y + 8, a))
    body = ellipse(layer(), CX, 71 + squash * 0.5, 20.3 + puff, 24.6 - squash * 0.5, round_shade(FUR, 0.2, 2.6))
    ellipse(body, CX, 74 + breath * 0.5, 15.3 + puff, 20.3 - squash * 0.4,
            lambda u, v: BELLY[(math.hypot(u + 0.25, v + 0.3) >= 0.72) + (math.hypot(u + 0.2, v + 0.25) >= 1.05)])
    for r in range(6):  # the bars on the breast
        for k in range(-3, 4):
            x, by = CX + k * 4.6 + (r % 2) * 2.3, 61 + r * 5.2 - abs(k) * 0.35 + breath
            if ((x - CX) / 13) ** 2 + ((by - 74) / 18.5) ** 2 < 1:
                for i in (-1, 0, 1):
                    put(body, x + i, by + (i == 0), BAR)
    over(b, outlined(body, LINE))
    if not wings:
        for s in (-1, 1):
            over(b, folded(s, y, puff))
    for s, up in zip((-1, 1), feet):
        foot(b, CX + s * 8, 97 - up, curl)
    hx, hy = CX + nod[0], 41 + breath + squash + nod[1]
    over(b, rotated(head(hx, hy, mode, look, beak, ears, turn, wide), tilt, hx, hy + 6))
    return over(over(layer(), *back), moved(b, 0, bob), *front)


def feathers(i, n=4):
    """Loose down that drifts to the ground."""
    l = layer()
    for k in range(n):
        p = (i / 8 + k * 0.37) % 1
        x = CX + (k - n / 2 + 0.5) * 20 + 4 * math.sin(p * 9 + k)
        for q in range(4):
            put(l, x + q, 34 + p * 58 + abs(q - 1.5) * (1 if k % 2 else -1), BELLY[q % 2])
    return l


def notes(i):
    l = layer()
    for k, x in enumerate((8, 84)):
        p = (i / 8 + k * 0.5) % 1
        text(l, x + 2 * math.sin(p * 8), 40 - p * 26, [".###", ".#.#", ".#.#", "##.#", "##.."], "#fff0c8")
    return outlined(l, "#3a2214")


FLAP = (55, 30, -5, -40, -50, -20, 15, 45)


def rows():
    r = []
    r.append([owl(breath=b, mode="shut" if i == 1 else "open", ears=0.3 * (i in (3, 4))) for i, b in enumerate((0, 0, 0, 1, 1, 1))])
    # Dragged: it flies along with the cursor.
    fly = [sheared(owl(bob=-5 + round(2 * math.sin(i * math.tau / 8)), wings=(FLAP[i],) * 2, look=(2, 0), curl=True, feet=(-1, 1), ears=1.2),
                   lambda y: (60 - y) / 11) for i in range(8)]
    r += [fly, [flipped(l) for l in fly]]
    r.append([owl(wings=(-58, a), mode="happy" if i in (1, 2) else "open", tilt=-5) for i, a in enumerate((25, 52, 30, 55))])
    r.append([owl(squash=4, mode="shut"), owl(bob=-7, wings=(-30, -30), mode="happy", ears=1), owl(bob=-14, wings=(35, 35), mode="happy", beak=2, curl=True),
              owl(bob=-7, wings=(10, 10), mode="happy", curl=True), owl(squash=4)])
    # It went wrong: puffed up and sorry, losing feathers.
    r.append([owl(squash=2, puff=1.5, mode="sad", look=(0, 2), ears=2, nod=((-1, 0, 1, 0)[i % 4] if 2 <= i <= 5 else 0, 2), front=[feathers(i)])
              for i in range(8)])
    # Listening: owls tip their heads to hear where a sound comes from.
    r.append([owl(tilt=t, wide=0.4, ears=-0.2, mode="shut" if i == 5 else "open") for i, t in enumerate((0, 10, 16, 16, 8, 0))])
    r.append([owl(look=(2, -2), breath=(0, 0, 1, 1, 0, 0)[i], tilt=6, feet=(0, 2 * (i % 2)), front=[thinking(layer(), i, 76, 22)]) for i in range(6)])
    r.append([owl(bob=(0, -3, -5, -5, -3, 0)[i], wings=((20, 48, 30, 52, 28, 40)[i],) * 2, mode="happy", beak=2 * (i % 2 + 1) * 0.6,
                  front=[spark(spark(layer(), 14, 14, big=i % 2 == 0), 83, 17, big=i % 2 == 1)]) for i in range(6)])
    looks = []
    for n in range(16):
        a = math.radians(n * 22.5)
        looks.append(owl(look=(round(2 * math.sin(a)), round(-2 * math.cos(a))), nod=(round(2 * math.sin(a)), round(-1.4 * math.cos(a))), turn=0.12 * math.sin(a)))
    r += [looks[:8], looks[8:]]
    # rise: glides down from the top of the window and lands.
    r.append([owl(bob=(-92, -70, -48, -28, -13, -3, 0, 0)[i], wings=((12, 22, 14, 40, 58, 35)[i],) * 2 if i < 6 else None, squash=4 if i == 6 else 0,
                  ears=1.2 if i < 6 else 0, look=(0, 2) if i < 6 else (0, 0), feet=(-2, -2) if 2 < i < 6 else (0, 0), curl=i < 3) for i in range(8)])
    r.append([owl(breath=3 + (2 <= i <= 5), squash=2, puff=1, mode="shut", ears=1.4, nod=(0, 3), feet=(0, 3), front=[sleepy(layer(), i, 74, 30)]) for i in range(8)])
    # preen: beak into one wing, then a ruffle.
    r.append([owl(nod=((0, -4, -7, -7, -7, -4, 0, 0)[i], (0, 4, 9 - i % 2, 9 - i % 2, 9 - i % 2, 4, 0, 0)[i]), tilt=(0, -10, -22, -24, -22, -10, 0, 0)[i],
                  mode="open" if i in (0, 7) else "shut", puff=1.5 * (i == 6), ears=1.2 * (i == 6), front=[feathers(i, 2)] if 3 <= i else []) for i in range(8)])
    # special: turns its head all the way round, then hoots.
    r.append([owl(turn=(0.45, 0.95, 2, 2, -0.95, -0.45, 0, 0)[i], beak=(0, 0, 0, 0, 0, 0, 2, 1)[i], wide=0.6 * (i >= 6), look=((2, 2, 0, 0, -2, -2, 0, 0)[i], 0),
                  front=[notes(i)] if i >= 6 else []) for i in range(8)])
    # deliver: owl post.
    r.append([owl(squash=4 if i == 1 else 0, bob=(0, 0, -8, -20, -38, -60, -84, -104)[i], wings=(FLAP[(i * 3) % 8],) * 2 if i > 1 else None, look=(0, -2) if i > 1 else (0, 2),
                  curl=i > 1, front=[moved(letter(layer(), CX - 6, 55), 0, (0, 4, -8, -20, -38, -60, -84, -104)[i])]) for i in range(8)])
    return r


if __name__ == "__main__":
    save("hoot", rows())
