#!/usr/bin/env python3
"""Draw the menu bar icon: a flame, black on transparent, 22 points at 2x.
Needs only Pillow.

    python3 tools/make_tray.py
"""
import math
from pathlib import Path

from PIL import Image

ICON = Path(__file__).resolve().parent.parent / "app/src-tauri/icons/tray-template.png"


class Grid:
    def __init__(self):
        self.p = set()

    def ellipse(self, cx, cy, rx, ry):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    self.p.add((x, y))

    def flame(self, x, y, h, w, lean):
        """A tongue of fire that stands on (x, y) and tapers to its tip."""
        for i in range(h):
            t = i / max(1, h - 1)
            half = w / 2 * (1 - t) ** 0.75
            mid = x + lean * t * t
            for k in range(math.ceil(mid - half - 0.5), math.floor(mid + half + 0.5) + 1):
                self.p.add((k, y - i))


def tray():
    g = Grid()
    g.ellipse(10.5, 13.5, 6.2, 6.2)
    g.flame(10, 12, 11, 9, 1)
    g.flame(6, 12, 6, 5, -1)
    for x, y in ((8, 13), (8, 14), (13, 13), (13, 14), (10, 16), (11, 16)):
        g.p.discard((x, y))
    im = Image.new("RGBA", (22, 22))
    for x, y in g.p:
        if 0 <= x < 22 and 0 <= y < 22:
            im.putpixel((x, y), (0, 0, 0, 255))
    return im.resize((44, 44), Image.NEAREST)


tray().save(ICON)
