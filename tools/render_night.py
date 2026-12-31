# Доска «Ночь»: варианты нового рисунка (слои для tools/blender_generic.py).
#   python3 tools/render_night.py obsidian|moon|carved|leather  → .preview/layers-night-<вариант>.npz
import math, os, sys
import numpy as np
from PIL import ImageDraw
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import halves as hv
from render_boards import S, W, H, canvas, to_arr, P, poly, polys, rrect, circle, lines, ptX, is_top, put, fbm, vnoise, star_poly, spiral, bez
from render_real import photo_wood, outline, hinge

BRASS = np.array((.93, .70, .34)); SILVER = np.array((.80, .82, .86))
xx, yy = hv.grid()


def flat(c): return np.ones((H, W, 3)) * np.array(c, float)
def disk(d, x, y, r, f=255): d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=f)
def discs(pts, aa=.5):
    im = canvas(); d = ImageDraw.Draw(im)
    for x, y, r in pts: disk(d, x, y, r)
    return to_arr(im, aa)


def nacre(seed, base=(.66, .665, .66)):
    """перламутр: светлый, с плавными розово-зелёными переливами и тонкими слоями"""
    a = fbm(H, W, 14, 22, seed, 3); b = fbm(H, W, 11, 17, seed + 5, 3)
    ph = a * 9 + .35 * np.sin(yy / 3.1 + b * 12)
    c = np.stack([.5 + .5 * np.cos(ph), .5 + .5 * np.cos(ph + 2.2), .5 + .5 * np.cos(ph + 4.1)], -1)
    return np.clip(np.array(base) * (.90 + .14 * c) * (.93 + .14 * b[..., None]), 0, 1)


class Board:
    def __init__(s, frame, field, **kw):
        s.b = hv.box(**kw); s.h = s.b['h']; s.f = s.b['fields']
        fr = photo_wood(H, W, *frame, seed=61, vertical=True, contrast=.8)
        fl = photo_wood(H, W, *field, seed=63, vertical=True, contrast=.6)
        s.alb = put(fr, s.f, fl) * hv.contact(s.f, .5)[..., None]
        s.alb = s.alb * (1 - s.b['trays'][..., None] * .3)
        s.gloss = np.full((H, W), .85); s.metal = np.zeros((H, W))

    def inlay(s, m, tex, up=.6, burn=.75, w=.8, metal=0.0):
        """вставка: контур-прорезь, материал, чуть выше поля"""
        if burn: s.alb = s.alb * (1 - outline(m, w)[..., None] * burn)
        s.alb = put(s.alb, m, tex); s.h = s.h + m * up
        s.metal = np.maximum(s.metal * (1 - m), m * metal) if metal else s.metal * (1 - m)

    def brass(s, m, up=.9): s.inlay(m, flat(BRASS) * (.92 + .16 * fbm(H, W, 60, 60, 5, 2))[..., None], up, burn=.5, metal=1.0)

    def rim(s):
        """тонкая латунная нить по борту каждой половины"""
        for x0, x1 in ((0, hv.FOLD - hv.GAP), (hv.FOLD + hv.GAP, 1100)):
            m = np.clip(rrect(x0 + 8, 8, x1 - 8, 692, 10, .4) - rrect(x0 + 9.6, 9.6, x1 - 9.6, 690.4, 9, .4), 0, 1)
            s.alb = put(s.alb, m, flat(BRASS)); s.metal = np.maximum(s.metal, m)

    def done(s, name, hy=(110, 590), silver=False):
        for y in hy:
            m0, a0 = s.metal.copy(), s.alb.copy()
            s.alb, s.h, s.metal = hinge(s.alb, s.h, s.metal, 550, y, .76, hv.WALL, (.50, .37, .19))
            if silver:                                        # те же литые петли, но серебряные
                w = (np.abs(s.alb - a0).sum(-1) > .002)[..., None]; s.alb = np.where(w, s.alb.mean(-1, keepdims=True) * np.array((1.75, 1.78, 1.84)), s.alb)
        hv.dump(name, s.alb, s.h, s.gloss, s.metal, s.b['body'])


def tri(x, top, tip=248, half=27, base=33):
    """классический длинный пункт-клинок с чуть вогнутыми боками"""
    y = (lambda v: v) if top else (lambda v: 700 - v)
    side = [(half * (1 - t) ** 1.12, base + (tip - base) * t) for t in np.linspace(0, 1, 30)]
    return [(x - u, y(v)) for u, v in side] + [(x + u, y(v)) for u, v in side[::-1]]


def split(shape):
    """пункты через один: (первые, вторые)"""
    A, C = [], []
    for i in range(24): (A if (i + (i >= 12)) % 2 else C).append(shape(ptX(i), is_top(i)))
    return A, C


def ridge(half=27):
    """двускатный гребень по оси каждого пункта, 0…1"""
    f = np.zeros((H, W))
    for i in range(24): u = np.abs(xx - ptX(i)); f = np.where(u < half, 1 - u / half, f)
    return f


# ---------- «Обсидиан и туф»: камни Армении ----------
def night_obsidian():
    B = Board(((.13, .08, .05), (.05, .03, .02)), ((.03, .03, .03), (.02, .02, .02)))
    f = B.f; con = hv.contact(f, .5)[..., None]
    # обсидиан: чёрное вулканическое стекло с застывшими струями — бурыми и дымчатыми
    w1, w2 = fbm(H, W, 3, 4, 11, 4), fbm(H, W, 5, 3, 12, 4)
    fl = yy / 95 + xx / 260 + w1 * 7 + w2 * 3
    band = np.clip(np.sin(fl * 2.6) * .5 + .5, 0, 1) ** 3 * np.clip(fbm(H, W, 4, 5, 14, 3) * 3 - .85, 0, 1)
    fine = np.clip(np.sin(fl * 21 + w2 * 9) * .5 + .5, 0, 1) ** 3
    obs = flat((.016, .016, .02)) + band[..., None] * np.array((.25, .085, .04)) * (.35 + .9 * fine[..., None]) + (fine * .012)[..., None] * np.array((1, 1.05, 1.25))
    smoke = np.clip(fbm(H, W, 3, 5, 31, 4) - .5, 0, 1)[..., None]; obs = obs + smoke * np.array((.05, .055, .07))
    B.alb = put(B.alb, f, np.clip(obs, 0, 1) * con); B.gloss = B.gloss * (1 - f) + f * 1.0
    # туф: матовый, розово-терракотовый, с порами; второй камень — дымчатый базальт, отполированный
    por = np.clip(vnoise(H, W, 260, 410, 21) - .70, 0, 1) * 3 + np.clip(vnoise(H, W, 120, 190, 22) - .78, 0, 1) * 3
    tuf = flat((.36, .185, .15)) * (.80 + .34 * fbm(H, W, 16, 26, 23, 5))[..., None] * (1 - .45 * np.clip(por, 0, 1))[..., None]
    bas = flat((.30, .30, .31)) * (.78 + .36 * fbm(H, W, 90, 140, 24, 4))[..., None] * (1 - .35 * np.clip(vnoise(H, W, 300, 470, 25) - .68, 0, 1) * 3)[..., None]
    A, C = split(tri); a, c = polys(A), polys(C)
    B.brass(np.clip(ndi.grey_dilation(np.maximum(a, c), size=6), 0, 1) * f, .8)
    B.inlay(a, tuf, .8, 0); B.h -= a * por * 1.3; B.gloss = B.gloss * (1 - a) + a * .12
    B.inlay(c, bas, .8, 0); B.gloss = B.gloss * (1 - c) + c * .75
    fr = np.zeros((H, W))
    for x0, x1 in hv.FIELDS: fr = np.maximum(fr, np.clip(rrect(x0, 30, x1, 670, 5, .4) - rrect(x0 + 2, 32, x1 - 2, 668, 4, .4), 0, 1))
    B.brass(fr); B.done('night-obsidian')


# ---------- «Полная луна»: одна серебряная луна на обе половины, щель проходит ровно через неё ----------
def night_moon():
    B = Board(((.075, .07, .075), (.035, .033, .038)), ((.055, .058, .075), (.022, .024, .036)))
    f = B.f; body = B.b['body']; r = np.hypot(xx - 550, yy - 350)
    ham = fbm(H, W, 95, 150, 7, 2)                            # следы чеканки
    sil = flat((.78, .79, .81)) * (.90 + .16 * fbm(H, W, 50, 80, 8, 3))[..., None]
    arcs = np.zeros((H, W))                                    # лунная дорожка: тонкие кольца расходятся по обеим половинам и редеют
    for k, R in enumerate(np.cumsum(np.linspace(13, 34, 14)) + 118):
        arcs = np.maximum(arcs, np.clip(1.6 - np.abs(r - R) * S / (.85 + .02 * k), 0, 1) * max(.12, .8 - k * .055))
    arcs = arcs * f
    A, C = split(lambda x, t: tri(x, t, 236, 26)); a, c = polys(A), polys(C)
    keep = 1 - np.clip(ndi.grey_dilation(np.maximum(a, c), size=9), 0, 1)
    B.alb = put(B.alb, arcs * keep, sil); B.metal = np.maximum(B.metal, arcs * keep * .9)
    # пункты: чеканное серебро и чернёное серебро с тонким светлым краем
    g = ridge(26)
    B.inlay(np.maximum(a, c), sil, .8, .8, metal=1.0)
    inner = polys(split(lambda x, t: tri(x, t, 222, 22.6, 37))[1])
    B.alb = put(B.alb, inner, flat((.115, .12, .145)) * (.8 + .4 * fbm(H, W, 60, 90, 9, 3))[..., None]); B.h -= inner * 1.2
    B.h += a * (g * 2.6 + (ham - .5) * 1.9) + inner * g * 1.2
    # луна: диск через борта и щель; моря — чернение, кратеры — чеканка
    m = np.clip((104 - r) * S + .5, 0, 1) * body
    sea = np.clip((fbm(H, W, 7, 11, 40, 4) - .49) * 5, 0, 1)
    moon = flat((.86, .85, .81)) * (1 - .42 * sea)[..., None] * (.88 + .2 * fbm(H, W, 60, 90, 41, 3))[..., None]
    rng = np.random.default_rng(5); cr = np.zeros((H, W))
    for _ in range(46):
        q, R = rng.uniform(0, 2 * math.pi), 98 * math.sqrt(rng.random()); cx, cy, cr_ = 550 + R * math.cos(q), 350 + R * math.sin(q), rng.choice((2.5, 3.5, 5, 8), p=(.4, .3, .2, .1))
        d = np.hypot(xx - cx, yy - cy) / cr_; cr += np.where(d < 1.5, np.exp(-((d - 1) / .22) ** 2) * 1.5 - np.clip(1 - d, 0, 1) * 1.6, 0) * min(1, cr_ / 5)
    B.alb = put(B.alb, m, moon * (1 + .10 * np.clip(cr, -1, 1))[..., None]); B.metal = np.maximum(B.metal * (1 - m), m)
    B.h += m * (1.2 + cr * .9 + (ham - .5) * 1.6); B.gloss = B.gloss * (1 - m) + m * .55
    ring = np.clip(1.8 - np.abs(r - 109) * S, 0, 1) * body; B.alb = put(B.alb, ring, sil); B.metal = np.maximum(B.metal, ring)
    B.done('night-moon', (105, 595), silver=True)


# ---------- «Чёрная резьба»: доска целиком вырезана из морёного дуба, по гребням — потёртая позолота ----------
def night_carved():
    B = Board(((.12, .085, .06), (.045, .03, .022)), ((.115, .08, .056), (.04, .028, .02)))
    from scipy.spatial import cKDTree
    from render_boards import weave
    f = B.f; rng = np.random.default_rng(3); B.gloss = B.gloss * (1 - f) + f * .38
    # фон выбран стамеской: лунки вразнобой
    st = 10; gx, gy = np.meshgrid(np.arange(0, 1101, st), np.arange(0, 701, st * 1.3)); pts = np.stack([gx.ravel(), gy.ravel()], 1) + rng.uniform(-.42, .42, (gx.size, 2)) * st
    d, _ = cKDTree(pts * (1, .77)).query(np.stack([xx.ravel(), yy.ravel()], 1) * (1, .77)); sc = np.clip(d.reshape(H, W) / (st * .75), 0, 1) ** 2
    edt = lambda m: ndi.distance_transform_edt(m > .5) / S
    B.h += f * (sc * 2.2 - 4) * np.clip(edt(f) / 3, 0, 1); B.alb = B.alb * (1 - f * (1 - sc) * .32)[..., None]
    gold = flat(BRASS * (1.0, .97, .92)) * (.85 + .3 * fbm(H, W, 40, 60, 5, 3))[..., None]
    wear = np.clip(fbm(H, W, 30, 45, 17, 4) * 2 + .35, .80, 1)     # позолота местами стёрта
    pol = photo_wood(H, W, (.20, .13, .085), (.075, .046, .03), seed=66, vertical=True, contrast=.7)
    def up(m, height, rnd, tex=pol, sharp=False):
        t = np.clip(edt(m) / rnd, 0, 1); p = t if sharp else np.sqrt(1 - (1 - t) ** 2)
        base = ndi.gaussian_filter(B.h, 6 * S); B.h = B.h * (1 - m) + m * (base + p * height + 3)      # форма гладкая: следы стамески только на фоне
        B.gloss = B.gloss * (1 - m) + m * .7; B.alb = put(B.alb * (1 - outline(m, 1.6)[..., None] * .55), m, tex)
    def gild(m, k=1.0):
        w = m * wear * k; B.alb = put(B.alb, w, gold); B.metal = np.maximum(B.metal, w)
    A, C = split(lambda x, t: tri(x, t, 240, 28)); a, c = polys(A), polys(C); g = ridge(28)
    up(np.maximum(a, c), 11, 11, sharp=True)
    # через один: гранёный клинок с золотой кромкой и клинок, покрытый золотом по граням
    edge_a = np.clip(a - polys(split(lambda x, t: tri(x, t, 226, 24.4, 36))[0]), 0, 1); gild(edge_a, 1.2)
    inn = polys(split(lambda x, t: tri(x, t, 226, 24.4, 36))[1]); gild(inn, 1.25)
    # медальон: плетёное кольцо и двенадцатилепестковая розетка, врезанные в то же дерево
    for cx in hv.CX:
        r = np.hypot(xx - cx, yy - 350); q = np.arctan2(yy - 350, xx - cx)
        ring = lambda r0, r1: np.clip((r1 - r) * S + .5, 0, 1) * np.clip((r - r0) * S + .5, 0, 1)
        up(ring(91, 95), 6, 2); gild(ring(91, 95), 1.3); up(ring(66, 69.5), 6, 1.8); gild(ring(66, 69.5), 1.3)
        wv = weave(q / (2 * math.pi) * 36 * 9.0, r - 80.5, 9.0 * .7071, .30) * ring(70.5, 90)
        B.h += wv * 5; B.alb = put(B.alb, ring(70.5, 90) * np.clip(wv * 1.6, 0, 1) * .9, pol)
        for n, R0, R1, hw, off, hh in ((12, 30, 63, 8.2, 0, 8), (12, 12, 44, 5.6, .5, 11)):
            ph = ((q / (2 * math.pi) * n + off) % 1 - .5) / n * 2 * math.pi; t = np.clip((r - R0) / (R1 - R0), 0, 1)
            half = hw * np.sin(math.pi * np.clip(t, 0, 1) ** .75); u = r * np.sin(ph)
            m = np.clip((half - np.abs(u)) * S, 0, 1) * (r > R0) * (r < R1); p = np.sqrt(np.clip(1 - (u / np.maximum(half, .1)) ** 2, 0, 1)) * m
            B.h = B.h + p * hh; B.alb = put(B.alb * (1 - outline(m, 1.2)[..., None] * .5), m, pol); gild(m * (np.abs(u) < 1.0), 1.4)
        b = np.clip((9 - r) * S + .5, 0, 1); B.h += b * np.sqrt(np.clip(1 - (r / 9) ** 2, 0, 1)) * 14; B.alb = put(B.alb, b, gold); B.metal = np.maximum(B.metal, b)
    B.done('night-carved')


# ---------- «Клубная кожа»: тиснёная кожа в ореховом корпусе, пункты вшиты ниткой ----------
def night_leather():
    B = Board(((.34, .19, .10), (.15, .08, .045)), ((.03, .03, .03), (.02, .02, .02)))
    f = B.f
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(8); st = 3.4; gx, gy = np.meshgrid(np.arange(0, 1101, st), np.arange(0, 701, st)); pts = np.stack([gx.ravel(), gy.ravel()], 1) + rng.uniform(-.5, .5, (gx.size, 2)) * st
    d, _ = cKDTree(pts).query(np.stack([xx.ravel(), yy.ravel()], 1), k=2); grain = np.clip((d[:, 1] - d[:, 0]).reshape(H, W) / 1.5, 0, 1)   # зерно кожи
    def hide(c, seed): return flat(c) * (.80 + .36 * fbm(H, W, 5, 8, seed, 4))[..., None] * (.72 + .28 * grain)[..., None]
    con = hv.contact(f, .5)[..., None]
    B.alb = put(B.alb, f, hide((.040, .062, .085), 3) * con); B.gloss = B.gloss * (1 - f) + f * .42; B.h += f * grain * .8
    A, C = split(lambda x, t: tri(x, t, 246, 28.5)); a, c = polys(A), polys(C); both = np.maximum(a, c)
    B.alb = B.alb * (1 - np.clip(ndi.gaussian_filter(ndi.grey_dilation(both, size=7), 3) - both, 0, 1)[..., None] * .7)
    B.alb = put(B.alb, a, hide((.47, .235, .095), 5)); B.alb = put(B.alb, c, hide((.62, .53, .40), 6))
    t = np.clip(ndi.distance_transform_edt(both > .5) / S / 4.5, 0, 1); B.h += both * np.sqrt(1 - (1 - t) ** 2) * 4.5   # кожа чуть пухлая, к шву стянута
    # строчка: стежки вдоль боков пунктов и по краю поля
    seg = []
    def stitch(p, q, L=5.2, gap=3.0):
        D = math.hypot(q[0] - p[0], q[1] - p[1]); n = int(D // (L + gap)); ux, uy = (q[0] - p[0]) / D, (q[1] - p[1]) / D
        for k in range(n): s0 = k * (L + gap) + gap / 2; seg.append([(p[0] + ux * s0, p[1] + uy * s0), (p[0] + ux * (s0 + L), p[1] + uy * (s0 + L))])
    for i in range(24):
        x, tp = ptX(i), is_top(i); y = (lambda v: v) if tp else (lambda v: 700 - v)
        for sg in (-1, 1): stitch((x + sg * 23.5, y(38)), (x + sg * 2.6, y(218)))
    for cx in hv.CX:                                           # в центре — слепое тиснение: восьмилучевая звезда и два кольца, прошитые по кругу
        r = np.hypot(xx - cx, yy - 350)
        for R in (88, 80): B.h -= np.clip(1.5 - np.abs(r - R), 0, 1) * 3.2; B.alb = B.alb * (1 - np.clip(1.5 - np.abs(r - R), 0, 1)[..., None] * .5)
        sm = poly(star_poly(cx, 350, 74, 24, 8), .5); q = np.arctan2(yy - 350, xx - cx); fac = np.abs(((q + math.pi / 2) / (math.pi / 4) + .5) % 1 - .5) * 2
        B.h += sm * (3.5 * (1 - fac) - 1.5); B.alb = B.alb * (1 - outline(sm, 1.4)[..., None] * .6); B.alb = put(B.alb, sm, hide((.070, .100, .130), 3))
        n = 78
        for k in range(n): p0, p1 = 2 * math.pi * k / n, 2 * math.pi * (k + .6) / n; seg.append([(cx + 94 * math.cos(p0), 350 + 94 * math.sin(p0)), (cx + 94 * math.cos(p1), 350 + 94 * math.sin(p1))])
    th = lines(seg, 1.7, .45); dt = np.clip(ndi.gaussian_filter(th, 2.0) * 1.5, 0, 1)
    B.h -= dt * 2.4; B.alb = B.alb * (1 - dt[..., None] * .35); B.alb = put(B.alb, th, flat((.80, .66, .42))); B.h += th * 3.6; B.gloss = B.gloss * (1 - th) + th * .3
    B.done('night-leather')


if __name__ == '__main__':
    for n in sys.argv[1:] or ('obsidian', 'moon', 'carved', 'leather'): globals()['night_' + n]()
