# -*- mode: python ; coding: utf-8 -*-
"""
Сборка VLauncherSetup.exe.
Перед запуском: python prepare_tcl.py  (делает build.bat).
Нужно для Python 3.15 / TclTk 9 — иначе нет _tcl_data в бандле.
"""

from pathlib import Path

ROOT = Path(SPECPATH)
ICO = ROOT / "logo.ico"
TCL_DATA = ROOT / "build_tcl" / "_tcl_data"
TK_DATA = ROOT / "build_tcl" / "_tk_data"

if not TCL_DATA.is_dir() or not TK_DATA.is_dir():
    raise SystemExit(
        "Нет build_tcl/_tcl_data и _tk_data.\n"
        "Сначала запустите: python prepare_tcl.py\n"
        "или просто build.bat"
    )

datas = [
    (str(TCL_DATA), "_tcl_data"),
    (str(TK_DATA), "_tk_data"),
]
if ICO.is_file():
    datas.append((str(ICO), "."))

a = Analysis(
    ["main.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "numpy",
        "pandas",
        "PIL",
        "matplotlib",
        "scipy",
        "pytest",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="VLauncherSetup",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX ломает Tcl DLL на части систем
    console=False,
    disable_windowed_traceback=False,
    icon=str(ICO) if ICO.is_file() else None,
)
