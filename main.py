"""Gemgem — point d'entrée.

    python main.py                 (ordinateur)
    pygbag .                       (version navigateur)
"""
import asyncio

from gemgem.app import App
from gemgem.scenes.menu import MenuScene


async def main():
    app = App()
    await app.run(MenuScene(app))


asyncio.run(main())
