"""Simule les 20 niveaux faits main de l'Aventure avec un joueur automatique pour régler la difficulté :
    python tools/calibrate_levels.py [parties_par_niveau]"""
import random
import statistics
import sys

sys.path.insert(0, ".")
from gemgem.board import Board  # noqa: E402
from gemgem.levels import HANDMADE, level  # noqa: E402
from gemgem.modes import AdventureRules  # noqa: E402


def play(number, seed, skill):
    r = AdventureRules(number)
    rng = random.Random(seed)
    b = Board(*r.size, r.colors, seed=seed)
    b.fill(r.ice)
    while True:
        st = r.status(b)
        if st:
            break
        move = b.best_move() if rng.random() < skill else rng.choice(b.valid_moves())
        steps = b.swap(*move)
        r.on_move()
        for s in steps:
            r.on_step(s)
    if st == "win":
        r.finish_bonus()
    return st == "win", r.score, r.stars()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    for i in range(1, HANDMADE + 1):
        res = [play(i, s, 0.75) for s in range(n)]
        wins = [sc for w, sc, _ in res if w]
        stars = [st for _, _, st in res]
        q = statistics.quantiles(wins, n=10) if len(wins) >= 10 else [0] * 9
        print(f"niveau {i:2d} : victoires {100*len(wins)/n:5.1f} %  score médian {int(statistics.median(wins)) if wins else 0:6d}"
              f"  p50={int(q[4])} p80={int(q[7])}  étoiles 3★ {100*stars.count(3)/n:4.1f} %  2★+ {100*sum(1 for s in stars if s>=2)/n:4.1f} %"
              f"  seuils {level(i)['stars']}  proposés ({int(q[4]) // 100 * 100}, {int(q[8]) // 100 * 100})")
