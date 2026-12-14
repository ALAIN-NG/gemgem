"""Niveaux de l'Aventure : 20 faits main + niveaux générés et calibrés."""
import json
import os

import pytest

from gemgem import levels as L
from gemgem.modes import AdventureRules


def test_nombre_de_niveaux():
    assert L.LEVEL_COUNT >= 5000
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "levels.json")
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)["levels"]
    assert len(rows) == L.LEVEL_COUNT - L.HANDMADE
    # le jeu charge bien ces données (et ne retombe pas sur les valeurs par défaut)
    assert L._data() == rows
    variant, moves, s2, s3 = rows[1372 - L.HANDMADE - 1]
    assert L.level(1372)["moves"] == moves and L.level(1372)["stars"] == (s2, s3)
    assert L.level(1372)["goals"] == L.generate(1372, variant)["goals"]


def test_niveaux_faits_main_inchanges():
    assert L.level(1) is L.HANDMADE_LEVELS[0]
    assert L.level(20)["tip"] == "Le dernier défi !"


def test_generation_deterministe():
    assert L.generate(1234) == L.generate(1234)
    assert L.generate(1234) != L.generate(1235)


@pytest.mark.parametrize("n", [0, L.LEVEL_COUNT + 1])
def test_hors_limites(n):
    with pytest.raises(ValueError):
        L.level(n)


def test_tous_les_niveaux_sont_jouables():
    kinds = set()
    for n in range(1, L.LEVEL_COUNT + 1):
        lv = L.level(n)
        w, h = lv["size"]
        assert 8 <= w <= 10 and 8 <= h <= 9 and lv["colors"] in (6, 7)
        assert 14 <= lv["moves"] <= 60, n
        s2, s3 = lv["stars"]
        assert 0 < s2 < s3, n
        assert lv["tip"] and 1 <= len(lv["goals"]) <= 3
        for g in lv["goals"]:
            kinds.add(g["type"])
            if g["type"] == "collect":
                assert 0 <= g["color"] < lv["colors"] and g["count"] > 0
            if g["type"] == "ice":
                cells = L.ice_for(lv)
                assert cells and all(0 <= x < w and 0 <= y < h and v in (1, 2) for (x, y), v in cells.items()), n
    assert kinds == {"score", "collect", "ice", "special"}


def test_difficulte_croissante():
    assert L.target_win(21) > L.target_win(1021) > L.target_win(4981)  # même place dans le chapitre
    assert L.is_boss(40) and not L.is_boss(20) and not L.is_boss(41)
    assert L.target_win(40) < L.target_win(39)
    early = sum(L.level(n)["colors"] == 7 for n in range(21, 521))
    late = sum(L.level(n)["colors"] == 7 for n in range(4501, 5001))
    assert late > early


def test_regles_niveau_genere():
    r = AdventureRules(4321)
    assert r.moves_left == L.level(4321)["moves"]
    assert r.title == "Aventure 4321"
