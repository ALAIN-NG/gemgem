"""Effets visuels : courbes d'animation, particules, textes flottants, tremblement."""
from __future__ import annotations

import math
import random

import pygame


# ---- courbes d'accélération (t de 0 à 1)
def ease_out_cubic(t): return 1 - (1 - t) ** 3
def ease_in_cubic(t): return t ** 3
def ease_in_out(t): return 3 * t * t - 2 * t * t * t


def ease_out_back(t, s=1.70158):
    t -= 1
    return t * t * ((s + 1) * t + s) + 1


def ease_out_bounce(t):
    n, d = 7.5625, 2.75
    if t < 1 / d:
        return n * t * t
    if t < 2 / d:
        t -= 1.5 / d
        return n * t * t + 0.75
    if t < 2.5 / d:
        t -= 2.25 / d
        return n * t * t + 0.9375
    t -= 2.625 / d
    return n * t * t + 0.984375


def fall_curve(t):
    """Chute avec gravité puis léger rebond."""
    if t < 0.82:
        return (t / 0.82) ** 2
    k = (t - 0.82) / 0.18
    return 1 - 0.06 * math.sin(k * math.pi)


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "gravity", "kind", "angle", "spin")

    def __init__(self, x, y, vx, vy, life, color, size, gravity=600.0, kind="glow"):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.color, self.size, self.gravity, self.kind = color, size, gravity, kind
        self.angle = random.uniform(0, math.tau)
        self.spin = random.uniform(-8, 8)


class Particles:
    def __init__(self, assets):
        self.assets = assets
        self.items: list[Particle] = []
        self.enabled = True
        self.scale = 1.0

    def burst(self, x, y, color, n=12, speed=260, size=7, life=0.6, gravity=700):
        if not self.enabled:
            n = max(1, n // 4)
        for _ in range(int(n * self.scale)):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.3, 1.0) * speed
            self.items.append(Particle(x, y, math.cos(a) * v, math.sin(a) * v - speed * 0.3,
                                       random.uniform(0.6, 1.0) * life, color, random.uniform(0.6, 1.2) * size, gravity))

    def shards(self, x, y, color, n=6, speed=320):
        for _ in range(int(n * self.scale)):
            a = random.uniform(0, math.tau)
            v = random.uniform(0.5, 1.0) * speed
            self.items.append(Particle(x, y, math.cos(a) * v, math.sin(a) * v - 150, random.uniform(0.5, 0.9),
                                       color, random.uniform(5, 9), 900, "shard"))

    def confetti(self, w, n=120):
        colors = [(248, 196, 78), (96, 222, 232), (232, 40, 70), (170, 90, 240), (110, 226, 140)]
        for _ in range(int(n * self.scale)):
            self.items.append(Particle(random.uniform(0, w), random.uniform(-80, -10), random.uniform(-60, 60),
                                       random.uniform(80, 260), random.uniform(2.0, 3.5), random.choice(colors),
                                       random.uniform(5, 9), 120, "confetti"))

    def update(self, dt):
        alive = []
        for p in self.items:
            p.life -= dt
            if p.life <= 0:
                continue
            p.vy += p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.angle += p.spin * dt
            alive.append(p)
        self.items = alive

    def draw(self, surf):
        for p in self.items:
            k = p.life / p.max_life
            if p.kind == "glow":
                r = max(2, int(p.size * (0.4 + 0.6 * k)))
                g = self.assets.glow(p.color, r * 2, min(1, k * 1.6))
                surf.blit(g, (p.x - r * 2, p.y - r * 2), special_flags=pygame.BLEND_ADD)
            else:
                s = p.size
                ca, sa = math.cos(p.angle), math.sin(p.angle)
                w = s if p.kind == "shard" else s * 0.5
                pts = [(p.x + ca * s - sa * w * 0.3, p.y + sa * s + ca * w * 0.3),
                       (p.x - sa * w, p.y + ca * w),
                       (p.x - ca * s + sa * w * 0.3, p.y - sa * s - ca * w * 0.3),
                       (p.x + sa * w, p.y - ca * w)]
                col = p.color if k > 0.3 else tuple(int(c * (0.4 + 2 * k)) for c in p.color)
                pygame.draw.polygon(surf, col, pts)


class FloatText:
    def __init__(self, text, x, y, font, color, life=0.9, rise=60, big=False):
        self.surf = font.render(text, True, color)
        self.shadow = font.render(text, True, (20, 14, 40))
        self.x, self.y, self.life, self.max_life, self.rise, self.big = x, y, life, life, rise, big

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        k = 1 - self.life / self.max_life
        y = self.y - self.rise * ease_out_cubic(k)
        alpha = 255 if k < 0.6 else int(255 * (1 - (k - 0.6) / 0.4))
        if self.big:
            sc = ease_out_back(min(1, k * 3)) if k < 0.34 else 1.0
            s = pygame.transform.rotozoom(self.surf, 0, max(0.05, sc))
            sh = pygame.transform.rotozoom(self.shadow, 0, max(0.05, sc))
        else:
            s, sh = self.surf, self.shadow
        s.set_alpha(alpha)
        sh.set_alpha(alpha)
        r = s.get_rect(center=(self.x, y))
        surf.blit(sh, r.move(3, 4))
        surf.blit(s, r)


class Shake:
    def __init__(self):
        self.t = 0.0
        self.power = 0.0
        self.enabled = True

    def kick(self, power, duration=0.3):
        if self.enabled:
            self.power = max(self.power, power)
            self.t = max(self.t, duration)

    def update(self, dt):
        self.t = max(0.0, self.t - dt)
        if self.t == 0:
            self.power = 0.0

    def offset(self):
        if self.t <= 0:
            return 0, 0
        p = self.power * min(1, self.t / 0.3)
        return random.uniform(-p, p), random.uniform(-p, p)
