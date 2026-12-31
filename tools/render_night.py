# Доска «Ночь» — «Серебряная луна»: чёрный лак, пункты из чеканного серебра и одна луна под сгибом двух половин.
#   python3 tools/render_night.py  → .preview/layers-night.npz, дальше tools/blender_generic.py night и tools/save_board.py night. Крышка — night в render_lids.py
import math, os, sys
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import halves as hv
from render_boards import S, W, H, polys, ptX, is_top, put, fbm
from render_real import photo_wood, outline, hinge

xx, yy = hv.grid()


def flat(c): return np.ones((H, W, 3)) * np.array(c, float)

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

    def done(s, name, hy=(110, 590), silver=False):
        for y in hy:
            a0 = s.alb.copy()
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


# ---------- «Серебряная луна»: одна серебряная луна на обе половины, щель проходит через её середину ----------
def night():
    B = Board(((.075, .07, .075), (.035, .033, .038)), ((.055, .058, .075), (.022, .024, .036)))
    f = B.f; r = np.hypot(xx - 550, yy - 350)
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
    # луна — только на полях: борта у щели остаются чистыми, будто она лежит под ними; моря — чернение, кратеры — чеканка
    m = np.clip((104 - r) * S + .5, 0, 1) * f
    sea = np.clip((fbm(H, W, 7, 11, 40, 4) - .49) * 5, 0, 1)
    moon = flat((.86, .85, .81)) * (1 - .42 * sea)[..., None] * (.88 + .2 * fbm(H, W, 60, 90, 41, 3))[..., None]
    rng = np.random.default_rng(5); cr = np.zeros((H, W))
    for _ in range(46):
        q, R = rng.uniform(0, 2 * math.pi), 98 * math.sqrt(rng.random()); cx, cy, cr_ = 550 + R * math.cos(q), 350 + R * math.sin(q), rng.choice((2.5, 3.5, 5, 8), p=(.4, .3, .2, .1))
        d = np.hypot(xx - cx, yy - cy) / cr_; cr += np.where(d < 1.5, np.exp(-((d - 1) / .22) ** 2) * 1.5 - np.clip(1 - d, 0, 1) * 1.6, 0) * min(1, cr_ / 5)
    B.alb = put(B.alb, m, moon * (1 + .10 * np.clip(cr, -1, 1))[..., None]); B.metal = np.maximum(B.metal * (1 - m), m)
    B.h += m * (1.2 + cr * .9 + (ham - .5) * 1.6); B.gloss = B.gloss * (1 - m) + m * .55
    ring = np.clip(1.8 - np.abs(r - 109) * S, 0, 1) * f; B.alb = put(B.alb, ring, sil); B.metal = np.maximum(B.metal, ring)
    B.done('night', (105, 595), silver=True)



if __name__ == '__main__': night()
