"""Gemgem — point d'entrée.

    python main.py                 (ordinateur)
    pygbag .                       (version navigateur)
"""
import asyncio
import os
import sys
import traceback

# pygbag (version navigateur) ne charge pygame que s'il voit cet import dans main.py
import pygame  # noqa: F401


def crash_log(text: str) -> str:
    """Écrit l'erreur dans un fichier (l'exécutable Windows n'a pas de console)."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    folder = os.path.join(base, "Gemgem" if os.name == "nt" else "gemgem")
    try:
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "erreur.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path
    except OSError:
        return ""


async def main():
    from gemgem.app import App
    from gemgem.scenes.menu import MenuScene

    app = App()
    await app.run(MenuScene(app))


if sys.platform == "emscripten":
    asyncio.run(main())
else:
    try:
        asyncio.run(main())
    except Exception:
        info = f"Gemgem {sys.version}\nexécutable : {sys.executable}\n_MEIPASS : {getattr(sys, '_MEIPASS', '-')}\n\n"
        log = crash_log(info + traceback.format_exc())
        if os.environ.get("GEMGEM_SMOKE"):
            print(info + traceback.format_exc(), file=sys.stderr)
            sys.exit(1)
        raise RuntimeError(f"Gemgem n'a pas pu démarrer. Détails enregistrés dans : {log}") from None
