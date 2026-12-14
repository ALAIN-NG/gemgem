"""Chargement et cache des ressources graphiques (polices, gemmes, effets)."""
from __future__ import annotations

import math

import pygame

from .config import GEM_COLORS, resource


class Assets:
    def __init__(self):
        self._fonts: dict[tuple[int, int], pygame.font.Font] = {}
        self._raw = {}
        self._scaled: dict[tuple, pygame.Surface] = {}
        names = [f"gem{i}" for i in range(7)] + ["cube", "overlay_bomb", "overlay_star", "ice1", "ice2", "icon"]
        for n in names:
            self._raw[n] = pygame.image.load(resource("images", f"{n}.png")).convert_alpha()
        self._glow: dict[tuple, pygame.Surface] = {}

    # ---- polices (Fredoka, 3 graisses)
    def font(self, size: int, weight: int = 600) -> pygame.font.Font:
        key = (size, weight)
        if key not in self._fonts:
            self._fonts[key] = pygame.font.Font(resource("fonts", f"Fredoka-{weight}.ttf"), size)
        return self._fonts[key]

    # ---- images mises à l'échelle (cache)
    def image(self, name: str, size: int) -> pygame.Surface:
        key = (name, size)
        if key not in self._scaled:
            self._scaled[key] = pygame.transform.smoothscale(self._raw[name], (size, size))
        return self._scaled[key]

    def gem(self, color: int, special: str | None, size: int) -> pygame.Surface:
        """Sprite complet d'une gemme (avec son pouvoir éventuel)."""
        key = ("gem", color, special, size)
        if key not in self._scaled:
            if special == "cube" or color < 0:
                surf = self.image("cube", size).copy()
            else:
                surf = self.image(f"gem{color}", size).copy()
                if special == "bomb":
                    surf.blit(self.image("overlay_bomb", size), (0, 0))
                elif special == "star":
                    surf.blit(self.image("overlay_star", size), (0, 0))
            self._scaled[key] = surf
        return self._scaled[key]

    def glow(self, color: tuple[int, int, int], radius: int, intensity: float = 1.0) -> pygame.Surface:
        """Halo lumineux à ajouter (BLEND_ADD). Les couleurs sont « prémultipliées » :
        le mélange additif ignore la transparence, donc l'intensité est dans le RGB.
        Mis en cache par couleur, taille et intensité (10 paliers)."""
        radius = max(2, int(radius))
        level = max(0, min(10, round(intensity * 10)))
        key = (color, radius, level)
        if key not in self._glow:
            s = pygame.Surface((radius * 2, radius * 2))
            s.fill((0, 0, 0))
            k0 = level / 10
            for r in range(radius, 0, -1):
                k = k0 * (1 - r / radius) ** 1.8
                pygame.draw.circle(s, [int(c * k) for c in color], (radius, radius), r)
            self._glow[key] = s
        return self._glow[key]


def vertical_gradient(size: tuple[int, int], top, bottom) -> pygame.Surface:
    w, h = size
    s = pygame.Surface((w, h))
    for y in range(h):
        k = y / max(1, h - 1)
        c = [int(top[i] + (bottom[i] - top[i]) * k) for i in range(3)]
        pygame.draw.line(s, c, (0, y), (w, y))
    return s


def crystal_background(size, top, bottom, seed: int = 3) -> pygame.Surface:
    """Fond « grotte de cristal » : dégradé + facettes translucides + poussière d'étoiles."""
    import random

    rnd = random.Random(seed)
    s = vertical_gradient(size, top, bottom)
    w, h = size
    layer = pygame.Surface(size, pygame.SRCALPHA)
    for _ in range(26):
        cx, cy = rnd.uniform(-100, w + 100), rnd.uniform(-60, h + 60)
        r = rnd.uniform(60, 220)
        n = rnd.choice([5, 6, 7])
        rot = rnd.uniform(0, math.pi)
        pts = [(cx + r * math.cos(rot + 2 * math.pi * i / n) * rnd.uniform(0.7, 1.1),
                cy + r * math.sin(rot + 2 * math.pi * i / n) * rnd.uniform(0.7, 1.1)) for i in range(n)]
        col = rnd.choice(GEM_COLORS)
        pygame.draw.polygon(layer, (*col, rnd.randint(6, 14)), pts)
        pygame.draw.polygon(layer, (255, 255, 255, rnd.randint(6, 12)), pts, 1)
    for _ in range(140):
        x, y = rnd.randrange(w), rnd.randrange(h)
        a = rnd.randint(30, 120)
        layer.set_at((x, y), (255, 255, 255, a))
    s.blit(layer, (0, 0))
    return s
