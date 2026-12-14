"""Réglages : pseudo, volumes, vitesse, indices, accessibilité, plein écran."""
from __future__ import annotations

import pygame

from .. import config as C
from ..app import Scene
from ..ui import Button, Choice, Slider, TextInput, draw_text, panel


class SettingsScene(Scene):
    music = "menu"

    def __init__(self, app):
        super().__init__(app)
        s = app.settings
        x, w = 240, 800
        y = 150
        self.confirm_reset = False
        items = [
            TextInput((x, y, w, 52), "Pseudo", s["name"], self._set("name")),
            Slider((x, y + 70, w, 52), "Musique", s["music"], self._volume("music")),
            Slider((x, y + 140, w, 52), "Effets sonores", s["sfx"], self._volume("sfx")),
            Choice((x, y + 210, w, 52), "Animations", [("normal", "Normales"), ("rapide", "Rapides")], s["speed"], self._set("speed")),
            Choice((x, y + 280, w, 52), "Indice après", [(0, "Jamais"), (3, "3 s"), (6, "6 s"), (10, "10 s")], s["hints"], self._set("hints")),
            Choice((x, y + 350, w, 52), "Mouvements réduits", [(False, "Non"), (True, "Oui")], s["reduced_motion"], self._set("reduced_motion")),
        ]
        if not C.IS_WEB:
            items.append(Choice((x, y + 420, w, 52), "Plein écran (F11)", [(False, "Non"), (True, "Oui")],
                                bool(app.window.get_flags() & pygame.FULLSCREEN), self._fullscreen))
        self.reset_btn = Button((x, 640, 380, 50), "Effacer scores et progression", self.reset, kind="ghost", size=20)
        self.widgets = items + [self.reset_btn,
                                Button((40, 30, 170, 54), "Menu", self.back, kind="ghost", size=24, icon_name="back")]

    def _set(self, key):
        def f(v):
            self.app.settings[key] = v
            self.app.storage.save()
        return f

    def _volume(self, key):
        def f(v):
            self.app.settings[key] = round(v, 2)
            self.app.audio.refresh_volume()
            if key == "sfx":
                self.app.audio.play("select")
            self.app.storage.save()
        return f

    def _fullscreen(self, v):
        self.app.toggle_fullscreen(force=v)

    def reset(self):
        if not self.confirm_reset:
            self.confirm_reset = True
            self.reset_btn.label = "Cliquer encore pour confirmer"
            self.reset_btn.kind = "primary"
            return
        st = self.app.storage
        st.data["scores"] = {}
        st.data["adventure"] = {"unlocked": 1, "stars": {}, "best": {}}
        st.data["stats"] = {"games": 0, "gems": 0, "specials": 0, "best_combo": 0, "time": 0}
        st.data["saved_game"] = None
        st.save()
        self.reset_btn.label = "Scores et progression effacés"
        self.reset_btn.kind = "ghost"
        self.reset_btn.enabled = False

    def back(self):
        from .menu import MenuScene

        self.app.storage.save()
        self.app.go(MenuScene(self.app))

    def handle(self, e):
        typing = any(isinstance(w, TextInput) and w.active for w in self.widgets)
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE and not typing:
            self.back()
            return True
        if typing:
            for w in self.widgets:
                if w.handle(e):
                    return True
            return False
        return super().handle(e)

    def draw(self, surf):
        a = self.app.assets
        surf.blit(self.app.background, (0, 0))
        draw_text(surf, "Réglages", a.font(52, 700), C.GOLD, (C.W // 2, 62))
        panel(surf, (200, 120, 880, 530 if not C.IS_WEB else 460), radius=26, alpha=215)
        super().draw(surf)
