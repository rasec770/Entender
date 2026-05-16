# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = []
datas += [("src/companion/templates/companion.html", "src/companion/templates")]
datas += collect_data_files("customtkinter")

hiddenimports = []
hiddenimports += collect_submodules("flask")
hiddenimports += collect_submodules("werkzeug")
hiddenimports += collect_submodules("jinja2")
hiddenimports += collect_submodules("qrcode")
hiddenimports += collect_submodules("customtkinter")
hiddenimports += collect_submodules("anthropic")
hiddenimports += collect_submodules("src.copilot")
hiddenimports += [
    "pyaudiowpatch",
    "PIL._tkinter_finder",
    "dotenv",
    "assemblyai",
    "openai",
    "httpx",
    "certifi",
    "keyboard",
    "websocket",
    "audioop",
]


a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "numpy.tests", "pytest", "PyQt5", "PyQt6", "PySide2", "PySide6"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Entender",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Entender",
)
