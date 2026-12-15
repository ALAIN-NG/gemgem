"""Écran de jeu : plateau animé, interface latérale, pause et fin de partie."""
from __future__ import annotations

import math

import pygame

from .. import config as C
from ..board import BOMB, CUBE, STAR, Board
from ..fx import FloatText, Particles, Shake, ease_in_cubic, ease_in_out, ease_out_back, ease_out_cubic, fall_curve
from ..levels import LEVEL_COUNT
from ..modes import AdventureRules, ClassicRules, Rules, TimedRules, ZenRules, rules_kind
from ..app import Scene
from ..ui import Button, dim, draw_text, icon, panel, star_shape, wrap

COMBO_WORDS = {2: "Bien !", 3: "Super !", 4: "Génial !", 5: "Incroyable !", 6: "Fabuleux !"}


def fmt(n: int) -> str:
    return f"{int(n):,}".replace(",", " ")


def fmt_time(s: float) -> str:
    s = max(0, math.ceil(s))
    return f"{s // 60}:{s % 60:02d}"


class Sprite:
    __slots__ = ("gx", "gy", "color", "special", "scale", "alpha", "flash", "pop")

    def __init__(self, gx, gy, color, special):
        self.gx, self.gy, self.color, self.special = gx, gy, color, special
        self.scale, self.alpha, self.flash, self.pop = 1.0, 255, 0.0, 0.0


class Phase:
    def __init__(self, dur, start=None, update=None, end=None):
        self.dur, self.t = max(0.001, dur), 0.0
        self.start, self.update, self.end = start, update, end
        self.started = False


class GameScene(Scene):
    music = "jeu"

    def __init__(self, app, rules: Rules, saved_board: dict | None = None):
        super().__init__(app)
        self.rules = rules
        if saved_board:
            self.board = Board.from_dict(saved_board)
        else:
            self.board = Board(*rules.size, rules.colors)
            self.board.fill(getattr(rules, "ice", None))
        self.speed = 1.45 if app.settings["speed"] == "rapide" else 1.0
        reduced = app.settings["reduced_motion"]
        # ---- mise en page : panneau à gauche, plateau à droite
        bw, bh = self.board.w, self.board.h
        area = pygame.Rect(400, 40, 840, 650)
        self.cell = int(min(area.w / bw, area.h / bh, 84))
        self.origin = (area.x + (area.w - bw * self.cell) // 2, area.y + (area.h - bh * self.cell) // 2)
        self.board_rect = pygame.Rect(*self.origin, bw * self.cell, bh * self.cell)
        # ---- état visuel
        self.sprites: dict[int, Sprite] = {}
        for x, y in self.board.cells():
            g = self.board.get(x, y)
            self.sprites[g.id] = Sprite(x, y, g.color, g.special)
        self.ice_view = [col[:] for col in self.board.ice]
        self.phases: list[Phase] = []
        self.particles = Particles(app.assets)
        self.particles.enabled = not reduced
        self.shake = Shake()
        self.shake.enabled = not reduced
        self.texts: list[FloatText] = []
        self.beams: list[list] = []      # [x1, y1, x2, y2, couleur, vie, vie_max, épaisseur]
        self.rings: list[list] = []      # [x, y, rayon_max, vie, vie_max, couleur]
        self.selected = None
        self.cursor = (bw // 2, bh // 2)
        self.show_cursor = False
        self.drag_from = None
        self.drag_start = (0, 0)
        self.hint = None
        self.idle = 0.0
        self.score_view = float(rules.score)
        self.state = "intro" if isinstance(rules, AdventureRules) and not saved_board else "play"
        self.end_info: dict = {}
        self.overlay_t = 0.0
        self.play_time = 0.0
        self.tick_last = None
        self.combo_record = 0
        self.saved_on_leave = False
        self.pending = []          # étapes « resolve » calculées mais pas encore jouées
        self._build_buttons()
        if self.state == "intro":
            self._overlay_buttons([("C'est parti !", self.start_from_intro, "primary")])
            for b in self.overlay_widgets:
                b.rect.y += 112

    # ================================================================ interface
    def _build_buttons(self):
        self.btn_pause = Button((40, 610, 150, 58), "Pause", self.pause, icon_name="pause", size=24)
        self.btn_hint = Button((210, 610, 150, 58), "Indice", self.show_hint, icon_name="hint", size=24)
        self.widgets = [self.btn_pause, self.btn_hint]
        for w in self.widgets:
            w.focusable = False

    def _overlay_buttons(self, specs, top=None):
        """Boutons centrés du panneau superposé (pause, fin…)."""
        self.overlay_widgets = []
        y = top if top is not None else 360 if len(specs) <= 3 else 330
        for i, (label, cb, kind) in enumerate(specs):
            b = Button((C.W // 2 - 170, y + i * 74, 340, 60), label, cb, kind=kind, size=26)
            b.appear = -0.15 * i
            self.overlay_widgets.append(b)
        self.overlay_widgets[0].focus = True

    def pause(self):
        if self.state != "play":
            return
        self.state = "pause"
        self.overlay_t = 0
        self.app.audio.pause_music(True)
        specs = [("Reprendre", self.resume, "primary"), ("Recommencer", self.restart, "secondary")]
        specs.append(("Sauvegarder et quitter" if self._can_save() else "Menu principal", self.to_menu, "secondary"))
        self._overlay_buttons(specs, top=300)  # le panneau va de 150 à 550

    def resume(self):
        self.state = "play"
        self.app.audio.pause_music(False)

    def restart(self):
        self.saved_on_leave = True
        self.app.audio.pause_music(False)
        self.app.go(GameScene(self.app, self._fresh_rules()))

    def _fresh_rules(self):
        r = self.rules
        if isinstance(r, ClassicRules):
            return ClassicRules(r.difficulty)
        if isinstance(r, AdventureRules):
            return AdventureRules(r.number)
        return type(r)()

    def _can_save(self):
        return isinstance(self.rules, (ClassicRules, ZenRules)) and self.state in ("play", "pause")

    def to_menu(self):
        from .menu import MenuScene

        self.app.audio.pause_music(False)
        self.save_game()
        self.app.go(MenuScene(self.app))

    def to_map(self):
        from .levelselect import LevelSelectScene

        self.saved_on_leave = True
        from ..levels import chapter_of
        self.app.go(LevelSelectScene(self.app, chapter_of(self.rules.number)))

    def next_level(self):
        self.saved_on_leave = True
        n = self.rules.number + 1
        if n <= LEVEL_COUNT:
            self.app.go(GameScene(self.app, AdventureRules(n)))
        else:
            self.to_map()

    def save_game(self):
        if self._can_save():
            # Quitter pendant une animation : le plateau est déjà dans son état final,
            # on comptabilise les points des étapes pas encore affichées.
            for st in self.pending:
                self.rules.on_step(st)
            self.pending = []
            self.app.storage.data["saved_game"] = {
                "kind": rules_kind(self.rules), "state": self.rules.to_dict(), "board": self.board.to_dict()}
            self.app.storage.save()
            self.saved_on_leave = True

    def leave(self):
        if not self.saved_on_leave and self.state in ("play", "pause"):
            self.save_game()

    # ================================================================ conversions
    def cell_at(self, pos):
        if not self.board_rect.collidepoint(pos):
            return None
        return ((pos[0] - self.origin[0]) // self.cell, (pos[1] - self.origin[1]) // self.cell)

    def px(self, gx, gy):
        return self.origin[0] + (gx + 0.5) * self.cell, self.origin[1] + (gy + 0.5) * self.cell

    # ================================================================ entrées
    def handle(self, e):
        if e.type == getattr(pygame, "WINDOWFOCUSLOST", -1) and self.state == "play":
            self.pause()
            return True
        if self.state in ("pause", "end", "intro"):
            return self._handle_overlay(e)
        for w in self.widgets:
            if w.handle(e):
                return True
        locked = bool(self.phases)
        if e.type == pygame.KEYDOWN:
            self.idle = 0
            if e.key in (pygame.K_ESCAPE, pygame.K_p):
                self.pause()
                return True
            if e.key == pygame.K_h:
                self.show_hint()
                return True
            dirs = {pygame.K_LEFT: (-1, 0), pygame.K_RIGHT: (1, 0), pygame.K_UP: (0, -1), pygame.K_DOWN: (0, 1)}
            if e.key in dirs:
                dx, dy = dirs[e.key]
                self.show_cursor = True
                if self.selected and not locked:
                    target = (self.selected[0] + dx, self.selected[1] + dy)
                    if self.board.inside(*target):
                        self.try_swap(self.selected, target)
                        self.cursor = target
                else:
                    cx, cy = self.cursor
                    self.cursor = (min(self.board.w - 1, max(0, cx + dx)), min(self.board.h - 1, max(0, cy + dy)))
                return True
            if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER) and not locked:
                self.show_cursor = True
                self.click_cell(self.cursor)
                return True
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.show_cursor = False
            self.idle = 0
            cell = self.cell_at(e.pos)
            if cell and not locked:
                self.click_cell(cell)
                self.drag_from = cell
                self.drag_start = e.pos
            return True
        if e.type == pygame.MOUSEMOTION and self.drag_from and not locked and e.buttons[0]:
            dx, dy = e.pos[0] - self.drag_start[0], e.pos[1] - self.drag_start[1]
            if max(abs(dx), abs(dy)) > self.cell * 0.42:
                step = (1 if dx > 0 else -1, 0) if abs(dx) > abs(dy) else (0, 1 if dy > 0 else -1)
                target = (self.drag_from[0] + step[0], self.drag_from[1] + step[1])
                origin = self.drag_from
                self.drag_from = None
                if self.board.inside(*target):
                    self.try_swap(origin, target)
            return True
        if e.type == pygame.MOUSEBUTTONUP:
            self.drag_from = None
        return False

    def _handle_overlay(self, e):
        for w in getattr(self, "overlay_widgets", []):
            if w.handle(e):
                return True
        if e.type == pygame.KEYDOWN:
            ws = self.overlay_widgets
            cur = next((i for i, w in enumerate(ws) if w.focus), 0)
            if e.key in (pygame.K_DOWN, pygame.K_TAB, pygame.K_UP):
                ws[cur].focus = False
                ws[(cur + (-1 if e.key == pygame.K_UP else 1)) % len(ws)].focus = True
                return True
            if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                ws[cur].activate()
                return True
            if e.key == pygame.K_ESCAPE and self.state == "pause":
                self.resume()
                return True
        if e.type == pygame.MOUSEMOTION:
            for w in self.overlay_widgets:
                w.focus = False
        return False

    def click_cell(self, cell):
        self.hint = None
        if self.selected is None:
            self.selected = cell
            self.app.audio.play("select", 0.7)
        elif self.selected == cell:
            self.selected = None
        elif Board.adjacent(self.selected, cell):
            self.try_swap(self.selected, cell)
        else:
            self.selected = cell
            self.app.audio.play("select", 0.7)

    def show_hint(self):
        if self.state != "play" or self.phases:
            return
        self.hint = self.board.best_move()
        self.hint_t = 0.0

    # ================================================================ coups et animations
    def try_swap(self, a, b):
        self.selected = None
        self.hint = None
        self.idle = 0
        ga, gb = self.board.get(*a), self.board.get(*b)
        steps = self.board.swap(a, b)
        if steps is None:
            self._bad_swap(a, b, ga.id, gb.id)
            return
        self.rules.on_move()
        self.app.audio.play("swap", 0.6)
        self.pending = [s for s in steps if s["kind"] == "resolve"]
        for s in steps:
            self.phases.append(self._phase_for(s))
        self.phases.append(Phase(0.01, end=self._after_turn))

    def _dur(self, d):
        return d / self.speed

    def _tween_swap(self, ida, idb, a, b, back=False):
        sa, sb = self.sprites[ida], self.sprites[idb]

        def upd(k):
            k = ease_in_out(k)
            if back:
                k = 1 - k
            sa.gx, sa.gy = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
            sb.gx, sb.gy = b[0] + (a[0] - b[0]) * k, b[1] + (a[1] - b[1]) * k
        return upd

    def _bad_swap(self, a, b, ida, idb):
        self.app.audio.play("bad", 0.7)
        self.phases.append(Phase(self._dur(0.14), update=self._tween_swap(ida, idb, a, b)))
        self.phases.append(Phase(self._dur(0.16), update=self._tween_swap(ida, idb, a, b, back=True)))

    def _phase_for(self, step):
        kind = step["kind"]
        if kind == "swap":
            a, b = step["a"], step["b"]
            return Phase(self._dur(0.16), update=self._tween_swap(*step["ids"], a, b))
        if kind == "resolve":
            return self._resolve_phase(step)
        if kind == "fall":
            return self._fall_phase(step)
        return self._shuffle_phase(step)

    def _resolve_phase(self, step):
        cleared = [self.sprites[c["id"]] for c in step["cleared"] if c["id"] in self.sprites]
        heavy = bool(step["blasts"])

        def start():
            au = self.app.audio
            if step in self.pending:
                self.pending.remove(step)
            self.rules.on_step(step)
            wave = step["wave"]
            au.match(wave)
            self.combo_record = max(self.combo_record, wave)
            for bl in step["blasts"]:
                self._blast_fx(bl)
            for t in step["transformed"]:
                sp = self.sprites.get(t["id"])
                if sp:
                    sp.special = t["special"]
                    sp.flash = 1.0
            for c in step["cleared"]:
                x, y = self.px(c["x"], c["y"])
                col = C.GEM_COLORS[c["color"]] if c["color"] >= 0 else (255, 255, 255)
                self.particles.burst(x, y, col, n=7, speed=230, size=6)
                self.particles.shards(x, y, col, n=2)
            for ih in step["ice"]:
                self.ice_view[ih["x"]][ih["y"]] = ih["left"]
                x, y = self.px(ih["x"], ih["y"])
                self.particles.shards(x, y, (210, 240, 255), n=6, speed=260)
            if step["ice"]:
                au.play("ice", 0.7)
            if step["created"]:
                au.play("create", 0.8)
            # points flottants et compliments
            cx, cy = self.px(*step["at"])
            self.texts.append(FloatText(f"+{fmt(step['points'])}", cx, cy, self.app.assets.font(34, 700),
                                        C.GOLD if wave < 3 else C.AQUA))
            if wave >= 2:
                word = COMBO_WORDS.get(min(wave, 6))
                bx, by = self.board_rect.center
                self.texts.append(FloatText(f"{word}  ×{wave}", bx, by, self.app.assets.font(64, 700), C.TEXT,
                                            life=1.1, rise=30, big=True))
                if wave >= 3:
                    au.play("combo", 0.6)
                    self.shake.kick(4 + wave, 0.25)

        def upd(k):
            k2 = ease_in_cubic(min(1, k * 1.15))
            for sp in cleared:
                sp.scale = 1 + 0.25 * math.sin(min(1, k * 2) * math.pi) - k2
                sp.alpha = int(255 * (1 - k2))

        def end():
            for c in step["cleared"]:
                self.sprites.pop(c["id"], None)
            for c in step["created"]:
                sp = Sprite(c["x"], c["y"], c["color"], c["special"])
                sp.pop = 1.0
                sp.flash = 1.0
                self.sprites[c["id"]] = sp

        return Phase(self._dur(0.30 + (0.18 if heavy else 0)), start, upd, end)

    def _blast_fx(self, bl):
        au = self.app.audio
        x, y = self.px(bl["x"], bl["y"])
        t = bl["type"]
        if t == BOMB:
            r = self.cell * (1.6 if bl.get("radius", 1) == 1 else 2.8)
            self.rings.append([x, y, r, 0.45, 0.45, C.GOLD])
            self.particles.burst(x, y, C.GOLD, n=30, speed=420, size=9)
            self.shake.kick(7 if bl.get("radius", 1) == 1 else 12, 0.35)
            au.play("bomb", 0.9)
        elif t == STAR:
            l, rr = self.board_rect.left, self.board_rect.right
            tp, bt = self.board_rect.top, self.board_rect.bottom
            self.beams.append([l, y, rr, y, C.AQUA, 0.45, 0.45, self.cell * 0.5])
            self.beams.append([x, tp, x, bt, C.AQUA, 0.45, 0.45, self.cell * 0.5])
            self.shake.kick(5, 0.25)
            au.play("star", 0.8)
        elif t in (CUBE, "nova"):
            col = C.GEM_COLORS[bl["color"]] if "color" in bl and bl["color"] >= 0 else (255, 255, 255)
            for tx, ty in bl.get("targets", [])[:40]:
                ex, ey = self.px(tx, ty)
                self.beams.append([x, y, ex, ey, col, 0.5, 0.5, 6])
            self.rings.append([x, y, self.cell * (6 if t == "nova" else 3), 0.6, 0.6, col])
            self.shake.kick(10 if t == "nova" else 6, 0.4)
            au.play("cube", 0.9)
        elif t == "cross3":
            for d in (-1, 0, 1):
                _, yy = self.px(0, bl["y"] + d)
                xx, _ = self.px(bl["x"] + d, 0)
                self.beams.append([self.board_rect.left, yy, self.board_rect.right, yy, C.GOLD, 0.5, 0.5, self.cell * 0.45])
                self.beams.append([xx, self.board_rect.top, xx, self.board_rect.bottom, C.GOLD, 0.5, 0.5, self.cell * 0.45])
            self.shake.kick(10, 0.4)
            au.play("bomb", 0.9)
            au.play("star", 0.6)

    def _fall_phase(self, step):
        moves = []  # (sprite, from, to)

        def start():
            for m in step["moves"]:
                sp = self.sprites.get(m["id"])
                if sp:
                    moves.append((sp, m["from_y"], m["to_y"]))
            for s in step["spawns"]:
                sp = Sprite(s["x"], s["from_y"], s["color"], None)
                self.sprites[s["id"]] = sp
                moves.append((sp, s["from_y"], s["to_y"]))

        def upd(k):
            k = fall_curve(k)
            for sp, a, b in moves:
                sp.gy = a + (b - a) * k

        def end():
            for sp, a, b in moves:
                sp.gy = b

        dist = max([m["to_y"] - m["from_y"] for m in step["moves"] + step["spawns"]] or [1])
        return Phase(self._dur(0.14 + 0.055 * dist), start, upd, end)

    def _shuffle_phase(self, step):
        moves = []

        def start():
            self.app.audio.play("shuffle", 0.9)
            bx, by = self.board_rect.center
            self.texts.append(FloatText("Plus de coup possible : mélange !", bx, by, self.app.assets.font(40, 700), C.AQUA,
                                        life=1.4, rise=20, big=True))
            for m in step["moves"]:
                sp = self.sprites.get(m["id"])
                if sp:
                    moves.append((sp, m["from"], m["to"]))

        def upd(k):
            e = ease_in_out(k)
            cx, cy = (self.board.w - 1) / 2, (self.board.h - 1) / 2
            for sp, a, b in moves:
                pull = math.sin(k * math.pi) * 0.55  # les gemmes passent par le centre
                sp.gx = (a[0] + (b[0] - a[0]) * e) * (1 - pull) + cx * pull
                sp.gy = (a[1] + (b[1] - a[1]) * e) * (1 - pull) + cy * pull

        def end():
            for sp, a, b in moves:
                sp.gx, sp.gy = b

        return Phase(self._dur(0.8), start, upd, end)

    def _after_turn(self):
        """Fin d'un coup (toutes animations jouées) : passages de niveau, fin de partie."""
        r = self.rules
        for ev in r.events:
            if ev[0] == "levelup":
                self.app.audio.play("level")
                bx, by = self.board_rect.center
                self.texts.append(FloatText(f"Niveau {ev[1]} !", bx, by - 40, self.app.assets.font(72, 700), C.GOLD,
                                            life=1.6, rise=30, big=True))
                self.texts.append(FloatText(f"+{ev[2]} secondes", bx, by + 40, self.app.assets.font(34, 600), C.AQUA,
                                            life=1.6, rise=30))
                self.particles.confetti(C.W, 70)
            elif ev[0] == "time":
                x, y = 200, 470
                self.texts.append(FloatText(f"+{ev[1]} s", x, y, self.app.assets.font(30, 700), C.AQUA))
        r.events.clear()
        self._check_end()

    def _check_end(self):
        st = self.rules.status(self.board)
        if st and self.state == "play" and not self.phases:
            self.end_game(st)

    # ================================================================ fin de partie
    def end_game(self, result):
        r = self.rules
        self.state = "end"
        self.selected = self.hint = None
        st = self.app.storage
        info = {"result": result, "bonus": 0, "stars": 0, "place": None, "best_before": st.best(r.key)}
        if isinstance(r, AdventureRules):
            if result == "win":
                info["bonus"] = r.finish_bonus()
                info["stars"] = r.stars()
                self.app.audio.play("level")
                self.particles.confetti(C.W, 160)
            else:
                self.app.audio.play("gameover")
            st.adventure_result(r.number, info["stars"], r.score if result == "win" else 0)
            info["title"] = "Niveau réussi !" if result == "win" else "Plus de coups !"
        else:
            info["title"] = "Temps écoulé !"
            self.app.audio.play("gameover")
        info["place"] = st.add_score(r.key, r.score, getattr(r, "level", None))
        if info["place"] == 1 and info["best_before"] > 0:
            self.particles.confetti(C.W, 160)
        st.add_stats(r.gems, r.specials, self.combo_record, self.play_time)
        if st.data.get("saved_game") and isinstance(r, (ClassicRules, ZenRules)):
            if st.data["saved_game"].get("kind") == rules_kind(r):
                st.data["saved_game"] = None
                st.save()
        self.saved_on_leave = True
        self.end_info = info
        self.overlay_t = 0
        self.stars_shown = 0
        if isinstance(r, AdventureRules):
            specs = []
            if result == "win" and r.number < LEVEL_COUNT:
                specs.append(("Niveau suivant", self.next_level, "primary"))
            specs += [("Rejouer", self.restart, "primary" if result != "win" else "secondary"),
                      ("Carte des niveaux", self.to_map, "secondary")]
        else:
            specs = [("Rejouer", self.restart, "primary"), ("Menu principal", self.to_menu, "secondary")]
        self._overlay_buttons(specs)
        for b in self.overlay_widgets:
            b.rect.y += 70

    def start_from_intro(self):
        self.state = "play"

    # ================================================================ mise à jour
    def update(self, dt):
        super().update(dt)
        self.particles.update(dt)
        self.shake.update(dt)
        self.texts = [t for t in self.texts if t.update(dt)]
        for b in self.beams:
            b[5] -= dt
        self.beams = [b for b in self.beams if b[5] > 0]
        for r in self.rings:
            r[3] -= dt
        self.rings = [r for r in self.rings if r[3] > 0]
        for sp in self.sprites.values():
            if sp.flash > 0:
                sp.flash = max(0.0, sp.flash - dt * 2.5)
            if sp.pop > 0:
                sp.pop = max(0.0, sp.pop - dt * 3.2)
        self.score_view += (self.rules.score - self.score_view) * min(1, dt * 8)
        if abs(self.rules.score - self.score_view) < 1:
            self.score_view = self.rules.score

        if self.state in ("pause", "end", "intro"):
            self.overlay_t += dt
            for w in self.overlay_widgets:
                w.appear = min(1.0, w.appear + dt * 4)
                w.update(dt)
            if self.state == "end":
                self._update_end(dt)
            return

        # ---- jeu en cours
        self.play_time += dt
        self.rules.update(dt)
        if self.rules.time_left is not None:
            sec = math.ceil(self.rules.time_left)
            if self.rules.time_left <= 10 and sec != self.tick_last and self.rules.time_left > 0:
                self.tick_last = sec
                self.app.audio.play("tick", 0.6)
            if self.rules.time_left <= 0 and not self.phases:
                self.end_game("lose")
                return
        if self.phases:
            ph = self.phases[0]
            if not ph.started:
                ph.started = True
                if ph.start:
                    ph.start()
            ph.t += dt
            if ph.update:
                ph.update(min(1.0, ph.t / ph.dur))
            if ph.t >= ph.dur:
                self.phases.pop(0)
                if ph.end:
                    ph.end()
        else:
            self.idle += dt
            delay = self.app.settings["hints"]
            if delay and self.idle > delay and self.hint is None and not self.selected:
                self.hint = self.board.best_move()
                self.hint_t = 0.0
        if self.hint is not None:
            self.hint_t += dt

    def _update_end(self, dt):
        if isinstance(self.rules, AdventureRules) and self.end_info["result"] == "win":
            want = min(self.end_info["stars"], int((self.overlay_t - 0.5) / 0.45) + 1) if self.overlay_t > 0.5 else 0
            if want > self.stars_shown:
                self.stars_shown = want
                self.app.audio.play("starwin")
                cx = C.W // 2 + (want - 2) * 90
                self.particles.burst(cx, 250, C.GOLD, n=26, speed=300, size=8)

    # ================================================================ dessin
    def draw(self, surf):
        surf.blit(self.app.background, (0, 0))
        ox, oy = self.shake.offset()
        self._draw_board(surf, ox, oy)
        self._draw_hud(surf)
        for w in self.widgets:
            w.draw(surf, self.app.assets)
        self.particles.draw(surf)
        for t in self.texts:
            t.draw(surf)
        if self.state == "pause":
            self._draw_pause(surf)
        elif self.state == "end":
            self._draw_end(surf)
        elif self.state == "intro":
            self._draw_intro(surf)

    def _draw_board(self, surf, ox, oy):
        a = self.app.assets
        br = self.board_rect.move(ox, oy)
        panel(surf, br.inflate(28, 28), (20, 16, 52), radius=26, alpha=225)
        c = self.cell
        for x, y in self.board.cells():
            r = pygame.Rect(br.x + x * c, br.y + y * c, c, c)
            pygame.draw.rect(surf, C.CELL_A if (x + y) % 2 == 0 else C.CELL_B, r.inflate(-3, -3), border_radius=10)
        t = self.app.time
        # indice : halo doux qui pulse
        if self.hint and self.state == "play":
            k = 0.5 + 0.5 * math.sin(self.hint_t * 6)
            for hx, hy in self.hint:
                cx, cy = self.px(hx, hy)
                g = a.glow(C.GOLD, int(c * 0.75), 0.35 + 0.5 * k)
                surf.blit(g, (cx + ox - g.get_width() // 2, cy + oy - g.get_height() // 2), special_flags=pygame.BLEND_ADD)
        # sélection
        if self.selected:
            sx, sy = self.selected
            r = pygame.Rect(br.x + sx * c, br.y + sy * c, c, c).inflate(-2, -2)
            pulse = 2 + int(2 * (0.5 + 0.5 * math.sin(t * 10)))
            pygame.draw.rect(surf, C.GOLD, r, pulse + 1, border_radius=12)
        clip = surf.get_clip()
        surf.set_clip(br.inflate(6, 6))
        gem_size = int(c * 0.9)
        for sp in list(self.sprites.values()):
            cx, cy = self.px(sp.gx, sp.gy)
            cx, cy = cx + ox, cy + oy
            scale = sp.scale
            if sp.pop > 0:
                scale *= 1 + 0.35 * math.sin((1 - sp.pop) * math.pi) * sp.pop + (0 if sp.pop < 0.75 else -(sp.pop - 0.75) * 3)
            if sp.special:
                glow_col = C.GEM_COLORS[sp.color] if sp.color >= 0 else (255, 255, 255)
                g = a.glow(glow_col, int(c * 0.62), 0.55 + 0.25 * math.sin(t * 4 + sp.gx))
                surf.blit(g, (cx - g.get_width() // 2, cy - g.get_height() // 2), special_flags=pygame.BLEND_ADD)
                if sp.special == BOMB:
                    scale *= 1 + 0.04 * math.sin(t * 8)
            if scale <= 0.02 or sp.alpha <= 0:
                continue
            img = a.gem(sp.color, sp.special, gem_size)
            if sp.special == CUBE:
                img = pygame.transform.rotozoom(img, (t * 90) % 360, max(0.05, scale))
            elif abs(scale - 1) > 0.01:
                sz = max(2, int(gem_size * scale))
                img = pygame.transform.smoothscale(img, (sz, sz))
            if sp.alpha < 255:
                img = img.copy()
                img.set_alpha(sp.alpha)
            surf.blit(img, img.get_rect(center=(cx, cy)))
            if sp.flash > 0:
                g = a.glow((255, 255, 255), int(c * 0.6), 0.9 * sp.flash)
                surf.blit(g, (cx - g.get_width() // 2, cy - g.get_height() // 2), special_flags=pygame.BLEND_ADD)
        surf.set_clip(clip)
        # glace par-dessus les gemmes
        for x, y in self.board.cells():
            n = self.ice_view[x][y]
            if n:
                img = a.image(f"ice{min(2, n)}", c - 4)
                surf.blit(img, (br.x + x * c + 2, br.y + y * c + 2))
        # curseur clavier
        if self.show_cursor and self.state == "play":
            kx, ky = self.cursor
            r = pygame.Rect(br.x + kx * c, br.y + ky * c, c, c).inflate(-2, -2)
            pygame.draw.rect(surf, C.TEXT, r, 3, border_radius=12)
        # rayons et ondes de choc
        for x1, y1, x2, y2, col, life, mx, width in self.beams:
            k = life / mx
            w = max(1, int(width * k))
            pygame.draw.line(surf, col, (x1 + ox, y1 + oy), (x2 + ox, y2 + oy), w)
            pygame.draw.line(surf, (255, 255, 255), (x1 + ox, y1 + oy), (x2 + ox, y2 + oy), max(1, w // 3))
        for x, y, rmax, life, mx, col in self.rings:
            k = 1 - life / mx
            rad = int(rmax * ease_out_cubic(k))
            if rad > 2:
                pygame.draw.circle(surf, col, (x + ox, y + oy), rad, max(1, int(10 * (1 - k))))

    # ---- panneau de gauche
    def _draw_hud(self, surf):
        a = self.app.assets
        r = self.rules
        panel(surf, (24, 40, 352, 650), radius=26, alpha=215)
        draw_text(surf, r.title, a.font(40, 700), C.GOLD, (200, 86))
        sub = r.subtitle if not isinstance(r, AdventureRules) else f"{len(r.goals)} objectif{'s' if len(r.goals) > 1 else ''}"
        draw_text(surf, sub, a.font(21, 500), C.MUTED, (200, 124), shadow=False)
        draw_text(surf, "Score", a.font(20, 500), C.MUTED, (200, 166), shadow=False)
        draw_text(surf, fmt(self.score_view), a.font(54, 700), C.TEXT, (200, 206))
        best = self.app.storage.best(r.key)
        if best:
            draw_text(surf, f"Record : {fmt(best)}", a.font(19, 500), C.MUTED, (200, 246), shadow=False)
        y = 282
        if isinstance(r, ClassicRules):
            draw_text(surf, f"Niveau {r.level}", a.font(30, 600), C.TEXT, (56, y), "midleft")
            draw_text(surf, f"{fmt(r.level_points)} / {fmt(r.target())}", a.font(19, 500), C.MUTED, (344, y), "midright", False)
            self._bar(surf, (56, y + 24, 288, 16), r.level_points / r.target(), C.GOLD)
            self._time_block(surf, y + 84, r.time_left, max(1, r.time_left, 60))
        elif isinstance(r, TimedRules):
            self._time_block(surf, y + 10, r.time_left, max(120, r.time_left))
            draw_text(surf, "Chaque pouvoir créé rend 2 s.", a.font(19, 500), C.MUTED, (200, y + 120), shadow=False)
        elif isinstance(r, ZenRules):
            draw_text(surf, f"{fmt(r.gems)} gemmes", a.font(30, 600), C.TEXT, (200, y + 20))
            draw_text(surf, f"{r.specials} pouvoirs créés", a.font(22, 500), C.MUTED, (200, y + 62), shadow=False)
            draw_text(surf, f"Meilleure cascade : ×{max(1, r.best_wave)}", a.font(22, 500), C.MUTED, (200, y + 96), shadow=False)
        else:
            self._adventure_block(surf, y)

    def _time_block(self, surf, y, left, full):
        a = self.app.assets
        low = left <= 10
        col = C.DANGER if low else C.AQUA
        k = 1 + (0.08 * math.sin(self.app.time * 12) if low else 0)
        f = a.font(int(52 * k), 700)
        draw_text(surf, fmt_time(left), f, col, (200, y + 20))
        self._bar(surf, (56, y + 58, 288, 14), left / full, col)

    def _adventure_block(self, surf, y):
        a = self.app.assets
        r: AdventureRules = self.rules
        low = r.moves_left <= 5
        draw_text(surf, "Coups restants", a.font(20, 500), C.MUTED, (200, y), shadow=False)
        draw_text(surf, str(max(0, r.moves_left)), a.font(56, 700), C.DANGER if low else C.TEXT, (200, y + 40))
        gy = y + 92
        r.ice_left = sum(map(sum, self.ice_view))  # état affiché (suit les animations)
        for goal in r.goals:
            done, need = r.goal_progress(goal)
            ok = done >= need
            pygame.draw.rect(surf, (28, 22, 64), (52, gy, 296, 50), border_radius=14)
            self._goal_icon(surf, goal, (82, gy + 25))
            label = {"score": "Score", "collect": C.GEM_NAMES[goal.get("color", 0)].capitalize(),
                     "ice": "Glace", "special": {"any": "Pouvoirs", BOMB: "Bombes", STAR: "Étoiles", CUBE: "Hypercubes"}.get(goal.get("kind"), "")}[goal["type"]]
            draw_text(surf, label, a.font(21, 600), C.TEXT, (112, gy + 25), "midleft", False)
            txt = "✓" if ok else f"{fmt(done)} / {fmt(need)}"
            if ok:
                pygame.draw.circle(surf, C.SUCCESS, (322, gy + 25), 14)
                pygame.draw.lines(surf, C.INK, False, [(315, gy + 25), (320, gy + 31), (330, gy + 19)], 4)
            else:
                draw_text(surf, txt, a.font(20, 500), C.MUTED, (338, gy + 25), "midright", False)
            gy += 58
        # barre d'étoiles
        s2, s3 = r.level_def["stars"]
        top = s3 * 1.08
        self._bar(surf, (56, gy + 12, 288, 12), r.score / top, C.GOLD)
        for i, thr in enumerate((s2 * 0.0, s2, s3)):
            if i == 0:
                xx = 56 + 6
                lit = r.goals_done()
            else:
                xx = 56 + int(288 * thr / top)
                lit = r.score >= thr and r.goals_done()
            star_shape(surf, (xx, gy + 18), 13, C.GOLD if lit else (70, 62, 120), (20, 14, 40))

    def _goal_icon(self, surf, goal, center):
        a = self.app.assets
        t = goal["type"]
        if t == "collect":
            img = a.gem(goal["color"], None, 38)
        elif t == "ice":
            img = a.image("ice2", 34)
        elif t == "special":
            kind = goal["kind"]
            img = a.gem(0, BOMB, 38) if kind in ("any", BOMB) else a.gem(2, STAR, 38) if kind == STAR else a.gem(-1, CUBE, 38)
        else:
            star_shape(surf, center, 15, C.GOLD, (20, 14, 40))
            return
        surf.blit(img, img.get_rect(center=center))

    @staticmethod
    def _bar(surf, rect, k, col):
        r = pygame.Rect(rect)
        pygame.draw.rect(surf, (24, 18, 56), r, border_radius=r.h // 2)
        f = r.copy()
        f.w = max(0, min(r.w, int(r.w * k)))
        if f.w > 4:
            pygame.draw.rect(surf, col, f, border_radius=r.h // 2)
            hl = f.inflate(-4, -r.h // 2)
            hl.y = f.y + 2
            pygame.draw.rect(surf, tuple(min(255, c + 50) for c in col), hl, border_radius=r.h // 4)

    # ---- panneaux superposés
    def _draw_overlay_panel(self, surf, h=430, top=None):
        dim(surf, int(min(1, self.overlay_t * 4) * 165))
        k = ease_out_back(min(1, self.overlay_t * 3.2))
        w = 560
        rect = pygame.Rect(0, 0, int(w * (0.6 + 0.4 * k)), int(h * (0.6 + 0.4 * k)))
        rect.center = (C.W // 2, top + h // 2 if top else C.H // 2)
        panel(surf, rect, radius=30, alpha=248)
        return rect

    def _draw_pause(self, surf):
        rect = self._draw_overlay_panel(surf, 400, 150)
        draw_text(surf, "Pause", self.app.assets.font(56, 700), C.GOLD, (C.W // 2, rect.y + 62))
        draw_text(surf, "Échap pour reprendre", self.app.assets.font(20, 500), C.MUTED, (C.W // 2, rect.y + 108), shadow=False)
        for w in self.overlay_widgets:
            w.draw(surf, self.app.assets)

    def _draw_intro(self, surf):
        a = self.app.assets
        r: AdventureRules = self.rules
        rect = self._draw_overlay_panel(surf, 440, 120)
        draw_text(surf, f"Niveau {r.number}", a.font(54, 700), C.GOLD, (C.W // 2, rect.y + 60))
        lines = wrap(r.level_def["tip"], a.font(23, 500), 460)
        for i, ln in enumerate(lines):
            draw_text(surf, ln, a.font(23, 500), C.TEXT, (C.W // 2, rect.y + 112 + i * 30), shadow=False)
        gy = rect.y + 130 + len(lines) * 30
        for i, goal in enumerate(r.goals):
            x = C.W // 2 + (i - (len(r.goals) - 1) / 2) * 150
            self._goal_icon(surf, goal, (int(x), gy + 22))
            need = goal.get("count") or goal.get("value") or r.ice_total
            label = fmt(need) if goal["type"] != "ice" else "toute la glace"
            draw_text(surf, label, a.font(22, 600), C.TEXT, (int(x), gy + 62), shadow=False)
        draw_text(surf, f"en {r.moves_left} coups", a.font(22, 500), C.MUTED, (C.W // 2, gy + 100), shadow=False)
        for w in self.overlay_widgets:
            w.draw(surf, self.app.assets)

    def _draw_end(self, surf):
        a = self.app.assets
        info = self.end_info
        r = self.rules
        n_btn = len(self.overlay_widgets)
        rect = self._draw_overlay_panel(surf, 440 + n_btn * 74, 30 if n_btn > 2 else 70)
        win = info["result"] == "win"
        draw_text(surf, info["title"], a.font(52, 700), C.GOLD if (win or not isinstance(r, AdventureRules)) else C.DANGER,
                  (C.W // 2, rect.y + 60))
        y = rect.y + 110
        if isinstance(r, AdventureRules) and win:
            for i in range(3):
                cx = C.W // 2 + (i - 1) * 90
                shown = i < self.stars_shown
                k = 1.0
                star_shape(surf, (cx, y + 52), 38 * k, C.GOLD if shown else (64, 56, 112), (20, 14, 40))
            y += 110
        shown_score = int(r.score * min(1, self.overlay_t / 0.9))
        draw_text(surf, fmt(shown_score), a.font(64, 700), C.TEXT, (C.W // 2, y + 36))
        y += 82
        if info.get("bonus"):
            draw_text(surf, f"dont {fmt(info['bonus'])} pour les coups restants", a.font(20, 500), C.MUTED, (C.W // 2, y), shadow=False)
            y += 30
        if info["place"] == 1:
            draw_text(surf, "Nouveau record !", a.font(32, 700), C.AQUA, (C.W // 2, y + 10))
        elif info["place"]:
            draw_text(surf, f"{info['place']}e meilleur score", a.font(26, 600), C.AQUA, (C.W // 2, y + 10))
        elif info["best_before"]:
            draw_text(surf, f"Record : {fmt(info['best_before'])}", a.font(24, 500), C.MUTED, (C.W // 2, y + 10), shadow=False)
        if isinstance(r, ClassicRules):
            draw_text(surf, f"Niveau atteint : {r.level}", a.font(24, 500), C.MUTED, (C.W // 2, y + 46), shadow=False)
        base = y + 80
        for i, w in enumerate(self.overlay_widgets):
            w.rect.y = base + i * 74
            w.draw(surf, a)
