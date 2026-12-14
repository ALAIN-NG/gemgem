"""Les niveaux du mode Aventure : 20 niveaux faits main, puis des niveaux générés.

Les niveaux 21 à LEVEL_COUNT sont produits par ``level(n)`` de façon déterministe
(le niveau n est toujours le même). Leur nombre de coups et leurs seuils d'étoiles
viennent de ``assets/levels.json``, calculé par simulation (tools/generate_levels.py).

Objectifs possibles :
- ``score``   : atteindre un score ;
- ``collect`` : détruire N gemmes d'une couleur ;
- ``ice``     : briser toute la glace ;
- ``special`` : créer N gemmes spéciales (``kind`` = bomb, star, cube ou any).

Une étoile = objectifs remplis ; deux et trois étoiles = scores ``stars[0]`` et ``stars[1]``
(le score inclut le bonus des coups restants).
"""
from __future__ import annotations

import json
import math
import random
from functools import lru_cache

from . import config as C

LEVEL_COUNT = 5000
CHAPTER = 20
HANDMADE = 20


def ice_center(w, h, cw, ch, n=1):
    x0, y0 = (w - cw) // 2, (h - ch) // 2
    return {(x, y): n for x in range(x0, x0 + cw) for y in range(y0, y0 + ch)}


def ice_rows(w, h, rows, n=1, bottom=False):
    ys = range(h - rows, h) if bottom else range(rows)
    return {(x, y): n for x in range(w) for y in ys}


def ice_cross(w, h, n=1):
    cells = {}
    for i in range(min(w, h)):
        cells[(i, i)] = n
        cells[(w - 1 - i, i)] = n
    return cells


def ice_checker(w, h, n=1, rows=None):
    ys = range(h) if rows is None else rows
    return {(x, y): n for x in range(w) for y in ys if (x + y) % 2 == 0}


def ice_frame(w, h, n=1):
    return {(x, y): n for x in range(w) for y in range(h) if x in (0, w - 1) or y in (0, h - 1)}


HANDMADE_LEVELS = [
    # 1 à 5 : découverte
    dict(size=(8, 8), colors=6, moves=20, goals=[dict(type="score", value=1500)], stars=(2800, 3700),
         tip="Alignez au moins 3 gemmes identiques. Atteignez 1 500 points."),
    dict(size=(8, 8), colors=6, moves=20, goals=[dict(type="collect", color=0, count=25)], stars=(3000, 4500),
         tip="Détruisez 25 rubis."),
    dict(size=(8, 8), colors=6, moves=22, goals=[dict(type="collect", color=1, count=22), dict(type="collect", color=2, count=22)],
         stars=(3500, 5200), tip="Saphirs et émeraudes : deux objectifs à la fois."),
    dict(size=(8, 8), colors=6, moves=20, goals=[dict(type="ice")], ice=("center", 4, 2, 1), stars=(2800, 3600),
         tip="La glace se brise quand une gemme posée dessus est détruite."),
    dict(size=(8, 8), colors=6, moves=24, goals=[dict(type="special", kind="any", count=3)], stars=(3300, 4000),
         tip="Alignez 4 gemmes pour une bombe, en L ou en T pour une étoile."),
    # 6 à 10 : on combine
    dict(size=(8, 8), colors=6, moves=28, goals=[dict(type="ice")], ice=("rows", 2, 1, False), stars=(3700, 5400),
         tip="Toute la glace est en haut : visez les cascades."),
    dict(size=(8, 8), colors=7, moves=30, goals=[dict(type="score", value=2200)], stars=(3100, 4600),
         tip="Sept couleurs : les alignements sont plus rares."),
    dict(size=(8, 8), colors=6, moves=36, goals=[dict(type="collect", color=3, count=22), dict(type="ice")],
         ice=("cross", 1), stars=(5700, 7100), tip="Une croix de glace et des topazes."),
    dict(size=(8, 8), colors=6, moves=25, goals=[dict(type="special", kind="bomb", count=4)], stars=(3500, 4500),
         tip="Quatre bombes : alignez exactement 4 gemmes."),
    dict(size=(9, 8), colors=6, moves=40, goals=[dict(type="ice")], ice=("checker", 1, None), stars=(6900, 8500),
         tip="Damier de glace : chaque case compte."),
    # 11 à 15 : plus dur
    dict(size=(9, 8), colors=7, moves=30, goals=[dict(type="collect", color=4, count=22), dict(type="collect", color=5, count=22)],
         stars=(3300, 4500), tip="Améthystes et citrines, avec sept couleurs."),
    dict(size=(9, 8), colors=6, moves=30, goals=[dict(type="special", kind="star", count=2)], stars=(4900, 6600),
         tip="Deux étoiles : formez des L et des T."),
    dict(size=(9, 8), colors=6, moves=28, goals=[dict(type="ice")], ice=("center", 3, 3, 2), stars=(4000, 5500),
         tip="Glace épaisse au centre : deux couches à briser."),
    dict(size=(9, 8), colors=7, moves=30, goals=[dict(type="score", value=3200)], stars=(3900, 5100),
         tip="Un gros score en 24 coups. Pensez aux combinaisons de pouvoirs !"),
    dict(size=(9, 8), colors=6, moves=44, goals=[dict(type="special", kind="cube", count=2)], stars=(7000, 8800),
         tip="Deux hypercubes : alignez 5 gemmes."),
    # 16 à 20 : maîtrise
    dict(size=(9, 8), colors=6, moves=32, goals=[dict(type="ice"), dict(type="collect", color=0, count=30)],
         ice=("rows", 3, 1, True), stars=(5100, 7800), tip="La glace est tout en bas."),
    dict(size=(10, 8), colors=7, moves=32, goals=[dict(type="collect", color=1, count=20), dict(type="collect", color=3, count=20),
                                                   dict(type="collect", color=6, count=20)],
         stars=(4200, 5500), tip="Trois couleurs à récolter."),
    dict(size=(10, 8), colors=6, moves=42, goals=[dict(type="ice")], ice=("frame", 1), stars=(7300, 9200),
         tip="Un cadre de glace tout autour du plateau."),
    dict(size=(10, 9), colors=7, moves=36, goals=[dict(type="score", value=3500), dict(type="special", kind="any", count=4)],
         stars=(4800, 7000), tip="Score et pouvoirs."),
    dict(size=(10, 9), colors=7, moves=46, goals=[dict(type="ice"), dict(type="special", kind="cube", count=1)],
         ice=("checker", 1, range(2, 7)), stars=(5800, 8000), tip="Le dernier défi !"),
]


def ice_diamond(w, h, r, n=1):
    cx, cy = (w - 1) / 2, (h - 1) / 2
    return {(x, y): n for x in range(w) for y in range(h) if abs(x - cx) + abs(y - cy) <= r}


def ice_corners(w, h, k, n=1):
    return {(x, y): n for x in range(w) for y in range(h)
            if (x < k or x >= w - k) and (y < k or y >= h - k)}


def ice_columns(w, h, k, n=1, outer=False):
    if outer:
        xs = set(range(k)) | set(range(w - k, w))
    else:
        x0 = (w - k) // 2
        xs = set(range(x0, x0 + k))
    return {(x, y): n for x in xs for y in range(h)}


def ice_ring(w, h, n=1):
    """Anneau intérieur (un cran à l'intérieur du bord)."""
    return {(x, y): n for x in range(1, w - 1) for y in range(1, h - 1)
            if x in (1, w - 2) or y in (1, h - 2)}


def ice_sym(w, h, seed, count, n=1, double=0):
    """Motif aléatoire symétrique (miroir gauche-droite) : ``count`` cases environ,
    dont ``double`` à deux couches."""
    rng = random.Random(seed)
    half = [(x, y) for x in range((w + 1) // 2) for y in range(h)]
    rng.shuffle(half)
    cells = {}
    for x, y in half:
        if len(cells) >= count:
            break
        cells[(x, y)] = n
        cells[(w - 1 - x, y)] = n
    for x, y in list(cells)[:double]:
        cells[(x, y)] = 2
        cells[(w - 1 - x, y)] = 2
    return cells


def ice_for(level: dict) -> dict:
    spec = level.get("ice")
    if not spec:
        return {}
    w, h = level["size"]
    kind, *args = spec
    if kind == "center":
        cw, ch, n = args
        return ice_center(w, h, cw, ch, n)
    if kind == "rows":
        rows, n, bottom = args
        return ice_rows(w, h, rows, n, bottom)
    if kind == "cross":
        return ice_cross(w, h, args[0])
    if kind == "checker":
        n, rows = args
        if isinstance(rows, (list, tuple)):
            rows = range(*rows)
        return ice_checker(w, h, n, rows)
    if kind == "frame":
        return ice_frame(w, h, args[0])
    if kind == "diamond":
        return ice_diamond(w, h, *args)
    if kind == "corners":
        return ice_corners(w, h, *args)
    if kind == "columns":
        return ice_columns(w, h, *args)
    if kind == "ring":
        return ice_ring(w, h, *args)
    if kind == "sym":
        return ice_sym(w, h, *args)
    raise ValueError(kind)


# ====================================================================== niveaux générés
PLURALS = ["rubis", "saphirs", "émeraudes", "topazes", "améthystes", "citrines", "aigues-marines"]
SPECIAL_NAMES = {"bomb": ("bombe", "bombes"), "star": ("étoile", "étoiles"),
                 "cube": ("hypercube", "hypercubes"), "any": ("gemme spéciale", "gemmes spéciales")}
# Rendements moyens par coup d'un bon joueur (mesurés par simulation)
RATE_COLLECT = {6: 1.5, 7: 0.9}
RATE_SCORE = {6: 150, 7: 100}
RATE_SPECIAL = {"any": 0.3, "bomb": 0.2, "star": 0.05, "cube": 0.02}
DEFAULT_DATA = [0, 30, 0, 0]          # variante, coups, seuil 2★, seuil 3★ (avant calibrage)


def chapter_of(n: int) -> int:
    return (n - 1) // CHAPTER + 1


def is_boss(n: int) -> bool:
    return n > HANDMADE and n % CHAPTER == 0


def progress(n: int) -> float:
    """0 au niveau 21, tend vers 1 au fil des milliers de niveaux."""
    return 1 - math.exp(-max(0, n - HANDMADE) / 900)


def target_win(n: int) -> float:
    """Part de victoires visée pour le joueur automatique de référence."""
    pos = (n - 1) % CHAPTER
    p = 0.80 - 0.32 * progress(n) + 0.08 * (1 - pos / (CHAPTER - 1)) - 0.04
    if is_boss(n):
        p -= 0.12
    return max(0.3, min(0.92, p))


def _pick(rng, weighted):
    total = sum(w for _, w in weighted)
    r = rng.random() * total
    for item, w in weighted:
        r -= w
        if r <= 0:
            return item
    return weighted[-1][0]


def _ice_spec(rng, w, h, budget, t, seed):
    """Choisit un motif de glace dont l'ampleur colle à peu près au budget de coups."""
    layers2 = rng.random() < 0.15 + 0.45 * t
    for _ in range(12):
        kind = _pick(rng, [("center", 3), ("rows", 2), ("cross", 1), ("checker", 1), ("frame", 1), ("diamond", 2),
                           ("corners", 2), ("columns", 2), ("ring", 1), ("sym", 5)])
        n = 2 if layers2 and kind in ("center", "diamond", "corners", "sym") else 1
        if kind == "center":
            spec = ("center", rng.randint(2, min(5, w - 2)), rng.randint(2, min(4, h - 2)), n)
        elif kind == "rows":
            spec = ("rows", rng.randint(1, 2), 1, rng.random() < 0.6)
        elif kind == "cross":
            spec = ("cross", 1)
        elif kind == "checker":
            y0 = rng.randint(0, h - 4)
            spec = ("checker", 1, (y0, y0 + rng.randint(3, h - y0)))
        elif kind == "frame":
            spec = ("frame", 1)
        elif kind == "diamond":
            spec = ("diamond", rng.randint(1, 3), n)
        elif kind == "corners":
            spec = ("corners", rng.randint(2, 3), n)
        elif kind == "columns":
            spec = ("columns", rng.randint(1, 2), 1, rng.random() < 0.5)
        elif kind == "ring":
            spec = ("ring", 1)
        else:
            count = rng.randint(8, max(9, int(budget * 0.9)))
            spec = ("sym", seed, count, 1, rng.randint(0, count // 3) if layers2 else 0)
        cost = sum(_ice_cells(spec, w, h).values())
        if 5 <= cost <= budget * 0.8:
            return spec
    return ("center", 2, 2, 1)


def _ice_cells(spec, w, h):
    return ice_for({"ice": spec, "size": (w, h)})


def generate(n: int, variant: int = 0) -> dict:
    """Paramètres du niveau n (> 20) : plateau, objectifs, glace, conseil.
    Le nombre de coups et les étoiles sont ajoutés par ``level``."""
    rng = random.Random(f"gemgem:{n}:{variant}")
    t = progress(n)
    boss = is_boss(n)
    size = _pick(rng, [((8, 8), 3 - 2 * t), ((9, 8), 2), ((9, 9), 0.5 + 1.5 * t), ((10, 8), 0.5 + t),
                       ((10, 9), 0.2 + 1.8 * t)])
    colors = 7 if rng.random() < 0.15 + 0.5 * t + (0.2 if boss else 0) else 6
    w, h = size
    budget = rng.randint(18, 26) + int(14 * t) + (8 if boss else 0)
    rc, rs = RATE_COLLECT[colors], RATE_SCORE[colors]
    kinds = [("score", 2), ("collect", 4), ("collect2", 3), ("collect3", 1 + 2 * t), ("ice", 4), ("ice+collect", 2 + t),
             ("special", 2), ("score+special", 1 + t), ("ice+special", 0.5 + 1.5 * t)]
    if boss:
        kinds = [(k, wt) for k, wt in kinds if "+" in k or k in ("collect3", "ice")]
    kind = _pick(rng, kinds)
    palette = list(range(colors))
    rng.shuffle(palette)
    goals, ice = [], None

    def collect(k, share):
        for c in palette[:k]:
            goals.append(dict(type="collect", color=c, count=max(8, round(budget * rc * share))))
        del palette[:k]

    def special(share):
        sk = _pick(rng, [("any", 4), ("bomb", 3), ("star", 1.5 + t), ("cube", 0.3 + 1.2 * t)])
        cnt = max(1, round(budget * RATE_SPECIAL[sk] * share))
        if sk == "cube":
            cnt = min(cnt, 2)
        goals.append(dict(type="special", kind=sk, count=cnt))

    if kind == "score":
        goals.append(dict(type="score", value=int(budget * rs * 0.8) // 100 * 100))
    elif kind == "collect":
        collect(1, 0.8)
    elif kind == "collect2":
        collect(2, 0.7)
    elif kind == "collect3":
        collect(3, 0.6)
    elif kind == "special":
        special(0.8)
    elif kind == "score+special":
        goals.append(dict(type="score", value=int(budget * rs * 0.65) // 100 * 100))
        special(0.6)
    if "ice" in kind:
        ice = _ice_spec(rng, w, h, budget, t, n * 7 + variant)
        goals.insert(0, dict(type="ice"))
        if kind == "ice+collect":
            collect(1, 0.6)
        elif kind == "ice+special":
            special(0.5)
    lv = dict(size=size, colors=colors, goals=goals, tip=describe(goals, boss), boss=boss)
    if ice:
        lv["ice"] = ice
    return lv


def describe(goals, boss=False) -> str:
    parts = []
    for g in goals:
        if g["type"] == "score":
            parts.append(f"atteignez {g['value']:,} points".replace(",", "\u202f"))
        elif g["type"] == "collect":
            parts.append(f"{g['count']} {PLURALS[g['color']]}")
        elif g["type"] == "ice":
            parts.append("toute la glace")
        else:
            one, many = SPECIAL_NAMES[g["kind"]]
            parts.append(f"créez {g['count']} {one if g['count'] == 1 else many}")
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " et " + parts[-1]
    if not text.startswith(("atteignez", "créez")):
        text = "Détruisez " + text
    text = text[0].upper() + text[1:] + "."
    return ("Défi du chapitre ! " + text) if boss else text


@lru_cache(maxsize=1)
def _data():
    try:
        with open(C.resource("levels.json"), encoding="utf-8") as f:
            return json.load(f)["levels"]
    except (OSError, ValueError, KeyError):
        return []


@lru_cache(maxsize=256)
def level(n: int) -> dict:
    """Définition complète du niveau n (1 ≤ n ≤ LEVEL_COUNT)."""
    if not 1 <= n <= LEVEL_COUNT:
        raise ValueError(n)
    if n <= HANDMADE:
        return HANDMADE_LEVELS[n - 1]
    data = _data()
    variant, moves, s2, s3 = data[n - HANDMADE - 1] if len(data) >= n - HANDMADE else DEFAULT_DATA
    lv = generate(n, variant)
    if not s2:
        s2, s3 = moves * 100 + 1500, moves * 160 + 2500
    lv.update(moves=moves, stars=(s2, s3))
    return lv
