"""Construit l'exécutable autonome (Windows : dist/Gemgem/Gemgem.exe) :
    pip install pyinstaller
    python tools/build_exe.py
"""
import os
import sys

import PyInstaller.__main__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
PyInstaller.__main__.run([
    os.path.join(ROOT, "main.py"),
    "--name=Gemgem",
    "--noconfirm",
    "--windowed",
    "--clean",
    f"--icon={os.path.join(ROOT, 'assets', 'images', 'icon.ico')}",
    f"--add-data={os.path.join(ROOT, 'assets')}{os.pathsep}assets",
    "--exclude-module=numpy",
    "--exclude-module=scipy",
    "--exclude-module=pkg_resources",
    "--exclude-module=setuptools",
] + sys.argv[1:])
