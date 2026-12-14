"""Sons et musique, avec volumes séparés. Ne plante jamais si l'audio est indisponible."""
from __future__ import annotations

import random

import pygame

try:  # dans le navigateur (pygbag), le module son n'est pas chargé automatiquement
    import pygame.mixer  # noqa: F401
except ImportError:
    pass

from .config import resource

SOUNDS = ["select", "swap", "bad", "bomb", "star", "cube", "create", "shuffle", "level",
          "gameover", "starwin", "tick", "ice", "combo"] + [f"match{i}" for i in range(8)]


class Audio:
    def __init__(self, settings: dict):
        self.settings = settings
        self.ok = pygame.mixer.get_init() is not None
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.current_music: str | None = None
        if self.ok:
            pygame.mixer.set_num_channels(24)
            for name in SOUNDS:
                try:
                    self.sounds[name] = pygame.mixer.Sound(resource("sounds", f"{name}.ogg"))
                except Exception:
                    pass

    def play(self, name: str, volume: float = 1.0) -> None:
        snd = self.sounds.get(name)
        if snd is None:
            return
        v = self.settings["sfx"] * volume
        if v <= 0:
            return
        snd.set_volume(min(1.0, v))
        snd.play()

    def match(self, wave: int) -> None:
        self.play(f"match{min(7, max(0, wave - 1))}", 0.9)

    def music(self, name: str | None) -> None:
        if not self.ok or name == self.current_music:
            return
        self.current_music = name
        try:
            if name is None:
                pygame.mixer.music.fadeout(400)
                return
            pygame.mixer.music.load(resource("music", f"{name}.ogg"))
            pygame.mixer.music.set_volume(self.settings["music"])
            pygame.mixer.music.play(-1, fade_ms=800)
        except Exception:
            pass

    def refresh_volume(self) -> None:
        if self.ok:
            try:
                pygame.mixer.music.set_volume(self.settings["music"])
            except Exception:
                pass

    def pause_music(self, paused: bool) -> None:
        if self.ok:
            (pygame.mixer.music.pause if paused else pygame.mixer.music.unpause)()

    @staticmethod
    def jitter() -> float:
        return random.uniform(0.85, 1.0)
