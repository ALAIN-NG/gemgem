"""Règles des quatre modes de jeu. Indépendant de Pygame (testable).

Chaque mode reçoit les étapes produites par le plateau (``on_step``) et dit si
la partie est finie (``status``).
"""
from __future__ import annotations

from .board import BOMB, CUBE, STAR
from .levels import ice_for, level

DIFFICULTIES = {
    "facile": dict(size=(8, 8), colors=6, time=120, bonus=40, base=600, step=300, label="Facile"),
    "moyen": dict(size=(9, 8), colors=7, time=100, bonus=30, base=800, step=400, label="Moyen"),
    "difficile": dict(size=(10, 9), colors=7, time=80, bonus=25, base=1000, step=500, label="Difficile"),
}

END_BONUS_PER_MOVE = 150


class Rules:
    key = ""
    title = ""
    subtitle = ""
    size = (8, 8)
    colors = 6
    time_left: float | None = None
    moves_left: int | None = None

    def __init__(self):
        self.score = 0
        self.gems = 0
        self.specials = 0
        self.best_wave = 0
        self.collected = [0] * 7
        self.created = {BOMB: 0, STAR: 0, CUBE: 0}
        self.events: list[tuple] = []  # messages pour l'interface : ("levelup", n), ("time", s)…

    # ---- comptage commun
    def on_step(self, step: dict) -> None:
        if step["kind"] != "resolve":
            return
        self.score += step["points"]
        self.best_wave = max(self.best_wave, step["wave"])
        for c in step["cleared"]:
            self.gems += 1
            if 0 <= c["color"] < 7:
                self.collected[c["color"]] += 1
        for c in step["created"]:
            self.specials += 1
            self.created[c["special"]] += 1

    def on_move(self) -> None:
        """Appelé à chaque coup valide joué."""
        if self.moves_left is not None:
            self.moves_left -= 1

    def update(self, dt: float) -> None:
        if self.time_left is not None:
            self.time_left = max(0.0, self.time_left - dt)

    def status(self, board) -> str | None:
        """None (en cours), 'win' ou 'lose'."""
        return None

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in ("score", "gems", "specials", "best_wave", "collected",
                                               "time_left", "moves_left")} | {"created": dict(self.created)}

    def load(self, d: dict) -> None:
        for k, v in d.items():
            setattr(self, k, v)


class ClassicRules(Rules):
    """Atteindre le score du niveau avant la fin du temps ; chaque niveau rapporte du temps."""

    def __init__(self, difficulty: str = "moyen"):
        super().__init__()
        self.difficulty = difficulty
        p = DIFFICULTIES[difficulty]
        self.key = f"classique-{difficulty}"
        self.title = "Classique"
        self.subtitle = p["label"]
        self.size, self.colors = p["size"], p["colors"]
        self.time_left = float(p["time"])
        self.level = 1
        self.level_points = 0

    def target(self) -> int:
        p = DIFFICULTIES[self.difficulty]
        return p["base"] + p["step"] * (self.level - 1)

    def on_step(self, step):
        before = self.score
        super().on_step(step)
        self.level_points += self.score - before
        while self.level_points >= self.target():
            self.level_points -= self.target()
            self.level += 1
            bonus = DIFFICULTIES[self.difficulty]["bonus"]
            self.time_left += bonus
            self.events.append(("levelup", self.level, bonus))

    def status(self, board):
        return "lose" if self.time_left <= 0 else None

    def to_dict(self):
        return super().to_dict() | {"level": self.level, "level_points": self.level_points, "difficulty": self.difficulty}


class TimedRules(Rules):
    """Deux minutes pour le meilleur score ; chaque pouvoir créé rend 2 secondes."""

    key = "chrono"
    title = "Contre-la-montre"
    subtitle = "2 minutes"
    size, colors = (8, 8), 7

    def __init__(self):
        super().__init__()
        self.time_left = 120.0

    def on_step(self, step):
        super().on_step(step)
        if step["kind"] == "resolve" and step["created"]:
            extra = 2 * len(step["created"])
            self.time_left += extra
            self.events.append(("time", extra))

    def status(self, board):
        return "lose" if self.time_left <= 0 else None


class ZenRules(Rules):
    key = "zen"
    title = "Zen"
    subtitle = "Sans limite"
    size, colors = (8, 8), 6


class AdventureRules(Rules):
    def __init__(self, number: int, level_def: dict | None = None):
        super().__init__()
        self.number = number
        lv = level_def or level(number)
        self.level_def = lv
        self.key = f"aventure-{number}"
        self.title = f"Aventure {number}"
        self.subtitle = lv["tip"]
        self.size, self.colors = lv["size"], lv["colors"]
        self.moves_left = lv["moves"]
        self.goals = lv["goals"]
        self.ice = ice_for(lv)
        self.ice_total = sum(self.ice.values())
        self.ice_left = self.ice_total
        self.end_bonus = 0

    def goal_progress(self, goal: dict) -> tuple[int, int]:
        t = goal["type"]
        if t == "score":
            return min(self.score, goal["value"]), goal["value"]
        if t == "collect":
            return min(self.collected[goal["color"]], goal["count"]), goal["count"]
        if t == "ice":
            return self.ice_total - self.ice_left, self.ice_total
        if t == "special":
            n = sum(self.created.values()) if goal["kind"] == "any" else self.created[goal["kind"]]
            return min(n, goal["count"]), goal["count"]
        raise ValueError(t)

    def goals_done(self) -> bool:
        return all(done >= need for done, need in (self.goal_progress(g) for g in self.goals))

    def status(self, board):
        self.ice_left = board.ice_left()
        if self.goals_done():
            return "win"
        if self.moves_left <= 0:
            return "lose"
        return None

    def finish_bonus(self) -> int:
        """Bonus des coups restants, ajouté au score en cas de victoire."""
        self.end_bonus = max(0, self.moves_left) * END_BONUS_PER_MOVE
        self.score += self.end_bonus
        return self.end_bonus

    def stars(self) -> int:
        if not self.goals_done():
            return 0
        s2, s3 = self.level_def["stars"]
        return 3 if self.score >= s3 else 2 if self.score >= s2 else 1

    def to_dict(self):
        return super().to_dict() | {"number": self.number, "ice_left": self.ice_left}


def rules_from_dict(d: dict) -> Rules:
    kind = d["kind"]
    if kind == "classique":
        r = ClassicRules(d["state"]["difficulty"])
    elif kind == "chrono":
        r = TimedRules()
    elif kind == "zen":
        r = ZenRules()
    else:
        r = AdventureRules(d["state"]["number"])
    r.load({k: v for k, v in d["state"].items() if k not in ("difficulty", "number")})
    return r


def rules_kind(r: Rules) -> str:
    return {ClassicRules: "classique", TimedRules: "chrono", ZenRules: "zen", AdventureRules: "aventure"}[type(r)]
