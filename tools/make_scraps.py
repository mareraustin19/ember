#!/usr/bin/env python3
"""Draw Scraps, a Tasmanian devil. Needs Pillow and numpy.

    python3 tools/make_scraps.py

An original character, drawn from the real animal: a stocky black marsupial with
a white bar across the chest, pink ears, long whiskers and a very wide yawn.
"""
import math

from pixels import *

INK, COAL, FUR, SHEEN, GLOSS = "#0a0a10", "#17161f", "#25242f", "#383644", "#524f62"
WHITE, SHADE, PINK, ROSE, WINE = "#f6f1e8", "#cfc6c4", "#f08c9c", "#c65a70", "#7a1c30"
CLAW, SHINE, DIRT, SOIL = "#d8cfc0", "#ffffff", "#7a5230", "#4e321d"
CX = 48


def fur(u, v):
    d = math.hypot(u + 0.35, v + 0.55)
    return GLOSS if d < 0.28 else SHEEN if d < 0.62 else FUR if d < 1.15 else COAL


def tuft(l, x, y, dx, dy, c=FUR):
    for i in range(4):
        put(l, x + dx * i / 3, y + dy * i / 3, c)
        if i < 2:
            put(l, x + dx * i / 3 + 1, y + dy * i / 3, c)


def ear(l, x, y, side, tilt=0):
    e = layer()
    ellipse(e, x + side * tilt, y, 6.5, 7.5, fur)
    ellipse(e, x + side * tilt - side * 0.6, y + 1, 4, 5, lambda u, v: ROSE if v > 0.35 else PINK)
    # Light shows through a devil's thin ears: a few dark veins.
    put(e, x + side * tilt, y + 1, ROSE)
    put(e, x + side * tilt - side, y + 3, ROSE)
    over(l, outlined(e, INK))


def head(cx, cy, mode="open", look=(0, 0), gap=0, ears=0, sniff=0):
    l = layer()
    ear(l, cx - 14, cy - 12, -1, ears)
    ear(l, cx + 14, cy - 12, 1, ears)
    h = layer()
    ellipse(h, cx, cy, 19, 14.5, fur)
    ellipse(h, cx, cy + 6, 15, 9 + gap * 0.3, lambda u, v: SHEEN if v < -0.4 and abs(u) < 0.6 else FUR)
    if gap:
        ellipse(h, cx, cy + 10 + gap * 0.5, 11 + gap * 0.25, 4 + gap * 0.62, FUR)
    for sx in (-1, 1):  # cheek tufts
        tuft(h, cx + sx * 18, cy + 4, sx * 4, 2)
        tuft(h, cx + sx * 17, cy + 8, sx * 4, 3)
    h = outlined(h, INK)
    if gap:
        r = 2 + gap * 0.55
        my = cy + 10 + gap * 0.45
        ellipse(h, cx, my, 8 + gap * 0.28, r, WINE)
        ellipse(h, cx, my + r * 0.45, 5 + gap * 0.15, r * 0.5, PINK)
        if gap > 3:
            for sx in (-1, 1):  # the big teeth
                for i in range(4):
                    for k in range(3 - (i + 1) // 2):
                        put(h, cx + sx * (6 + k), my - r * 0.75 + i, WHITE)
                        if gap > 6:
                            put(h, cx + sx * (5 + k), my + r * 0.72 - i, WHITE)
            for i in range(-3, 4):
                put(h, cx + i, my - r + 1, WHITE)
    else:
        for i in range(-6, 7):  # a mouth that turns up at the ends
            put(h, cx + i, cy + 12 - (abs(i) > 4) - (abs(i) > 5), INK)
        for sx in (-1, 1):
            put(h, cx + sx * 4, cy + 13, WHITE)
        put(h, cx, cy + 11, INK)
    # Nose.
    ny = cy + 6 - gap * 0.25 - sniff
    ellipse(h, cx, ny, 4.4, 2.9, lambda u, v: PINK if v < 0.2 else ROSE)
    put(h, cx - 1.5, ny - 1.4, "#ffd0d6")
    for sx in (-1, 1):
        put(h, cx + sx * 2, ny + 1, WINE)
        for k, y in enumerate((8, 10, 12)):  # whiskers
            for i in range(9 - k):
                put(h, cx + sx * (12 + i), cy + y + (k - 1) * i * 0.3 - 1, SHADE if i % 4 else GLOSS)
    for sx in (-1, 1):
        ex, ey = cx + sx * 9, cy - 1
        if mode in ("open", "half"):
            ellipse(h, ex, ey, 4.4, 4.6, INK)
            ellipse(h, ex, ey, 3.6, 3.9, "#fbe9c8")
            ellipse(h, ex + look[0] * 0.8, ey + look[1] * 0.8, 3.1, 3.5, "#1a0d08")
            for x, y in ((-1, -2), (0, -2), (-1, -1), (0, -1), (1, 1)):
                put(h, ex + round(look[0] * 0.8) + x, ey + round(look[1] * 0.8) + y, SHINE)
            if mode == "half":
                for y in (-4, -3, -2, -1):
                    for x in range(-4, 5):
                        put(h, ex + x, ey + y, INK if y == -1 else SHEEN)
        else:
            for i in range(-3, 4):
                up = {"shut": 1.4 * (1 - (i / 3) ** 2), "happy": -2.4 * (1 - (i / 3) ** 2) + 1}[mode]
                put(h, ex + i, ey + up, GLOSS)
                put(h, ex + i, ey + up + 1, INK)
    return over(l, h)


def paw(l, x, y, r=4.2):
    p = layer()
    ellipse(p, x, y, r, 3, FUR)
    for i in (-2, 0, 2):
        put(p, x + i, y + 3, CLAW)
    over(l, outlined(p, INK))


def arm(l, x, y, x2, y2):
    a = layer()
    plume(a, [(x, y), ((x + x2) / 2 - 1, (y + y2) / 2), (x2, y2)], 3.6, [FUR, FUR, SHEEN], [COAL, COAL, FUR])
    over(l, outlined(a, INK))
    paw(l, x2, y2, 3.6)


def devil(bob=0, breath=0, squash=0, mode="open", look=(0, 0), gap=0, ears=0, nod=(0, 0), wag=0, left=None, right=None,
          feet=(0, 0), sniff=0, back=(), front=()):
    """One frame. `left` and `right` are where the front paws are, or None on the ground."""
    l = over(layer(), *back)
    b = layer()
    t = layer()  # the short thick tail, where a devil keeps its fat
    plume(t, [(CX + 13, 92), (CX + 26, 95), (CX + 33, 84 + wag)], 4.2, [FUR, FUR, SHEEN, FUR], [COAL], tip=0.35)
    over(b, outlined(t, INK))
    for sx, up in ((-1, feet[0]), (1, feet[1])):
        haunch = layer()
        ellipse(haunch, CX + sx * 14, 89 - up, 8.5, 8, fur)
        over(b, outlined(haunch, INK))
        paw(b, CX + sx * 16, 97 - up, 6)
    body = layer()
    ellipse(body, CX, 78 + squash, 17, 19 - squash, fur)
    over(b, outlined(body, INK))
    for x in range(-12, 13):  # the white bar on the chest
        y = 71 + breath + 3.4 * (1 - (x / 12) ** 2)
        for k in range(5 - (abs(x) > 8) - (abs(x) > 10)):
            if b[int(round(y + k)), CX + x, 3]:
                put(b, CX + x, y + k, SHADE if k > 2 else WHITE)
    for x in (12, 13, 14, 15):  # and the spot on the rump
        put(b, CX + x, 84, WHITE)
        put(b, CX + x - 1, 85, SHADE)
    for sx, place in ((-1, left), (1, right)):
        if place is None:
            arm(b, CX + sx * 8, 80 + breath, CX + sx * 7, 96)
        else:
            arm(b, CX + sx * 11, 76 + breath, *place)
    over(b, head(CX + nod[0], 51 + breath + squash + nod[1], mode, look, gap, ears, sniff))
    return over(l, moved(b, 0, bob), *front)


def dust(i, n=6):
    l = layer()
    for k in range(n):
        p = (i / 8 + k * 0.31) % 1
        sx = -1 if k % 2 else 1
        r = 1 + 2 * p
        ellipse(l, CX + sx * (16 + p * 24), 97 - p * 10 - (k % 3), r, r, ["#a58a68", "#8a6e4e", "#6d5538"][min(2, int(p * 3))])
    return l


def mound(size):
    l = layer()
    ellipse(l, CX, 101, 14 + size * 16, 2 + size * 9, lambda u, v: DIRT if (int(u * 13) + int(v * 7)) % 3 else SOIL)
    l[101:] = 0
    return outlined(l, "#2c1b0f")


def clods(i, n=8):
    l = layer()
    for k in range(n):
        p = (i / 8 + k * 0.23) % 1
        x = CX + (k - n / 2 + 0.5) * 9 * (0.4 + p)
        ellipse(l, x, 92 - 60 * p * (1 - p) * (0.7 + 0.3 * (k % 3)), 1.6, 1.4, DIRT if k % 2 else SOIL)
    return l


def shout(i, cx, cy):
    """Arcs of noise. A devil's screech is where its name comes from."""
    l = layer()
    for k in range(3):
        r = 23 + ((i * 3 + k * 7) % 21)
        for a in range(-24, 25, 2):
            for sx in (0, 180):
                t = math.radians(a + sx)
                put(l, cx + math.cos(t) * r, cy + math.sin(t) * r, "#ffb12e" if k % 2 else "#ff6a4a")
    return l


def rows():
    r = []
    r.append([devil(breath=b, mode="shut" if i == 1 else "open", wag=[0, 0, -2, -3, -2, 0][i], sniff=i in (3, 4))
              for i, b in enumerate((0, 0, 0, 1, 1, 1))])
    # Dragged: carried by the scruff, all paws dangling.
    drag = []
    for i in range(8):
        s = math.sin(i * math.tau / 8)
        one = devil(bob=-6, mode="open" if i % 8 < 6 else "shut", look=(1, 1), ears=2, gap=2, wag=6 + 3 * s,
                    left=(CX - 14 + 3 * s, 90), right=(CX + 12 + 3 * s, 91), feet=(1 + s, 1 - s))
        drag.append(sheared(one, lambda y: s * max(0, y - 50) / 16 - (y > 50) * (y - 50) / 12))
    r += [drag, [flipped(l) for l in drag]]
    r.append([devil(mode="happy" if i in (1, 2) else "open", left=(CX - 27, y), ears=-1, gap=3) for i, y in enumerate((60, 48, 55, 47))])
    r.append([devil(squash=3, mode="shut"), devil(bob=-6, mode="happy", ears=2, feet=(-1, -1), left=(CX - 20, 70), right=(CX + 20, 70)),
              devil(bob=-13, mode="happy", gap=4, ears=3, feet=(-1, -1), left=(CX - 25, 62), right=(CX + 25, 62)),
              devil(bob=-6, mode="happy", ears=1, left=(CX - 20, 70), right=(CX + 20, 70)), devil(squash=3, front=[dust(3)])])
    # It went wrong: ears red (they really do that), paws over the nose.
    r.append([devil(breath=2, mode="half", look=(0, 1), ears=3, nod=((-1, 0, 1, 0)[i % 4] if 2 <= i <= 5 else 0, 2),
                    left=(CX - 9, 72), right=(CX + 9, 72)) for i in range(8)])
    r.append([devil(ears=-1 if i % 6 < 4 else 0, look=(0, -1), nod=(0, -1 if i in (1, 2) else 0), sniff=i % 2, mode="shut" if i == 5 else "open",
                    wag=-2 * (i % 3)) for i in range(6)])
    r.append([devil(look=(1, -1), breath=[0, 0, 1, 1, 0, 0][i], right=(CX + 9, 66 + (i % 2)), wag=-3 * (i % 2),
                    front=[thinking(layer(), i, 76, 24)]) for i in range(6)])
    r.append([devil(bob=[0, -3, -5, -5, -3, 0][i], mode="happy", gap=[2, 5, 6, 6, 5, 3][i], ears=-1, left=(CX - 25, 56 + (i % 2) * 5),
                    right=(CX + 25, 61 - (i % 2) * 5), wag=-6 * (i % 2),
                    front=[spark(spark(layer(), 9, 22, big=i % 2 == 0), 87, 26, big=i % 2 == 1)]) for i in range(6)])
    looks = [devil(look=(round(1.5 * math.sin(math.radians(n * 22.5))), round(-1.5 * math.cos(math.radians(n * 22.5)))),
                   nod=(round(2 * math.sin(math.radians(n * 22.5))), round(-1.4 * math.cos(math.radians(n * 22.5))))) for n in range(16)]
    r += [looks[:8], looks[8:]]
    # rise: digs itself out of its burrow.
    rise = []
    for i in range(8):
        l = layer()
        up = (90, 66, 52, 34, 16, -4, 0, 0)[i]
        him = moved(devil(mode=("shut", "open", "open", "shut", "open", "happy", "shut", "open")[i], ears=(3, 3, 2, 3, 1, 0, 0, 0)[i],
                          left=(CX - 20, 74) if i < 6 else None, right=(CX + 20, 74) if i < 6 else None), 0, up)
        him[100:] = 0
        over(l, him, mound((0.5, 0.8, 1, 1, 0.9, 0.7, 0.35, 0.1)[i])) if i < 7 else over(l, him)
        if i < 6:
            over(l, clods(i, 9))
        rise.append(l)
    r.append(rise)
    r.append([devil(breath=4 + (1 if 2 <= i <= 5 else 0), squash=3, mode="shut", ears=3, nod=(-2, 6), front=[sleepy(layer(), i, 74, 40)])
              for i in range(8)])
    # preen: washes its face with both paws.
    r.append([devil(mode="shut" if 1 <= i <= 6 else "open", nod=(0, 2 if 1 <= i <= 6 else 0),
                    left=(CX - 8, 62 + 5 * (i % 2)) if 1 <= i <= 6 else None, right=(CX + 8, 67 - 5 * (i % 2)) if 1 <= i <= 6 else None)
              for i in range(8)])
    # special: the yawn that ends in a screech.
    r.append([devil(gap=(0, 5, 9, 13, 13, 13, 7, 0)[i], mode="open" if i in (0, 7) else "shut", ears=(0, 1, 2, 3, 3, 3, 1, 0)[i],
                    nod=(0, (0, -1, -3, -4, -4, -4, -2, 0)[i]), front=[shout(i, CX, 58)] if 3 <= i <= 5 else []) for i in range(8)])
    # deliver: dives back into its burrow with a letter in its teeth.
    r.append([])
    for i in range(8):
        down = (0, 0, -8, 4, 26, 52, 76, 104)[i]
        him = moved(devil(squash=3 if i == 1 else 0, mode="open" if i < 3 else "happy", ears=0 if i < 2 else 2, look=(0, 1 if i < 2 else 0),
                          left=(CX - 20, 66) if 2 <= i else None, right=(CX + 20, 66) if 2 <= i else None, front=[letter(layer(), CX - 6, 62)]), 0, down)
        him[100:] = 0
        over(him, mound((0, 0.5, 0.8, 1, 1, 1, 0.8, 0.5)[i])) if i else him
        r[-1].append(over(him, clods(i, 9)) if i > 1 else him)
    return r


if __name__ == "__main__":
    save("scraps", rows())
