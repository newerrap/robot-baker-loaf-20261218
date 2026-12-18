import math, os, struct, zlib

W = H = 1024
BUF = bytearray(W * H * 3)

def save_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += BUF[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)

def blend(x, y, col, a):
    if a <= 0.003 or x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    r, g, b = col
    if a >= 1.0:
        BUF[i] = r; BUF[i + 1] = g; BUF[i + 2] = b
    else:
        BUF[i] = int(BUF[i] + (r - BUF[i]) * a + 0.5)
        BUF[i + 1] = int(BUF[i + 1] + (g - BUF[i + 1]) * a + 0.5)
        BUF[i + 2] = int(BUF[i + 2] + (b - BUF[i + 2]) * a + 0.5)

def rect(x0, y0, x1, y1, col, a=1.0):
    x0 = max(0, int(math.floor(x0))); y0 = max(0, int(math.floor(y0)))
    x1 = min(W, int(math.ceil(x1))); y1 = min(H, int(math.ceil(y1)))
    if x1 <= x0 or y1 <= y0:
        return
    r, g, b = col
    if a >= 1.0:
        row = bytes((r, g, b)) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * W + x0) * 3
            BUF[i:i + len(row)] = row
    else:
        for y in range(y0, y1):
            for x in range(x0, x1):
                blend(x, y, col, a)

def ell(cx, cy, rx, ry, col, rot=0.0, a=1.0, hole=0.0):
    if rx <= 0 or ry <= 0 or a <= 0:
        return
    c = math.cos(rot); s = math.sin(rot)
    hw = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    hh = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    x0 = max(0, int(cx - hw) - 1); x1 = min(W, int(cx + hw) + 2)
    y0 = max(0, int(cy - hh) - 1); y1 = min(H, int(cy + hh) + 2)
    m = max(1.0, min(rx, ry))
    irx = rx - hole; iry = ry - hole
    im = max(1.0, min(irx, iry)) if hole > 0 else 1.0
    r, g, b = col
    for y in range(y0, y1):
        dy = y + 0.5 - cy
        for x in range(x0, x1):
            dx = x + 0.5 - cx
            u = (dx * c + dy * s) / rx
            v = (-dx * s + dy * c) / ry
            q = math.sqrt(u * u + v * v)
            cov = 0.5 + (1.0 - q) * m
            if cov <= 0.0:
                continue
            if cov > 1.0:
                cov = 1.0
            if hole > 0 and irx > 0 and iry > 0:
                ui = (dx * c + dy * s) / irx
                vi = (-dx * s + dy * c) / iry
                qi = math.sqrt(ui * ui + vi * vi)
                cin = 0.5 + (1.0 - qi) * im
                if cin > 0.0:
                    cov -= min(1.0, cin)
            cov *= a
            if cov > 0.003:
                i = (y * W + x) * 3
                if cov >= 1.0:
                    BUF[i] = r; BUF[i + 1] = g; BUF[i + 2] = b
                else:
                    BUF[i] = int(BUF[i] + (r - BUF[i]) * cov + 0.5)
                    BUF[i + 1] = int(BUF[i + 1] + (g - BUF[i + 1]) * cov + 0.5)
                    BUF[i + 2] = int(BUF[i + 2] + (b - BUF[i + 2]) * cov + 0.5)

def ring(cx, cy, r, w, col, rot=0.0, a=1.0):
    ell(cx, cy, r, r, col, rot, a, hole=w)

def poly(pts, col, a=1.0):
    ys = [p[1] for p in pts]
    y0 = max(0, int(math.floor(min(ys)))); y1 = min(H, int(math.ceil(max(ys))) + 1)
    n = len(pts)
    r, g, b = col
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            xa, ya = pts[i]; xb, yb = pts[(i + 1) % n]
            if (ya <= yc < yb) or (yb <= yc < ya):
                xs.append(xa + (yc - ya) * (xb - xa) / (yb - ya))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[k] - 0.5))); xb = min(W, int(math.floor(xs[k + 1] - 0.5)) + 1)
            for x in range(xa, xb):
                if a >= 1.0:
                    i = (y * W + x) * 3
                    BUF[i] = r; BUF[i + 1] = g; BUF[i + 2] = b
                else:
                    blend(x, y, col, a)

def line(x0, y0, x1, y1, w, col, a=1.0):
    dx = x1 - x0; dy = y1 - y0
    L = math.hypot(dx, dy)
    if L < 1e-6:
        ell(x0, y0, w / 2, w / 2, col, 0.0, a); return
    nx = -dy / L * w / 2; ny = dx / L * w / 2
    poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col, a)
    ell(x0, y0, w / 2, w / 2, col, 0.0, a)
    ell(x1, y1, w / 2, w / 2, col, 0.0, a)

def rrect(x0, y0, x1, y1, r, col, a=1.0):
    rect(x0 + r, y0, x1 - r, y1, col, a)
    rect(x0, y0 + r, x1, y1 - r, col, a)
    ell(x0 + r, y0 + r, r, r, col, 0.0, a)
    ell(x1 - r, y0 + r, r, r, col, 0.0, a)
    ell(x0 + r, y1 - r, r, r, col, 0.0, a)
    ell(x1 - r, y1 - r, r, r, col, 0.0, a)

DARK = (48, 41, 62)
AQUA = (172, 224, 223)
AQUA_D = (120, 190, 197)
AQUA_L = (226, 248, 244)
HAT = (255, 250, 238)
LOAF = (236, 165, 72)
LOAF_L = (250, 198, 106)
LOAF_D = (188, 112, 42)


def draw_character():
    # arms behind the body
    for pts in ([(365, 720), (238, 558), (505, 360)],
                [(665, 720), (768, 575), (772, 392)]):
        for i in range(len(pts) - 1):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 42, DARK)
        for i in range(len(pts) - 1):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 22, AQUA)

    # feet
    for fx in (438, 586):
        ell(fx, 928, 62, 31, DARK)
        ell(fx, 924, 52, 24, AQUA_D)
        ell(fx, 920, 34, 12, AQUA, 0.0, 0.6)

    # torso
    rrect(326, 664, 698, 924, 86, DARK)
    rrect(337, 675, 687, 913, 76, AQUA)
    ell(650, 842, 24, 54, AQUA_D, 0.0, 0.5)
    ell(392, 742, 52, 26, AQUA_L, -0.35, 0.8)
    rrect(408, 744, 616, 872, 30, DARK)
    rrect(419, 755, 605, 861, 22, AQUA_L)
    ell(468, 808, 17, 17, (236, 120, 96))
    ell(512, 808, 17, 17, (244, 190, 84))
    ell(556, 808, 17, 17, (96, 172, 178))

    # neck + ears
    rect(474, 648, 550, 700, DARK)
    for ex in (300, 724):
        ell(ex, 560, 30, 30, DARK)
        ell(ex, 560, 16, 16, (236, 120, 96))
        ell(ex - 4, 555, 5, 5, (255, 220, 200), 0.0, 0.7)

    # head
    rrect(314, 398, 710, 706, 98, DARK)
    rrect(325, 409, 699, 695, 88, AQUA)
    ell(396, 460, 62, 22, AQUA_L, -0.25, 0.75)
    ell(646, 678, 36, 12, AQUA_D, 0.2, 0.45)

    # tilted chef hat
    hx, hy, t = 392, 410, -0.32
    hat_parts = ((0, 0, 96, 34), (-42, -56, 74, 60),
                 (12, -80, 86, 70), (40, -50, 54, 46))
    for dx, dy, rx, ry in hat_parts:
        ell(hx + dx, hy + dy, rx + 9, ry + 9, DARK, t)
    for dx, dy, rx, ry in hat_parts:
        ell(hx + dx, hy + dy, rx, ry, HAT, t)
        ell(hx + dx + 22, hy + dy + 16, rx * 0.48, ry * 0.32, (232, 222, 206), t + 0.15, 0.42)
    ell(hx, hy + 8, 86, 20, (232, 222, 208), t, 0.35)

    # face
    for cx, cy in ((432, 552), (596, 546)):
        ell(cx, cy, 62, 68, DARK)
        ell(cx, cy, 51, 57, (255, 255, 255))
        ell(cx + 17, cy - 22, 24, 24, DARK)
        ell(cx + 25, cy - 30, 8, 8, (255, 255, 255))
        ell(cx + 6, cy - 12, 4, 4, (255, 255, 255))
    line(386, 480, 470, 464, 13, DARK)
    line(558, 460, 642, 478, 13, DARK)
    ell(355, 642, 29, 21, (255, 122, 132), 0.1, 0.8)
    ell(664, 638, 29, 21, (255, 122, 132), -0.1, 0.8)
    ell(512, 656, 44, 27, DARK)
    ell(512, 641, 30, 8, (255, 252, 245))
    ell(512, 665, 26, 12, (232, 104, 108))

    # loaf (two lobes, lopsided)
    lobes = ((548, 262, 142, 94, -0.12), (732, 256, 162, 134, 0.12))
    for cx, cy, rx, ry, r in lobes:
        ell(cx, cy, rx + 11, ry + 11, DARK, r)
    for cx, cy, rx, ry, r in lobes:
        ell(cx, cy, rx, ry, LOAF, r)
    ell(690, 216, 96, 62, LOAF_L, 0.1, 0.65)
    ell(552, 222, 78, 34, LOAF_L, -0.12, 0.5)
    ell(690, 332, 118, 24, LOAF_D, 0.05, 0.4)
    for pts in ([(476, 210), (500, 226), (520, 240), (536, 254)],
                [(614, 194), (642, 210), (668, 228), (688, 246)],
                [(694, 172), (724, 190), (752, 210), (774, 232)],
                [(770, 170), (798, 190), (822, 210), (840, 228)]):
        for i in range(len(pts) - 1):
            line(pts[i][0] + 2, pts[i][1] + 3, pts[i + 1][0] + 2, pts[i + 1][1] + 3, 16, (170, 94, 38), 0.75)
        for i in range(len(pts) - 1):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 9, (255, 232, 170))
            ell(pts[i][0], pts[i][1], 4.5, 4.5, (255, 232, 170))

    # mitt hands gripping the loaf
    for hx2, hy2 in ((505, 358), (772, 392)):
        ell(hx2, hy2, 30, 26, DARK)
        ell(hx2, hy2, 20, 17, AQUA)
        ell(hx2 - 4, hy2 - 4, 9, 7, AQUA_L, 0.0, 0.7)
        ell(hx2 - 11, hy2 - 11, 4, 4, AQUA_L, 0.0, 0.6)


WHITE = (255, 252, 245)


def draw_background():
    # warm wall gradient
    for i in range(0, 1024, 16):
        t = i / 1024.0
        col = (int(252 - 10 * t), int(231 - 34 * t), int(196 - 48 * t))
        rect(0, i, W, i + 16, col)
    # soft glow around robot and oven
    ell(560, 430, 420, 400, (255, 238, 196), 0.0, 0.4)
    ell(166, 700, 215, 220, (255, 190, 92), 0.0, 0.3)
    # oven
    ell(166, 710, 235, 240, (255, 200, 110), 0.0, 0.16)
    rrect(46, 486, 286, 945, 34, (74, 56, 58))
    rrect(56, 496, 276, 940, 26, (126, 94, 84))
    rrect(56, 496, 276, 566, 26, (146, 110, 94))
    for kx, kc in ((110, (236, 120, 96)), (166, (244, 190, 84)), (222, (96, 172, 178))):
        ell(kx, 532, 22, 22, (74, 56, 58))
        ell(kx, 532, 13, 13, kc)
    rrect(72, 574, 260, 900, 30, (74, 56, 58))
    rrect(82, 584, 250, 890, 24, (90, 66, 62))
    rrect(100, 622, 232, 824, 38, (255, 170, 72))
    rrect(114, 636, 218, 812, 30, (255, 216, 124))
    ell(166, 716, 44, 64, (255, 242, 190), 0.0, 0.95)
    line(112, 706, 220, 706, 8, (146, 84, 50), 0.55)
    line(112, 768, 220, 768, 8, (146, 84, 50), 0.55)
    line(104, 596, 228, 596, 12, (210, 170, 120))
    # counter
    rect(0, 940, W, 1024, (196, 134, 82))
    rect(0, 940, W, 954, (226, 164, 106))
    rect(0, 986, W, 1024, (154, 96, 60))
    rect(0, 984, W, 988, (120, 74, 50))
    ell(512, 958, 245, 22, (92, 54, 40), 0.0, 0.25)
    # rolling pin on the counter
    ell(170, 988, 175, 16, (92, 54, 40), 0.0, 0.25)
    line(28, 972, 62, 972, 26, DARK)
    line(278, 972, 312, 972, 26, DARK)
    line(58, 972, 282, 972, 50, DARK)
    line(28, 972, 62, 972, 14, (176, 116, 72))
    line(278, 972, 312, 972, 14, (176, 116, 72))
    line(58, 972, 282, 972, 36, (228, 178, 114))
    line(84, 962, 256, 962, 9, (248, 212, 156), 0.85)
    # flour dusting on the counter
    for fx, fy, rx, ry, fa in ((150, 966, 34, 10, 0.5), (240, 978, 46, 12, 0.35),
                               (358, 966, 74, 22, 0.65), (404, 976, 44, 16, 0.5),
                               (824, 966, 66, 20, 0.55), (880, 978, 38, 12, 0.4)):
        ell(fx, fy, rx, ry, WHITE, 0.0, fa)


def handprint(x, y, rot, a=0.66, s=1.0):
    c = math.cos(rot); sn = math.sin(rot)
    def put(ox, oy, rx, ry):
        ell(x + ox * c - oy * sn, y + ox * sn + oy * c, rx * s, ry * s, WHITE, rot, a)
    put(0, 0, 15, 13)
    for ox, oy, r in ((-17, -13, 5.5), (-6, -22, 6.2), (6, -22, 6.2), (17, -13, 5.5), (-21, 3, 6.0)):
        put(ox, oy, r, r)


def steam(pts, w=13):
    for i in range(len(pts) - 1):
        line(pts[i][0] + 4, pts[i][1] + 5, pts[i + 1][0] + 4, pts[i + 1][1] + 5, w, (140, 96, 66), 0.18)
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, (255, 253, 246), 0.92)
        ell(pts[i][0], pts[i][1], w / 2, w / 2, (255, 253, 246), 0.0, 0.92)


def draw_details():
    # steam curls rising from the loaf
    steam([(560, 168), (538, 128), (556, 88), (534, 48)], 13)
    steam([(708, 136), (684, 98), (706, 62), (682, 26)], 14)
    steam([(848, 160), (824, 130), (844, 96), (822, 62)], 12)
    # flour dusting on the top of the loaf
    for fx, fy, rx, ry, a in ((610, 186, 44, 13, 0.28), (700, 160, 50, 14, 0.24),
                              (790, 152, 42, 12, 0.26), (524, 206, 32, 11, 0.24)):
        ell(fx, fy, rx, ry, WHITE, 0.0, a)
    # flour puffs drifting in the air
    for fx, fy, r, fa in ((318, 286, 26, 0.55), (350, 262, 40, 0.42), (296, 330, 18, 0.5),
                          (266, 424, 22, 0.45), (240, 470, 30, 0.32), (836, 452, 26, 0.5),
                          (880, 480, 38, 0.34), (906, 430, 16, 0.5), (764, 506, 15, 0.45),
                          (660, 96, 13, 0.4), (880, 250, 14, 0.4), (118, 352, 20, 0.4),
                          (86, 392, 12, 0.5), (150, 300, 10, 0.45), (204, 368, 9, 0.4)):
        ell(fx, fy, r, r, WHITE, 0.0, fa)
    # flour dust motes
    for dx, dy, r, da in ((338, 210, 5, 0.8), (372, 398, 4, 0.7), (296, 512, 6, 0.6),
                           (284, 640, 4, 0.75), (356, 694, 5, 0.6), (244, 768, 7, 0.5),
                           (196, 842, 5, 0.55), (854, 384, 5, 0.75), (902, 528, 4, 0.65),
                           (934, 610, 6, 0.5), (806, 566, 4, 0.7), (736, 594, 5, 0.55),
                           (640, 472, 4, 0.5), (392, 322, 4, 0.65), (452, 610, 4, 0.45),
                           (672, 690, 5, 0.5), (594, 716, 4, 0.45), (430, 880, 5, 0.55),
                           (580, 898, 4, 0.5), (918, 336, 4, 0.55), (132, 430, 5, 0.5),
                           (88, 446, 4, 0.45), (560, 205, 3, 0.55), (645, 180, 3, 0.5),
                           (740, 150, 4, 0.55), (825, 175, 3, 0.5), (680, 300, 3, 0.45),
                           (780, 290, 4, 0.5)):
        ell(dx, dy, r, r, WHITE, 0.0, da)
    # flour handprints on head and body
    handprint(654, 452, 0.35, 0.68, 1.0)
    handprint(628, 876, -0.3, 0.68, 1.0)
    handprint(384, 750, 0.5, 0.42, 0.9)
    # extra flour smudges on the shell
    for sx, sy, rx, ry, sa, sr in ((652, 760, 28, 15, 0.32, 0.25), (372, 836, 26, 14, 0.3, -0.3),
                                   (470, 724, 34, 12, 0.3, 0.1)):
        ell(sx, sy, rx, ry, WHITE, sr, sa)


def main():
    draw_background()
    draw_character()
    draw_details()
    out = os.path.join(os.environ.get("OUTPUT_DIR", "/output"), "entry.png")
    save_png(out)

if __name__ == "__main__":
    main()
