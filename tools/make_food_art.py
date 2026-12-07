"""Draws an original flat-style illustration (SVG) for every dish in foods_data.py.

Run from the project folder:   python tools/make_food_art.py
Output: static/img/food/<slug>.svg   (400 x 300, top-down "plate" view)

Real photos are optional: put <slug>.jpg (or .webp / .png) in static/img/food/photos/ and the
website shows the photo instead of the illustration automatically.
"""
import math, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from foods_data import FOODS  # noqa: E402

SLOT = {'c': (200, 150), 'l': (142, 150), 'r': (258, 150), 't': (200, 98), 'b': (200, 202),
        'tl': (150, 104), 'tr': (250, 104), 'bl': (150, 198), 'br': (250, 198)}


def f1(x): return f'{x:.1f}'


def shadow(cx, cy, rx, ry, op=.16):
    return f'<ellipse cx="{f1(cx + 3)}" cy="{f1(cy + 7)}" rx="{f1(rx)}" ry="{f1(ry)}" fill="#1b2559" opacity="{op}"/>'


def circ(cx, cy, r, fill, stroke=None, sw=2, op=None):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    o = f' opacity="{op}"' if op is not None else ''
    return f'<circle cx="{f1(cx)}" cy="{f1(cy)}" r="{f1(r)}" fill="{fill}"{s}{o}/>'


def ell(cx, cy, rx, ry, fill, rot=0, stroke=None, sw=1.5, op=None):
    s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ''
    o = f' opacity="{op}"' if op is not None else ''
    return (f'<ellipse cx="{f1(cx)}" cy="{f1(cy)}" rx="{f1(rx)}" ry="{f1(ry)}" fill="{fill}"'
            f' transform="rotate({f1(rot)} {f1(cx)} {f1(cy)})"{s}{o}/>')


def scatter(r, cx, cy, radius, n):
    pts = []
    for _ in range(n):
        a = r.random() * math.tau
        d = math.sqrt(r.random()) * radius
        pts.append((cx + math.cos(a) * d, cy + math.sin(a) * d))
    return pts


# ----------------------------------------------------------------- components (top-down)
def c_bowl(r, cx, cy, s, liquid='#d9a441', top=None, size=36):
    R = size * s
    o = shadow(cx, cy, R, R * .96)
    o += circ(cx, cy, R, '#d6dbe5', '#a9b2c2')
    o += circ(cx, cy, R * .83, liquid)
    o += circ(cx, cy, R * .83, 'none', '#ffffff', 3, .25)
    o += (f'<path d="M{f1(cx - R * .5)} {f1(cy - R * .22)} Q{f1(cx)} {f1(cy - R * .62)} {f1(cx + R * .5)} {f1(cy - R * .12)}"'
          ' stroke="#fff" stroke-opacity=".32" stroke-width="3" fill="none" stroke-linecap="round"/>')
    if top:
        for x, y in scatter(r, cx, cy, R * .55, 9):
            o += circ(x, y, 2 + r.random() * 2.2, top, op=.9)
    return o


def c_roti(r, cx, cy, s, n=1):
    o = ''
    for i in range(int(n)):
        x, y = cx + (i - (n - 1) / 2) * 9, cy - (i - (n - 1) / 2) * 7
        o += shadow(x, y, 34 * s, 33 * s, .14)
        o += circ(x, y, 34 * s, '#ebca8f', '#c9985a')
        o += circ(x, y, 27 * s, '#f1d6a3', op=.7)
        if i == n - 1:
            for px, py in scatter(r, x, y, 24 * s, 7):
                o += ell(px, py, 4.5 * s, 3 * s, '#b87a3d', r.random() * 180, op=.55)
    return o


def c_chilla(r, cx, cy, s, color='#dfc86e'):
    o = shadow(cx, cy, 36 * s, 34 * s, .14) + circ(cx, cy, 36 * s, color, '#b8963f')
    o += circ(cx, cy, 28 * s, '#ffffff', op=.12)
    for px, py in scatter(r, cx, cy, 28 * s, 10):
        o += circ(px, py, 2.4 * s, '#5f9b3c', op=.85)
    for px, py in scatter(r, cx, cy, 28 * s, 5):
        o += circ(px, py, 2.2 * s, '#d94b3a', op=.85)
    return o


def c_rice(r, cx, cy, s):
    R = 37 * s
    o = shadow(cx, cy, R, R * .95) + circ(cx, cy, R, '#fbfaf4', '#e2dccb')
    for px, py in scatter(r, cx, cy, R * .86, 26):
        o += ell(px, py, 4.2 * s, 1.6 * s, '#ffffff', r.random() * 180, '#e8e2d2', 1)
    return o


def c_salad(r, cx, cy, s):
    R = 38 * s
    o = shadow(cx, cy, R, R * .9, .12)
    for i, col in enumerate(['#4f9e4a', '#7cc06a', '#3d8a43', '#8fcf72', '#58a850', '#6fb85f'] * 2):
        a = i * 30 + r.random() * 12
        x, y = cx + math.cos(math.radians(a)) * R * .55, cy + math.sin(math.radians(a)) * R * .55
        o += ell(x, y, 16 * s, 8 * s, col, a, '#356f38', 1)
    for x, y in scatter(r, cx, cy, R * .6, 3):
        o += circ(x, y, 7 * s, '#e2493b', '#b52f27', 1.2) + circ(x - 2 * s, y - 2 * s, 2 * s, '#fff', op=.5)
    for x, y in scatter(r, cx, cy, R * .6, 2):
        o += circ(x, y, 8 * s, '#e5f2c4', '#9cc767', 1.5) + circ(x, y, 4 * s, '#cfe69f')
    o += circ(cx + 10 * s, cy - 8 * s, 6 * s, 'none', '#a24a8a', 2)
    return o


def c_eggs(r, cx, cy, s):
    o = ''
    for dx, dy in ((-17, 6), (18, -8)):
        x, y = cx + dx * s, cy + dy * s
        o += shadow(x, y, 17 * s, 23 * s, .14)
        o += ell(x, y, 17 * s, 23 * s, '#ffffff', 0, '#e2dbc6', 1.5)
        o += circ(x, y + 3 * s, 9 * s, '#f5b82e') + circ(x - 2.5 * s, y, 2.5 * s, '#fff', op=.5)
    return o


def c_omelette(r, cx, cy, s):
    o = shadow(cx, cy + 6, 44 * s, 32 * s)
    o += (f'<path d="M{f1(cx - 42 * s)} {f1(cy + 8 * s)} A{f1(42 * s)} {f1(36 * s)} 0 0 1 {f1(cx + 42 * s)} {f1(cy + 8 * s)}'
          f' Q{f1(cx)} {f1(cy + 24 * s)} {f1(cx - 42 * s)} {f1(cy + 8 * s)}Z" fill="#f7d34a" stroke="#dcae28" stroke-width="2"/>')
    o += f'<path d="M{f1(cx - 30 * s)} {f1(cy + 6 * s)} Q{f1(cx)} {f1(cy - 20 * s)} {f1(cx + 30 * s)} {f1(cy + 6 * s)}" stroke="#e9b92e" stroke-width="2" fill="none"/>'
    for i, (x, y) in enumerate(scatter(r, cx, cy, 24 * s, 9)):
        o += circ(x, y - 4 * s, 2.3 * s, '#4f9e4a' if i % 3 else '#d94b3a')
    return o


def c_cubes(r, cx, cy, s, color='#fff3c4', edge='#d9a64a'):
    o = ''
    pts = [(cx + math.cos(math.tau * i / 5 + .4) * 24 * s, cy + math.sin(math.tau * i / 5 + .4) * 22 * s) for i in range(5)]
    for x, y in pts + [(cx, cy)]:
        sz = 19 * s
        o += (f'<rect x="{f1(x - sz / 2)}" y="{f1(y - sz / 2)}" width="{f1(sz)}" height="{f1(sz)}" rx="{f1(4 * s)}" fill="{color}"'
              f' stroke="{edge}" stroke-width="2" transform="rotate({f1(r.random() * 60 - 30)} {f1(x)} {f1(y)})"/>')
    return o


def c_chicken(r, cx, cy, s):
    o = ''
    for dx, dy, rot in ((-8, -14, -25), (12, 16, 20)):
        x, y = cx + dx * s, cy + dy * s
        o += shadow(x, y, 26 * s, 17 * s, .15)
        o += ell(x + 12 * s, y + 5 * s, 9 * s, 3.4 * s, '#fffaf0', rot, '#d8cdb4', 1.5)
        o += ell(x, y, 25 * s, 16 * s, '#b9632b', rot, '#8f4519', 2)
        o += ell(x - 4 * s, y - 5 * s, 12 * s, 4.5 * s, '#e0904e', rot, op=.7)
    return o


def c_fish(r, cx, cy, s):
    o = shadow(cx, cy, 44 * s, 20 * s)
    o += f'<polygon points="{f1(cx + 32 * s)},{f1(cy)} {f1(cx + 56 * s)},{f1(cy - 15 * s)} {f1(cx + 56 * s)},{f1(cy + 15 * s)}" fill="#c98b4a" stroke="#9c6428" stroke-width="2"/>'
    o += ell(cx, cy, 40 * s, 18 * s, '#dca566', 0, '#9c6428', 2)
    for i in range(5):
        o += f'<path d="M{f1(cx - 20 * s + i * 11 * s)} {f1(cy - 11 * s)} Q{f1(cx - 14 * s + i * 11 * s)} {f1(cy)} {f1(cx - 20 * s + i * 11 * s)} {f1(cy + 11 * s)}" stroke="#9c6428" stroke-width="2" fill="none" opacity=".6"/>'
    o += circ(cx - 28 * s, cy - 4 * s, 3 * s, '#fff', '#333', 1.2) + circ(cx - 28 * s, cy - 4 * s, 1.2 * s, '#222')
    return o


def c_fruit(r, cx, cy, s, kind='mixed'):
    o = ''
    if kind in ('apple', 'mixed'):
        x, y = (cx, cy) if kind == 'apple' else (cx - 22 * s, cy - 10 * s)
        o += shadow(x, y, 18 * s, 17 * s, .15) + circ(x, y, 18 * s, '#d23b3b', '#a82727') + circ(x - 6 * s, y - 6 * s, 5 * s, '#fff', op=.35)
        o += ell(x + 5 * s, y - 20 * s, 7 * s, 3.4 * s, '#4f9e4a', -30) + f'<line x1="{f1(x)}" y1="{f1(y - 16 * s)}" x2="{f1(x + 1 * s)}" y2="{f1(y - 24 * s)}" stroke="#6b4a2a" stroke-width="2"/>'
    if kind in ('banana', 'mixed'):
        x, y = (cx, cy) if kind == 'banana' else (cx + 14 * s, cy + 14 * s)
        o += (f'<path d="M{f1(x - 34 * s)} {f1(y - 6 * s)} Q{f1(x)} {f1(y + 34 * s)} {f1(x + 34 * s)} {f1(y - 12 * s)}"'
              f' stroke="#a88a1c" stroke-width="{f1(15 * s)}" fill="none" stroke-linecap="round"/>'
              f'<path d="M{f1(x - 34 * s)} {f1(y - 6 * s)} Q{f1(x)} {f1(y + 34 * s)} {f1(x + 34 * s)} {f1(y - 12 * s)}"'
              f' stroke="#f5d442" stroke-width="{f1(11 * s)}" fill="none" stroke-linecap="round"/>')
    if kind in ('berries', 'mixed'):
        n = 8 if kind == 'berries' else 6
        base = (cx, cy) if kind == 'berries' else (cx + 22 * s, cy - 18 * s)
        for i, (x, y) in enumerate(scatter(r, base[0], base[1], 22 * s, n)):
            col = '#c2294b' if i % 2 else '#5b3aa0'
            o += circ(x, y, 7.5 * s, col, '#fff', 1) + circ(x - 2 * s, y - 2 * s, 2 * s, '#fff', op=.55)
    return o


def c_nuts(r, cx, cy, s):
    o = ''
    for i, (x, y) in enumerate(scatter(r, cx, cy, 24 * s, 14)):
        col = ('#c98f52', '#e3b77a', '#8a5a2b')[i % 3]
        o += ell(x, y, 7 * s, 5 * s, col, r.random() * 180, '#6e4620', 1.2)
    return o


def c_toast(r, cx, cy, s, top=None):
    sz = 64 * s
    x0, y0 = cx - sz / 2, cy - sz / 2
    o = shadow(cx, cy, sz / 2, sz / 2, .14)
    o += f'<rect x="{f1(x0)}" y="{f1(y0)}" width="{f1(sz)}" height="{f1(sz)}" rx="{f1(12 * s)}" fill="#dcae6c" stroke="#b78544" stroke-width="2"/>'
    o += f'<rect x="{f1(x0 + 6 * s)}" y="{f1(y0 + 6 * s)}" width="{f1(sz - 12 * s)}" height="{f1(sz - 12 * s)}" rx="{f1(8 * s)}" fill="#f2d6a2"/>'
    if top == 'avocado':
        for x, y in scatter(r, cx, cy, 16 * s, 5):
            o += ell(x, y, 13 * s, 9 * s, '#8fc24b', r.random() * 180, '#5f9a2a', 1.2)
        o += circ(cx + 6 * s, cy, 5 * s, '#d94b3a')
    return o


def c_mound(r, cx, cy, s, color='#f2c230', topping=None, size=38):
    R = size * s
    o = shadow(cx, cy, R, R * .95) + circ(cx, cy, R, color, '#00000022', 2)
    for x, y in scatter(r, cx, cy, R * .95, int(R * R / 30)):
        o += ell(x, y, 3.2 * s, 1.7 * s, '#ffffff', r.random() * 180, op=.28)
    for x, y in scatter(r, cx, cy, R * .95, int(R * R / 45)):
        o += ell(x, y, 3 * s, 1.6 * s, '#000000', r.random() * 180, op=.07)
    k = max(6, int(R / 4))
    if topping in ('peanut', 'chili'):
        for i, (x, y) in enumerate(scatter(r, cx, cy, R * .75, k)):
            o += ell(x, y, 4 * s, 3 * s, '#d9a46a' if topping == 'peanut' else '#d94b3a', r.random() * 180, '#a8743d' if topping == 'peanut' else None, 1)
    if topping in ('veg', 'spinach', 'sprouts', 'quinoa', 'oat'):
        cols = {'veg': ['#d94b3a', '#4f9e4a', '#f08a2a'], 'spinach': ['#3f8a3a', '#5fae5a'], 'sprouts': ['#f4efc2', '#8fc24b', '#d94b3a'],
                'quinoa': ['#c9a05a', '#f6efd6'], 'oat': ['#c9a05a', '#f6efd6']}[topping]
        for i, (x, y) in enumerate(scatter(r, cx, cy, R * .8, k * 2)):
            o += circ(x, y, 2.4 * s, cols[i % len(cols)])
    return o


def c_veg(r, cx, cy, s, kind='mixed'):
    o = ''
    if kind in ('broccoli', 'mixed'):
        for dx, dy in ((-14, 4), (6, -8), (16, 12)) if kind == 'broccoli' else ((-18, 6), (-2, -12)):
            x, y = cx + dx * s, cy + dy * s
            o += f'<rect x="{f1(x - 3 * s)}" y="{f1(y)}" width="{f1(6 * s)}" height="{f1(14 * s)}" rx="2" fill="#9cc767"/>'
            for ox, oy in ((-7, -2), (0, -8), (7, -2), (0, 0)):
                o += circ(x + ox * s, y + oy * s, 8 * s, '#3f8a3a', '#2d6a2d', 1)
    if kind in ('carrot', 'mixed'):
        pts = [(cx - 6, cy + 16), (cx + 14, cy + 6), (cx + 24, cy - 12)] if kind == 'mixed' else [(cx - 12, cy), (cx + 8, cy - 8), (cx + 4, cy + 14), (cx + 20, cy + 4)]
        for x, y in pts:
            o += circ(x, y, 9 * s, '#f08a2a', '#c96a12', 1.5) + circ(x, y, 4 * s, '#f7b25e')
    if kind == 'mixed':
        o += circ(cx + 26 * s, cy + 18 * s, 7 * s, '#d94b3a', '#b52f27', 1.2)
    return o


def c_sweetpotato(r, cx, cy, s):
    o = shadow(cx, cy, 36 * s, 20 * s)
    o += ell(cx, cy, 34 * s, 17 * s, '#a85a3c', -15, '#7d3d25', 2)
    o += ell(cx - 2 * s, cy - 3 * s, 26 * s, 9 * s, '#f1a244', -15, '#d9822a', 1.5)
    o += ell(cx - 6 * s, cy - 5 * s, 14 * s, 3 * s, '#fbd38a', -15, op=.8)
    return o


def c_lemon(r, cx, cy, s):
    o = f'<path d="M{f1(cx - 18 * s)} {f1(cy)} A{f1(18 * s)} {f1(18 * s)} 0 0 1 {f1(cx + 18 * s)} {f1(cy)}Z" fill="#f6e04d" stroke="#d9bc1f" stroke-width="2"/>'
    for i in range(5):
        a = math.radians(200 + i * 35)
        o += f'<line x1="{f1(cx)}" y1="{f1(cy)}" x2="{f1(cx + math.cos(a) * 14 * s)}" y2="{f1(cy + math.sin(a) * 14 * s)}" stroke="#fff6a0" stroke-width="1.6"/>'
    return o


def c_leaf(r, cx, cy, s):
    return ell(cx, cy, 11 * s, 5 * s, '#3f8a3a', -35, '#2d6a2d', 1) + ell(cx + 12 * s, cy + 8 * s, 10 * s, 4.5 * s, '#5fae5a', 25, '#2d6a2d', 1)


def c_idli(r, cx, cy, s):
    o = ''
    for dx, dy in ((-16, -26), (-16, 12), (20, -6)):
        x, y = cx + dx * s, cy + dy * s
        o += shadow(x, y, 24 * s, 21 * s, .14) + circ(x, y, 22 * s, '#fffdf6', '#dfd8c4', 2) + circ(x - 5 * s, y - 6 * s, 9 * s, '#fff', op=.7)
    return o


def c_sandwich(r, cx, cy, s, fill='#a86a33'):
    o = ''
    for k, (dx, dy) in enumerate(((-6, -10), (8, 12))):
        x, y = cx + dx * s, cy + dy * s
        pts = f'{f1(x - 32 * s)},{f1(y + 22 * s)} {f1(x + 32 * s)},{f1(y + 22 * s)} {f1(x)},{f1(y - 26 * s)}'
        o += f'<polygon points="{pts}" fill="#dcae6c" stroke="#b78544" stroke-width="2" stroke-linejoin="round"/>'
        o += f'<polygon points="{f1(x - 24 * s)},{f1(y + 15 * s)} {f1(x + 24 * s)},{f1(y + 15 * s)} {f1(x)},{f1(y - 17 * s)}" fill="#f2d6a2"/>'
        if k == 0:
            o += f'<line x1="{f1(x - 28 * s)}" y1="{f1(y + 20 * s)}" x2="{f1(x + 28 * s)}" y2="{f1(y + 20 * s)}" stroke="{fill}" stroke-width="{f1(5 * s)}"/>'
    return o


def c_glass(r, cx, cy, s, color='#f2dc9a', kind='plain'):
    w1, w2, h = 28 * s, 22 * s, 44 * s
    top, bot = cy - h, cy + h
    o = shadow(cx, cy + h - 4, 30 * s, 8 * s, .2)
    o += f'<polygon points="{f1(cx - w1)},{f1(top)} {f1(cx + w1)},{f1(top)} {f1(cx + w2)},{f1(bot)} {f1(cx - w2)},{f1(bot)}" fill="#ffffff" fill-opacity=".55" stroke="#9fb0c8" stroke-width="2.5" stroke-linejoin="round"/>'
    lt = top + 10 * s
    lw = w1 - 2 * s
    o += f'<polygon points="{f1(cx - lw)},{f1(lt)} {f1(cx + lw)},{f1(lt)} {f1(cx + w2 - 3)},{f1(bot - 3)} {f1(cx - w2 + 3)},{f1(bot - 3)}" fill="{color}"/>'
    o += ell(cx, lt, lw, 6 * s, '#ffffff', 0, op=.55)
    o += f'<path d="M{f1(cx - w1 + 7)} {f1(top + 8)} L{f1(cx - w2 + 7)} {f1(bot - 8)}" stroke="#fff" stroke-width="3" stroke-opacity=".6" stroke-linecap="round"/>'
    if kind in ('banana', 'peanut'):
        o += f'<line x1="{f1(cx + 6 * s)}" y1="{f1(lt)}" x2="{f1(cx + 22 * s)}" y2="{f1(top - 22 * s)}" stroke="#e0527a" stroke-width="{f1(5 * s)}" stroke-linecap="round"/>'
    return o


def c_cup(r, cx, cy, s, color='#a8c96b'):
    o = shadow(cx, cy, 36 * s, 34 * s, .15)
    o += circ(cx, cy, 36 * s, '#ffffff', '#cfd6e2', 2)
    o += f'<rect x="{f1(cx + 28 * s)}" y="{f1(cy - 7 * s)}" width="{f1(18 * s)}" height="{f1(14 * s)}" rx="{f1(6 * s)}" fill="#fff" stroke="#cfd6e2" stroke-width="2"/>'
    o += circ(cx, cy, 28 * s, '#f4f6fa', '#d7dde8', 1.5) + circ(cx, cy, 23 * s, color) + circ(cx - 7 * s, cy - 7 * s, 7 * s, '#fff', op=.3)
    return o


COMP = {'bowl': c_bowl, 'roti': c_roti, 'chilla': c_chilla, 'rice': c_rice, 'salad': c_salad, 'eggs': c_eggs, 'omelette': c_omelette,
        'cubes': c_cubes, 'chicken': c_chicken, 'fish': c_fish, 'fruit': c_fruit, 'nuts': c_nuts, 'toast': c_toast, 'mound': c_mound,
        'veg': c_veg, 'sweetpotato': c_sweetpotato, 'lemon': c_lemon, 'leaf': c_leaf, 'idli': c_idli, 'sandwich': c_sandwich,
        'glass': c_glass, 'cup': c_cup}


# ----------------------------------------------------------------- scene
def base_layer(kind, bg, slug):
    o = f'<rect width="400" height="300" fill="{bg}"/>'
    o += '<circle cx="330" cy="40" r="120" fill="#fff" opacity=".28"/><circle cx="40" cy="280" r="90" fill="#fff" opacity=".2"/>'
    r = random.Random(slug + 'bg')
    for x, y in scatter(r, 200, 150, 190, 28):
        o += circ(x, y, 2 + r.random() * 2, '#fff', op=.35)
    if kind in ('plate', 'thali'):
        R = 124
        o += shadow(200, 150, R, R)
        if kind == 'thali':
            o += circ(200, 150, R, '#dfe3ea', '#a8b0bf', 3) + circ(200, 150, R - 12, '#f1f3f7', '#c4cad6', 2)
        else:
            o += circ(200, 150, R, '#ffffff', '#dfe3ec', 3) + circ(200, 150, R - 16, '#f7f8fb', '#e8ebf2', 2)
    elif kind == 'bowl':
        R = 124
        o += shadow(200, 150, R, R) + circ(200, 150, R, '#3a4f86', '#27386b', 3) + circ(200, 150, R - 14, '#4a63a0')
        o += circ(200, 150, R - 28, '#f5f1e8', '#e2dccb', 2)
    elif kind == 'board':
        o += shadow(200, 150, 150, 100)
        o += '<rect x="52" y="52" width="296" height="196" rx="26" fill="#c99a62" stroke="#a97a45" stroke-width="3"/>'
        for i, y in enumerate((80, 112, 150, 188, 220)):
            o += f'<path d="M70 {y} Q200 {y + (i % 2) * 8 - 4} 330 {y}" stroke="#b07f48" stroke-width="2" fill="none" opacity=".55"/>'
    elif kind == 'tray':
        o += shadow(200, 150, 118, 118) + circ(200, 150, 118, '#ffffff', '#dfe3ec', 3) + circ(200, 150, 100, '#f7f8fb', '#e8ebf2', 2)
    return o


def make_svg(food):
    kind, bg, parts = food['art']
    r = random.Random(food['slug'])
    body = base_layer(kind, bg, food['slug'])
    for part in parts:
        name, slot, scale, *args = part
        cx, cy = SLOT[slot]
        zoom = {'plate': 1.18, 'board': 1.15, 'tray': 1.15, 'thali': 1.08}.get(kind, 1.0)
        body += COMP[name](r, cx, cy, scale * zoom, *args)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300" role="img" aria-label="{food["name"]}">'
            f'<title>{food["name"]}</title>{body}</svg>')


def main():
    out = ROOT / 'static' / 'img' / 'food'
    out.mkdir(parents=True, exist_ok=True)
    for food in FOODS:
        (out / f'{food["slug"]}.svg').write_text(make_svg(food), encoding='utf-8')
    (out / 'default.svg').write_text(make_svg({'slug': 'default', 'name': 'Meal', 'art': ('plate', '#e9edf7', [('bowl', 'c', 1.6, '#e0a733', '#7fa83c')])}), encoding='utf-8')
    print(f'Wrote {len(FOODS) + 1} pictures to {out}')


if __name__ == '__main__':
    main()
