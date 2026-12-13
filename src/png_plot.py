"""Tiny standard-library PNG plotter used by the demo. Grayscale only.

It draws lines (solid or dashed), markers, rectangles and 5x7 bitmap text
on a pixel canvas, and writes an 8-bit grayscale PNG using zlib. It exists
so the demo needs nothing outside the Python standard library.
"""
import math
import struct
import zlib

# 5x7 bitmap glyphs, one string of seven 5-bit rows per character.
_GLYPHS = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 10001 11001 10101 10011 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010",
    "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "Z": "11111 00001 00010 00100 01000 10000 11111",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00010 00100 01000 11111",
    "3": "11111 00010 00100 00010 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00010 01100",
    "-": "00000 00000 00000 11111 00000 00000 00000",
    ".": "00000 00000 00000 00000 00000 01100 01100",
    ",": "00000 00000 00000 00000 01100 00100 01000",
    ":": "00000 01100 01100 00000 01100 01100 00000",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    "+": "00000 00100 00100 11111 00100 00100 00000",
    "(": "00010 00100 01000 01000 01000 00100 00010",
    ")": "01000 00100 00010 00010 00010 00100 01000",
    "/": "00000 00001 00010 00100 01000 10000 00000",
    ">": "01000 00100 00010 00001 00010 00100 01000",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}
FONT = {ch: [int(row, 2) for row in rows.split()] for ch, rows in _GLYPHS.items()}
GLYPH_W, GLYPH_H, ADVANCE = 5, 7, 6


def text_width(s, scale=1):
    """Pixel width of a string drawn with the bitmap font."""
    return max(0, len(s) * ADVANCE * scale - scale)


def _dash_on(dash, pos):
    """True if position pos (within one dash period) falls on an 'on' segment."""
    on = True
    for seg in dash:
        if pos < seg:
            return on
        pos -= seg
        on = not on
    return on


class Canvas:
    """Grayscale pixel canvas, 0 is black and 255 is white."""

    def __init__(self, width, height, background=255):
        self.width = width
        self.height = height
        self.pixels = bytearray([background]) * (width * height)

    def set_pixel(self, x, y, gray):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.pixels[y * self.width + x] = gray

    def fill_rect(self, x0, y0, x1, y1, gray):
        """Fill the inclusive pixel rectangle [x0, x1] x [y0, y1]."""
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.width - 1, int(x1))
        y1 = min(self.height - 1, int(y1))
        if x1 < x0 or y1 < y0:
            return
        run = bytes([gray]) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            row = y * self.width
            self.pixels[row + x0:row + x1 + 1] = run

    def rect_outline(self, x0, y0, x1, y1, gray):
        self.fill_rect(x0, y0, x1, y0, gray)
        self.fill_rect(x0, y1, x1, y1, gray)
        self.fill_rect(x0, y0, x0, y1, gray)
        self.fill_rect(x1, y0, x1, y1, gray)

    def dot(self, x, y, gray, width=1):
        half = (width - 1) // 2
        xi = int(round(x)) - half
        yi = int(round(y)) - half
        self.fill_rect(xi, yi, xi + width - 1, yi + width - 1, gray)

    def line(self, x0, y0, x1, y1, gray, width=1, dash=None, offset=0.0):
        """Draw a line segment. Returns the dash offset at its end."""
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        steps = max(1, int(math.ceil(length * 2)))
        period = float(sum(dash)) if dash else 0.0
        for i in range(steps + 1):
            t = i / steps
            if dash and not _dash_on(dash, (offset + t * length) % period):
                continue
            self.dot(x0 + t * dx, y0 + t * dy, gray, width)
        return offset + length

    def polyline(self, points, gray, width=1, dash=None):
        offset = 0.0
        for (xa, ya), (xb, yb) in zip(points[:-1], points[1:]):
            offset = self.line(xa, ya, xb, yb, gray, width, dash, offset)

    def marker(self, x, y, kind, gray, size=4):
        """Filled marker: o circle, s square, ^ triangle, D diamond, x cross."""
        xc = int(round(x))
        yc = int(round(y))
        r = size
        if kind == "x":
            self.line(xc - r, yc - r, xc + r, yc + r, gray, 2)
            self.line(xc - r, yc + r, xc + r, yc - r, gray, 2)
            return
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if kind == "o":
                    inside = dx * dx + dy * dy <= r * r
                elif kind == "s":
                    inside = abs(dx) <= r - 1 and abs(dy) <= r - 1
                elif kind == "^":
                    inside = 2 * abs(dx) <= dy + r
                elif kind == "D":
                    inside = abs(dx) + abs(dy) <= r
                else:
                    raise ValueError("unknown marker " + str(kind))
                if inside:
                    self.set_pixel(xc + dx, yc + dy, gray)

    def text(self, x, y, s, gray=0, scale=1, align="left"):
        """Draw text with its top edge at y. align is left, center or right."""
        s = s.upper()
        w = text_width(s, scale)
        x = int(x)
        y = int(y)
        if align == "center":
            x -= w // 2
        elif align == "right":
            x -= w
        for i, ch in enumerate(s):
            rows = FONT.get(ch, FONT[" "])
            for r, bits in enumerate(rows):
                for col in range(GLYPH_W):
                    if (bits >> (GLYPH_W - 1 - col)) & 1:
                        px = x + (i * ADVANCE + col) * scale
                        py = y + r * scale
                        self.fill_rect(px, py, px + scale - 1, py + scale - 1, gray)

    def text_vertical(self, x, y_center, s, gray=0, scale=1):
        """Text rotated 90 degrees counterclockwise, reading bottom to top.

        x is the left edge of the rotated text, y_center its vertical middle.
        """
        s = s.upper()
        w = text_width(s, scale)
        base = int(y_center) + w // 2
        x = int(x)
        for i, ch in enumerate(s):
            rows = FONT.get(ch, FONT[" "])
            for r, bits in enumerate(rows):
                for col in range(GLYPH_W):
                    if (bits >> (GLYPH_W - 1 - col)) & 1:
                        px = x + r * scale
                        py = base - (i * ADVANCE + col) * scale - (scale - 1)
                        self.fill_rect(px, py, px + scale - 1, py + scale - 1, gray)

    def save_png(self, path):
        """Write the canvas as an 8-bit grayscale PNG."""
        w, h = self.width, self.height
        raw = bytearray()
        for y in range(h):
            raw.append(0)  # filter type: none
            raw.extend(self.pixels[y * w:(y + 1) * w])

        def chunk(tag, data):
            body = tag + data
            crc = zlib.crc32(body) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + body + struct.pack(">I", crc)

        header = struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


class Axes:
    """One plot panel inside a pixel box, with an optional y transform."""

    def __init__(self, canvas, box, xlim, ylim, ytransform=None):
        self.canvas = canvas
        self.left, self.top, self.right, self.bottom = box
        self.xlim = xlim
        self.ylim = ylim  # in transformed units
        self.ytransform = ytransform or (lambda v: v)

    def x_px(self, x):
        f = (x - self.xlim[0]) / (self.xlim[1] - self.xlim[0])
        return self.left + f * (self.right - self.left)

    def y_px(self, y):
        t = self.ytransform(y)
        f = (t - self.ylim[0]) / (self.ylim[1] - self.ylim[0])
        return self.bottom - f * (self.bottom - self.top)

    def grid(self, xs, ys, gray=225):
        c = self.canvas
        for x in xs:
            px = self.x_px(x)
            c.line(px, self.top, px, self.bottom, gray)
        for y in ys:
            py = self.y_px(y)
            c.line(self.left, py, self.right, py, gray)

    def frame(self, gray=0):
        self.canvas.rect_outline(self.left, self.top, self.right, self.bottom, gray)

    def xticks(self, values, labels, scale=2):
        c = self.canvas
        for v, lab in zip(values, labels):
            px = self.x_px(v)
            c.line(px, self.bottom, px, self.bottom + 4, 0)
            c.text(px, self.bottom + 8, lab, 0, scale, "center")

    def yticks(self, values, labels, scale=2):
        c = self.canvas
        for v, lab in zip(values, labels):
            py = self.y_px(v)
            c.line(self.left - 4, py, self.left, py, 0)
            c.text(self.left - 7, py - (GLYPH_H * scale) // 2, lab, 0, scale, "right")

    def xlabel(self, s, scale=2):
        self.canvas.text((self.left + self.right) / 2, self.bottom + 34, s, 0, scale, "center")

    def title(self, s, scale=2):
        self.canvas.text((self.left + self.right) / 2, self.top - 22, s, 0, scale, "center")

    def vline(self, x, gray=0, dash=None, width=1):
        px = self.x_px(x)
        self.canvas.line(px, self.top, px, self.bottom, gray, width, dash)

    def plot(self, xs, ys, gray=0, dash=None, marker=None, width=2, marker_size=4):
        pts = [(self.x_px(x), self.y_px(y)) for x, y in zip(xs, ys)]
        self.canvas.polyline(pts, gray, width, dash)
        if marker:
            for px, py in pts:
                self.canvas.marker(px, py, marker, gray, marker_size)

    def legend(self, entries, scale=1):
        """Legend box in the upper right. entries: list of (label, style dict)."""
        c = self.canvas
        row_h = (GLYPH_H + 6) * scale
        text_w = max(text_width(lab.upper(), scale) for lab, _ in entries)
        box_w = 6 + 30 + 6 + text_w + 6
        box_h = len(entries) * row_h + 6
        x1 = self.right - 6
        x0 = x1 - box_w
        y0 = self.top + 6
        y1 = y0 + box_h
        c.fill_rect(x0, y0, x1, y1, 255)
        c.rect_outline(x0, y0, x1, y1, 120)
        for i, (lab, st) in enumerate(entries):
            cy = y0 + 3 + i * row_h + row_h // 2
            gray = st.get("gray", 0)
            c.line(x0 + 6, cy, x0 + 36, cy, gray, 2, st.get("dash"))
            if st.get("marker"):
                c.marker(x0 + 21, cy, st["marker"], gray, st.get("marker_size", 4))
            c.text(x0 + 42, cy - (GLYPH_H * scale) // 2, lab, 0, scale)
