"""Packs the app into one Windows file: dist/BeamAndBloom.exe

    pip install pyinstaller
    python tools/build_exe.py
"""
import sys
from pathlib import Path

import PyInstaller.__main__
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import config as c                      # noqa: E402
from app.anim.gfx import bloom_mark              # noqa: E402

build = ROOT / "build"
build.mkdir(exist_ok=True)
icon = Image.new("RGBA", (256, 256), c.COCOA)
icon.alpha_composite(bloom_mark(216, c.GOLD), (20, 20))
icon.save(build / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])

PyInstaller.__main__.run([
    str(ROOT / "main.py"), "--name", "BeamAndBloom", "--onefile", "--windowed", "--noconfirm",
    "--icon", str(build / "icon.ico"), "--add-data", f"{ROOT / 'assets'};assets",
    "--collect-data", "customtkinter", "--collect-submodules", "app",
    "--distpath", str(ROOT / "dist"), "--workpath", str(build), "--specpath", str(build),
])
