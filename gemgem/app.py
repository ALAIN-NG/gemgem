"""Boucle principale, gestion des écrans (scènes) et mise à l'échelle de la fenêtre.

La boucle est asynchrone (``await asyncio.sleep(0)`` à chaque image) : c'est ce
qui permet à pygbag d'exécuter le même code dans un navigateur.
"""
from __future__ import annotations

import asyncio
import os

import pygame

try:  # dans le navigateur (pygbag), le module son n'est pas chargé automatiquement
    import pygame.mixer  # noqa: F401
except ImportError:
    pass

from . import config
from .assets import Assets, crystal_background
from .audio import Audio
from .storage import Storage
from .ui import Widget


class Scene:
    music: str | None = "menu"

    def __init__(self, app: "App"):
        self.app = app
        self.widgets: list[Widget] = []
        self.focus_index = -1

    # ---- cycle de vie
    def enter(self):
        pass

    def leave(self):
        pass

    # ---- navigation au clavier entre les widgets
    def _focusables(self):
        return [w for w in self.widgets if w.visible and w.enabled and w.focusable]

    def move_focus(self, delta):
        items = self._focusables()
        if not items:
            return
        cur = next((i for i, w in enumerate(items) if w.focus), -1)
        for w in items:
            w.focus = False
        nxt = (cur + delta) % len(items) if cur >= 0 else (0 if delta > 0 else len(items) - 1)
        items[nxt].focus = True

    def handle(self, e):
        for w in list(self.widgets):
            if w.visible and w.handle(e):
                return True
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_DOWN, pygame.K_TAB):
                self.move_focus(1)
                return True
            if e.key == pygame.K_UP:
                self.move_focus(-1)
                return True
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                for w in self._focusables():
                    if w.focus:
                        w.activate()
                        return True
        if e.type == pygame.MOUSEMOTION:
            for w in self.widgets:
                w.focus = False
        return False

    def update(self, dt):
        for w in self.widgets:
            w.update(dt)

    def draw(self, surf):
        for w in self.widgets:
            w.draw(surf, self.app.assets)


class App:
    def __init__(self):
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
        except (AttributeError, pygame.error):
            pass
        pygame.init()
        try:
            pygame.mixer.init()
        except (AttributeError, pygame.error):
            pass
        self.storage = Storage()
        self.settings = self.storage.settings
        pygame.display.set_caption(config.TITLE)
        flags = 0 if config.IS_WEB else pygame.RESIZABLE
        self.window = pygame.display.set_mode((config.W, config.H), flags)
        self.screen = pygame.Surface((config.W, config.H)).convert()
        self.assets = Assets()
        try:
            pygame.display.set_icon(self.assets.image("icon", 64))
        except Exception:
            pass
        self.audio = Audio(self.settings)
        self.background = crystal_background((config.W, config.H), config.BG_TOP, config.BG_BOTTOM)
        self.clock = pygame.time.Clock()
        self.scene: Scene | None = None
        self.running = True
        self.time = 0.0
        self._view = (1.0, 0, 0)  # échelle, décalage x, décalage y
        if self.settings.get("fullscreen") and not config.IS_WEB:
            self.toggle_fullscreen(force=True)

    # ---- scènes
    def go(self, scene: Scene):
        if self.scene:
            self.scene.leave()
        self.scene = scene
        self.audio.music(scene.music)
        scene.enter()

    # ---- fenêtre
    def toggle_fullscreen(self, force=None):
        if config.IS_WEB:
            return
        full = (not bool(self.window.get_flags() & pygame.FULLSCREEN)) if force is None else force
        if full:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode((config.W, config.H), pygame.RESIZABLE)
        self.settings["fullscreen"] = full
        self.storage.save()

    def _to_virtual(self, pos):
        s, ox, oy = self._view
        return int((pos[0] - ox) / s), int((pos[1] - oy) / s)

    def _translate(self, e):
        if e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            d = dict(e.dict)
            d["pos"] = self._to_virtual(e.pos)
            return pygame.event.Event(e.type, d)
        return e

    def present(self):
        ww, wh = self.window.get_size()
        if (ww, wh) == (config.W, config.H):
            self._view = (1.0, 0, 0)
            self.window.blit(self.screen, (0, 0))
        else:
            s = min(ww / config.W, wh / config.H)
            w, h = int(config.W * s), int(config.H * s)
            ox, oy = (ww - w) // 2, (wh - h) // 2
            self._view = (s, ox, oy)
            self.window.fill((6, 4, 18))
            self.window.blit(pygame.transform.smoothscale(self.screen, (w, h)), (ox, oy))
        pygame.display.flip()

    def quit(self):
        if self.scene:
            self.scene.leave()
        self.storage.save()
        self.running = False

    # ---- boucle
    async def run(self, first_scene: Scene):
        self.go(first_scene)
        # GEMGEM_SMOKE=n : quitte après n images (test automatique de l'exécutable)
        smoke = int(os.environ.get("GEMGEM_SMOKE", "0") or 0)
        frame = 0
        while self.running:
            frame += 1
            if smoke and frame > smoke:
                self.quit()
                break
            dt = min(self.clock.tick(config.FPS) / 1000.0, 1 / 20)
            self.time += dt
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                    break
                if e.type == pygame.KEYDOWN and e.key == pygame.K_F11:
                    self.toggle_fullscreen()
                    continue
                self.scene.handle(self._translate(e))
            if not self.running:
                break
            self.scene.update(dt)
            self.scene.draw(self.screen)
            self.present()
            await asyncio.sleep(0)
        pygame.quit()
