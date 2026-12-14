"""Meilleurs scores par mode et statistiques générales."""
from __future__ import annotations

import pygame

from .. import config as C
from ..app import Scene
from ..levels import LEVEL_COUNT
from ..ui import Button, draw_text, panel

TABS = [("classique-facile", "Classique facile"), ("classique-moyen", "Classique moyen"),
        ("classique-difficile", "Classique difficile"), ("chrono", "Contre-la-montre")]


class ScoresScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.tab = 0
        self.widgets = []
        for i, (_, label) in enumerate(TABS):
            b = Button((60 + i * 205, 120, 195, 54), label, lambda i=i: self.set_tab(i), kind="secondary", size=20)
            self.widgets.append(b)
        self.widgets.append(Button((40, 30, 170, 54), "Menu", self.back, kind="ghost", size=24, icon_name="back"))
        self._refresh()

    def set_tab(self, i):
        self.tab = i
        self._refresh()

    def _refresh(self):
        for i, b in enumerate(self.widgets[:len(TABS)]):
            b.kind = "primary" if i == self.tab else "secondary"

    def back(self):
        from .menu import MenuScene

        self.app.go(MenuScene(self.app))

    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.back()
                return True
            if e.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.set_tab((self.tab + (1 if e.key == pygame.K_RIGHT else -1)) % len(TABS))
                return True
        return super().handle(e)

    def draw(self, surf):
        a = self.app.assets
        st = self.app.storage
        surf.blit(self.app.background, (0, 0))
        draw_text(surf, "Meilleurs scores", a.font(52, 700), C.GOLD, (C.W // 2, 62))
        panel(surf, (60, 196, 800, 490), radius=24, alpha=220)
        key = TABS[self.tab][0]
        rows = st.top_scores(key)
        if not rows:
            draw_text(surf, "Pas encore de score dans ce mode.", a.font(26, 500), C.MUTED, (460, 430), shadow=False)
        heads = [("#", 100, "midleft"), ("Joueur", 150, "midleft"), ("Score", 560, "midright"),
                 ("Niveau" if key.startswith("classique") else "", 680, "midright"), ("Date", 830, "midright")]
        for text, x, anch in heads:
            draw_text(surf, text, a.font(20, 600), C.MUTED, (x, 230), anch, shadow=False)
        for i, row in enumerate(rows):
            y = 274 + i * 40
            col = C.GOLD if i == 0 else C.TEXT
            draw_text(surf, str(i + 1), a.font(24, 700), col, (100, y), "midleft", shadow=False)
            draw_text(surf, row["name"], a.font(24, 500), col, (150, y), "midleft", shadow=False)
            draw_text(surf, f"{row['score']:,}".replace(",", " "), a.font(24, 600), col, (560, y), "midright", shadow=False)
            if row.get("level"):
                draw_text(surf, str(row["level"]), a.font(22, 500), C.MUTED, (680, y), "midright", shadow=False)
            draw_text(surf, row.get("date", ""), a.font(20, 500), C.MUTED, (830, y), "midright", shadow=False)
        # statistiques
        panel(surf, (890, 120, 330, 566), radius=24, alpha=220)
        s = st.data["stats"]
        adv = st.data["adventure"]
        h, m = divmod(s["time"] // 60, 60)
        stats = [("Parties jouées", s["games"]), ("Gemmes détruites", s["gems"]), ("Pouvoirs créés", s["specials"]),
                 ("Cascade record", f"×{s['best_combo']}"), ("Temps de jeu", f"{h} h {m:02d}"),
                 ("Étoiles Aventure", f"{sum(adv['stars'].values())} / {3 * LEVEL_COUNT}")]
        draw_text(surf, "Statistiques", a.font(30, 700), C.TEXT, (1055, 160))
        for i, (label, val) in enumerate(stats):
            y = 222 + i * 70
            draw_text(surf, label, a.font(19, 500), C.MUTED, (920, y), "midleft", shadow=False)
            draw_text(surf, str(val), a.font(28, 700), C.TEXT, (920, y + 28), "midleft", shadow=False)
        super().draw(surf)
