"""Constantes du jeu : résolution, couleurs, chemins."""
import os
import sys

TITLE = "Gemgem"
VERSION = "2.0.1"

# Le jeu est dessiné sur une surface virtuelle de cette taille, puis mis à
# l'échelle de la fenêtre (en gardant les proportions).
W, H = 1280, 720
FPS = 60

IS_WEB = sys.platform == "emscripten"


def resource(*parts: str) -> str:
    """Chemin d'une ressource, y compris dans l'exécutable PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, "assets", *parts)


# ---- Palette « grotte de cristal » : indigo profond, or chaud, aigue-marine.
BG_TOP = (16, 14, 44)
BG_BOTTOM = (46, 20, 72)
INK = (22, 18, 50)
TEXT = (245, 241, 255)
MUTED = (172, 166, 214)
GOLD = (248, 196, 78)
GOLD_DARK = (176, 120, 20)
AQUA = (96, 222, 232)
DANGER = (255, 96, 112)
SUCCESS = (110, 226, 140)
PANEL = (34, 28, 78)
PANEL_LIGHT = (52, 44, 108)
CELL_A = (40, 34, 92)
CELL_B = (46, 40, 102)

# Couleur « vive » de chaque gemme (particules, textes) — alignée sur tools/make_gems.py.
GEM_COLORS = [
    (232, 40, 70), (50, 120, 245), (40, 200, 110), (250, 200, 40),
    (170, 90, 240), (250, 130, 30), (70, 220, 230),
]
GEM_NAMES = ["rubis", "saphir", "émeraude", "topaze", "améthyste", "citrine", "aigue-marine"]
