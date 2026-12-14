"""Menu principal : pluie de gemmes, choix du mode, accès aux autres écrans."""
from __future__ import annotations

import math
import random

import pygame

from .. import config as C
from ..app import Scene
from ..fx import ease_out_back, ease_out_cubic
from ..levels import LEVEL_COUNT
from ..modes import DIFFICULTIES, ClassicRules, TimedRules, ZenRules, rules_from_dict
from ..ui import Button, draw_text


class GemRain:
    """Gemmes qui tombent lentement en tournant, en arrière-plan."""

    def __init__(self, assets, n=26, seed=None):
        self.assets = assets
        self.rnd = random.Random(seed)
        self.items = [self._new(initial=True) for _ in range(n)]

    def _new(self, initial=False):
        r = self.rnd
        size = r.choice([34, 44, 56, 70, 90])
        return {"x": r.uniform(-40, C.W + 40), "y": r.uniform(-C.H, C.H) if initial else r.uniform(-200, -60),
                "vy": r.uniform(18, 45) * (size / 60), "a": r.uniform(0, 360), "spin": r.uniform(-30, 30),
                "c": r.randrange(7), "size": size, "alpha": int(40 + size * 1.2)}

    def update(self, dt):
        for i, g in enumerate(self.items):
            g["y"] += g["vy"] * dt
            g["a"] += g["spin"] * dt
            if g["y"] > C.H + 80:
                self.items[i] = self._new()

    def draw(self, surf):
        for g in sorted(self.items, key=lambda g: g["size"]):
            img = pygame.transform.rotozoom(self.assets.gem(g["c"], None, g["size"]), g["a"], 1)
            img.set_alpha(min(160, g["alpha"]))
            surf.blit(img, img.get_rect(center=(g["x"], g["y"])))


class MenuScene(Scene):
    music = "menu"

    def __init__(self, app, sub="main"):
        super().__init__(app)
        self.rain = GemRain(app.assets)
        self.t = 0.0
        self.sub = sub
        self._build()

    def _build(self):
        st = self.app.storage
        x, w = 760, 440
        self.widgets = []
        if self.sub == "main":
            items = []
            saved = st.data.get("saved_game")
            if saved:
                try:
                    r = rules_from_dict(saved)
                    items.append(("Continuer la partie", f"{r.title}, {r.subtitle.lower()} : {r.score} points",
                                  self.resume, "primary"))
                except Exception:
                    st.data["saved_game"] = None
            adv = st.data["adventure"]
            stars = sum(adv["stars"].values())
            items += [
                ("Classique", "Atteins chaque palier avant la fin du temps", lambda: self._switch("classic"), "secondary"),
                ("Aventure", f"{LEVEL_COUNT:,} niveaux : {stars:,} / {3 * LEVEL_COUNT:,} étoiles".replace(",", "\u202f"), self.adventure, "secondary"),
                ("Contre-la-montre", "Deux minutes pour le meilleur score", lambda: self.start(TimedRules()), "secondary"),
                ("Zen", "Sans chrono, pour se détendre", lambda: self.start(ZenRules()), "secondary"),
            ]
            if not saved:
                items[0] = (items[0][0], items[0][1], items[0][2], "primary")
            y = 120 if saved else 150
            for i, (label, sub, cb, kind) in enumerate(items):
                b = Button((x, y + i * 90, w, 76), label, cb, kind=kind, size=30, sub=sub)
                b.appear = -0.12 * i
                self.widgets.append(b)
            row = [("Scores", self.scores), ("Réglages", self.settings), ("Aide", self.help)]
            if not C.IS_WEB:
                row.append(("Quitter", self.app.quit))
            bw = (w - 12 * (len(row) - 1)) // len(row)
            for i, (label, cb) in enumerate(row):
                b = Button((x + i * (bw + 12), 640, bw, 52), label, cb, kind="ghost", size=22)
                b.appear = -0.12 * (len(items) + i)
                self.widgets.append(b)
        else:  # choix de la difficulté du mode Classique
            for i, key in enumerate(DIFFICULTIES):
                p = DIFFICULTIES[key]
                best = st.best(f"classique-{key}")
                sub = f"{p['size'][0]} × {p['size'][1]}, {p['colors']} couleurs, {p['time']} s"
                if best:
                    sub += f", record {best}"
                b = Button((x, 170 + i * 96, w, 80), p["label"], (lambda k=key: self.start(ClassicRules(k))),
                           kind="primary" if key == "moyen" else "secondary", size=32, sub=sub)
                b.appear = -0.1 * i
                self.widgets.append(b)
            back = Button((x, 470, w, 58), "Retour", lambda: self._switch("main"), kind="ghost", size=24, icon_name="back")
            back.appear = -0.3
            self.widgets.append(back)
        if self.widgets:
            self.widgets[0].focus = False

    def _switch(self, sub):
        self.sub = sub
        self._build()

    # ---- actions
    def start(self, rules):
        from .game import GameScene

        self.app.go(GameScene(self.app, rules))

    def resume(self):
        from .game import GameScene

        saved = self.app.storage.data["saved_game"]
        rules = rules_from_dict(saved)
        self.app.storage.data["saved_game"] = None
        self.app.storage.save()
        self.app.go(GameScene(self.app, rules, saved_board=saved["board"]))

    def adventure(self):
        from .levelselect import LevelSelectScene

        self.app.go(LevelSelectScene(self.app))

    def scores(self):
        from .scores import ScoresScene

        self.app.go(ScoresScene(self.app))

    def settings(self):
        from .settings import SettingsScene

        self.app.go(SettingsScene(self.app))

    def help(self):
        from .help import HelpScene

        self.app.go(HelpScene(self.app))

    # ---- boucle
    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE and self.sub != "main":
            self._switch("main")
            return True
        return super().handle(e)

    def update(self, dt):
        super().update(dt)
        self.t += dt
        self.rain.update(dt)
        for w in self.widgets:
            w.appear = min(1.0, w.appear + dt * 3.5)

    def draw(self, surf):
        a = self.app.assets
        surf.blit(self.app.background, (0, 0))
        self.rain.draw(surf)
        # titre : chaque lettre rebondit à l'arrivée puis ondule doucement
        title = "Gemgem"
        font = a.font(148, 700)
        widths = [font.size(ch)[0] for ch in title]
        total = sum(widths)
        x = 360 - total // 2
        for i, ch in enumerate(title):
            k = ease_out_back(min(1, max(0, (self.t - 0.08 * i) * 2.2)))
            y = 220 - (1 - k) * 160 + math.sin(self.t * 2 + i * 0.7) * 6
            col = C.GEM_COLORS[[0, 3, 4, 2, 1, 5][i]]
            sh = font.render(ch, True, (10, 6, 28))
            surf.blit(sh, sh.get_rect(midleft=(x + 6, y + 9)))
            img = font.render(ch, True, col)
            light = font.render(ch, True, tuple(min(255, c + 90) for c in col))
            # reflet : la moitié haute de la lettre, plus claire
            top = light.subsurface((0, 0, light.get_width(), int(light.get_height() * 0.52)))
            rect = img.get_rect(midleft=(x, y))
            surf.blit(img, rect)
            surf.blit(top, rect)
            x += widths[i]
        k = ease_out_cubic(min(1, max(0, self.t - 0.6) * 2))
        draw_text(surf, "Aligne, fais exploser, enchaîne.", a.font(30, 500), C.TEXT, (360, 330), alpha=int(255 * k))
        best_line = self._records_line()
        if best_line:
            draw_text(surf, best_line, a.font(21, 500), C.MUTED, (360, 372), shadow=False, alpha=int(255 * k))
        if self.sub == "classic":
            draw_text(surf, "Choisis la difficulté", a.font(34, 700), C.GOLD, (980, 120))
        draw_text(surf, f"v{C.VERSION}, d'après Gemgem d'Al Sweigart", a.font(16, 500), C.MUTED, (24, C.H - 16),
                  "bottomleft", shadow=False)
        super().draw(surf)

    def _records_line(self):
        st = self.app.storage
        s = st.data["stats"]
        if s["games"] == 0:
            return ""
        return f"{s['games']} parties, {s['gems']} gemmes détruites, cascade record ×{s['best_combo']}"
