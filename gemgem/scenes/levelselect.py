"""Carte du mode Aventure : 5 000 niveaux répartis en chapitres de 20, étoiles, niveaux verrouillés."""
from __future__ import annotations

import math

import pygame

from .. import config as C
from ..app import Scene
from ..levels import CHAPTER, LEVEL_COUNT, chapter_of, is_boss, level
from ..modes import AdventureRules
from ..ui import Button, draw_text, icon, star_shape

CHAPTERS = (LEVEL_COUNT + CHAPTER - 1) // CHAPTER


def fmt(n: int) -> str:
    return f"{n:,}".replace(",", " ")


class LevelButton(Button):
    def __init__(self, rect, number, stars, locked, on_click):
        super().__init__(rect, str(number), on_click)
        self.number, self.stars, self.locked = number, stars, locked
        self.boss = is_boss(number)
        self.enabled = not locked

    def draw(self, surf, assets):
        r = self.rect.copy()
        r.y -= int(4 * self.lift)
        c = r.center
        rad = r.w // 2
        if self.boss:
            # couronne de pointes pour les défis de chapitre
            pts = []
            for k in range(24):
                a = k * math.pi / 12
                rr = rad + (14 if k % 2 == 0 else 5)
                pts.append((c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)))
            pygame.draw.polygon(surf, (150, 60, 90) if not self.locked else (50, 40, 90), pts)
        if self.locked:
            pygame.draw.circle(surf, (36, 30, 76), c, rad)
            pygame.draw.circle(surf, (60, 52, 110), c, rad, 3)
            icon(surf, "lock", (c[0], c[1] - 8), 26, (110, 100, 170))
            draw_text(surf, str(self.number), assets.font(18, 600), (110, 100, 170), (c[0], c[1] + 22), shadow=False)
            return
        done = self.stars > 0
        base = C.GOLD if done else (C.DANGER if self.boss else C.PANEL_LIGHT)
        pygame.draw.circle(surf, C.GOLD_DARK if done else (26, 20, 60), (c[0], c[1] + 5), rad)
        pygame.draw.circle(surf, tuple(min(255, int(v + 25 * self.lift)) for v in base), c, rad)
        pygame.draw.circle(surf, (255, 255, 255), c, rad, 3 if (self.focus or self.lift > 0.5) else 1)
        size = 34 if self.number < 100 else 30 if self.number < 1000 else 25
        draw_text(surf, str(self.number), assets.font(size, 700), C.INK if done else C.TEXT, (c[0], c[1] - 2),
                  shadow=not done)
        for i in range(3):
            star_shape(surf, (c[0] + (i - 1) * 24, r.bottom + 16), 11, C.GOLD if i < self.stars else (60, 52, 108),
                       (18, 12, 40))


class LevelSelectScene(Scene):
    music = "menu"

    def __init__(self, app, chapter: int | None = None):
        super().__init__(app)
        adv = app.storage.data["adventure"]
        self.adv = adv
        self.total = sum(adv["stars"].values())
        current = min(max(1, adv["unlocked"]), LEVEL_COUNT)
        # premier niveau débloqué pas encore réussi : c'est là qu'on ouvre la carte
        self.current = next((n for n in range(1, current + 1) if adv["stars"].get(str(n), 0) == 0), current)
        self.t = 0.0
        self.slide = 0.0
        self.show(chapter or chapter_of(self.current))

    # ------------------------------------------------------------------ pages
    def show(self, chapter, direction=0):
        self.chapter = max(1, min(CHAPTERS, chapter))
        self.slide = 60 * direction
        adv = self.adv
        first = (self.chapter - 1) * CHAPTER + 1
        self.levels = []
        for i in range(CHAPTER):
            n = first + i
            if n > LEVEL_COUNT:
                break
            col, row = i % 5, i // 5
            # chemin en zigzag : les rangées alternent de sens
            x = 260 + (col if row % 2 == 0 else 4 - col) * 190
            y = 214 + row * 120
            self.levels.append(LevelButton((x - 42, y - 42, 84, 84), n, adv["stars"].get(str(n), 0), n > adv["unlocked"],
                                           lambda n=n: self.play(n)))
        self.path = [b.rect.center for b in self.levels]
        nav = [
            Button((40, 30, 170, 54), "Menu", self.back, kind="ghost", size=24, icon_name="back"),
            Button((30, 340, 64, 80), "‹", lambda: self.turn(-1), kind="ghost", size=48),
            Button((C.W - 94, 340, 64, 80), "›", lambda: self.turn(1), kind="ghost", size=48),
            Button((30, 440, 64, 54), "−10", lambda: self.turn(-10), kind="ghost", size=20),
            Button((C.W - 94, 440, 64, 54), "+10", lambda: self.turn(10), kind="ghost", size=20),
        ]
        self.btn_current = Button((C.W - 300, 84, 250, 42), f"Niveau {fmt(self.current)}", self.go_current,
                                  kind="ghost", size=20, icon_name="play")
        nav.append(self.btn_current)
        nav[1].enabled = nav[3].enabled = self.chapter > 1
        nav[2].enabled = nav[4].enabled = self.chapter < CHAPTERS
        self.btn_current.visible = chapter_of(self.current) != self.chapter
        self.widgets = self.levels + nav
        target = next((b for b in self.levels if b.number == self.current), None) \
            or next((b for b in self.levels if not b.locked), None)
        if target:
            target.focus = True
        first_n, last_n = first, first + len(self.levels) - 1
        self.chapter_stars = sum(adv["stars"].get(str(n), 0) for n in range(first_n, last_n + 1))

    def turn(self, delta):
        new = max(1, min(CHAPTERS, self.chapter + delta))
        if new != self.chapter:
            self.app.audio.play("swap", 0.5)
            self.show(new, 1 if delta > 0 else -1)

    def go_current(self):
        self.show(chapter_of(self.current), 1 if chapter_of(self.current) > self.chapter else -1)

    def play(self, n):
        from .game import GameScene

        self.app.go(GameScene(self.app, AdventureRules(n)))

    def back(self):
        from .menu import MenuScene

        self.app.go(MenuScene(self.app))

    # ------------------------------------------------------------------ entrées
    def handle(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.back()
                return True
            if e.key == pygame.K_PAGEDOWN:
                self.turn(1)
                return True
            if e.key == pygame.K_PAGEUP:
                self.turn(-1)
                return True
            if e.key == pygame.K_HOME:
                self.go_current()
                return True
            if e.key in (pygame.K_LEFT, pygame.K_RIGHT):
                step = 1 if e.key == pygame.K_RIGHT else -1
                focused = next((b for b in self.levels if b.focus), None)
                avail = [b for b in self.levels if not b.locked]
                if focused and avail and focused is (avail[-1] if step > 0 else avail[0]):
                    self.turn(step)  # au bord de la page : chapitre voisin
                    return True
                self.move_focus(step)
                return True
        if e.type == pygame.MOUSEWHEEL:
            self.turn(-1 if e.y > 0 else 1)
            return True
        return super().handle(e)

    def update(self, dt):
        super().update(dt)
        self.t += dt
        self.slide *= max(0.0, 1 - dt * 12)

    # ------------------------------------------------------------------ dessin
    def draw(self, surf):
        a = self.app.assets
        surf.blit(self.app.background, (0, 0))
        draw_text(surf, "Aventure", a.font(50, 700), C.GOLD, (C.W // 2, 48))
        draw_text(surf, f"Chapitre {fmt(self.chapter)} / {fmt(CHAPTERS)}", a.font(26, 600), C.TEXT, (C.W // 2, 96))
        draw_text(surf, f"{self.chapter_stars} / {3 * len(self.levels)} étoiles dans ce chapitre", a.font(18, 500),
                  C.MUTED, (C.W // 2, 128), shadow=False)
        star_shape(surf, (C.W - 270, 48), 20, C.GOLD, (20, 14, 40))
        draw_text(surf, f"{fmt(self.total)} / {fmt(3 * LEVEL_COUNT)}", a.font(28, 600), C.TEXT, (C.W - 242, 48), "midleft")
        dx = int(self.slide)
        for b in self.levels:
            b.rect.x += dx
        path = [(x + dx, y) for x, y in self.path]
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            dist = math.hypot(x2 - x1, y2 - y1)
            for k in range(0, int(dist), 18):
                t = k / dist
                pygame.draw.circle(surf, (90, 80, 150), (int(x1 + (x2 - x1) * t), int(y1 + (y2 - y1) * t)), 3)
        super().draw(surf)
        for b in self.levels:
            b.rect.x -= dx
        focused = next((w for w in self.levels if w.focus or w.hover), None)
        if focused and not focused.locked:
            draw_text(surf, level(focused.number)["tip"], a.font(22, 500), C.TEXT, (C.W // 2, C.H - 26), shadow=False)
        else:
            draw_text(surf, "Molette, flèches ou Page préc./suiv. pour changer de chapitre", a.font(18, 500), C.MUTED,
                      (C.W // 2, C.H - 26), shadow=False)
