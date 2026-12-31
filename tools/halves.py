# Общая конструкция раскрытых нард: ДВЕ отдельные коробки-половины по 550 единиц, каждая со своим бортом кругом,
# утопленным полем и лотками у внешнего борта; между ними щель от верхнего края до нижнего, через неё — петли.
# Сгиб ровно посередине (x = 550), поэтому доска в игре — те же две половины, что раскрываются в меню.
import os, sys, math
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(__file__))
import render_boards as rb
from render_boards import S, W, H, rrect

FOLD = 550; GAP = 2.6                                         # половина ширины щели
FIELDS = ((97, 523), (577, 1003))                             # поля по x (y 30…670)
CX = (310, 790)                                               # центры половин поля
TRAYS = ((15, 81), (1019, 1085))                              # лотки по x
WALL = 38                                                     # высота борта (в единицах карты высот)


def grid():
    yy, xx = np.mgrid[0:H, 0:W] / S
    return xx, yy


def two(r=16, wavy=None):
    """маска двух половин; wavy(x0, x1) — свой контур половины вместо прямого"""
    if wavy: a, b = (rb.poly(wavy(0, FOLD - GAP), aa=.8), rb.poly(wavy(FOLD + GAP, 1100), aa=.8))
    else: a, b = rrect(0, 0, FOLD - GAP, 700, r, aa=.8), rrect(FOLD + GAP, 0, 1100, 700, r, aa=.8)
    return a, b


def waves(amp):
    """волнистый резной край половины; сторона у щели прямая — половины сходятся вплотную"""
    def f(x0, x1):
        m = 7; left = x0 < FOLD - 100
        a, b = (x0 + m, x1) if left else (x0, x1 - m)
        t = np.linspace(0, 1, 90)
        wx = lambda q: amp * .55 * np.sin(q * 4 * math.pi) * np.sin(q * math.pi) ** .5
        wy = lambda q: amp * .3 * np.sin(q * 3 * math.pi) * np.sin(q * math.pi) ** .5
        X = a + (b - a) * t; Y = 10 + 680 * t
        top = [(x, 10 - wx(q)) for x, q in zip(X, t)]; bot = [(x, 690 + wx(q)) for x, q in zip(X, t)][::-1]
        if left: return top + bot + [(a - wy(q), y) for y, q in zip(Y, t)][::-1]
        return top + [(b + wy(q), y) for y, q in zip(Y, t)] + bot
    return f


def box(wavy=None, r=16, field_r=5, tray_r=30, depth=32, groove=3.0):
    """Силуэт и высоты: скруглённые борта каждой половины, глубокое поле, лотки.
    → dict(body, h, fields, trays, d — расстояние до края половины)"""
    xx, yy = grid()
    a, b = two(r, wavy)
    d = np.maximum(ndi.distance_transform_edt(a > .5), ndi.distance_transform_edt(b > .5)) / S
    h = WALL - 4.5 * (1 - np.clip(d / 9, 0, 1)) ** 2             # скруглённая кромка без обрыва: иначе углы горят белым бликом
    fields = np.maximum(rrect(FIELDS[0][0], 30, FIELDS[0][1], 670, field_r), rrect(FIELDS[1][0], 30, FIELDS[1][1], 670, field_r))
    # внутренняя кромка борта чуть снята — на ней живой блик
    df = ndi.distance_transform_edt(fields < .5) / S
    h -= groove * np.exp(-(df / 2.2) ** 2) * (fields < .5)
    h -= ndi.gaussian_filter(fields, .55 * S) * depth
    trays = np.zeros((H, W))
    for x0, x1 in TRAYS:
        for y0 in (40, 360): trays = np.maximum(trays, rrect(x0, y0, x1, y0 + 300, tray_r))
    dt = ndi.distance_transform_edt(trays > .5) / S
    h -= trays * 27 * (1 - np.exp(-dt / 7))
    return dict(body=np.maximum(a, b), h=h, fields=np.clip(fields, 0, 1), trays=trays, d=d, xx=xx, yy=yy)


def contact(fields, k=.55, w=8):
    """тень у стенок внутри поля (затемнение дерева): поле лежит на дне коробки"""
    di = ndi.distance_transform_edt(fields > .5) / S
    return 1 - k * np.exp(-di / w) * fields


def finish_alpha(body):
    """щель между половинами: сквозь неё не стол, а тень между бортами; у самых краёв щель раскрыта (видны скругления)"""
    slit = rrect(FOLD - GAP - 1, 5, FOLD + GAP + 1, 695, 2)
    return np.clip(np.maximum(body, slit * .92), 0, 1), slit * (1 - body)


def dump(name, alb, h, gloss, metal, body):
    alpha, slit = finish_alpha(body)
    slit = slit * (1 - np.clip(metal * 1.5, 0, 1)) * (np.abs(grid()[0] - FOLD) < 8)   # оси петель идут поверх щели
    alpha = np.maximum(alpha, np.clip(metal, 0, 1))
    alb = alb * (1 - slit[..., None]) + np.array((.012, .008, .006)) * slit[..., None]
    h = h * (1 - slit) - 6 * slit; gloss = gloss * (1 - slit); metal = metal * (1 - slit)
    p = os.path.join(os.path.dirname(__file__), '..', '.preview', f'layers-{name}.npz'); os.makedirs(os.path.dirname(p), exist_ok=True)
    np.savez(p, **{k: np.asarray(v, np.float32) for k, v in dict(h=h, alb=np.clip(alb, 0, 1), gloss=gloss, metal=metal, alpha=alpha).items()})
    print('saved layers', name)
