"""Petits composants d'interface : texte, panneaux, boutons, curseurs, interrupteurs, saisie."""
from __future__ import annotations

import pygame

from .config import GOLD, GOLD_DARK, INK, MUTED, PANEL, PANEL_LIGHT, TEXT
from .fx import ease_out_back


def draw_text(surf, text, font, color, pos, anchor="center", shadow=True, alpha=255):
    img = font.render(str(text), True, color)
    r = img.get_rect(**{anchor: pos})
    if shadow:
        sh = font.render(str(text), True, (12, 8, 30))
        sh.set_alpha(int(160 * alpha / 255))
        surf.blit(sh, r.move(2, 3))
    if alpha < 255:
        img.set_alpha(alpha)
    surf.blit(img, r)
    return r


def wrap(text, font, width):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if font.size(test)[0] <= width:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def panel(surf, rect, color=PANEL, radius=22, alpha=238, border=(255, 255, 255, 28), shadow=True):
    rect = pygame.Rect(rect)
    if shadow:
        sh = pygame.Surface((rect.w + 24, rect.h + 24), pygame.SRCALPHA)
        for i in range(6):
            pygame.draw.rect(sh, (0, 0, 0, 14), sh.get_rect().inflate(-i * 4, -i * 4).move(0, 4), border_radius=radius + 6)
        surf.blit(sh, (rect.x - 12, rect.y - 6))
    s = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(s, (*color, alpha), s.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(s, border, s.get_rect(), 2, border_radius=radius)
    surf.blit(s, rect)


def dim(surf, alpha=150):
    s = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    s.fill((8, 6, 24, alpha))
    surf.blit(s, (0, 0))


# ---- icônes vectorielles simples
def icon(surf, name, center, size, color):
    x, y = center
    s = size
    if name == "pause":
        pygame.draw.rect(surf, color, (x - s * 0.35, y - s * 0.4, s * 0.22, s * 0.8), border_radius=3)
        pygame.draw.rect(surf, color, (x + s * 0.13, y - s * 0.4, s * 0.22, s * 0.8), border_radius=3)
    elif name == "hint":
        pygame.draw.circle(surf, color, (x, y - s * 0.12), s * 0.3)
        pygame.draw.rect(surf, color, (x - s * 0.15, y + s * 0.12, s * 0.3, s * 0.22), border_radius=2)
        pygame.draw.line(surf, color, (x - s * 0.12, y + s * 0.42), (x + s * 0.12, y + s * 0.42), 3)
    elif name == "back":
        pygame.draw.lines(surf, color, False, [(x + s * 0.15, y - s * 0.3), (x - s * 0.15, y), (x + s * 0.15, y + s * 0.3)], 5)
    elif name == "play":
        pygame.draw.polygon(surf, color, [(x - s * 0.22, y - s * 0.32), (x + s * 0.32, y), (x - s * 0.22, y + s * 0.32)])
    elif name == "lock":
        pygame.draw.rect(surf, color, (x - s * 0.3, y - s * 0.05, s * 0.6, s * 0.45), border_radius=4)
        pygame.draw.arc(surf, color, (x - s * 0.2, y - s * 0.4, s * 0.4, s * 0.6), 0, 3.15, 4)


def star_shape(surf, center, r, color, outline=None):
    import math

    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((center[0] + rr * math.cos(a), center[1] + rr * math.sin(a)))
    pygame.draw.polygon(surf, color, pts)
    if outline:
        pygame.draw.polygon(surf, outline, pts, 2)


class Widget:
    focusable = True

    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.hover = False
        self.focus = False
        self.enabled = True
        self.visible = True

    def handle(self, e) -> bool:
        return False

    def activate(self):
        pass

    def update(self, dt):
        pass

    def draw(self, surf, assets):
        pass


class Button(Widget):
    def __init__(self, rect, label, on_click=None, kind="secondary", icon_name=None, size=28, sub=None):
        super().__init__(rect)
        self.label, self.on_click, self.kind, self.icon_name, self.size, self.sub = label, on_click, kind, icon_name, size, sub
        self._down = False
        self.lift = 0.0
        self.appear = 1.0  # 0 -> 1 : animation d'apparition

    def activate(self):
        if self.enabled and self.on_click:
            self.on_click()

    def handle(self, e):
        if not (self.visible and self.enabled):
            return False
        if e.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(e.pos)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos):
            self._down = True
            return True
        elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            was = self._down
            self._down = False
            if was and self.rect.collidepoint(e.pos):
                self.activate()
                return True
        return False

    def update(self, dt):
        target = 1.0 if (self.hover or self.focus) and self.enabled else 0.0
        self.lift += (target - self.lift) * min(1, dt * 14)

    def draw(self, surf, assets):
        if not self.visible:
            return
        k = ease_out_back(min(1, max(0, self.appear)))
        if k <= 0.01:
            return
        r = self.rect.copy()
        if k < 1:
            r = r.inflate(-r.w * (1 - k), -r.h * (1 - k))
        r.y -= int(3 * self.lift) - (2 if self._down else 0)
        if self.kind == "primary":
            base, edge, fg = GOLD, GOLD_DARK, INK
        elif self.kind == "ghost":
            base, edge, fg = (0, 0, 0), None, TEXT
        else:
            base, edge, fg = PANEL_LIGHT, (26, 20, 60), TEXT
        if not self.enabled:
            fg = MUTED
        if self.kind != "ghost":
            pygame.draw.rect(surf, edge, r.move(0, 5), border_radius=16)
            col = base if self.enabled else (70, 64, 110)
            if self.lift > 0.05 and self.enabled:
                col = tuple(min(255, int(c + 22 * self.lift)) for c in col)
            pygame.draw.rect(surf, col, r, border_radius=16)
            rim = (255, 228, 160) if self.kind == "primary" else (92, 82, 160)
            pygame.draw.rect(surf, rim, r, 2, border_radius=16)
        else:
            if self.lift > 0.05:
                s = pygame.Surface(r.size, pygame.SRCALPHA)
                pygame.draw.rect(s, (255, 255, 255, int(28 * self.lift)), s.get_rect(), border_radius=16)
                surf.blit(s, r)
        if self.focus:
            pygame.draw.rect(surf, (255, 255, 255), r.inflate(8, 8), 3, border_radius=19)
        font = assets.font(self.size, 600)
        if self.icon_name and not self.label:
            icon(surf, self.icon_name, r.center, min(r.w, r.h) * 0.6, fg)
            return
        x = r.centerx
        if self.icon_name:
            icon(surf, self.icon_name, (r.x + 34, r.centery), 30, fg)
            x += 14
        if self.sub:
            draw_text(surf, self.label, font, fg, (x, r.centery - 11), shadow=False)
            draw_text(surf, self.sub, assets.font(17, 500), fg if self.kind == "primary" else MUTED,
                      (x, r.centery + 17), shadow=False)
        else:
            draw_text(surf, self.label, font, fg, (x, r.centery + 1), shadow=False)


class Slider(Widget):
    def __init__(self, rect, label, value, on_change):
        super().__init__(rect)
        self.label, self.value, self.on_change = label, value, on_change
        self._drag = False

    def _set_from(self, x):
        bar = self._bar()
        self.value = max(0.0, min(1.0, (x - bar.x) / bar.w))
        self.on_change(self.value)

    def _bar(self):
        return pygame.Rect(self.rect.x + 260, self.rect.centery - 5, self.rect.w - 340, 10)

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rect.collidepoint(e.pos):
            self._drag = True
            self._set_from(e.pos[0])
            return True
        if e.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(e.pos)
            if self._drag:
                self._set_from(e.pos[0])
        if e.type == pygame.MOUSEBUTTONUP:
            self._drag = False
        if e.type == pygame.KEYDOWN and self.focus and e.key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.value = max(0.0, min(1.0, self.value + (0.1 if e.key == pygame.K_RIGHT else -0.1)))
            self.on_change(self.value)
            return True
        return False

    def draw(self, surf, assets):
        draw_text(surf, self.label, assets.font(26, 500), TEXT, (self.rect.x, self.rect.centery), "midleft", False)
        bar = self._bar()
        pygame.draw.rect(surf, (24, 18, 56), bar, border_radius=5)
        fill = bar.copy()
        fill.w = int(bar.w * self.value)
        pygame.draw.rect(surf, GOLD, fill, border_radius=5)
        knob = (bar.x + fill.w, bar.centery)
        pygame.draw.circle(surf, (255, 255, 255), knob, 13 if (self.hover or self.focus) else 11)
        pygame.draw.circle(surf, GOLD_DARK, knob, 13 if (self.hover or self.focus) else 11, 2)
        draw_text(surf, f"{round(self.value * 100)} %", assets.font(22, 500), MUTED,
                  (self.rect.right, self.rect.centery), "midright", False)
        if self.focus:
            pygame.draw.rect(surf, (255, 255, 255), self.rect.inflate(16, 10), 2, border_radius=12)


class Choice(Widget):
    """Choix parmi quelques options (boutons segmentés)."""

    def __init__(self, rect, label, options, value, on_change):
        super().__init__(rect)
        self.label, self.options, self.value, self.on_change = label, options, value, on_change

    def _rects(self):
        n = len(self.options)
        x0 = self.rect.x + 260
        w = (self.rect.right - x0) // n
        return [pygame.Rect(x0 + i * w, self.rect.y + 4, w - 6, self.rect.h - 8) for i in range(n)]

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            for (val, _), r in zip(self.options, self._rects()):
                if r.collidepoint(e.pos):
                    self.value = val
                    self.on_change(val)
                    return True
        if e.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(e.pos)
        if e.type == pygame.KEYDOWN and self.focus and e.key in (pygame.K_LEFT, pygame.K_RIGHT):
            vals = [v for v, _ in self.options]
            i = (vals.index(self.value) + (1 if e.key == pygame.K_RIGHT else -1)) % len(vals)
            self.value = vals[i]
            self.on_change(self.value)
            return True
        return False

    def draw(self, surf, assets):
        draw_text(surf, self.label, assets.font(26, 500), TEXT, (self.rect.x, self.rect.centery), "midleft", False)
        for (val, text), r in zip(self.options, self._rects()):
            on = val == self.value
            pygame.draw.rect(surf, GOLD if on else (30, 24, 66), r, border_radius=12)
            draw_text(surf, text, assets.font(21, 600), INK if on else MUTED, r.center, shadow=False)
        if self.focus:
            pygame.draw.rect(surf, (255, 255, 255), self.rect.inflate(16, 10), 2, border_radius=12)


class TextInput(Widget):
    def __init__(self, rect, label, value, on_change, max_len=14):
        super().__init__(rect)
        self.label, self.value, self.on_change, self.max_len = label, value, on_change, max_len
        self.active = False
        self.t = 0.0

    def _box(self):
        return pygame.Rect(self.rect.x + 260, self.rect.y, self.rect.w - 260, self.rect.h)

    def activate(self):
        self.active = True
        pygame.key.start_text_input()

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONUP and e.button == 1:
            was = self.active
            self.active = self._box().collidepoint(e.pos)
            if self.active and not was:
                pygame.key.start_text_input()
            return self.active
        if not self.active:
            return False
        if e.type == pygame.TEXTINPUT:
            allowed = "".join(ch for ch in e.text if ch.isalnum() or ch in " -_.'")
            self.value = (self.value + allowed)[: self.max_len]
            self.on_change(self.value)
            return True
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.value = self.value[:-1]
                self.on_change(self.value)
                return True
            if e.key in (pygame.K_RETURN, pygame.K_ESCAPE, pygame.K_TAB):
                self.active = False
                if not self.value.strip():
                    self.value = "Joueur"
                    self.on_change(self.value)
                return e.key != pygame.K_TAB
        return False

    def update(self, dt):
        self.t += dt

    def draw(self, surf, assets):
        draw_text(surf, self.label, assets.font(26, 500), TEXT, (self.rect.x, self.rect.centery), "midleft", False)
        box = self._box()
        pygame.draw.rect(surf, (24, 18, 56), box, border_radius=12)
        pygame.draw.rect(surf, GOLD if self.active else (90, 80, 150), box, 2, border_radius=12)
        r = draw_text(surf, self.value, assets.font(24, 500), TEXT, (box.x + 16, box.centery), "midleft", False)
        if self.active and int(self.t * 2) % 2 == 0:
            pygame.draw.line(surf, TEXT, (r.right + 3, box.y + 10), (r.right + 3, box.bottom - 10), 2)
        if self.focus and not self.active:
            pygame.draw.rect(surf, (255, 255, 255), self.rect.inflate(16, 10), 2, border_radius=12)
