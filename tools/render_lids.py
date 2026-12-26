# Крышки закрытых нард (главное меню, заставка, победа, «Поделиться») — у каждой доски своя, в её материалах:
#   night — зелёное сукно, солнце из пунктов вокруг золотой звезды; glass — чёрная кожа и стальная роза ветров;
#   yerevan — резной хачкар в плетёной раме; pomegranate — большой гранат маркетри, по раме листья и зёрна;
#   sevan — синий шпон, Севанаванк, бегущая волна; winter — ночной шпон и большая снежинка;
#   goldrev — тёмный орех, золотой аревахач (goldrev-plain — та же крышка без него, для заставки).
# Крышка «Аревахача» (boards/lid.webp) — в render_real.py, «Гравюры» — в render_gravura_lid.py.
# 1) python3 tools/render_lids.py <имя>            → .preview/layers-<имя>-lid.npz
# 2) python (с bpy) tools/blender_generic.py <имя>-lid  → .preview/blender-<имя>-lid.png
# 3) python3 tools/render_lids.py save <имя>       → boards/<имя>-lid.webp (825×1050); потом tools/stamp.py
import math, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_real as rr
from render_boards import (S, W, H, OUT, poly, polys, rrect, circle, lines, put, star_halves, star_poly, fleur, weave, khachkar, fbm, vnoise)
from render_real import photo_wood, outline, rope_ring, hinge

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
LW, LH = 550, 700                                         # крышка — левая половина холста доски
CX, CY = 275, 350
yy, xx = np.mgrid[0:H, 0:W] / S
GOLD, GOLD_D = np.array((.93, .72, .34)), np.array((.60, .40, .14))
STEEL, STEEL_D = np.array((.90, .91, .93)), np.array((.42, .44, .48))
wood = lambda tone, seed, contrast=.85: photo_wood(H, W, *tone, seed=seed, vertical=True, contrast=contrast)
maple = lambda seed=12: wood(rr.INLAY, seed, .3)


class Lid:
    """Слои крышки: цвет, высота, глянец, металл. Корпус — скруглённый прямоугольник с профилем по краю, как у lid.webp."""
    def __init__(s, tex, gloss=1.0):
        s.body = rrect(0, 0, LW, LH, 18, aa=.8) * (xx < LW)
        edge = np.minimum.reduce([xx, LW - xx, yy, LH - yy])
        s.alb = tex * (.80 + .20 * np.clip(edge / 70, 0, 1))[..., None]
        d = ndi.distance_transform_edt(s.body > .5) / S
        s.h = 26 * np.clip(d / 12, 0, 1) ** .55 - 4 * np.exp(-((d - 16) / 2) ** 2)
        s.gloss = np.full((H, W), float(gloss)); s.metal = np.zeros((H, W))

    def field(s, m, tex, gloss=1.0, depth=3):
        """утопленное поле из другого материала"""
        s.alb = put(s.alb, m, tex) * (1 - outline(m, 1.2)[..., None] * .55)
        s.h -= ndi.gaussian_filter(m, 1.2 * S) * depth
        s.gloss = s.gloss * (1 - m) + gloss * m

    def inlay(s, m, tex, burn=.75, lift=.6, w=.8):
        s.alb = put(s.alb, m, tex) * (1 - (outline(m, w) * burn)[..., None])
        s.h += m * lift; s.gloss = np.maximum(s.gloss, m)

    def met(s, m, col, lift=1.0, burn=.5):
        s.alb = put(s.alb, m, np.asarray(col, float) * np.ones((H, W, 3))) * (1 - (outline(m, .8) * burn)[..., None])
        s.metal = np.maximum(s.metal, m); s.h += m * lift; s.gloss = np.maximum(s.gloss, m)

    def rope(s, r_out=30, r_in=52, light=None):
        """резной жгут вдоль края, как на крышке «Аревахача»; light — валики светлой инкрустацией"""
        mid = (r_out + r_in) / 2; hw = (r_in - r_out) / 2
        band = np.clip(rrect(r_out, r_out, LW - r_out, LH - r_out, 14) - rrect(r_in, r_in, LW - r_in, LH - r_in, 10), 0, 1)
        along = np.where((xx > mid) & (xx < LW - mid) & ((yy < r_in) | (yy > LH - r_in)), xx, yy)
        across = np.minimum.reduce([np.abs(xx - mid), np.abs(xx - LW + mid), np.abs(yy - mid), np.abs(yy - LH + mid)])
        roll = np.sqrt(np.clip(1 - ((((along + across * 1.3) / 9) % 1 - .5) * 2.1) ** 2, 0, 1)) * np.sqrt(np.clip(1 - (across / hw) ** 2, 0, 1))
        if light is not None: s.alb = put(s.alb, band * np.clip(roll * 3, 0, 1), light)
        s.h += band * (roll * 4.5 - 3); s.alb = s.alb * (1 - band[..., None] * (1 - np.clip(roll * 1.8, 0, 1))[..., None] * .55)

    def frame(s, r0, w, r=8):
        return np.clip(rrect(r0, r0, LW - r0, LH - r0, r) - rrect(r0 + w, r0 + w, LW - r0 - w, LH - r0 - w, max(1, r - w)), 0, 1)

    def medal(s, fn, k, tones, dy=0):
        """медальон доски (pomegranate_center и т. п.), увеличенный в k раз; tones — дерево для каналов R (фон), G, B"""
        a = np.zeros((H, W, 3)); a[..., 0] = 1
        a, hh = fn(a, np.zeros((H, W)), 550, None)
        q = 125; box = (slice((350 - q) * S, (350 + q) * S), slice((550 - q) * S, (550 + q) * S))
        a = np.clip(ndi.zoom(a[box], (k, k, 1), order=1), 0, 1); hh = ndi.zoom(hh[box], k, order=1)
        n = a.shape[0]; y0, x0 = int((CY + dy) * S - n / 2), CX * S - n // 2
        ys, xs = max(0, -y0), max(0, -x0); A = np.zeros((H, W, 3)); A[..., 0] = 1; Hh = np.zeros((H, W))
        a, hh = a[ys:, xs:], hh[ys:, xs:]; y0, x0 = max(0, y0), max(0, x0); a, hh = a[:H - y0, :W - x0], hh[:H - y0, :W - x0]
        A[y0:y0 + a.shape[0], x0:x0 + a.shape[1]] = a; Hh[y0:y0 + a.shape[0], x0:x0 + a.shape[1]] = hh
        s.alb = s.alb * A[..., :1] + tones[0] * A[..., 1:2] + tones[1] * A[..., 2:3]; s.h += Hh * 1.3

    def ring(s, r0, r1): return np.clip(circle(CX, CY, r1) - circle(CX, CY, r0), 0, 1)

    def rope_medal(s, r0, r1, light, n=88):
        rope, rb = rope_ring(CX, CY, r0, r1, n=n)
        s.alb = put(s.alb, rb * .9, light) * (1 - (rb * (1 - np.clip(rope * 1.6, 0, 1)))[..., None] * .75); s.h += rope * 1.6
        for a, b in ((r0 - 8, r0 - 5.5), (r1 + 5, r1 + 7.5)): s.inlay(s.ring(a, b), light, .4, 0)

    def bronze(s):
        """петли на корешке справа, застёжка слева"""
        for x, y in ((LW, 150), (LW, 550), (-8, 350)): s.alb, s.h, s.metal = hinge(s.alb, s.h, s.metal, x, y)

    def steel(s):
        for x0, y0, x1, y1, sc in ((LW - 24, 122, LW, 178, (LW - 13, 150)), (LW - 24, 522, LW, 578, (LW - 13, 550)), (0, 318, 22, 382, (12, 350))):
            m = rrect(x0, y0, x1, y1, 4); s.met(m, STEEL * .9, 3)
            for dy in (-18, 0, 18):
                c = circle(sc[0], sc[1] + dy, 3); s.h -= c * 1.4; s.alb = s.alb * (1 - outline(c, .6)[..., None] * .7)

    def out(s):
        c = lambda a: np.asarray(a[:, :LW * S], np.float32)
        return dict(h=c(s.h), alb=c(np.clip(s.alb, 0, 1)), gloss=c(np.clip(s.gloss, 0, 1)), metal=c(np.clip(s.metal, 0, 1)), alpha=c(s.body))


def corners(x, y):
    return [(x, y, 1, 1), (LW - x, y, -1, 1), (x, LH - y, 1, -1), (LW - x, LH - y, -1, -1)]


def star8(l, x, y, R, r, col=GOLD, col_d=GOLD_D, n=8, lift=2.0):
    """гранёная звезда: у каждого луча светлая и тёмная грань"""
    hv = star_halves(x, y, R, r, n)
    l.met(polys([a for a, _ in hv]), col, lift); l.met(polys([b for _, b in hv]), col_d, lift * .6)


def leaf(x, y, L, w, ang, n=16):
    a = math.radians(ang); c, s_ = math.cos(a), math.sin(a)
    side = lambda k: [(x + c * t * L - k * s_ * w * math.sin(math.pi * t ** .8), y + s_ * t * L + k * c * w * math.sin(math.pi * t ** .8)) for t in np.linspace(0, 1, n)]
    return side(1) + side(-1)[::-1]


def night():
    l = Lid(wood(((.40, .24, .12), (.20, .11, .05)), 21))
    felt = np.array((.055, .20, .13)) * (.86 + .28 * vnoise(H, W, H / 2, W / 2, 3))[..., None]
    f = rrect(54, 54, LW - 54, LH - 54, 6); l.field(f, felt, .0, 4)
    l.met(l.frame(28, 2.2, 10), GOLD, .5); l.met(l.frame(50, 3, 8), GOLD, 1.2)
    for x, y, *_ in corners(39.5, 39.5): star8(l, x, y, 11, 4)
    # солнце из 24 пунктов доски: красные и светлые клинья остриями к звезде
    red, ivory = wood(rr.RED, 14, .5), maple()
    R1, R0 = 190, 98
    for k in range(24):
        a = 2 * math.pi * (k + .5) / 24; hw = math.pi / 24 * .94
        arc = [(CX + R1 * math.cos(a + t), CY + R1 * math.sin(a + t)) for t in np.linspace(-hw, hw, 8)]
        l.inlay(poly(arc + [(CX + R0 * math.cos(a), CY + R0 * math.sin(a))]), red if k % 2 else ivory, .55, 1.2)
    l.met(l.ring(194, 198), GOLD, 1.5); l.met(l.ring(204, 205.6), GOLD, .8)
    l.met(l.ring(86, 88.5), GOLD, 1.2)
    star8(l, CX, CY, 80, 27, lift=3)
    for x, y, *_ in corners(98, 100): star8(l, x, y, 24, 8)
    for x, y in ((CX, 92), (CX, LH - 92)): star8(l, x, y, 15, 5)
    for x, y, sx, sy in corners(98, 100):
        for dx, dy in ((40, -18), (-16, 44)): l.met(circle(x + sx * dx, y + sy * dy, 2.4), GOLD, 1)
    l.bronze(); return l.out()


def glass():
    l = Lid(wood(((.46, .28, .14), (.24, .13, .06)), 23))
    # кожа — с фестонами сверху и снизу, как у поля доски
    n = 7; x0, x1 = 46, LW - 46; w = (x1 - x0) / n
    pts = [(x0 + w * (k + t), 62 - 16 * math.sin(math.pi * t) ** .6) for k in range(n) for t in np.linspace(0, 1, 14)]
    pts = pts + [(x, LH - y) for x, y in pts[::-1]]
    grain = vnoise(H, W, H / 5, W / 5, 5) * .6 + vnoise(H, W, H / 11, W / 11, 6) * .4
    lea = np.array((.050, .053, .064)) * (.8 + .4 * grain)[..., None]
    f = poly(pts); l.field(f, lea, .38, 5); l.h += f * (grain - .5) * 1.1
    # строчка
    inn = np.clip(ndi.distance_transform_edt(f > .5) / S, 0, 99)
    along = np.where((yy < 90) | (yy > LH - 90), xx, yy)
    st = np.clip(1.2 - np.abs(inn - 9), 0, 1) * (((along / 8) % 1) < .62)
    l.h -= np.exp(-((inn - 9) / 2) ** 2) * f * 1.2; l.alb = put(l.alb, st * f, np.array((.72, .70, .66)) * np.ones((H, W, 3))); l.h += st * 1.0
    # лимб компаса и роза
    l.met(l.ring(166, 169), STEEL, 1); l.met(l.ring(188, 190), STEEL, 1)
    tick = lambda r0, r1, m, skip: [[(CX + r0 * math.cos(math.radians(a)), CY + r0 * math.sin(math.radians(a))), (CX + r1 * math.cos(math.radians(a)), CY + r1 * math.sin(math.radians(a)))] for a in range(0, 360, m) if a % skip]
    l.met(lines(tick(172, 185, 15, 45), 2.2), STEEL, .8); l.met(lines(tick(177, 185, 5, 15), 1.1), STEEL, .6)
    W_, G_ = np.array((.93, .93, .94)), np.array((.30, .32, .37))
    base = float(l.h[CY * S, 120 * S])
    def rose(R, r, n, rot, k, lv):
        hv = star_halves(CX, CY, R, r, n, rot); m = polys([q for pair in hv for q in pair])
        l.h = l.h * (1 - m) + (base + lv) * m                     # под лучами ровно: ни зерна кожи, ни нижних лучей
        for i, col, up in ((0, W_, .9), (1, G_, 0)): l.met(polys([q[i] for q in hv]), col * k, up, 0)
        l.alb = l.alb * (1 - np.maximum(outline(m, .8), lines([[(CX, CY), q[0][1]] for q in hv], .8))[..., None] * .6)
    rose(122, 40, 8, -67.5, .72, 1.5); rose(174, 40, 4, -45, .92, 3); rose(216, 36, 4, -90, 1, 4.5)
    l.met(circle(CX, CY, 11), STEEL, 2); l.met(circle(CX, CY, 5), STEEL_D, 1)
    for x, y, *_ in corners(92, 108): star8(l, x, y, 17, 5, W_, G_, 4)
    l.steel(); return l.out()


def yerevan():
    l = Lid(wood(((.74, .50, .24), (.40, .22, .07)), 25, .9), .55)
    # плетёная рама
    b0, b1 = 26, 58
    band = np.clip(rrect(b0, b0, LW - b0, LH - b0, 10) - rrect(b1, b1, LW - b1, LH - b1, 4), 0, 1)
    hw_ = weave(xx - CX, yy - CY, 10.67, .24, 45)
    rel = np.zeros((H, W)); rel += band * (hw_ * 5 - 6)
    f = rrect(b1 + 4, b1 + 4, LW - b1 - 4, LH - b1 - 4, 4); rel -= ndi.gaussian_filter(f, 1.5 * S) * 5
    # хачкар во всю крышку
    k = 5.4; hl = khachkar(sc=k).result(); nh, nw = hl.shape
    y0, x0 = int(round((CY + 14) * S - nh / 2)), int(round(CX * S - nw / 2)); ys, xs = max(0, -y0), max(0, -x0)
    hl = hl[ys:, xs:]; y0, x0 = max(0, y0), max(0, x0); hl = hl[:H - y0, :W - x0]
    big = np.zeros((H, W)); big[y0:y0 + hl.shape[0], x0:x0 + hl.shape[1]] = hl * 2.0
    rel += big * f
    l.h += rel
    cav = np.clip((ndi.gaussian_filter(rel, 8) - rel) / 6, 0, 1) + np.clip(-rel / 16, 0, 1) * .5
    pw = (np.clip(cav, 0, 1) * .6 * l.body)[..., None]
    l.alb = l.alb * (1 - pw) + np.array((.30, .16, .06)) * pw
    l.bronze(); return l.out()


def pomegranate():
    l = Lid(wood(rr.WOOD_TONE['pomegranate'], 31)); light, red = maple(), wood(rr.RED, 14, .5)
    l.inlay(l.frame(24, 1.8, 10), light, .4, 0); l.inlay(l.frame(66, 1.8, 6), light, .4, 0)
    # по раме — ветка: светлые листья парами и гранатовые зёрна между ними
    lv, seeds, sd, stem = [], [], np.zeros((H, W)), l.frame(45, 1.5, 12)
    def run(p, q, n):
        ang = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
        for i in range(n):
            t = (i + .5) / n; x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            for s_ in (-1, 1): lv.append(leaf(x, y, 21, 4.6, ang + s_ * 38))
            seeds.append((x - 9 * math.cos(math.radians(ang)), y - 9 * math.sin(math.radians(ang))))
    a, b, c, d = 46, LW - 46, 46, LH - 46
    run((a + 22, c), (b - 22, c), 12); run((b, c + 22), (b, d - 22), 16); run((b - 22, d), (a + 22, d), 12); run((a, d - 22), (a, c + 22), 16)
    l.inlay(stem, light, .5, .3); l.inlay(polys(lv), light, .7, .8)
    for x, y in seeds: sd = np.maximum(sd, circle(x, y, 4.2))
    for x, y, *_ in corners(46, 46): sd = np.maximum(sd, circle(x, y, 8))
    l.inlay(sd, red, .8, 1.4)
    # плод: дольки двух тонов красного дерева, корона-чашечка, разлом с зёрнами; под ним — две ветки с листьями
    cy, R = CY + 14, 134
    red_d, red_l = wood(((.40, .06, .05), (.24, .03, .025)), 15, .5), wood(((.74, .17, .11), (.50, .08, .05)), 16, .5)
    lv, ribs, stems = [], [], []
    for sg in (-1, 1):
        arc = [(CX + sg * 178 * math.sin(t), cy + 12 + 176 * math.cos(t)) for t in np.linspace(-.12, 1.75, 40)]; stems.append(arc)
        for i in range(6, 39, 5):
            (x, y), (u, v) = arc[i], arc[i + 1]; g = math.degrees(math.atan2(v - y, u - x))
            for sd_, L_ in ((-1, 50), (1, 44)):
                if (sd_ * sg > 0): L_ = 36                       # внутренние листья короче: рядом плод
                q = g + sd_ * 40; lv.append(leaf(x, y, L_, L_ * .2, q)); c_, s__ = math.cos(math.radians(q)), math.sin(math.radians(q))
                ribs.append([(x + c_ * 4, y + s__ * 4), (x + c_ * L_ * .82, y + s__ * L_ * .82)])
        (x, y), (u, v) = arc[-2], arc[-1]; lv.append(leaf(u, v, 46, 9, math.degrees(math.atan2(v - y, u - x))))
    l.inlay(lines(stems, 3.2), light, .7, .6); l.inlay(polys(lv), light, .8, 1.0)
    rb_ = lines(ribs, 1.1); l.alb = l.alb * (1 - rb_[..., None] * .6); l.h -= rb_ * .8
    th = np.linspace(0, 2 * math.pi, 140)
    prof = lambda t: R * (1 + .022 * math.cos(5 * t + .4)) * (1 - .05 * max(0, math.sin(t)))
    fruit = poly([(CX + prof(t) * 1.03 * math.cos(t), cy + prof(t) * math.sin(t)) for t in th])
    top = cy - R + 6; sep = []
    for a0, L_, w_ in ((-46, 50, 15), (46, 50, 15), (-23, 58, 15), (23, 58, 15), (0, 62, 16)):
        sep.append([(CX - 26 + (a0 + 46) / 92 * 52 - w_, top + 8), (CX - 26 + (a0 + 46) / 92 * 52 + w_, top + 8), (CX + a0 * .95, top - L_ + abs(a0) * .25)])
    neck = poly([(CX - 38, top + 14), (CX - 34, top - 6), (CX + 34, top - 6), (CX + 38, top + 14)])
    l.inlay(polys(sep), red_d, .85, 2.0); l.inlay(neck, red, .6, 1.0)
    l.inlay(fruit, red, .9, 0)
    d = np.clip(1 - ((xx - CX) / (R * 1.03)) ** 2 - ((yy - cy) / R) ** 2, 0, 1)
    u = (xx - CX) / (R * 1.03 * np.sqrt(np.clip(1 - ((yy - cy) / (R * 1.02)) ** 2, 1e-4, 1)))     # меридианы плода
    g = np.arcsin(np.clip(u, -1, 1)) / math.pi * 9 + .5
    odd = (np.floor(g) % 2 == 1).astype(float); odd = ndi.gaussian_filter(odd, .7) * fruit
    l.alb = put(l.alb, odd * .85, red_l)
    seam = np.exp(-((g - np.round(g)) * R / 9 / .55) ** 2) * fruit * (np.abs(u) < .97); l.alb = l.alb * (1 - seam[..., None] * .45)
    l.h += fruit * np.sqrt(d) * 12
    # разлом
    o_ = lambda k: [(CX + 30 + k * 40 * math.cos(t) * (1 + .10 * math.cos(3 * t)), cy + 16 + k * 62 * math.sin(t) * (1 + .07 * math.sin(4 * t))) for t in th]
    l.inlay(poly(o_(1.14)), red_d, .7, .8); cut = poly(o_(1)); l.inlay(cut, light, .6, -1.5)
    zr = np.zeros((H, W)); zh = np.zeros((H, W)); inner = ndi.distance_transform_edt(cut > .5) / S
    for j in range(-6, 7):
        for i in range(-5, 6):
            x, y = CX + 30 + (i + (j % 2) * .5) * 12.4, cy + 16 + j * 10.8
            if not (0 <= int(y * S) < H) or inner[int(y * S), int(x * S)] < 6.2: continue
            rr_ = np.hypot(xx - x, (yy - y) * .92) / 5.3; zr = np.maximum(zr, np.clip((1 - rr_) * 9, 0, 1)); zh = np.maximum(zh, np.sqrt(np.clip(1 - rr_ ** 2, 0, 1)))
    l.inlay(zr, red_l * 1.05, .9, 0); l.h += zh * 4
    l.bronze(); return l.out()


def sevan():
    l = Lid(wood(rr.WOOD_TONE['sevan'], 11)); light, red = maple(), wood(rr.RED, 14, .5)
    blue = wood(rr.FIELD_TONE['sevan'], 13, .6)
    l.field(rrect(40, 40, LW - 40, LH - 40, 8), blue); l.inlay(l.frame(46, 2, 7), light, .4, 0)
    l.medal(rr.sevan_center, 1.7, (light, red)); l.rope_medal(176, 202, light)
    # бегущая волна сверху и снизу
    P_ = 41.0
    for y0, s_ in ((112, 1), (LH - 112, -1)):
        crest = []
        for k in range(10):
            x = 82.5 + k * P_
            sp = [(x + 20 + r * math.cos(a), y0 - s_ * (4 + r * math.sin(a))) for a, r in zip(np.linspace(math.pi * 1.0, -math.pi * 1.1, 34), np.linspace(17, 3.5, 34))]
            crest.append([(x - 20, y0 + s_ * 18), (x - 8, y0 + s_ * 15), (x, y0 + s_ * 7)] + sp)
        l.inlay(np.clip(lines(crest, 4.4, aa=.4) + lines([[(62, y0 + s_ * 20), (LW - 62, y0 + s_ * 20)]], 3), 0, 1) * rrect(56, 56, LW - 56, LH - 56, 4), light, .7, .8)
    l.bronze(); return l.out()


def flake(x, y, R, w):
    segs = []
    for k in range(6):
        a = math.radians(90 + 60 * k); c, s_ = math.cos(a), math.sin(a); segs.append([(x, y), (x + c * R, y - s_ * R)])
        for t, L in ((.45, .32), (.72, .24)):
            for sg in (-1, 1): segs.append([(x + c * R * t, y - s_ * R * t), (x + c * R * t + math.cos(a + sg * .87) * R * L, y - s_ * R * t - math.sin(a + sg * .87) * R * L)])
    return lines(segs, w, aa=.4)


def winter():
    l = Lid(wood(rr.WOOD_TONE['winter'], 11)); silver, red = wood(rr.INLAY_WINTER, 12, .3), wood(rr.RED, 14, .5)
    l.rope(22, 42)
    l.field(rrect(48, 48, LW - 48, LH - 48, 8), wood(rr.FIELD_TONE['winter'], 13, .6)); l.inlay(l.frame(54, 1.8, 7), silver, .4, 0)
    # снежинка в кольце гранатовых зёрен — как в медальоне доски, но кружевная
    R = 162; big = [[], [], []]
    for k in range(6):
        a = math.radians(90 + 60 * k); q = lambda t, b=0, L=0: (CX + math.cos(a) * R * t + math.cos(a + b) * R * L, CY - math.sin(a) * R * t - math.sin(a + b) * R * L)
        big[0].append([q(.12), q(1)])
        for t, L in ((.34, .20), (.52, .30), (.70, .22), (.85, .12)):
            for sg in (-1, 1):
                b = sg * math.radians(56); big[1].append([q(t), q(t, b, L)])
                if L > .2: big[2].append([q(t, b, L * .55), (q(t, b, L * .55)[0] + math.cos(a) * R * .09, q(t, b, L * .55)[1] - math.sin(a) * R * .09)])
    hexa = lambda r_: [(CX + r_ * math.cos(math.radians(30 + 60 * k)), CY - r_ * math.sin(math.radians(30 + 60 * k))) for k in range(7)]
    fl = np.maximum.reduce([lines(big[0], 6.5, .4), lines(big[1], 4.4, .4), lines(big[2], 3.2, .4), lines([hexa(38)], 4), lines([hexa(66)], 2.4), polys([star_poly(CX, CY, 25, 9, 6)])])
    for k in range(6):
        a = math.radians(90 + 60 * k); fl = np.maximum(fl, polys([leaf(CX + math.cos(a) * R * .95, CY - math.sin(a) * R * .95, 24, 5.5, -math.degrees(a))]))
    l.inlay(np.clip(fl, 0, 1), silver, .7, 1.2)
    l.inlay(l.ring(189, 190.8), silver, .4, 0); l.inlay(l.ring(209, 210.8), silver, .4, 0)
    seeds = np.zeros((H, W))
    for k in range(36):
        a = 2 * math.pi * k / 36; seeds = np.maximum(seeds, polys([leaf(CX + 191.5 * math.cos(a), CY + 191.5 * math.sin(a), 17, 6.2, math.degrees(a))]))
    l.inlay(seeds, red, .8, 1.6)
    for x, y, *_ in corners(96, 98): l.inlay(flake(x, y, 25, 2.6), silver, .6, .8)
    for x, y in ((CX, 92), (CX, LH - 92)): l.inlay(flake(x, y, 17, 2.1), silver, .6, .8)
    rng = np.random.default_rng(8); snow = np.zeros((H, W)); placed = []
    while len(placed) < 46:                                    # редкий снег между узорами
        x, y = rng.uniform(66, LW - 66), rng.uniform(66, LH - 66)
        if math.hypot(x - CX, y - CY) < 220 or min(math.hypot(x - a, y - b) for a, b, *_ in corners(96, 98) + [(CX, 92), (CX, LH - 92)]) < 34: continue
        if placed and min(math.hypot(x - a, y - b) for a, b in placed) < 15: continue
        placed.append((x, y)); snow = np.maximum(snow, circle(x, y, rng.choice((1.3, 1.8, 2.4))))
    l.inlay(snow, silver, .4, .4)
    l.bronze(); return l.out()


def goldrev(plain=False):
    L = rr.board_lid_layers(medal=not plain)
    rr.to_generic('goldrev', L)                                # тёмный орех и золото — как у самой доски
    p = os.path.join(ROOT, '.preview', 'layers-goldrev.npz'); z = np.load(p); out = {k: z[k][:, :LW * S] for k in z.files}; z.close()
    os.remove(p); return out


LIDS = dict(night=night, glass=glass, yerevan=yerevan, pomegranate=pomegranate, sevan=sevan, winter=winter, goldrev=goldrev)
LIDS['goldrev-plain'] = lambda: goldrev(True)
fname = lambda n: 'goldrev-lid-plain' if n == 'goldrev-plain' else n + '-lid'

if __name__ == '__main__':
    if sys.argv[1] == 'save':
        for n in sys.argv[2:]:
            im = Image.open(os.path.join(ROOT, '.preview', f'blender-{fname(n)}.png')).convert('RGBA').resize((825, 1050), Image.LANCZOS)
            im.save(os.path.join(OUT, fname(n) + '.webp'), 'WEBP', quality=86, method=6); print('saved', fname(n))
        sys.exit()
    for n in sys.argv[1:]:
        o = LIDS[n](); np.savez_compressed(os.path.join(ROOT, '.preview', f'layers-{fname(n)}.npz'), **o)
        Image.fromarray((o['alb'] * 255).astype(np.uint8)).resize((LW, LH)).save(os.path.join(ROOT, '.preview', f'{fname(n)}-alb.png')); print('layers', fname(n))
