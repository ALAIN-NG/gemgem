"""Sauvegarde : réglages, meilleurs scores, progression de l'Aventure, partie en cours.

- Ordinateur : fichier JSON dans le dossier de l'utilisateur
  (Windows : %APPDATA%\\Gemgem, sinon ~/.local/share/gemgem).
- Navigateur (pygbag) : localStorage.
"""
from __future__ import annotations

import copy
import json
import os
import time

from .config import IS_WEB

KEY = "gemgem-save-v2"

DEFAULT = {
    "settings": {
        "name": "Joueur",
        "music": 0.55,
        "sfx": 0.8,
        "speed": "normal",      # normal | rapide
        "hints": 6,             # secondes d'inactivité avant un indice (0 = jamais)
        "reduced_motion": False,
        "fullscreen": False,
    },
    "scores": {},               # clé de mode -> [{name, score, level, date}]
    "adventure": {"unlocked": 1, "stars": {}, "best": {}},
    "stats": {"games": 0, "gems": 0, "specials": 0, "best_combo": 0, "time": 0},
    "saved_game": None,
}


def _path() -> str:
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "Gemgem")
    else:
        d = os.path.join(os.path.expanduser("~"), ".local", "share", "gemgem")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "save.json")


class Storage:
    def __init__(self, path: str | None = None):
        self.path = path
        self.data = copy.deepcopy(DEFAULT)
        self.load()

    # ---- bas niveau
    def _read(self) -> str | None:
        if IS_WEB:
            try:
                import platform  # module fourni par pygbag

                return platform.window.localStorage.getItem(KEY)
            except Exception:
                return None
        try:
            with open(self.path or _path(), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return None

    def _write(self, text: str) -> None:
        if IS_WEB:
            try:
                import platform

                platform.window.localStorage.setItem(KEY, text)
            except Exception:
                pass
            return
        path = self.path or _path()
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text)
            os.replace(tmp, path)  # écriture atomique : pas de fichier corrompu
        except OSError:
            pass

    def load(self) -> None:
        raw = self._read()
        if not raw:
            return
        try:
            saved = json.loads(raw)
        except ValueError:
            return
        for k, v in saved.items():
            if k in self.data and isinstance(self.data[k], dict) and isinstance(v, dict):
                self.data[k].update(v)
            elif k in self.data:
                self.data[k] = v

    def save(self) -> None:
        self._write(json.dumps(self.data, ensure_ascii=False))

    # ---- raccourcis
    @property
    def settings(self) -> dict:
        return self.data["settings"]

    def top_scores(self, mode_key: str) -> list[dict]:
        return self.data["scores"].get(mode_key, [])

    def best(self, mode_key: str) -> int:
        s = self.top_scores(mode_key)
        return s[0]["score"] if s else 0

    def add_score(self, mode_key: str, score: int, level: int | None = None) -> int | None:
        """Ajoute un score ; renvoie sa place (1..10) s'il entre au tableau, sinon None."""
        if score <= 0:
            return None
        lst = self.data["scores"].setdefault(mode_key, [])
        entry = {"name": self.settings["name"], "score": int(score), "level": level,
                 "date": time.strftime("%d/%m/%Y")}
        lst.append(entry)
        lst.sort(key=lambda e: -e["score"])
        del lst[10:]
        self.save()
        return lst.index(entry) + 1 if entry in lst else None

    def add_stats(self, gems: int, specials: int, combo: int, seconds: float) -> None:
        st = self.data["stats"]
        st["games"] += 1
        st["gems"] += gems
        st["specials"] += specials
        st["best_combo"] = max(st["best_combo"], combo)
        st["time"] += int(seconds)
        self.save()

    def adventure_result(self, level: int, stars: int, score: int) -> None:
        adv = self.data["adventure"]
        key = str(level)
        adv["stars"][key] = max(adv["stars"].get(key, 0), stars)
        adv["best"][key] = max(adv["best"].get(key, 0), score)
        if stars > 0:
            adv["unlocked"] = max(adv["unlocked"], level + 1)
        self.save()
