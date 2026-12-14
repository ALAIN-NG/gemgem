"""Pilote automatique sans écran : parcourt les menus, joue des parties et prend des captures.
    python tools/autoplay.py [dossier_captures]
Sert de test de bout en bout (aucune exception ne doit remonter)."""
import os
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["HOME"] = tempfile.mkdtemp()  # sauvegarde isolée
os.environ["APPDATA"] = os.environ["HOME"]
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from gemgem.app import App  # noqa: E402
from gemgem.modes import AdventureRules, ClassicRules, TimedRules, ZenRules  # noqa: E402
from gemgem.scenes.game import GameScene  # noqa: E402
from gemgem.scenes.help import HelpScene  # noqa: E402
from gemgem.scenes.levelselect import LevelSelectScene  # noqa: E402
from gemgem.scenes.menu import MenuScene  # noqa: E402
from gemgem.scenes.scores import ScoresScene  # noqa: E402
from gemgem.scenes.settings import SettingsScene  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "captures"
os.makedirs(OUT, exist_ok=True)
DT = 1 / 60


def frames(app, seconds):
    for _ in range(int(seconds / DT)):
        for e in pygame.event.get():
            app.scene.handle(app._translate(e))
        app.time += DT
        app.scene.update(DT)
        app.scene.draw(app.screen)


def shot(app, name):
    app.scene.draw(app.screen)
    pygame.image.save(app.screen, os.path.join(OUT, f"{name}.png"))
    print("capture", name)


def click(app, pos):
    for t in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        d = {"pos": pos, "rel": (0, 0), "buttons": (0, 0, 0)} if t == pygame.MOUSEMOTION else {"pos": pos, "button": 1}
        app.scene.handle(pygame.event.Event(t, d))


def key(app, k):
    app.scene.handle(pygame.event.Event(pygame.KEYDOWN, {"key": k, "mod": 0, "unicode": ""}))


def play_moves(app, n, capture_combo=None):
    g = app.scene
    played, best_wave_shot = 0, 0
    guard = 0
    while played < n and g.state == "play" and guard < 20000:
        guard += 1
        if not g.phases:
            move = g.board.best_move()
            # par la souris : glisser la gemme vers sa voisine
            (ax, ay), (bx, by) = move
            pa, pb = g.px(ax, ay), g.px(bx, by)
            g.handle(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (int(pa[0]), int(pa[1])), "button": 1}))
            g.handle(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (int(pb[0]), int(pb[1])), "rel": (0, 0), "buttons": (1, 0, 0)}))
            g.handle(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (int(pb[0]), int(pb[1])), "button": 1}))
            played += 1
        frames(app, DT * 4)
        if capture_combo and g.phases and g.texts:
            waves = max((t.max_life for t in g.texts if t.big), default=0)
            if waves and not best_wave_shot:
                best_wave_shot = 1
                frames(app, 0.12)
                shot(app, capture_combo)
        if app.scene is not g:
            break
    frames(app, 1.0)


def main():
    app = App()
    app.go(MenuScene(app))
    frames(app, 2.2)
    shot(app, "01_menu")
    # Classique : choix de la difficulté puis partie
    click(app, (980, 188))
    frames(app, 0.8)
    shot(app, "02_difficulte")
    click(app, (980, 306))  # « Moyen »
    frames(app, 0.5)
    assert isinstance(app.scene, GameScene), "la partie Classique n'a pas démarré"
    frames(app, 0.8)
    shot(app, "03_classique_debut")
    play_moves(app, 14, capture_combo="04_cascade")
    shot(app, "05_classique_en_cours")
    key(app, pygame.K_ESCAPE)
    frames(app, 0.6)
    shot(app, "06_pause")
    key(app, pygame.K_ESCAPE)
    g = app.scene
    g.rules.time_left = 0.01
    frames(app, 2.0)
    shot(app, "07_fin_classique")
    assert g.state == "end"

    # Sauvegarde d'une partie Zen puis reprise
    app.go(GameScene(app, ZenRules()))
    frames(app, 0.5)
    play_moves(app, 4)
    app.scene.to_menu()
    frames(app, 1.5)
    assert app.storage.data["saved_game"], "partie Zen non sauvegardée"
    shot(app, "08_menu_continuer")
    app.scene.resume()
    frames(app, 0.5)
    assert isinstance(app.scene.rules, ZenRules) and app.scene.rules.score > 0
    shot(app, "09_zen_repris")

    # Aventure : carte, intro, partie complète jusqu'à la fin
    app.go(LevelSelectScene(app))
    frames(app, 0.5)
    shot(app, "10_carte_aventure")
    for n in (4, 1):
        app.go(GameScene(app, AdventureRules(n)))
        frames(app, 0.7)
        if n == 4:
            shot(app, "11_intro_niveau4")
        key(app, pygame.K_RETURN)
        frames(app, 0.3)
        assert app.scene.state == "play"
        if n == 4:
            play_moves(app, 3)
            shot(app, "12_niveau4_glace")
        play_moves(app, 200)
        frames(app, 3.0)
        print(f"niveau {n} : {app.scene.end_info.get('result')} score {app.scene.rules.score} étoiles {app.scene.end_info.get('stars')}")
        shot(app, f"13_fin_niveau{n}")

    # Carte à 5 000 niveaux : navigation par chapitres, niveaux générés
    app.go(LevelSelectScene(app))
    frames(app, 0.3)
    m = app.scene
    assert m.chapter == 1 and m.levels[0].number == 1
    m.turn(1)
    assert m.chapter == 2 and m.levels[0].number == 21 and m.levels[0].locked
    key(app, pygame.K_PAGEDOWN)
    assert app.scene.chapter == 3
    m.turn(10)
    m.turn(-10)
    m.turn(10_000)
    assert m.chapter == 250 and m.levels[-1].number == 5000 and m.levels[-1].boss
    frames(app, 0.5)
    shot(app, "10b_carte_chapitre250")
    app.storage.data["adventure"]["unlocked"] = 5000
    app.go(LevelSelectScene(app, 87))
    frames(app, 0.5)
    shot(app, "10c_carte_chapitre87")
    for n in (1737, 5000):
        app.go(GameScene(app, AdventureRules(n)))
        frames(app, 0.7)
        shot(app, f"11b_intro_niveau{n}")
        key(app, pygame.K_RETURN)
        frames(app, 0.3)
        play_moves(app, 200)
        frames(app, 3.0)
        print(f"niveau {n} : {app.scene.end_info.get('result')} score {app.scene.rules.score}")
        assert app.scene.state == "end"
    app.scene.to_map()
    frames(app, 0.3)
    assert app.scene.chapter == 250

    # Contre-la-montre
    app.go(GameScene(app, TimedRules()))
    frames(app, 0.5)
    play_moves(app, 6)
    shot(app, "14_chrono")

    # Gemmes spéciales et combinaisons visibles : plateau préparé
    app.go(GameScene(app, ZenRules()))
    g = app.scene
    b = g.board
    from gemgem.board import BOMB, CUBE, STAR  # noqa: E402
    b.grid[2][3].special = BOMB
    b.grid[5][2].special = STAR
    b.grid[4][5].color, b.grid[4][5].special = -1, CUBE
    for (x, y), sp in {(2, 3): BOMB, (5, 2): STAR, (4, 5): CUBE}.items():
        s = g.sprites[b.grid[x][y].id]
        s.special, s.color = sp, b.grid[x][y].color
    frames(app, 0.5)
    shot(app, "15_pouvoirs")
    g.try_swap((4, 5), (4, 4))  # hypercube
    frames(app, 0.2)
    shot(app, "16_hypercube")
    frames(app, 3)

    for scene, name in ((ScoresScene, "17_scores"), (SettingsScene, "18_reglages"), (HelpScene, "19_aide")):
        app.go(scene(app))
        frames(app, 0.6)
        shot(app, name)

    # Mise à l'échelle : fenêtre plus grande, le clic doit tomber au même endroit
    app.window = pygame.display.set_mode((1600, 900))
    app.present()
    vx, vy = app._to_virtual((800, 450))
    assert (vx, vy) == (640, 360), (vx, vy)
    print("mise à l'échelle OK")
    app.storage.save()
    print("TOUT EST OK")


if __name__ == "__main__":
    main()
