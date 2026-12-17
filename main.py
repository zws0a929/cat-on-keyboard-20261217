"""Deny Everything: The Cat on the Keyboard.

Draws one 1024x1024 cartoon with a pure-standard-library
rasteriser and writes /output/entry.png: a big orange cat
caught sitting on the keyboard, one paw still planted on
the keys, eyes slid sideways in denial, while the monitor
behind it glows with the gibberish it just typed.
"""

import os
import struct
import sys
import zlib

W = H = 1024
PIX = bytearray(W * H * 3)

# Palette: deep teal room, warm desk, orange tabby, cream keys.
WALL = (23, 58, 66)
WALL_D = (16, 42, 50)
DESK = (122, 79, 48)
DESK_D = (96, 60, 35)
SCREEN = (16, 32, 48)
SCREEN_GLOW = (64, 200, 190)
CODE = (120, 240, 200)
CODE2 = (255, 205, 92)
BEZEL = (28, 30, 38)
KEY = (238, 232, 216)
KEY_D = (196, 188, 168)
BOARD = (52, 54, 66)
CAT = (240, 140, 52)
CAT_D = (198, 102, 34)
CAT_L = (255, 196, 128)
CREAM = (255, 240, 220)
PINK = (244, 140, 150)
INK = (32, 26, 24)
WHITE = (255, 255, 255)


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        PIX[i:i + 3] = bytes(color)


def rect(x0, y0, x1, y1, color):
    x0, x1 = max(0, x0), min(W - 1, x1)
    row = bytes(color) * max(0, x1 - x0 + 1)
    for y in range(max(0, y0), min(H - 1, y1) + 1):
        i = (y * W + x0) * 3
        PIX[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color):
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = int(rx * (1 - t * t) ** 0.5)
        rect(cx - dx, y, cx + dx, y, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def triangle(x0, y0, x1, y1, x2, y2, color):
    ymin, ymax = min(y0, y1, y2), max(y0, y1, y2)
    for y in range(ymin, ymax + 1):
        xs = []
        for ax, ay, bx, by in ((x0, y0, x1, y1), (x1, y1, x2, y2),
                               (x2, y2, x0, y0)):
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            rect(int(min(xs)), y, int(max(xs)), y, color)


def thick_line(x0, y0, x1, y1, width, color):
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for s in range(steps + 1):
        x = x0 + (x1 - x0) * s // steps
        y = y0 + (y1 - y0) * s // steps
        circle(x, y, width, color)


def rounded(x0, y0, x1, y1, r, color):
    rect(x0 + r, y0, x1 - r, y1, color)
    rect(x0, y0 + r, x1, y1 - r, color)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                    (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color)


# Tiny 5x7 bitmap font for the screen gibberish and bubble.
FONT = {
    "a": "01110 10001 10001 11111 10001 10001 10001",
    "s": "01111 10000 10000 01110 00001 00001 11110",
    "d": "11110 10001 10001 10001 10001 10001 11110",
    "f": "11111 10000 10000 11110 10000 10000 10000",
    "g": "01110 10001 10000 10111 10001 10001 01110",
    "h": "10001 10001 10001 11111 10001 10001 10001",
    "j": "00111 00010 00010 00010 00010 10010 01100",
    "k": "10001 10010 10100 11000 10100 10010 10001",
    "l": "10000 10000 10000 10000 10000 10000 11111",
    ";": "00000 00100 00100 00000 00100 00100 01000",
    "W": "10001 10001 10001 10101 10101 11011 10001",
    "n": "10001 11001 10101 10011 10001 10001 10001",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    "t": "11111 00100 00100 00100 00100 00100 00100",
    "m": "10001 11011 10101 10101 10001 10001 10001",
    "e": "11111 10000 10000 11110 10000 10000 11111",
    ".": "00000 00000 00000 00000 00000 00110 00110",
    " ": "00000 00000 00000 00000 00000 00000 00000",
    "q": "01110 10001 10001 10001 10101 10010 01101",
    "w": "10001 10001 10001 10101 10101 10101 01010",
    "r": "11110 10001 10001 11110 10100 10010 10001",
    "y": "10001 10001 01010 00100 00100 00100 00100",
    "u": "10001 10001 10001 10001 10001 10001 01110",
    "i": "01110 00100 00100 00100 00100 00100 01110",
    "o": "01110 10001 10001 10001 10001 10001 01110",
    "p": "11110 10001 10001 11110 10000 10000 10000",
}


def text(x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "]).split()
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + gx * scale + scale - 1,
                         y + gy * scale + scale - 1, color)
        cx += 6 * scale
    return cx


def draw_room():
    rect(0, 0, W - 1, H - 1, WALL)
    for i in range(0, W, 128):  # faint wall panels
        rect(i, 0, i + 3, 700, WALL_D)
    rect(0, 700, W - 1, H - 1, DESK)
    rect(0, 700, W - 1, 716, DESK_D)
    ellipse(512, 960, 470, 46, DESK_D)


def draw_monitor():
    # Stand and bezel, upper right so the cat owns the centre.
    rect(640, 470, 700, 560, BEZEL)
    rect(560, 548, 790, 572, BEZEL)
    rounded(430, 56, 982, 478, 26, BEZEL)
    rounded(458, 84, 954, 450, 16, SCREEN)
    # Title bar dots.
    for i, c in enumerate(((240, 90, 90), (250, 200, 80),
                           (90, 220, 130))):
        circle(492 + i * 42, 116, 13, c)
    rect(458, 140, 954, 144, SCREEN_GLOW)
    # The gibberish the paw just typed, big and glowing.
    text(500, 176, "asdfghjkl;", 7, CODE)
    text(500, 258, "qwertyuiop", 6, CODE2)
    text(500, 330, ";;;;asdf", 6, CODE)
    rect(492, 412, 560, 420, CODE)  # blinking cursor block


def draw_keyboard():
    # Board in shallow perspective across the bottom.
    triangle(70, 1023, 150, 742, 954, 742, BOARD)
    triangle(70, 1023, 954, 742, 1010, 1023, BOARD)
    rows = [(762, 34), (816, 40), (876, 46), (942, 52)]
    for r, (y, kh) in enumerate(rows):
        cols = 11
        x_start = 150 - r * 22
        kw = 66 + r * 4
        for c in range(cols):
            x = x_start + c * (kw + 8)
            if x + kw > 990:
                continue
            pressed = (r == 2 and c in (6, 7))  # under the paw
            rounded(x, y, x + kw, y + kh, 8,
                    CODE2 if pressed else KEY)
            rect(x + 8, y + kh - 8, x + kw - 8, y + kh - 4, KEY_D)
    # Space bar.
    rounded(330, 966, 760, 1012, 10, KEY)


def draw_cat():
    # Tail curling out to the left, striped tip.
    thick_line(250, 800, 130, 880, 34, CAT)
    thick_line(130, 880, 120, 770, 30, CAT)
    circle(122, 752, 34, CAT_D)
    # Body sitting squarely on the keys.
    ellipse(430, 720, 235, 215, CAT)
    ellipse(430, 790, 150, 140, CAT_L)
    for i in range(4):  # flank stripes
        thick_line(238, 640 + i * 62, 310, 668 + i * 62, 11, CAT_D)
        thick_line(622, 640 + i * 62, 550, 668 + i * 62, 11, CAT_D)
    # Ears with pink inners.
    triangle(252, 330, 300, 128, 430, 268, CAT)
    triangle(608, 330, 560, 128, 430, 268, CAT)
    triangle(292, 300, 316, 190, 392, 272, PINK)
    triangle(568, 300, 544, 190, 468, 272, PINK)
    # Head.
    ellipse(430, 430, 218, 192, CAT)
    ellipse(430, 520, 128, 92, CREAM)
    for i, dx in enumerate((-70, 0, 70)):  # forehead stripes
        thick_line(430 + dx, 262, 430 + dx, 306, 11, CAT_D)
    # Wide innocent eyes, pupils slid hard to the side:
    # the classic "I have never seen this keyboard" look.
    for cx in (342, 518):
        ellipse(cx, 428, 58, 66, WHITE)
        ellipse(cx, 428, 58, 66, WHITE)
        circle(cx + 30, 420, 27, INK)
        circle(cx + 38, 410, 9, WHITE)
    # Raised brows sell the denial.
    thick_line(292, 338, 392, 322, 10, CAT_D)
    thick_line(468, 322, 568, 338, 10, CAT_D)
    # Nose and small round "who, me?" mouth.
    triangle(408, 508, 452, 508, 430, 534, PINK)
    ellipse(430, 566, 24, 30, INK)
    ellipse(430, 574, 13, 16, PINK)
    # Whiskers.
    for dy in (-18, 8, 34):
        thick_line(310, 520 + dy, 150, 500 + dy * 2, 5, WHITE)
        thick_line(550, 520 + dy, 710, 500 + dy * 2, 5, WHITE)
    # Left paw tucked innocently on the desk.
    ellipse(268, 900, 78, 48, CAT)
    for dx in (-36, 0, 36):
        thick_line(268 + dx, 872, 268 + dx, 902, 6, CAT_D)
    # Right arm stretched out, paw still PLANTED on the keys.
    thick_line(590, 700, 742, 852, 52, CAT)
    ellipse(768, 884, 92, 58, CAT)
    for dx in (-48, -16, 16, 48):  # toe beans on the keycaps
        ellipse(768 + dx, 918, 15, 12, PINK)
        thick_line(768 + dx, 856, 768 + dx, 892, 6, CAT_D)


def draw_bubble():
    rounded(30, 40, 486, 164, 34, WHITE)
    triangle(300, 156, 384, 156, 356, 250, WHITE)
    text(64, 76, "Wasn't me.", 6, INK)


def render():
    draw_room()
    draw_monitor()
    draw_keyboard()
    draw_cat()
    draw_bubble()
    return bytes(PIX)


def write_png(path, raw):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    scan = b"".join(b"\x00" + raw[y * W * 3:(y + 1) * W * 3]
                    for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 6))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    with os.fdopen(fd, "wb") as handle:
        handle.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    size = write_png(path, render())
    assert size <= 1048576, size


if __name__ == "__main__":
    main()
