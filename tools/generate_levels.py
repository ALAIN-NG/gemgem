"""Calibre les niveaux générés de l'Aventure par simulation et écrit assets/levels.json.

Pour chaque niveau 21..LEVEL_COUNT : on joue GAMES parties avec le joueur automatique
(sans limite de coups), on note le nombre de coups nécessaires pour remplir les objectifs,
puis on fixe le nombre de coups pour que la part de victoires corresponde à
``target_win(n)``. Les seuils d'étoiles sont tirés des scores obtenus. Si le niveau
tiré est trop court ou trop long, on essaie une autre variante.

    python tools/generate_levels.py [premier] [dernier] [processus]
"""
import json
import math
import os
import random
import statistics
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from gemgem.board import Board  # noqa: E402
from gemgem.levels import HANDMADE, LEVEL_COUNT, generate, target_win  # noqa: E402
from gemgem.modes import END_BONUS_PER_MOVE, AdventureRules  # noqa: E402

GAMES = 16
SKILL = 0.75          # même joueur de référence que tools/calibrate_levels.py
CAP = 90              # au-delà, la partie est comptée comme un échec
MIN_MOVES, MAX_MOVES = 14, 50
VARIANTS = 8
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "levels.json")


def simulate(n, lv, seed):
    """Renvoie (coups nécessaires ou None, score à ce moment)."""
    r = AdventureRules(n, dict(lv, moves=CAP, stars=(0, 0)))
    rng = random.Random(seed)
    b = Board(*r.size, r.colors, seed=seed)
    b.fill(r.ice)
    used = 0
    while used < CAP:
        r.ice_left = b.ice_left()
        if r.goals_done():
            return used, r.score
        move = b.best_move() if rng.random() < SKILL else rng.choice(b.valid_moves())
        for s in b.swap(*move):
            r.on_step(s)
        used += 1
    r.ice_left = b.ice_left()
    return (used, r.score) if r.goals_done() else (None, r.score)


def calibrate(n):
    p = target_win(n)
    best = None
    for variant in range(VARIANTS):
        lv = generate(n, variant)
        runs = [simulate(n, lv, n * 1000 + variant * 100 + g) for g in range(GAMES)]
        need = sorted(u if u is not None else math.inf for u, _ in runs)
        k = max(0, min(GAMES - 1, math.ceil(p * GAMES) - 1))
        moves = need[k]
        ok = moves != math.inf and MIN_MOVES <= moves <= MAX_MOVES
        if ok or best is None or (moves != math.inf and abs(moves - 35) < abs(best[1] - 35)):
            best = (variant, moves, runs)
        if ok:
            break
    variant, moves, runs = best
    if moves == math.inf:
        moves = MAX_MOVES
    moves = int(max(MIN_MOVES, min(MAX_MOVES, moves)))
    finals = sorted(sc + END_BONUS_PER_MOVE * (moves - u) for u, sc in runs if u is not None and u <= moves)
    if len(finals) >= 2:
        s2 = int(statistics.median(finals)) // 100 * 100
        s3 = int(finals[min(len(finals) - 1, int(0.85 * len(finals)))]) // 100 * 100
    else:
        s2, s3 = moves * 120, moves * 180
    s3 = max(s3, s2 + 300)
    return n, [variant, moves, s2, s3]


def main():
    first = int(sys.argv[1]) if len(sys.argv) > 1 else HANDMADE + 1
    last = int(sys.argv[2]) if len(sys.argv) > 2 else LEVEL_COUNT
    procs = int(sys.argv[3]) if len(sys.argv) > 3 else os.cpu_count() or 1
    data = {}
    if os.path.exists(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)["levels"]
        data = {HANDMADE + 1 + i: v for i, v in enumerate(old)}
    t0 = time.time()
    todo = [n for n in range(first, last + 1)]
    with Pool(procs) as pool:
        for i, (n, row) in enumerate(pool.imap_unordered(calibrate, todo, chunksize=4), 1):
            data[n] = row
            if i % 100 == 0 or i == len(todo):
                el = time.time() - t0
                print(f"{i}/{len(todo)} niveaux, {el:.0f} s écoulées, reste ~{el / i * (len(todo) - i):.0f} s", flush=True)
                save(data)
    save(data)


def save(data):
    rows = []
    for n in range(HANDMADE + 1, LEVEL_COUNT + 1):
        if n not in data:
            break
        rows.append(data[n])
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write('{"format": "variante, coups, seuil 2 étoiles, seuil 3 étoiles (niveaux 21 et suivants)",\n "levels": [\n')
        f.write(",\n".join(json.dumps(r, separators=(",", ":")) for r in rows))
        f.write("\n]}\n")
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
