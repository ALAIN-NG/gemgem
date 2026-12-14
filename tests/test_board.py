"""Tests de la logique du plateau : pytest tests/"""
import random

import pytest

from gemgem.board import BOMB, CUBE, CUBE_COLOR, STAR, Board, Gem

LETTERS = "abcdefg"


def make(rows: list[str], colors: int = 7, seed: int = 1) -> Board:
    """Construit un plateau depuis du texte.
    Chaque case : lettre de couleur (a..g), suivie de B (bombe) ou S (étoile) ; « C » = cube.
    Les lignes sont séparées en cases par des espaces."""
    cells = [r.split() for r in rows]
    h, w = len(cells), len(cells[0])
    b = Board(w, h, colors, seed=seed)
    for y, row in enumerate(cells):
        for x, tok in enumerate(row):
            if tok == "C":
                b.grid[x][y] = b._gem(CUBE_COLOR, CUBE)
            else:
                special = {"B": BOMB, "S": STAR}.get(tok[1:], None) if len(tok) > 1 else None
                b.grid[x][y] = b._gem(LETTERS.index(tok[0]), special)
    return b


def first(steps, kind):
    return next(s for s in steps if s["kind"] == kind)


def test_remplissage_sans_alignement_et_avec_un_coup():
    for seed in range(50):
        b = Board(8, 8, 7, seed=seed)
        b.fill()
        assert b.find_runs() == []
        assert b.valid_moves(limit=1)


def test_echange_non_adjacent_ou_sans_alignement_refuse():
    b = make(["a b c d", "b c d a", "c d a b", "d a b c"])
    assert b.swap((0, 0), (2, 0)) is None
    assert b.swap((0, 0), (1, 0)) is None
    # le plateau n'a pas bougé
    assert b.get(0, 0).color == 0 and b.get(1, 0).color == 1


def test_alignement_simple_et_score():
    b = make([
        "a b a a",
        "c d e f",
        "d e f c",
        "e f c d",
    ])
    steps = b.swap((0, 0), (1, 0))  # b a a a -> trois « a »
    res = first(steps, "resolve")
    assert sorted((c["x"], c["y"]) for c in res["cleared"]) == [(1, 0), (2, 0), (3, 0)]
    assert res["points"] == 30 and res["wave"] == 1
    assert res["created"] == []
    assert all(b.get(x, y) is not None for x, y in b.cells())  # plateau rempli


def test_quatre_alignees_creent_une_bombe_a_la_case_jouee():
    b = make([
        "a a b a c",
        "d e a f d",
        "e f d e f",
        "f d e f e",
    ])
    steps = b.swap((2, 0), (2, 1))
    res = first(steps, "resolve")
    assert len(res["cleared"]) == 4
    assert res["created"][0]["special"] == BOMB
    assert (res["created"][0]["x"], res["created"][0]["y"]) == (2, 0)
    assert res["points"] == 40 + 50


def test_cinq_alignees_creent_un_cube():
    b = make([
        "a a b a a",
        "d e a f d",
        "e f d e f",
        "f d e f e",
    ])
    res = first(b.swap((2, 0), (2, 1)), "resolve")
    assert res["created"][0]["special"] == CUBE
    assert res["created"][0]["color"] == CUBE_COLOR


def test_forme_en_l_cree_une_etoile():
    b = make([
        "a b c d e",
        "a c d e f",
        "b a a e d",
        "a d e f e",
    ])
    # « a » descend en (0,2) : colonne a,a,a + ligne a,a,a -> forme en L
    res = first(b.swap((0, 2), (0, 3)), "resolve")
    assert res["created"][0]["special"] == STAR
    assert (res["created"][0]["x"], res["created"][0]["y"]) == (0, 2)


def test_bombe_explose_en_3x3_par_reaction():
    b = make([
        "c d e f g",
        "d e aB g c",
        "e f a c d",
        "f g b a e",
        "g c d e f",
    ])
    # amener « a » en (2,3) : colonne a(bombe),a,a -> la bombe saute
    res = first(b.swap((2, 3), (3, 3)), "resolve")
    assert any(bl["type"] == BOMB for bl in res["blasts"])
    cleared = {(c["x"], c["y"]) for c in res["cleared"]}
    assert {(1, 0), (2, 0), (3, 0), (1, 1), (3, 1), (1, 2), (3, 2)} <= cleared


def test_cube_echange_detruit_toute_une_couleur():
    b = make([
        "a b a c",
        "C a d b",
        "b c b d",
        "d a c a",
    ])
    steps = b.swap((0, 1), (1, 1))  # cube <-> « a »
    res = first(steps, "resolve")
    colors = {c["color"] for c in res["cleared"] if c["special"] is None}
    assert colors == {0}
    assert sum(1 for c in res["cleared"] if c["color"] == 0) == 5


def test_cube_plus_bombe_transforme_puis_explose():
    b = make([
        "a b c d e",
        "C aB d b c",
        "b c a e d",
        "d a e c b",
        "e d b a c",
    ])
    res = first(b.swap((0, 1), (1, 1)), "resolve")
    assert len(res["transformed"]) >= 3
    assert sum(1 for bl in res["blasts"] if bl["type"] == BOMB) >= 3


def test_deux_cubes_videnent_le_plateau():
    b = make(["a b c", "C C a", "b c a"])
    res = first(b.swap((0, 1), (1, 1)), "resolve")
    assert len(res["cleared"]) == 9


def test_etoile_detruit_ligne_et_colonne():
    b = make([
        "c d e f g",
        "d e aS g c",
        "e f a c d",
        "f g b a e",
        "g c d e f",
    ])
    res = first(b.swap((2, 3), (3, 3)), "resolve")
    cleared = {(c["x"], c["y"]) for c in res["cleared"]}
    assert {(x, 1) for x in range(5)} <= cleared
    assert {(2, y) for y in range(5)} <= cleared


def test_cascade_multiplie_les_points():
    total_waves = 0
    for seed in range(200):
        b = Board(8, 8, 5, seed=seed)
        b.fill()
        move = b.best_move()
        steps = b.swap(*move)
        waves = [s for s in steps if s["kind"] == "resolve"]
        for s in waves:
            assert s["points"] >= len(s["cleared"]) * 10 * s["wave"]
        total_waves = max(total_waves, len(waves))
    assert total_waves >= 2  # des cascades se produisent bien


def test_glace_perd_une_couche_par_destruction():
    b = make([
        "a b a a",
        "c d e f",
        "d e f c",
        "e f c d",
    ])
    b.ice[2][0] = 2
    res = first(b.swap((0, 0), (1, 0)), "resolve")
    assert res["ice"] == [{"x": 2, "y": 0, "left": 1}]
    assert b.ice_left() >= 1


def test_melange_quand_plus_aucun_coup():
    b = make([
        "a b c d",
        "c d a b",
        "a b c d",
        "c d a b",
    ], colors=4)
    assert b.valid_moves() == []
    step = b.shuffle()
    assert step["kind"] == "shuffle"
    assert b.find_runs() == [] and b.valid_moves(limit=1)


def test_sauvegarde_et_reprise():
    b = Board(9, 8, 6, seed=5)
    b.fill({(1, 1): 2})
    b2 = Board.from_dict(b.to_dict())
    assert [[g.to_list() for g in col] for col in b2.grid] == [[g.to_list() for g in col] for col in b.grid]
    assert b2.ice[1][1] == 2


@pytest.mark.parametrize("size,colors", [((8, 8), 6), ((10, 8), 7), ((11, 9), 7)])
def test_partie_aleatoire_longue_sans_incoherence(size, colors):
    """500 coups au hasard : le plateau reste plein, sans alignement en attente, et jouable."""
    rng = random.Random(7)
    b = Board(*size, colors, seed=11)
    b.fill()
    seen_specials = set()
    for _ in range(500):
        moves = b.valid_moves()
        assert moves, "plateau bloqué sans mélange"
        steps = b.swap(*rng.choice(moves))
        assert steps is not None
        for s in steps:
            if s["kind"] == "resolve":
                seen_specials |= {c["special"] for c in s["created"]}
        assert all(b.get(x, y) is not None for x, y in b.cells())
        assert b.find_runs() == []
        ids = [b.get(x, y).id for x, y in b.cells()]
        assert len(ids) == len(set(ids))
    assert {BOMB, STAR} <= seen_specials
