"""Logique pure du plateau (aucune dépendance à Pygame) : entièrement testable.

Vocabulaire
-----------
- Le plateau est une grille ``grid[x][y]`` (x = colonne, y = ligne, 0 en haut).
- Une gemme a une couleur (0 .. couleurs-1) et éventuellement un pouvoir :
    * ``bomb``  (alignement de 4)       : explose en 3 × 3 ;
    * ``star``  (alignement en L ou T)   : détruit sa ligne et sa colonne ;
    * ``cube``  (alignement de 5 ou +)   : sans couleur ; échangé avec une gemme,
      il détruit toutes les gemmes de cette couleur.
- La glace (``ice``) recouvre certaines cases : chaque destruction sur la case
  retire une couche.

Chaque action renvoie une liste d'« étapes » (dictionnaires) que l'interface
anime dans l'ordre : ``swap``, ``resolve`` (destructions, créations, explosions),
``fall`` (chutes et nouvelles gemmes) et ``shuffle`` (mélange).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

BOMB, STAR, CUBE = "bomb", "star", "cube"
CUBE_COLOR = -1

POINTS_PER_GEM = 10
CREATE_BONUS = {BOMB: 50, STAR: 100, CUBE: 200}


@dataclass
class Gem:
    color: int
    special: str | None = None
    id: int = 0

    def to_list(self) -> list:
        return [self.color, self.special, self.id]


Cell = tuple[int, int]


class Board:
    def __init__(self, width: int = 8, height: int = 8, colors: int = 7, seed: int | None = None):
        if colors < 4:
            raise ValueError("Il faut au moins 4 couleurs")
        self.w, self.h, self.colors = width, height, colors
        self.rng = random.Random(seed)
        self.grid: list[list[Gem | None]] = [[None] * height for _ in range(width)]
        self.ice: list[list[int]] = [[0] * height for _ in range(width)]
        self._next_id = 1

    # ------------------------------------------------------------------ outils
    def _gem(self, color: int, special: str | None = None) -> Gem:
        g = Gem(color, special, self._next_id)
        self._next_id += 1
        return g

    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.w and 0 <= y < self.h

    def get(self, x: int, y: int) -> Gem | None:
        return self.grid[x][y] if self.inside(x, y) else None

    def cells(self):
        for x in range(self.w):
            for y in range(self.h):
                yield x, y

    @staticmethod
    def adjacent(a: Cell, b: Cell) -> bool:
        return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1

    def _color_at(self, x: int, y: int) -> int | None:
        g = self.get(x, y)
        if g is None or g.color == CUBE_COLOR:
            return None
        return g.color

    def ice_left(self) -> int:
        return sum(sum(col) for col in self.ice)

    # ------------------------------------------------------- remplissage initial
    def fill(self, ice_cells: dict[Cell, int] | None = None) -> None:
        """Remplit le plateau sans alignement tout fait et avec au moins un coup."""
        for _ in range(500):
            for x, y in self.cells():
                choices = list(range(self.colors))
                if x >= 2 and self._color_at(x - 1, y) == self._color_at(x - 2, y):
                    c = self._color_at(x - 1, y)
                    if c in choices:
                        choices.remove(c)
                if y >= 2 and self._color_at(x, y - 1) == self._color_at(x, y - 2):
                    c = self._color_at(x, y - 1)
                    if c in choices:
                        choices.remove(c)
                self.grid[x][y] = self._gem(self.rng.choice(choices))
            if self.valid_moves(limit=1):
                break
        if ice_cells:
            for (x, y), n in ice_cells.items():
                if self.inside(x, y):
                    self.ice[x][y] = n

    # --------------------------------------------------------- alignements
    def find_runs(self) -> list[tuple[list[Cell], str, int]]:
        """Suites de 3 gemmes ou plus de même couleur : (cases, 'h'|'v', couleur)."""
        runs = []
        for y in range(self.h):
            x = 0
            while x < self.w:
                c = self._color_at(x, y)
                n = 1
                while c is not None and self._color_at(x + n, y) == c:
                    n += 1
                if c is not None and n >= 3:
                    runs.append(([(x + i, y) for i in range(n)], "h", c))
                x += n
        for x in range(self.w):
            y = 0
            while y < self.h:
                c = self._color_at(x, y)
                n = 1
                while c is not None and self._color_at(x, y + n) == c:
                    n += 1
                if c is not None and n >= 3:
                    runs.append(([(x, y + i) for i in range(n)], "v", c))
                y += n
        return runs

    def find_groups(self) -> list[dict]:
        """Regroupe les suites de même couleur qui se croisent (formes en L / T)."""
        runs = self.find_runs()
        parent = list(range(len(runs)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i in range(len(runs)):
            for j in range(i + 1, len(runs)):
                if runs[i][2] == runs[j][2] and set(runs[i][0]) & set(runs[j][0]):
                    parent[root(i)] = root(j)
        groups: dict[int, dict] = {}
        for i, run in enumerate(runs):
            g = groups.setdefault(root(i), {"cells": set(), "runs": [], "color": run[2]})
            g["cells"] |= set(run[0])
            g["runs"].append(run)
        return list(groups.values())

    @staticmethod
    def classify(group: dict) -> str | None:
        longest = max(len(r[0]) for r in group["runs"])
        orients = {r[1] for r in group["runs"]}
        if longest >= 5:
            return CUBE
        if len(orients) == 2:
            return STAR
        if longest == 4:
            return BOMB
        return None

    def _match_through(self, x: int, y: int) -> bool:
        """Y a-t-il un alignement passant par (x, y) ? (test local, rapide)"""
        c = self._color_at(x, y)
        if c is None:
            return False
        n = 1
        i = x - 1
        while self._color_at(i, y) == c:
            n += 1
            i -= 1
        i = x + 1
        while self._color_at(i, y) == c:
            n += 1
            i += 1
        if n >= 3:
            return True
        n = 1
        j = y - 1
        while self._color_at(x, j) == c:
            n += 1
            j -= 1
        j = y + 1
        while self._color_at(x, j) == c:
            n += 1
            j += 1
        return n >= 3

    def _raw_swap(self, a: Cell, b: Cell) -> None:
        (ax, ay), (bx, by) = a, b
        self.grid[ax][ay], self.grid[bx][by] = self.grid[bx][by], self.grid[ax][ay]

    def is_valid_swap(self, a: Cell, b: Cell) -> bool:
        if not (self.inside(*a) and self.inside(*b) and self.adjacent(a, b)):
            return False
        ga, gb = self.get(*a), self.get(*b)
        if ga is None or gb is None:
            return False
        if ga.special == CUBE or gb.special == CUBE or (ga.special and gb.special):
            return True
        self._raw_swap(a, b)
        ok = self._match_through(*a) or self._match_through(*b)
        self._raw_swap(a, b)
        return ok

    def valid_moves(self, limit: int | None = None) -> list[tuple[Cell, Cell]]:
        moves = []
        for x, y in self.cells():
            for nx, ny in ((x + 1, y), (x, y + 1)):
                if self.inside(nx, ny) and self.is_valid_swap((x, y), (nx, ny)):
                    moves.append(((x, y), (nx, ny)))
                    if limit and len(moves) >= limit:
                        return moves
        return moves

    def best_move(self) -> tuple[Cell, Cell] | None:
        """Coup conseillé : celui qui détruit le plus, avec un bonus pour les pouvoirs."""
        best, best_score = None, -1.0
        for a, b in self.valid_moves():
            ga, gb = self.get(*a), self.get(*b)
            if ga.special == CUBE or gb.special == CUBE or (ga.special and gb.special):
                score = 30.0
            else:
                self._raw_swap(a, b)
                score = 0.0
                for g in self.find_groups():
                    if a in g["cells"] or b in g["cells"]:
                        score += len(g["cells"]) + {None: 0, BOMB: 4, STAR: 6, CUBE: 10}[self.classify(g)]
                        score += sum(1 for c in g["cells"] if self.get(*c).special) * 3
                        score += sum(1 for c in g["cells"] if self.ice[c[0]][c[1]]) * 2
                self._raw_swap(a, b)
            score += self.rng.random() * 0.5
            if score > best_score:
                best, best_score = (a, b), score
        return best

    # --------------------------------------------------------------- explosions
    def _blast_area(self, cell: Cell, gem: Gem) -> tuple[set[Cell], dict]:
        x, y = cell
        if gem.special == BOMB:
            area = {(i, j) for i in range(x - 1, x + 2) for j in range(y - 1, y + 2) if self.inside(i, j)}
            return area, {"type": BOMB, "x": x, "y": y, "radius": 1}
        if gem.special == STAR:
            area = {(i, y) for i in range(self.w)} | {(x, j) for j in range(self.h)}
            return area, {"type": STAR, "x": x, "y": y}
        if gem.special == CUBE:
            present = [g.color for col in self.grid for g in col if g and g.color != CUBE_COLOR]
            color = self.rng.choice(present) if present else 0
            area = {c for c in self.cells() if self._color_at(*c) == color} | {cell}
            return area, {"type": CUBE, "x": x, "y": y, "color": color}
        return set(), {}

    def _combo(self, a: Cell, b: Cell) -> tuple[set[Cell], list[dict], list[dict], set[Cell]]:
        """Échange impliquant un cube ou deux pouvoirs. Renvoie
        (cases à détruire, explosions, gemmes transformées, pouvoirs déjà consommés)."""
        ga, gb = self.get(*a), self.get(*b)
        bx, by = b
        blasts, transformed = [], []
        consumed = {a, b}
        if ga.special == CUBE and gb.special == CUBE:
            area = set(self.cells())
            blasts.append({"type": "nova", "x": bx, "y": by})
        elif CUBE in (ga.special, gb.special):
            cube_cell, other_cell = (a, b) if ga.special == CUBE else (b, a)
            other = self.get(*other_cell)
            targets = {c for c in self.cells() if self._color_at(*c) == other.color}
            area = targets | {cube_cell, other_cell}
            blasts.append({"type": CUBE, "x": cube_cell[0], "y": cube_cell[1], "color": other.color,
                           "targets": sorted(targets)})
            if other.special in (BOMB, STAR):
                # Toutes les gemmes de la couleur prennent le pouvoir, puis explosent.
                for c in targets:
                    g = self.get(*c)
                    if c != other_cell and g.special is None:
                        g.special = other.special
                        transformed.append({"id": g.id, "x": c[0], "y": c[1], "special": other.special})
                consumed = {cube_cell}
        else:
            kinds = {ga.special, gb.special}
            if kinds == {BOMB}:
                area = {(i, j) for i in range(bx - 2, bx + 3) for j in range(by - 2, by + 3) if self.inside(i, j)}
                blasts.append({"type": BOMB, "x": bx, "y": by, "radius": 2})
            elif kinds == {STAR}:
                area = {(i, a[1]) for i in range(self.w)} | {(a[0], j) for j in range(self.h)}
                area |= {(i, by) for i in range(self.w)} | {(bx, j) for j in range(self.h)}
                blasts.append({"type": STAR, "x": a[0], "y": a[1]})
                blasts.append({"type": STAR, "x": bx, "y": by})
            else:  # bombe + étoile : trois lignes et trois colonnes
                area = set()
                for d in (-1, 0, 1):
                    area |= {(i, by + d) for i in range(self.w) if self.inside(i, by + d)}
                    area |= {(bx + d, j) for j in range(self.h) if self.inside(bx + d, j)}
                blasts.append({"type": "cross3", "x": bx, "y": by})
        return area, blasts, transformed, consumed

    # ------------------------------------------------------------------ coups
    def swap(self, a: Cell, b: Cell) -> list[dict] | None:
        """Joue l'échange a <-> b. Renvoie les étapes à animer, ou None si le coup est refusé."""
        if not self.is_valid_swap(a, b):
            return None
        ga, gb = self.get(*a), self.get(*b)
        self._raw_swap(a, b)
        steps: list[dict] = [{"kind": "swap", "a": a, "b": b, "ids": (ga.id, gb.id)}]
        ga, gb = self.get(*a), self.get(*b)  # après échange
        if ga.special == CUBE or gb.special == CUBE or (ga.special and gb.special):
            forced = self._combo(a, b)
            steps += self._resolve(swap_cells={a, b}, forced=forced)
        else:
            steps += self._resolve(swap_cells={a, b})
        return steps

    def _resolve(self, swap_cells: set[Cell] | None = None, forced=None) -> list[dict]:
        steps: list[dict] = []
        wave = 0
        while True:
            groups = self.find_groups()
            if not groups and not forced:
                break
            wave += 1
            to_clear: set[Cell] = set()
            creations: list[tuple[Cell, int, str]] = []
            blasts: list[dict] = []
            transformed: list[dict] = []
            processed: set[Cell] = set()

            for g in groups:
                to_clear |= g["cells"]
                special = self.classify(g)
                if special:
                    in_swap = [c for c in g["cells"] if swap_cells and c in swap_cells]
                    if in_swap:
                        pos = in_swap[0]
                    else:
                        run = max(g["runs"], key=lambda r: len(r[0]))[0]
                        if special == STAR:
                            # le coin / croisement du L ou du T
                            counts = {}
                            for r in g["runs"]:
                                for c in r[0]:
                                    counts[c] = counts.get(c, 0) + 1
                            pos = max(counts, key=counts.get)
                        else:
                            pos = run[len(run) // 2]
                    creations.append((pos, CUBE_COLOR if special == CUBE else g["color"], special))

            if forced:
                area, fblasts, transformed, consumed = forced
                to_clear |= area
                blasts += fblasts
                processed |= consumed
                forced = None

            # Réactions en chaîne des pouvoirs touchés.
            queue = [c for c in to_clear if self.get(*c) and self.get(*c).special and c not in processed]
            while queue:
                c = queue.pop()
                if c in processed:
                    continue
                processed.add(c)
                area, info = self._blast_area(c, self.get(*c))
                blasts.append(info)
                for cc in area:
                    g = self.get(*cc)
                    if g is not None and cc not in to_clear:
                        to_clear.add(cc)
                        if g.special and cc not in processed:
                            queue.append(cc)

            cleared, ice_hits = [], []
            for c in sorted(to_clear):
                g = self.get(*c)
                if g is None:
                    continue
                cleared.append({"id": g.id, "x": c[0], "y": c[1], "color": g.color, "special": g.special})
                self.grid[c[0]][c[1]] = None
                if self.ice[c[0]][c[1]] > 0:
                    self.ice[c[0]][c[1]] -= 1
                    ice_hits.append({"x": c[0], "y": c[1], "left": self.ice[c[0]][c[1]]})

            created = []
            used = set()
            for pos, color, special in creations:
                if pos in used:
                    continue
                used.add(pos)
                g = self._gem(color, special)
                self.grid[pos[0]][pos[1]] = g
                created.append({"id": g.id, "x": pos[0], "y": pos[1], "color": color, "special": special})

            points = len(cleared) * POINTS_PER_GEM * wave + sum(CREATE_BONUS[c["special"]] for c in created)
            cx = sum(c["x"] for c in cleared) / max(1, len(cleared))
            cy = sum(c["y"] for c in cleared) / max(1, len(cleared))
            steps.append({
                "kind": "resolve", "wave": wave, "cleared": cleared, "created": created,
                "blasts": [b for b in blasts if b], "transformed": transformed, "ice": ice_hits,
                "points": points, "at": (cx, cy),
            })
            steps.append(self._gravity())
            swap_cells = None

        if steps and not self.valid_moves(limit=1):
            steps.append(self.shuffle())
        return steps

    def _gravity(self) -> dict:
        moves, spawns = [], []
        for x in range(self.w):
            column = [g for g in self.grid[x] if g is not None]
            empty = self.h - len(column)
            # chutes des gemmes existantes (de bas en haut)
            new_col: list[Gem | None] = [None] * empty + column
            for to_y, g in enumerate(new_col):
                if g is None:
                    continue
                from_y = self.grid[x].index(g)
                if from_y != to_y:
                    moves.append({"id": g.id, "x": x, "from_y": from_y, "to_y": to_y})
            # nouvelles gemmes qui tombent du haut
            for i in range(empty):
                g = self._gem(self.rng.randrange(self.colors))
                new_col[i] = g
                spawns.append({"id": g.id, "x": x, "from_y": i - empty, "to_y": i, "color": g.color})
            self.grid[x] = new_col
        return {"kind": "fall", "moves": moves, "spawns": spawns}

    def shuffle(self) -> dict:
        """Mélange les gemmes jusqu'à obtenir un plateau sans alignement et avec un coup."""
        positions = list(self.cells())
        gems = [self.get(*c) for c in positions]
        before = {g.id: c for g, c in zip(gems, positions)}
        for attempt in range(300):
            self.rng.shuffle(gems)
            for (x, y), g in zip(positions, gems):
                self.grid[x][y] = g
            if not self.find_runs() and self.valid_moves(limit=1):
                break
            if attempt > 150:  # plateau vraiment bloqué : on change quelques couleurs
                g = self.rng.choice([g for g in gems if g.special is None])
                g.color = self.rng.randrange(self.colors)
        moves = [{"id": g.id, "from": before[g.id], "to": (x, y)} for (x, y), g in zip(positions, gems)]
        return {"kind": "shuffle", "moves": moves}

    # --------------------------------------------------------- sauvegarde
    def to_dict(self) -> dict:
        return {
            "w": self.w, "h": self.h, "colors": self.colors, "next_id": self._next_id,
            "grid": [[g.to_list() if g else None for g in col] for col in self.grid],
            "ice": self.ice,
        }

    @classmethod
    def from_dict(cls, d: dict, seed: int | None = None) -> "Board":
        b = cls(d["w"], d["h"], d["colors"], seed)
        b._next_id = d["next_id"]
        b.grid = [[Gem(*g) if g else None for g in col] for col in d["grid"]]
        b.ice = d["ice"]
        return b
