"""Comment jouer : règles, pouvoirs, modes et commandes."""
from __future__ import annotations

import math

import pygame

from .. import config as C
from ..app import Scene
from ..ui import Button, draw_text, panel, wrap


SECTIONS = [
    ("Le principe", [
        "Échange deux gemmes voisines pour en aligner au moins trois de la même couleur.",
        "Les gemmes alignées disparaissent, d'autres tombent : les cascades multiplient les points (×2, ×3…).",
    ]),
    ("Les modes", [
        "Classique : atteins chaque palier de score avant la fin du temps ; chaque palier rend des secondes.",
        "Aventure : 5 000 niveaux en chapitres de 20, coups limités, objectifs (couleurs, glace, pouvoirs).",
        "Contre-la-montre : deux minutes pour le meilleur score. Zen : sans chrono.",
    ]),
    ("Commandes", [
        "Souris ou doigt : clique deux gemmes voisines, ou fais glisser une gemme.",
        "Clavier : flèches pour se déplacer, Entrée pour choisir, puis une flèche pour échanger.",
        "H : indice. Échap ou P : pause. F11 : plein écran.",
    ]),
]

POWERS = [
    ("bomb", 0, "Bombe", "4 alignées : explose en 3 × 3."),
    ("star", 2, "Étoile", "Alignement en L ou en T : détruit sa ligne et sa colonne."),
    ("cube", -1, "Hypercube", "5 alignées : échange-le avec une gemme pour détruire toute sa couleur."),
    (None, 1, "Combinaisons", "Échange deux pouvoirs entre eux : effet géant (deux bombes, bombe + étoile…)."),
]


class HelpScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.widgets = [Button((40, 30, 170, 54), "Menu", self.back, kind="ghost", size=24, icon_name="back")]
        self.t = 0.0

    def back(self):
        from .menu import MenuScene

        self.app.go(MenuScene(self.app))

    def handle(self, e):
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.back()
            return True
        return super().handle(e)

    def update(self, dt):
        super().update(dt)
        self.t += dt

    def draw(self, surf):
        a = self.app.assets
        surf.blit(self.app.background, (0, 0))
        draw_text(surf, "Comment jouer", a.font(52, 700), C.GOLD, (C.W // 2, 62))
        panel(surf, (40, 110, 700, 580), radius=26, alpha=215)
        y = 140
        for title, lines in SECTIONS:
            draw_text(surf, title, a.font(27, 700), C.AQUA, (70, y), "midleft")
            y += 32
            for ln in lines:
                for part in wrap(ln, a.font(20, 500), 640):
                    draw_text(surf, part, a.font(20, 500), C.TEXT, (70, y), "midleft", shadow=False)
                    y += 25
                y += 5
            y += 10
        panel(surf, (770, 110, 470, 580), radius=26, alpha=215)
        draw_text(surf, "Les pouvoirs", a.font(28, 700), C.AQUA, (800, 140), "midleft")
        y = 200
        for special, color, name, text in POWERS:
            if special:
                img = a.gem(color, special, 76)
                if special == "cube":
                    img = pygame.transform.rotozoom(img, (self.t * 90) % 360, 1)
            else:
                img = a.gem(color, "bomb", 56)
                img2 = a.gem(3, "star", 56)
                surf.blit(img2, img2.get_rect(center=(845, y + 14)))
            g = a.glow(C.GEM_COLORS[color] if color >= 0 else (255, 255, 255), 50, 0.5 + 0.2 * math.sin(self.t * 3))
            surf.blit(g, g.get_rect(center=(830, y)), special_flags=pygame.BLEND_ADD)
            surf.blit(img, img.get_rect(center=(830 if special else 815, y if special else y - 10)))
            draw_text(surf, name, a.font(25, 700), C.TEXT, (890, y - 20), "midleft", shadow=False)
            for i, part in enumerate(wrap(text, a.font(19, 500), 320)):
                draw_text(surf, part, a.font(19, 500), C.MUTED, (890, y + 10 + i * 24), "midleft", shadow=False)
            y += 118
        super().draw(surf)
