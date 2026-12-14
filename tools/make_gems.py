"""Génère les images des gemmes (128 px) avec cairo : python tools/make_gems.py

Chaque couleur a sa propre forme (utile aussi aux daltoniens) :
rubis rond, saphir carré, émeraude octogonale, topaze losange,
améthyste triangle, citrine hexagone, aigue-marine goutte.
"""
import math
import os

import cairocffi as cairo

S = 128
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "images")

# (nom, couleur claire, couleur moyenne, couleur sombre)
GEMS = [
    ("rubis", (1.00, 0.55, 0.60), (0.89, 0.13, 0.24), (0.45, 0.02, 0.10)),
    ("saphir", (0.55, 0.75, 1.00), (0.15, 0.42, 0.95), (0.04, 0.13, 0.45)),
    ("emeraude", (0.55, 1.00, 0.70), (0.10, 0.72, 0.38), (0.02, 0.32, 0.15)),
    ("topaze", (1.00, 0.95, 0.55), (0.98, 0.77, 0.12), (0.55, 0.36, 0.02)),
    ("amethyste", (0.88, 0.70, 1.00), (0.62, 0.30, 0.92), (0.28, 0.08, 0.48)),
    ("citrine", (1.00, 0.78, 0.50), (0.98, 0.50, 0.10), (0.52, 0.20, 0.02)),
    ("aigue", (0.80, 1.00, 1.00), (0.25, 0.85, 0.90), (0.05, 0.38, 0.45)),
]


def polygon(n, r, rot=0.0, cx=S / 2, cy=S / 2):
    return [(cx + r * math.cos(rot + 2 * math.pi * i / n), cy + r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def outline(kind):
    c = S / 2
    if kind == 0:
        return None  # cercle
    if kind == 1:
        r = 44
        return [(c - r, c - r + 10), (c - r + 10, c - r), (c + r - 10, c - r), (c + r, c - r + 10),
                (c + r, c + r - 10), (c + r - 10, c + r), (c - r + 10, c + r), (c - r, c + r - 10)]
    if kind == 2:
        return polygon(8, 52, math.pi / 8)
    if kind == 3:
        return [(c, c - 56), (c + 44, c), (c, c + 56), (c - 44, c)]
    if kind == 4:
        return polygon(3, 58, -math.pi / 2, cy=c + 9)
    if kind == 5:
        return polygon(6, 53, 0)
    if kind == 6:
        pts = []
        for i in range(40):
            t = 2 * math.pi * i / 40
            # goutte : pointe en haut
            x = c + 40 * math.sin(t) * (1 - math.cos(t)) / 2 * 1.25
            y = c + 8 - 52 * math.cos(t) * 0.95
            pts.append((x, y))
        return pts
    raise ValueError(kind)


def path(ctx, kind, scale=1.0):
    c = S / 2
    pts = outline(kind)
    ctx.save()
    ctx.translate(c, c)
    ctx.scale(scale, scale)
    ctx.translate(-c, -c)
    if pts is None:
        ctx.arc(c, c, 50, 0, 2 * math.pi)
    else:
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
    ctx.restore()


def draw_gem(ctx, kind, light, mid, dark):
    c = S / 2
    # ombre portée douce
    for i in range(6, 0, -1):
        ctx.save()
        ctx.translate(0, 4)
        path(ctx, kind, 1.0 + i * 0.012)
        ctx.set_source_rgba(0, 0, 0, 0.05)
        ctx.fill()
        ctx.restore()
    # corps : dégradé radial
    path(ctx, kind)
    g = cairo.RadialGradient(c - 16, c - 20, 4, c, c, 64)
    g.add_color_stop_rgb(0, *light)
    g.add_color_stop_rgb(0.45, *mid)
    g.add_color_stop_rgb(1, *dark)
    ctx.set_source(g)
    ctx.fill_preserve()
    ctx.set_source_rgba(*dark, 1)
    ctx.set_line_width(3)
    ctx.stroke()
    # facettes : table intérieure + rayons
    pts = outline(kind)
    ctx.save()
    path(ctx, kind)
    ctx.clip()
    if pts is None:
        inner = polygon(8, 26, math.pi / 8)
        outer = polygon(8, 50, math.pi / 8)
    elif kind == 6:
        inner = [(c + (x - c) * 0.5, c + 4 + (y - c) * 0.5) for x, y in pts[::5]]
        outer = pts[::5]
    else:
        inner = [(c + (x - c) * 0.5, c + (y - c) * 0.5) for x, y in pts]
        outer = pts
    # table
    ctx.move_to(*inner[0])
    for p in inner[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    tg = cairo.LinearGradient(c - 30, c - 30, c + 30, c + 30)
    tg.add_color_stop_rgba(0, 1, 1, 1, 0.55)
    tg.add_color_stop_rgba(1, *mid, 0.0)
    ctx.set_source(tg)
    ctx.fill_preserve()
    ctx.set_source_rgba(1, 1, 1, 0.45)
    ctx.set_line_width(1.6)
    ctx.stroke()
    # arêtes entre table et contour
    for (ix, iy), (ox, oy) in zip(inner, outer):
        ctx.move_to(ix, iy)
        ctx.line_to(ox, oy)
    ctx.set_source_rgba(1, 1, 1, 0.22)
    ctx.set_line_width(1.4)
    ctx.stroke()
    # facettes sombres du bas
    for i in range(len(inner)):
        a, b = inner[i], inner[(i + 1) % len(inner)]
        oa, ob = outer[i], outer[(i + 1) % len(outer)]
        if (a[1] + b[1]) / 2 > c:
            ctx.move_to(*a)
            ctx.line_to(*b)
            ctx.line_to(*ob)
            ctx.line_to(*oa)
            ctx.close_path()
            ctx.set_source_rgba(*dark, 0.28)
            ctx.fill()
    ctx.restore()
    # reflet (limité à la forme de la gemme)
    ctx.save()
    path(ctx, kind, 0.94)
    ctx.clip()
    ctx.save()
    ctx.translate(c - 18, c - 22)
    ctx.rotate(-0.6)
    ctx.scale(1, 0.45)
    ctx.arc(0, 0, 14, 0, 2 * math.pi)
    ctx.restore()
    hg = cairo.RadialGradient(c - 18, c - 22, 0, c - 18, c - 22, 15)
    hg.add_color_stop_rgba(0, 1, 1, 1, 0.95)
    hg.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.set_source(hg)
    ctx.fill()
    ctx.restore()
    # petite étincelle
    sparkle(ctx, c + 20, c - 26, 7, 0.9)


def sparkle(ctx, x, y, r, alpha):
    ctx.move_to(x, y - r)
    ctx.curve_to(x + 1, y - 1, x + 1, y - 1, x + r, y)
    ctx.curve_to(x + 1, y + 1, x + 1, y + 1, x, y + r)
    ctx.curve_to(x - 1, y + 1, x - 1, y + 1, x - r, y)
    ctx.curve_to(x - 1, y - 1, x - 1, y - 1, x, y - r)
    ctx.set_source_rgba(1, 1, 1, alpha)
    ctx.fill()


def surface():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
    return s, cairo.Context(s)


def make_cube():
    s, ctx = surface()
    c = S / 2
    for i in range(6, 0, -1):
        ctx.arc(c, c + 4, 50 + i, 0, 2 * math.pi)
        ctx.set_source_rgba(0, 0, 0, 0.05)
        ctx.fill()
    # sphère arc-en-ciel à segments
    for i, (_, light, mid, dark) in enumerate(GEMS):
        a0 = 2 * math.pi * i / len(GEMS)
        a1 = 2 * math.pi * (i + 1) / len(GEMS)
        ctx.move_to(c, c)
        ctx.arc(c, c, 50, a0, a1)
        ctx.close_path()
        g = cairo.RadialGradient(c, c, 5, c, c, 52)
        g.add_color_stop_rgb(0, *light)
        g.add_color_stop_rgb(1, *mid)
        ctx.set_source(g)
        ctx.fill()
    ctx.arc(c, c, 50, 0, 2 * math.pi)
    ctx.set_source_rgba(0.1, 0.05, 0.2, 1)
    ctx.set_line_width(3)
    ctx.stroke()
    # cœur lumineux
    g = cairo.RadialGradient(c, c, 0, c, c, 26)
    g.add_color_stop_rgba(0, 1, 1, 1, 1)
    g.add_color_stop_rgba(0.5, 1, 1, 1, 0.75)
    g.add_color_stop_rgba(1, 1, 1, 1, 0)
    ctx.arc(c, c, 26, 0, 2 * math.pi)
    ctx.set_source(g)
    ctx.fill()
    sparkle(ctx, c, c, 16, 1)
    s.write_to_png(os.path.join(OUT, "cube.png"))


def make_overlays():
    c = S / 2
    # bombe : anneau sombre + mèche lumineuse (dessinée par-dessus la gemme)
    s, ctx = surface()
    ctx.arc(c, c, 56, 0, 2 * math.pi)
    ctx.set_source_rgba(0.08, 0.05, 0.15, 0.9)
    ctx.set_line_width(7)
    ctx.stroke()
    ctx.arc(c, c, 56, 0, 2 * math.pi)
    ctx.set_source_rgba(1, 0.85, 0.3, 0.9)
    ctx.set_line_width(2.5)
    ctx.stroke()
    for k in range(8):
        a = k * math.pi / 4
        x, y = c + 56 * math.cos(a), c + 56 * math.sin(a)
        ctx.arc(x, y, 4, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 0.9, 0.4, 1)
        ctx.fill()
    s.write_to_png(os.path.join(OUT, "overlay_bomb.png"))
    # étoile : rayons croisés
    s, ctx = surface()
    for ang in (0, math.pi / 2):
        ctx.save()
        ctx.translate(c, c)
        ctx.rotate(ang)
        g = cairo.LinearGradient(-64, 0, 64, 0)
        g.add_color_stop_rgba(0, 1, 1, 1, 0)
        g.add_color_stop_rgba(0.5, 1, 1, 1, 0.95)
        g.add_color_stop_rgba(1, 1, 1, 1, 0)
        ctx.rectangle(-64, -4, 128, 8)
        ctx.set_source(g)
        ctx.fill()
        ctx.restore()
    sparkle(ctx, c, c, 20, 1)
    s.write_to_png(os.path.join(OUT, "overlay_star.png"))
    # glace (1 et 2 couches)
    for n in (1, 2):
        s, ctx = surface()
        ctx.rectangle(4, 4, S - 8, S - 8)
        g = cairo.LinearGradient(0, 0, S, S)
        g.add_color_stop_rgba(0, 0.85, 0.95, 1, 0.55 + 0.15 * n)
        g.add_color_stop_rgba(1, 0.55, 0.80, 1, 0.35 + 0.15 * n)
        ctx.set_source(g)
        ctx.fill()
        ctx.rectangle(5, 5, S - 10, S - 10)
        ctx.set_source_rgba(1, 1, 1, 0.9)
        ctx.set_line_width(3)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.7)
        ctx.set_line_width(2)
        cracks = [((20, 30), (50, 55), (45, 80)), ((90, 18), (80, 50), (105, 70))]
        if n == 2:
            cracks += [((30, 100), (64, 90), (100, 110))]
        for a, b, d in cracks:
            ctx.move_to(*a)
            ctx.line_to(*b)
            ctx.line_to(*d)
            ctx.stroke()
        s.write_to_png(os.path.join(OUT, f"ice{n}.png"))


def make_icon():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 256, 256)
    ctx = cairo.Context(s)
    ctx.scale(2, 2)
    _, light, mid, dark = GEMS[4]
    draw_gem(ctx, 3, light, mid, dark)
    s.write_to_png(os.path.join(OUT, "icon.png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for i, (name, light, mid, dark) in enumerate(GEMS):
        s, ctx = surface()
        draw_gem(ctx, i, light, mid, dark)
        s.write_to_png(os.path.join(OUT, f"gem{i}.png"))
    make_cube()
    make_overlays()
    make_icon()
    print("images générées dans", os.path.abspath(OUT))
