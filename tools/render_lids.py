# Крышки закрытых нард (главное меню, заставка, победа, «Поделиться») — резные, у каждой доски своя, в её материалах:
#   ararat (lid.webp) — резной аревахач на орехе; night — ночной Ереван: Арарат, луна и окна города в латунном кольце;
#   glass — чёрная кожа и кованая роза ветров; yerevan — хачкар в плетёной раме; pomegranate — гранат с ветками;
#   sevan — Севанаванк над волнами; winter — снежинка в кольце гранатовых зёрен; goldrev — золочёный аревахач на тёмном орехе.
#   ararat-plain, goldrev-plain — те же крышки без аревахача: на них он падает в заставке.
# Крышка «Гравюры» — в render_gravura_lid.py (белый акрил с гравировкой, как у настоящей доски).
# Рельеф настоящий: карта высот становится сеткой в Blender. Ручная работа: фон выбран стамеской (лунки), формы
# скруглены от края, линии чуть гуляют, в углублениях тёмная патина, на выступах дерево потёрто.
# 1) python3 tools/render_lids.py <имя>…                → .preview/layers-<файл>.npz
# 2) LID=1 python (с bpy) tools/blender_generic.py <файл>  → .preview/blender-<файл>.png   (файл: night-lid, lid, lid-plain…)
# 3) python3 tools/render_lids.py save <имя>…           → boards/<файл>.webp (825×1050); потом tools/stamp.py
#    python3 tools/render_lids.py intro                → boards/intro-rev.webp (золотой знак заставки) из goldrev с SCALE=142
import math, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_real as rr
from render_boards import (S, W, H, OUT, poly, polys, rrect, circle, lines, put, star_halves, star_poly, weave, khachkar, fbm, vnoise, arevakhach_masks)
from render_real import photo_wood, outline, hinge

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
LW, LH = 550, 700                                         # крышка — левая половина холста доски
CX, CY = 275, 350
yy, xx = np.mgrid[0:H, 0:W] / S
rad = np.hypot(xx - CX, yy - CY); ang = np.arctan2(yy - CY, xx - CX)
GOLD, STEEL = np.array((.95, .72, .32)), np.array((.86, .87, .90))
TOP = 26.0                                                # высота верха крышки (3,3 единицы высоты ≈ 1 единица крышки)
wood = lambda tone, seed, contrast=.85: photo_wood(H, W, *tone, seed=seed, vertical=True, contrast=contrast)
maple = lambda seed=12: wood(((.86, .73, .52), (.70, .54, .34)), seed, .45)
edt = lambda m: ndi.distance_transform_edt(m > .5) / S


def scoops(seed, step=9.0):
    """следы полукруглой стамески: лунки вразнобой, между ними острые гребешки; 0 — дно лунки, 1 — гребешок"""
    rng = np.random.default_rng(seed); gx, gy = np.meshgrid(np.arange(-step, LW + step, step), np.arange(-step, LH + step, step * 1.35))
    pts = np.stack([gx.ravel(), gy.ravel()], 1) + rng.uniform(-.42, .42, (gx.size, 2)) * step
    q = np.stack([xx[:, :LW * S].ravel(), yy[:, :LW * S].ravel()], 1) * (1, .74); d, _ = cKDTree(pts * (1, .74)).query(q)
    out = np.zeros((H, W)); out[:, :LW * S] = np.clip(d.reshape(H, LW * S) / (step * .75), 0, 1) ** 2
    return out


class Lid:
    def __init__(s, tex, gloss=.5):
        s.body = rrect(0, 0, LW, LH, 18, aa=.8) * (xx < LW)
        s.alb = tex.copy(); d = edt(s.body)
        s.h = TOP * np.clip(d / 12, 0, 1) ** .55 - 4 * np.exp(-((d - 16) / 2) ** 2)
        s.g = s.h.copy()                                   # уровень фона без следов стамески: от него растут формы
        s.gloss = np.full((H, W), float(gloss)); s.metal = np.zeros((H, W))

    def sink(s, m, depth, tex=None, tool=0.0, gloss=None, seed=4, step=9.0):
        """выбрать фон на глубину depth; tool — глубина лунок от стамески"""
        soft = ndi.gaussian_filter(m, .7 * S)
        s.h = s.h * (1 - soft) + (TOP - depth) * soft; s.g = s.g * (1 - soft) + (TOP - depth) * soft
        if tool: s.h += scoops(seed, step) * tool * np.clip(edt(m) / 3, 0, 1)
        if tex is not None: s.alb = put(s.alb, m, tex)
        if gloss is not None: s.gloss = s.gloss * (1 - m) + gloss * m

    def up(s, m, height, rnd, tex=None, ridge=False, metal=False, lift=0.0, gloss=None, keep=False):
        """поднять форму: скруглённую от края (rnd — ширина скругления) или гранёную (ridge — скаты к хребту)"""
        t = np.clip(edt(m) / rnd, 0, 1); prof = height * (t if ridge else np.sqrt(1 - (1 - t) ** 2)) + lift
        base = s.h if keep else s.g
        s.h = s.h * (1 - m) + (base + prof) * m
        if tex is not None: s.alb = put(s.alb, m, tex * np.ones((H, W, 3)))
        s.metal = np.maximum(s.metal, m) if metal else s.metal * (1 - m)
        s.gloss = s.gloss * (1 - m) + (.9 if metal else (gloss if gloss is not None else .5)) * m

    def cut(s, m, depth):
        """прорезать бороздку"""
        s.h -= ndi.gaussian_filter(m, .5) * depth

    def frame(s, r0, w, r=8):
        return np.clip(rrect(r0, r0, LW - r0, LH - r0, r) - rrect(r0 + w, r0 + w, LW - r0 - w, LH - r0 - w, max(1, r - w)), 0, 1)

    def ring(s, r0, r1): return np.clip(circle(CX, CY, r1) - circle(CX, CY, r0), 0, 1)

    def _twist(s, band, phase, across, height, tex):
        roll = np.sqrt(np.clip(1 - ((phase % 1 - .5) * 2) ** 2, 0, 1)) * np.sqrt(np.clip(1 - across ** 2, 0, 1))
        s.h = s.h * (1 - band) + (s.g + roll * height - 2) * band
        if tex is not None: s.alb = put(s.alb, band, tex)
        s.metal *= 1 - band; s.gloss = s.gloss * (1 - band) + .5 * band

    def rope(s, r_out=26, r_in=50, tex=None, height=15, pitch=17):
        """витой жгут вдоль края: выбранный жёлоб и крупные косые валики"""
        mid, hw = (r_out + r_in) / 2, (r_in - r_out) / 2
        s.sink(s.frame(r_out - 3, r_in - r_out + 6, 14), 9)
        horiz = (np.minimum(yy, LH - yy) < np.minimum(xx, LW - xx))
        c = np.where(horiz, np.where(yy < CY, yy - mid, LH - mid - yy), np.where(xx < CX, xx - mid, LW - mid - xx)) / hw
        s._twist(s.frame(r_out, r_in - r_out, 12), np.where(horiz, xx, yy) / pitch + c * .55, c, height, tex)

    def rope_ring(s, r0, r1, tex=None, n=52, height=15, metal=False):
        c = (rad - (r0 + r1) / 2) / ((r1 - r0) / 2); b = s.ring(r0, r1)
        s._twist(b, ang / (2 * math.pi) * n + c * .55, c, height, tex)
        if metal: s.metal = np.maximum(s.metal, b); s.gloss = np.maximum(s.gloss, b * .9)

    def beads(s, r0, R=4.2, height=9, tex=None, metal=False):
        """бусины вдоль края"""
        n_, m_ = round((LW - 2 * r0) / (2.5 * R)), round((LH - 2 * r0) / (2.5 * R)); m = np.zeros((H, W))
        for i in range(n_ + 1):
            for y in (r0, LH - r0): m = np.maximum(m, _disc(r0 + (LW - 2 * r0) * i / n_, y, R))
        for i in range(1, m_):
            for x in (r0, LW - r0): m = np.maximum(m, _disc(x, r0 + (LH - 2 * r0) * i / m_, R))
        s.sink(s.frame(r0 - R - 2, 2 * R + 4, 6), 7); s.up(m, height, R, tex, metal=metal)

    def bronze(s):
        """петли на корешке справа, застёжка слева"""
        for x, y in ((LW, 150), (LW, 550), (-8, 350)): s.alb, s.h, s.metal = hinge(s.alb, s.h, s.metal, x, y)

    def steel(s):
        for x0, y0, x1, y1, cx, cy in ((LW - 24, 122, LW, 178, LW - 13, 150), (LW - 24, 522, LW, 578, LW - 13, 550), (0, 318, 22, 382, 12, 350)):
            m = rrect(x0, y0, x1, y1, 4); s.h = s.h * (1 - m) + (TOP + 4) * m; s.alb = put(s.alb, m, STEEL * .9 * np.ones((H, W, 3))); s.metal = np.maximum(s.metal, m)
            for dy in (-18, 0, 18):
                c = circle(cx, cy + dy, 3); s.h -= c * 3; s.alb = s.alb * (1 - outline(c, .6)[..., None] * .7)

    def out(s, hinges=None):
        # рука мастера: линии чуть гуляют, поверхность не идеально ровная
        amp = 1.0 * S; dy, dx = ((fbm(H, W, 14, 22, q, 2) - .5) * 2 * amp for q in (41, 42)); I = np.mgrid[0:H, 0:W].astype(float); I[0] += dy; I[1] += dx
        wp = lambda a: ndi.map_coordinates(a, I, order=1, mode='nearest')
        s.h = wp(s.h); s.metal = wp(s.metal); s.gloss = wp(s.gloss); s.alb = np.stack([wp(s.alb[..., i]) for i in range(3)], -1)
        s.h += (fbm(H, W, 90, 70, 43, 2) - .5) * 1.1 * (1 - s.metal)
        # патина в углублениях, потёртость на выступах
        cav = np.clip((ndi.gaussian_filter(s.h, 3) - s.h) / 3.0, 0, 1) * .5 + np.clip((ndi.gaussian_filter(s.h, 11) - s.h) / 9, 0, 1) * .6
        cav = np.clip(cav, 0, 1)[..., None]; s.alb = s.alb * (1 - cav * .72) + np.array((.10, .05, .02)) * cav * .35
        wear = np.clip((s.h - ndi.gaussian_filter(s.h, 4)) / 3.5, 0, 1)[..., None]; s.alb = s.alb * (1 + wear * .28) + wear * .02
        edge = np.minimum.reduce([xx, LW - xx, yy, LH - yy]); s.alb *= (.82 + .18 * np.clip(edge / 60, 0, 1))[..., None]
        s.gloss *= 1 - cav[..., 0] * .6
        getattr(s, hinges or 'bronze')()
        c = lambda a: np.asarray(a[:, :LW * S], np.float32)
        return dict(h=c(s.h), alb=c(np.clip(s.alb, 0, 1)), gloss=c(np.clip(s.gloss, 0, 1)), metal=c(np.clip(s.metal, 0, 1)), alpha=c(s.body))


def _disc(x, y, r): return np.clip((r - np.hypot(xx - x, yy - y)) * S + .5, 0, 1)


def corners(x, y):
    return [(x, y, 1, 1), (LW - x, y, -1, 1), (x, LH - y, 1, -1), (LW - x, LH - y, -1, -1)]


def facets(x, y, R, r, n, rot, height):
    """гранёная звезда: хребет по каждому лучу, скаты к краям (0 вне звезды)"""
    a = np.arctan2(yy - y, xx - x) - math.radians(rot); st = 2 * math.pi / n; a = (a + st / 2) % st - st / 2
    d = np.hypot(xx - x, yy - y); u, v = d * np.cos(a), np.abs(d * np.sin(a))
    vx, vy = r * math.cos(st / 2), r * math.sin(st / 2)     # впадина между лучами
    top = np.clip(1 - u / R, 0, 1) ** .55; side = np.where(u < vx, vy * u / max(vx, 1e-6), vy * (R - u) / (R - vx))
    t = np.clip(1 - v / np.maximum(side, 1e-3), 0, 1)
    return np.clip((side - v) * S + .5, 0, 1) * (u < R), height * (.25 + .75 * top) * (.18 + .82 * t)


def star8(l, x, y, R, r, tex=GOLD, n=8, rot=-90, height=14, metal=True, lift=0.0):
    m, hh = facets(x, y, R, r, n, rot, height); l.h = l.h * (1 - m) + (l.g + hh + lift) * m
    l.alb = put(l.alb, m, tex * np.ones((H, W, 3)))
    if metal: l.metal = np.maximum(l.metal, m); l.gloss = np.maximum(l.gloss, m * .9)


def leaf(x, y, L, w, a_, n=16):
    a = math.radians(a_); c, s_ = math.cos(a), math.sin(a)
    side = lambda k: [(x + c * t * L - k * s_ * w * math.sin(math.pi * t ** .8), y + s_ * t * L + k * c * w * math.sin(math.pi * t ** .8)) for t in np.linspace(0, 1, n)]
    return side(1) + side(-1)[::-1]


def rib(x, y, L, a_): c, s_ = math.cos(math.radians(a_)), math.sin(math.radians(a_)); return [(x + c * L * .1, y + s_ * L * .1), (x + c * L * .85, y + s_ * L * .85)]


def palm(l, x, y, sx, sy, tex, k=1.0, metal=False):
    """резной уголок: три листа веером и ягода"""
    lv = [(x, y, 34 * k, 6.5 * k, 45), (x, y, 28 * k, 5.5 * k, 8), (x, y, 28 * k, 5.5 * k, 82)]
    f = lambda a: math.degrees(math.atan2(sy * math.sin(math.radians(a)), sx * math.cos(math.radians(a))))
    for x_, y_, L, w, a in lv: l.up(poly(leaf(x_, y_, L, w, f(a))), 11, 5 * k, tex, metal=metal); l.cut(lines([rib(x_, y_, L, f(a))], 1.1), 4)
    l.up(_disc(x, y, 5.5 * k), 13, 5.5 * k, tex, metal=metal)


# ---------- сами крышки ----------
def arev(tone, tex, metal, medal):
    """резной аревахач: выпуклые лопасти, витой жгут; размеры — под заставку (знак R=128, жгут 145…168, обод до 175,5)"""
    l = Lid(wood(tone, 11)); l.rope(24, 48)
    l.up(l.frame(55, 5, 8), 6, 2.5); l.sink(rrect(62, 62, LW - 62, LH - 62, 6), 15, None, 3.6)
    for x, y, sx, sy in corners(88, 90): palm(l, x, y, sx, sy, tex, 1.1, metal)
    if medal:
        l.sink(circle(CX, CY, 176), 15)
        l.up(l.ring(170, 176), 12, 3, tex, metal=metal); l.rope_ring(145, 168, tex, height=17, metal=metal); l.up(l.ring(135.5, 141.5), 9, 3, tex, metal=metal)
        sl, union, petals, _ = arevakhach_masks(CX, CY, 128, n=12, band=.03)
        P = np.zeros((H, W)); hh = np.zeros((H, W)); w = np.zeros((H, W))
        for pm in petals:                                      # каждая лопасть выпуклая, к центру ниже
            d = ndi.distance_transform_edt(pm > .5) / S; t = np.clip(d / 13, 0, 1); w[sl] = np.maximum(w[sl], pm); hh[sl] = np.maximum(hh[sl], pm * np.sqrt(1 - (1 - t) ** 2))
        l.h = l.h * (1 - w) + (l.g + hh * 21) * w; l.alb = put(l.alb, w, tex * np.ones((H, W, 3)))
        if metal: l.metal = np.maximum(l.metal, w); l.gloss = np.maximum(l.gloss, w * .9)
        l.up(_disc(CX, CY, 7), 14, 7, tex, metal=metal)
    return l.out()


ararat = lambda medal=True: arev(rr.WOOD_TONE['lid'], maple(), False, medal)
goldrev = lambda medal=True: arev(((.24, .14, .075), (.10, .055, .03)), GOLD, True, medal)


def night():
    """«Ночной Ереван»: в латунном кольце — луна над Масисом и Сисом, внизу крыши города с горящими окнами; звёзды по полю"""
    from render_night import nacre
    ebony = wood(((.20, .12, .075), (.085, .05, .028)), 11); blue = wood(((.10, .155, .28), (.035, .058, .12)), 13, .6)
    l = Lid(ebony); rng = np.random.default_rng(6)
    l.beads(32, 4.0, 9, GOLD, metal=True); l.up(l.frame(46, 6, 8), 7, 3)
    l.sink(rrect(56, 56, LW - 56, LH - 56, 7), 17, blue, 4.0, .45)
    R = 186; l.sink(circle(CX, CY, R + 24), 17, blue, 0, .45)
    l.rope_ring(R + 2, R + 20, GOLD, 60, 13, metal=True); l.up(l.ring(R - 5, R - 1), 9, 2, GOLD, metal=True)
    disc = circle(CX, CY, R - 5)
    t = np.clip((yy - CY + R) / (2 * R), 0, 1)[..., None]
    sky = photo_wood(H, W, (.17, .25, .43), (.06, .10, .22), seed=71, vertical=False, contrast=.4) * (.55 + .95 * t)
    l.sink(disc, 19, sky, 0, .6)
    mx, my = CX + 74, CY - 88                                  # луна и тонкое сияние вокруг
    l.up(circle(mx, my, 31) * disc, 13, 24, nacre(44, (.80, .76, .66)), gloss=.9)
    for r0, r1 in ((39, 40.6), (47, 48)): l.up(np.clip(circle(mx, my, r1) - circle(mx, my, r0), 0, 1) * disc, 4, 1, GOLD, metal=True)
    st = np.zeros((H, W))
    for _ in range(46):
        x, y = rng.uniform(CX - R, CX + R), rng.uniform(CY - R, CY - 30)
        if math.hypot(x - mx, y - my) > 58 and math.hypot(x - CX, y - CY) < R - 14: st = np.maximum(st, _disc(x, y, rng.choice((1.3, 1.8, 2.5))))
    l.up(st, 5, 2, GOLD, metal=True)                          # звёзды — до гор: горы их закрывают
    def mount(pts, hgt, tex, seed, snow, apex):
        """гора с рёбрами: скаты расходятся от вершины, между рёбрами — ложбины"""
        g = np.random.default_rng(seed); X = np.linspace(pts[0][0], pts[-1][0], 160); Y = np.interp(X, *zip(*pts)) + np.convolve(g.normal(0, 1, 180), np.ones(5) / 5, 'same')[:160] * 2.2
        m = poly(list(zip(X, Y)) + [(pts[-1][0], CY + 200), (pts[0][0], CY + 200)]) * disc
        a_ = np.arctan2(xx - apex[0], yy - apex[1] + 26); dist = np.hypot(xx - apex[0], yy - apex[1])
        n = fbm(H, W, 9, 13, seed + 3, 3) - .5; rib_ = np.abs(((a_ * 5.2 + n * 1.6) % 1) - .5) * 2
        l.up(m, hgt, 26, tex * (.72 + .45 * rib_[..., None])); l.h += m * rib_ * np.clip(dist / 40, 0, 1) * 6
        cap = m * np.clip((snow - 20 * rib_ - n * 26 - (yy - apex[1])) * .8, 0, 1)
        l.alb = put(l.alb, cap, nacre(31, (.82, .83, .85))); l.h += cap * 1.5; l.gloss = l.gloss * (1 - cap) + .85 * cap
    rock = wood(((.31, .38, .52), (.16, .21, .32)), 73, .5)
    mount([(CX + 20, CY + 60), (CX + 70, CY + 36), (CX + 106, CY + 2), (CX + 118, CY + 4), (CX + 150, CY + 42), (CX + 190, CY + 62)], 8, rock * .86, 5, 34, (CX + 112, CY + 2))
    mount([(CX - 190, CY + 66), (CX - 140, CY + 34), (CX - 92, CY - 34), (CX - 62, CY - 72), (CX - 44, CY - 80), (CX - 26, CY - 70), (CX + 12, CY - 14), (CX + 60, CY + 44), (CX + 120, CY + 76)], 13, rock, 8, 72, (CX - 44, CY - 80))
    # город: крыши, купол церкви, Опера; окна — латунь
    blocks, wins, x = [[(CX - 200, CY + 200), (CX - 200, CY + 128), (CX + 200, CY + 128), (CX + 200, CY + 200)]], [], CX - 190
    while x < CX + 190:
        w = rng.uniform(22, 44); top = CY + rng.uniform(78, 116)
        if not (CX - 92 < x + w / 2 < CX - 48 or CX - 12 < x + w / 2 < CX + 124):
            blocks.append([(x, CY + 200), (x, top), (x + w - 2, top), (x + w - 2, CY + 200)])
            for i in range(int((w - 8) // 10)):
                for j in range(int((CY + 150 - top) // 13)):
                    if rng.random() < .75: wx, wy = x + 5 + i * 10, top + 8 + j * 13; wins.append([(wx, wy), (wx + 5, wy), (wx + 5, wy + 7), (wx, wy + 7)])
        x += w
    cx = CX - 70; blocks += [[(cx - 25, CY + 200), (cx - 25, CY + 104), (cx, CY + 92), (cx + 25, CY + 104), (cx + 25, CY + 200)], [(cx - 12, CY + 100), (cx - 12, CY + 68), (cx + 12, CY + 68), (cx + 12, CY + 100)], [(cx - 15.5, CY + 70), (cx, CY + 30), (cx + 15.5, CY + 70)]]
    for k in (-6, 0, 6): wins.append([(cx + k - 1.6, CY + 92), (cx + k - 1.6, CY + 76), (cx + k + 1.6, CY + 76), (cx + k + 1.6, CY + 92)])
    wins.append([(cx - 5, CY + 140), (cx - 5, CY + 122)] + [(cx - 5 * math.cos(q), CY + 122 - 5 * math.sin(q)) for q in np.linspace(0, math.pi, 8)] + [(cx + 5, CY + 140)])
    cx = CX + 56; blocks += [[(cx - 68, CY + 200), (cx - 68, CY + 100), (cx + 68, CY + 100), (cx + 68, CY + 200)], [(cx - 72, CY + 104), (cx - 69, CY + 96), (cx + 69, CY + 96), (cx + 72, CY + 104)], [(cx - 48, CY + 98), (cx - 48, CY + 76), (cx + 48, CY + 76), (cx + 48, CY + 98)],
                             [(cx - 53, CY + 78), (cx - 50, CY + 73), (cx - 13, CY + 63), (cx - 6, CY + 57), (cx + 6, CY + 57), (cx + 13, CY + 63), (cx + 50, CY + 73), (cx + 53, CY + 78)]]
    for k in range(8): ax = cx - 56 + k * 16; wins.append([(ax - 4.4, CY + 146), (ax - 4.4, CY + 118)] + [(ax - 4.4 * math.cos(q), CY + 116 - 4.4 * math.sin(q)) for q in np.linspace(0, math.pi, 8)] + [(ax + 4.4, CY + 146)])
    for k in range(6): ax = cx - 37.5 + k * 15; wins.append([(ax - 2.6, CY + 94), (ax - 2.6, CY + 82), (ax + 2.6, CY + 82), (ax + 2.6, CY + 94)])
    city = polys(blocks, .5) * disc; dark = wood(((.105, .08, .075), (.04, .032, .035)), 75, .5)
    l.up(city, 20, 3, dark); l.up(polys(wins, .35) * city * circle(CX, CY, R - 14), 1.2, 1.5, GOLD, metal=True, keep=True)
    c = CX - 70; l.up(lines([[(c, CY + 31), (c, CY + 16)], [(c - 5, CY + 22), (c + 5, CY + 22)]], 3.4, .4), 5, 1.7, GOLD, metal=True)
    for x, y, *_ in corners(98, 100): star8(l, x, y, 25, 7.5)
    for x, y in ((CX, 92), (CX, LH - 92)): star8(l, x, y, 16, 5)
    for x, y in ((150, 86), (400, 86), (150, 614), (400, 614), (84, 172), (466, 172), (84, 528), (466, 528), (190, 110), (360, 110), (190, 590), (360, 590)): l.up(_disc(x, y, 2.6), 6, 2.6, GOLD, metal=True)
    l.bronze(); return l.out()


def glass():
    l = Lid(wood(((.46, .28, .14), (.24, .13, .06)), 23)); l.rope(12, 30, height=13, pitch=14)
    n = 7; x0, x1 = 48, LW - 48; w = (x1 - x0) / n             # кожа с фестонами сверху и снизу, как у поля доски
    pts = [(x0 + w * (k + t), 66 - 16 * math.sin(math.pi * t) ** .6) for k in range(n) for t in np.linspace(0, 1, 14)]
    f = poly(pts + [(x, LH - y) for x, y in pts[::-1]])
    grain = vnoise(H, W, H / 5, W / 5, 5) * .6 + vnoise(H, W, H / 11, W / 11, 6) * .4
    lea = np.array((.055, .058, .070)) * (.8 + .4 * grain)[..., None]
    l.sink(f, 15, lea, 0, .42); inn = edt(f)
    l.h += f * (np.clip(inn / 16, 0, 1) ** .5 * 7 + (grain - .5) * 1.6); l.g += f * np.clip(inn / 16, 0, 1) ** .5 * 7      # кожа натянута подушкой
    along = np.where((yy < 90) | (yy > LH - 90), xx, yy); st = np.clip(1.6 - np.abs(inn - 13), 0, 1) * (((along / 9) % 1) < .64) * f
    l.h -= np.exp(-((inn - 13) / 2.4) ** 2) * f * 4; l.h += st * 3.5; l.alb = put(l.alb, st, np.array((.78, .74, .66)) * np.ones((H, W, 3)))
    # кованый лимб и роза: у каждого луча хребет
    l.up(l.ring(186, 194), 11, 4, STEEL, metal=True); l.up(l.ring(160, 166), 9, 3, STEEL, metal=True)
    tick = lambda r0, r1, m, skip: [[(CX + r * math.cos(math.radians(a)), CY + r * math.sin(math.radians(a))) for r in (r0, r1)] for a in range(0, 360, m) if a % skip]
    l.up(lines(tick(169, 183, 15, 45), 3), 7, 1.5, STEEL, metal=True); l.up(lines(tick(175, 183, 5, 15), 1.6), 5, .8, STEEL, metal=True)
    dark = STEEL * .62
    star8(l, CX, CY, 124, 42, dark, 8, -67.5, 14); star8(l, CX, CY, 178, 44, STEEL * .86, 4, -45, 22, lift=4); star8(l, CX, CY, 218, 40, STEEL, 4, -90, 30, lift=9)
    l.up(_disc(CX, CY, 13), 12, 13, STEEL, metal=True, lift=34)
    for x, y, *_ in corners(94, 112): star8(l, x, y, 20, 6, STEEL, 4, -90, 13)
    return l.out('steel')


def yerevan():
    l = Lid(wood(((.74, .50, .24), (.40, .22, .07)), 25, .9), .4)
    band = l.frame(24, 34, 10); l.sink(band, 13); l.h += band * weave(xx - CX, yy - CY, 13, .27, 45) * 11
    l.sink(rrect(66, 66, LW - 66, LH - 66, 4), 15, None, 3.4)
    k = 5.0; hl = khachkar(sc=k).result(); nh, nw = hl.shape   # хачкар во всю крышку
    y0, x0 = int(round((CY + 14) * S - nh / 2)), int(round(CX * S - nw / 2)); ys, xs = max(0, -y0), max(0, -x0)
    hl = hl[ys:, xs:]; y0, x0 = max(0, y0), max(0, x0); hl = hl[:H - y0, :W - x0]
    big = np.zeros((H, W)); big[y0:y0 + hl.shape[0], x0:x0 + hl.shape[1]] = hl
    m = np.clip(big / 4, 0, 1) if big.min() > -1 else np.clip((ndi.binary_fill_holes(big > 2)).astype(float), 0, 1)
    l.h = l.h * (1 - m) + (l.g + big * 2.9) * m
    return l.out()


def pomegranate():
    l = Lid(wood(rr.WOOD_TONE['pomegranate'], 31)); light = maple(); red = wood(((.68, .13, .09), (.46, .07, .05)), 14, .5)
    red_d = wood(((.42, .07, .05), (.26, .035, .03)), 15, .5); red_l = wood(((.80, .20, .13), (.58, .10, .07)), 16, .5)
    # рама: в жёлобе — ветка с парными листьями и гранатовыми зёрнами
    l.sink(l.frame(24, 44, 10), 14, None, 2.4, step=7); lv, rb, seeds = [], [], []
    def run(p, q, n):
        a = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
        for i in range(n):
            t = (i + .5) / n; x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            for s_ in (-1, 1): lv.append(leaf(x, y, 25, 5.4, a + s_ * 40)); rb.append(rib(x, y, 25, a + s_ * 40))
            seeds.append((x - 10 * math.cos(math.radians(a)), y - 10 * math.sin(math.radians(a))))
    a, b, c, d = 46, LW - 46, 46, LH - 46
    run((a + 24, c), (b - 20, c), 10); run((b, c + 24), (b, d - 20), 14); run((b - 24, d), (a + 20, d), 10); run((a, d - 24), (a, c + 20), 14)
    l.up(l.frame(44.5, 3, 12), 6, 1.5, light); l.up(polys(lv), 12, 4.5, light); l.cut(lines(rb, 1), 4)
    l.up(np.maximum.reduce([_disc(x, y, 5) for x, y in seeds]), 13, 5, red, gloss=.9)
    for x, y, *_ in corners(46, 46): l.up(_disc(x, y, 11), 17, 11, red, gloss=.9); l.cut(np.maximum.reduce([_disc(x, y, 3)]), 3)
    l.sink(rrect(74, 74, LW - 74, LH - 74, 6), 16, None, 3.8)
    # плод и две ветки
    cy, R = CY + 14, 132; lv, ribs, stems = [], [], []
    for sg in (-1, 1):
        arc = [(CX + sg * 172 * math.sin(t), cy + 12 + 176 * math.cos(t)) for t in np.linspace(-.12, 1.75, 40)]; stems.append(arc)
        for i in range(6, 39, 5):
            (x, y), (u, v) = arc[i], arc[i + 1]; g = math.degrees(math.atan2(v - y, u - x))
            for sd in (-1, 1):
                L_ = 36 if sd * sg > 0 else 46; lv.append(leaf(x, y, L_, L_ * .23, g + sd * 40)); ribs.append(rib(x, y, L_, g + sd * 40))
        (x, y), (u, v) = arc[-2], arc[-1]; g = math.degrees(math.atan2(v - y, u - x)); lv.append(leaf(u, v, 44, 10, g)); ribs.append(rib(u, v, 44, g))
    l.up(lines(stems, 5), 9, 2.5, light); l.up(polys(lv), 16, 8, light); l.cut(lines(ribs, 1.3), 5)
    th = np.linspace(0, 2 * math.pi, 140); prof = lambda t: R * (1 + .022 * math.cos(5 * t + .4)) * (1 - .05 * max(0, math.sin(t)))
    fruit = poly([(CX + prof(t) * 1.03 * math.cos(t), cy + prof(t) * math.sin(t)) for t in th]); top = cy - R + 6
    for a0, L_, w_ in ((-46, 46, 15), (46, 46, 15), (-23, 55, 15), (23, 55, 15), (0, 60, 16)):
        x = CX - 26 + (a0 + 46) / 92 * 52; l.up(poly([(x - w_, top + 10), (x + w_, top + 10), (CX + a0 * .95, top - L_ + abs(a0) * .25)]), 22, 9, red, ridge=True, lift=6)
    dome = np.sqrt(np.clip(1 - ((xx - CX) / (R * 1.07)) ** 2 - ((yy - cy) / (R * 1.05)) ** 2, 0, 1))
    u = (xx - CX) / (R * 1.03 * np.sqrt(np.clip(1 - ((yy - cy) / (R * 1.02)) ** 2, 1e-4, 1))); g = np.arcsin(np.clip(u, -1, 1)) / math.pi * 9 + .5
    fr = np.abs(g - np.round(g)); gore = np.sqrt(np.clip(1 - (1 - np.clip(fr / .5, 0, 1)) ** 2, 0, 1))           # дольки: между ними ложбины
    base = l.g + 4 + dome * 58 + gore * 7 * np.clip(dome * 2, 0, 1)
    l.h = l.h * (1 - fruit) + base * fruit; odd = ndi.gaussian_filter((np.floor(g) % 2 == 1).astype(float), .7)[..., None]
    l.alb = put(l.alb, fruit, red * (1 - odd * .6) + red_l * odd * .6); l.gloss = l.gloss * (1 - fruit) + .75 * fruit
    # разлом с зёрнами
    o_ = lambda k: [(CX + 32 + k * 44 * math.cos(t) * (1 + .10 * math.cos(3 * t)), cy + 16 + k * 66 * math.sin(t) * (1 + .07 * math.sin(4 * t))) for t in th]
    lip = poly(o_(1.16)); cut = poly(o_(1)); smooth = l.g + 4 + dome * 58
    l.h = l.h * (1 - lip) + (smooth + 9 * np.sqrt(np.clip(edt(lip) / 5, 0, 1))) * lip; l.alb = put(l.alb, lip, red_d)
    l.h = l.h * (1 - cut) + (smooth - 9) * cut; l.alb = put(l.alb, cut, light); inner = edt(cut)
    zr = np.zeros((H, W)); zh = np.zeros((H, W)); rng = np.random.default_rng(3)
    for j in range(-6, 7):
        for i in range(-5, 6):
            x, y = CX + 32 + (i + (j % 2) * .5) * 13.4 + rng.uniform(-1, 1), cy + 16 + j * 11.6 + rng.uniform(-1, 1)
            if inner[int(y * S), int(x * S)] < 5.5: continue
            q = np.hypot(xx - x, (yy - y) * .9) / rng.uniform(5.8, 6.6); zr = np.maximum(zr, np.clip((1 - q) * 9, 0, 1)); zh = np.maximum(zh, np.sqrt(np.clip(1 - q ** 2, 0, 1)))
    l.h += zh * 15; l.alb = put(l.alb, zr, red_l * 1.05); l.gloss = np.maximum(l.gloss, zr)
    return l.out()


def sevan():
    l = Lid(wood(rr.WOOD_TONE['sevan'], 11)); light = maple(); blue = wood(((.17, .33, .54), (.07, .17, .32)), 13, .6); red = wood(((.70, .15, .10), (.48, .08, .06)), 14, .5)
    l.rope(20, 40, height=13, pitch=15); l.up(l.frame(47, 5, 7), 6, 2.5); l.sink(rrect(54, 54, LW - 54, LH - 54, 6), 16, blue, 3.8, .4)
    l.sink(circle(CX, CY, 206), 16, blue, 0, .4); l.up(l.ring(198, 205), 13, 3.5, light); l.rope_ring(172, 196, light, 58, 17)
    R = 170; disc = circle(CX, CY, R); sky = np.zeros((H, W)); l.sink(disc, 25, light, 0); cx, cy = CX, CY
    k = 1.7; P = lambda pts: [(cx + x * k, cy + y * k) for x, y in pts]
    rays = disc * (yy < cy + 30) * (.5 + .5 * np.cos(np.arctan2(yy - (cy - 88), xx - (cx + 78)) * 26)); l.h += rays * 2.6   # лучи солнца по небу
    l.up(_disc(cx + 78, cy - 88, 23), 15, 14, red, gloss=.7)
    far = np.array((.62, .60, .55)); hill = lambda pts, h_, t, lift: l.up(np.minimum(poly(P(pts)), disc), h_, 26, t, lift=lift)
    hill([(-105, -14), (-60, -38), (-20, -22), (30, -46), (105, -12), (105, 24), (-105, 24)], 12, light * far, 1)
    hill([(-105, 2), (-72, -12), (-30, 2), (20, -8), (62, -18), (105, 4), (105, 26), (-105, 26)], 11, light * far * .72, 5)
    walnut = wood(((.42, .26, .14), (.24, .14, .07)), 17); stone = wood(((.66, .44, .25), (.44, .27, .14)), 18)
    hill([(-78, 24), (-44, 6), (10, 1), (62, 12), (88, 24)], 14, walnut, 9)
    for x0, w_, h_, dh in ((-36, 34, 32, 30), (8, 27, 25, 25)):                                   # два храма: стены, барабан, гранёный шатёр
        box = lambda a, b, c_, d_: poly(P([(a, b), (c_, b), (c_, d_), (a, d_)]))
        l.up(box(x0, 6 - h_, x0 + w_, 8), 9, 3, stone, lift=26); m = x0 + w_ / 2
        l.up(poly(P([(x0 - 2, 6 - h_), (m, 6 - h_ - 9), (x0 + w_ + 2, 6 - h_)])), 9, 5, walnut, ridge=True, lift=29)
        dr = box(m - w_ * .24, 6 - h_ - 17, m + w_ * .24, 6 - h_ - 3); u = np.clip(1 - ((xx - cx - m * k) / (w_ * .25 * k)) ** 2, 0, 1) ** .5
        l.up(dr, 1, 1, stone, lift=30); l.h += dr * u * 11; cone = poly(P([(m - w_ * .32, 6 - h_ - 16), (m, 6 - h_ - 16 - dh), (m + w_ * .32, 6 - h_ - 16)]))
        l.up(cone, 1, 1, walnut, lift=31); wd = np.clip((yy - (cy + (6 - h_ - 16 - dh) * k)) / (dh * k), .05, 1) * w_ * .32 * k
        l.h += cone * np.clip(1 - np.abs(xx - cx - m * k) / wd, 0, 1) * 13
        l.up(lines([P([(m, 6 - h_ - 16 - dh - 7), (m, 6 - h_ - 16 - dh + 1)]), P([(m - 2.4, 6 - h_ - 16 - dh - 4.6), (m + 2.4, 6 - h_ - 16 - dh - 4.6)])], 2), 5, 1, walnut, lift=30)
        for wx in (.25, .75): l.cut(box(x0 + w_ * wx - 1.1, 6 - h_ * .72, x0 + w_ * wx + 1.1, 6 - h_ * .38), 10)
        l.cut(np.maximum(box(m - 2.6, -4, m + 2.6, 8), _disc(cx + m * k, cy - 4 * k, 2.6 * k)), 11)
    # вода: валы один за другим, гребни светлее
    wy = cy + 22 * k * .62; water = disc * (yy > wy + 3 * np.sin(xx / 16)); ph = (yy - wy - 3 * np.sin(xx / 16)) / 19 + .16 * np.sin(xx / 21 + yy / 40)
    f = ph % 1; crest = np.where(f < .3, np.sin(f / .3 * math.pi / 2), np.cos((f - .3) / .7 * math.pi / 2)) ; l.h = l.h * (1 - water) + (l.g + 7 + crest * 15) * water
    foam = np.clip((crest - .72) / .2, 0, 1)[..., None]; l.alb = put(l.alb, water, blue * 1.1 * (1 - foam) + light * foam)
    # бегущая волна сверху и снизу
    for y0, s_ in ((108, 1), (LH - 108, -1)):
        cr = []
        for q in range(9):
            x = 88 + q * 43.5; cr.append([(x - 20, y0 + s_ * 19), (x - 8, y0 + s_ * 16), (x, y0 + s_ * 7)] + [(x + 20 + r * math.cos(a), y0 - s_ * (4 + r * math.sin(a))) for a, r in zip(np.linspace(math.pi, -math.pi * 1.1, 34), np.linspace(17, 3.5, 34))])
        l.up(lines(cr, 6.2, aa=.4) * (1 - circle(CX, CY, 207)), 13, 3.1, light); l.up(lines([[(64, y0 + s_ * 21), (LW - 64, y0 + s_ * 21)]], 4.5) * (1 - circle(CX, CY, 207)), 9, 2.2, light)
    return l.out()


def flake(x, y, R, w, w2):
    a_, b_ = [], []
    for k in range(6):
        a = math.radians(90 + 60 * k); c, s_ = math.cos(a), math.sin(a); a_.append([(x, y), (x + c * R, y - s_ * R)])
        for t, L in ((.45, .32), (.72, .24)):
            for sg in (-1, 1): b_.append([(x + c * R * t, y - s_ * R * t), (x + c * R * t + math.cos(a + sg * .9) * R * L, y - s_ * R * t - math.sin(a + sg * .9) * R * L)])
    return np.maximum(lines(a_, w, aa=.4), lines(b_, w2, aa=.4))


def winter():
    l = Lid(wood(((.30, .18, .10), (.14, .08, .04)), 11)); silver = wood(((.80, .83, .87), (.62, .67, .74)), 12, .35); red = wood(((.74, .13, .09), (.50, .07, .05)), 14, .5)
    blue = wood(((.10, .19, .38), (.04, .09, .19)), 13, .6); l.rope(20, 42, height=15)
    l.up(l.frame(49, 5, 8), 7, 2.5); l.sink(rrect(56, 56, LW - 56, LH - 56, 7), 17, blue, 4.4, .4)
    l.sink(circle(CX, CY, 212), 17, blue, 0, .4); l.up(l.ring(205, 211), 11, 3, silver); l.up(l.ring(178, 184), 11, 3, silver)
    l.up(polys([leaf(CX + 187 * math.cos(a), CY + 187 * math.sin(a), 16, 7.2, math.degrees(a)) for a in np.linspace(0, 2 * math.pi, 30, endpoint=False)]), 15, 6, red, gloss=.95)
    R = 160; big = [[], [], []]
    for k in range(6):
        a = math.radians(90 + 60 * k); q = lambda t, b=0, L=0: (CX + math.cos(a) * R * t + math.cos(a + b) * R * L, CY - math.sin(a) * R * t - math.sin(a + b) * R * L)
        big[0].append([q(.10), q(.93)])
        for t, L in ((.34, .20), (.52, .30), (.71, .22)):
            for sg in (-1, 1):
                b = sg * math.radians(56); big[1].append([q(t), q(t, b, L)])
                if L > .2: e = q(t, b, L * .55); big[2].append([e, (e[0] + math.cos(a) * R * .09, e[1] - math.sin(a) * R * .09)])
    hexa = lambda r_: [(CX + r_ * math.cos(math.radians(30 + 60 * k)), CY - r_ * math.sin(math.radians(30 + 60 * k))) for k in range(7)]
    l.up(lines([hexa(68)], 4), 9, 2, silver); l.up(lines(big[2], 4.6, .4), 10, 2.3, silver); l.up(lines(big[1], 7, .4), 14, 3.5, silver); l.up(lines([hexa(40)], 6), 13, 3, silver); l.up(lines(big[0], 10, .4), 19, 5, silver)
    for k in range(6): a = math.radians(90 + 60 * k); l.up(poly(leaf(CX + math.cos(a) * R * .84, CY - math.sin(a) * R * .84, 30, 8, -math.degrees(a))), 20, 8, silver, ridge=True, lift=2)
    star8(l, CX, CY, 34, 13, silver, 6, -90, 28, metal=False); l.up(_disc(CX, CY, 7.5), 14, 7.5, red, lift=17, gloss=.95)
    for x, y, *_ in corners(98, 100): l.up(flake(x, y, 29, 5, 3.6), 12, 2.4, silver)
    for x, y in ((CX, 92), (CX, LH - 92)): l.up(flake(x, y, 20, 3.8, 2.8), 10, 1.9, silver)
    rng = np.random.default_rng(8); snow = np.zeros((H, W)); placed = []; busy = [(a, b) for a, b, *_ in corners(98, 100)] + [(CX, 92), (CX, LH - 92)]
    while len(placed) < 30:                                    # редкий снег — выпуклые бусинки
        x, y = rng.uniform(70, LW - 70), rng.uniform(70, LH - 70)
        if math.hypot(x - CX, y - CY) < 222 or min(math.hypot(x - a, y - b) for a, b in busy) < 38 or (placed and min(math.hypot(x - a, y - b) for a, b in placed) < 17): continue
        placed.append((x, y)); snow = np.maximum(snow, _disc(x, y, rng.choice((2, 2.7, 3.4))))
    l.up(snow, 8, 3, silver)
    return l.out()


LIDS = {'ararat': ararat, 'ararat-plain': lambda: ararat(False), 'night': night, 'glass': glass, 'yerevan': yerevan, 'pomegranate': pomegranate,
        'sevan': sevan, 'winter': winter, 'goldrev': goldrev, 'goldrev-plain': lambda: goldrev(False)}
fname = lambda n: {'ararat': 'lid', 'ararat-plain': 'lid-plain', 'goldrev-plain': 'goldrev-lid-plain'}.get(n, n + '-lid')

if __name__ == '__main__':
    if sys.argv[1] == 'save':
        for n in sys.argv[2:]:
            im = Image.open(os.path.join(ROOT, '.preview', f'blender-{fname(n)}.png')).convert('RGBA').resize((825, 1050), Image.LANCZOS)
            im.save(os.path.join(OUT, fname(n) + '.webp'), 'WEBP', quality=84, method=6); print('saved', fname(n))
        sys.exit()
    if sys.argv[1] == 'intro':                                # золотой аревахач заставки и победы: круг из крышки goldrev (рендер с SCALE=142)
        im = Image.open(os.path.join(ROOT, '.preview', 'blender-goldrev-lid.png')).convert('RGB'); k = im.width / LW; U = 181.33; N = 1024
        im = im.crop([int(v) for v in ((CX - U) * k, (CY - U) * k, (CX + U) * k, (CY + U) * k)]).resize((N, N), Image.LANCZOS)
        y, x = (np.mgrid[0:N, 0:N] + .5) / N * 2 * U - U; im.putalpha(Image.fromarray((np.clip((177.3 - np.hypot(x, y)) * N / (2 * U) + .5, 0, 1) * 255).astype(np.uint8)))
        im.save(os.path.join(OUT, 'intro-rev.webp'), quality=88, method=6); sys.exit(print('saved intro-rev'))
    for n in sys.argv[1:]:
        o = LIDS[n](); np.savez(os.path.join(ROOT, '.preview', f'layers-{fname(n)}.npz'), **o); print('layers', fname(n))
