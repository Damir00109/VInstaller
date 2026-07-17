"""Ярлыки (рабочий стол / меню Пуск) и копирование VUpdater."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from config import (
    REPO_RAW_ICO,
    SHORTCUT_NAME,
    UPDATER_EXE_NAME,
    get_paths,
)
from winproc import hidden_run


def desktop_path() -> Path:
    userprofile = os.environ.get("USERPROFILE")
    if userprofile:
        return Path(userprofile) / "Desktop"
    return Path.home() / "Desktop"


def start_menu_programs_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return (
        Path.home()
        / "AppData"
        / "Roaming"
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
    )


def ensure_logo_ico() -> Path:
    paths = get_paths()
    ico = paths.repo / "logo.ico"
    if ico.is_file():
        return ico
    paths.updater.mkdir(parents=True, exist_ok=True)
    fallback = paths.updater / "logo.ico"
    if not fallback.is_file():
        req = Request(REPO_RAW_ICO, headers={"User-Agent": "VLauncher-Installer/1.0"})
        with urlopen(req, timeout=30) as resp:
            fallback.write_bytes(resp.read())
    return fallback


def deploy_updater() -> Path:
    """Копирует текущий exe (или bat-обёртку) в VUpdater рядом с установкой."""
    paths = get_paths()
    paths.updater.mkdir(parents=True, exist_ok=True)
    dest = paths.updater / UPDATER_EXE_NAME

    if getattr(sys, "frozen", False):
        src = Path(sys.executable)
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        return dest

    bat = paths.updater / "VUpdater.bat"
    root = Path(__file__).resolve().parent
    # pythonw — без консоли при запуске из ярлыка в dev-режиме
    bat.write_text(
        "@echo off\r\n"
        f'cd /d "{root}"\r\n'
        f'start "" /B pythonw "{root / "main.py"}" --update --root "{paths.root}"\r\n',
        encoding="utf-8",
    )
    return bat


def _vbs_escape(value: str) -> str:
    return value.replace('"', '""')


def _create_shortcut(link: Path, target: Path, ico: Path) -> None:
    """Создаёт .lnk через wscript (без окна консоли)."""
    link.parent.mkdir(parents=True, exist_ok=True)
    root = get_paths().root
    args = f"--update --root {root}"

    vbs = (
        'Set sh = CreateObject("WScript.Shell")\r\n'
        f'Set sc = sh.CreateShortcut("{_vbs_escape(str(link))}")\r\n'
        f'sc.TargetPath = "{_vbs_escape(str(target))}"\r\n'
        f'sc.WorkingDirectory = "{_vbs_escape(str(target.parent))}"\r\n'
        f'sc.IconLocation = "{_vbs_escape(str(ico))},0"\r\n'
        f'sc.Description = "VLauncher"\r\n'
        f'sc.Arguments = "{_vbs_escape(args)}"\r\n'
        "sc.Save\r\n"
    )

    with tempfile.TemporaryDirectory(prefix="vlauncher_lnk_") as tmp:
        script = Path(tmp) / "shortcut.vbs"
        script.write_text(vbs, encoding="utf-8")
        result = hidden_run(
            ["wscript.exe", "//Nologo", "//B", str(script)],
            timeout=30,
        )
        if result.returncode != 0 or not link.is_file():
            err = (result.stderr or result.stdout or "").strip()
            raise RuntimeError(err or f"Не удалось создать ярлык: {link}")


def create_start_menu_shortcut(target: Path | None = None) -> Path:
    """Ярлык в меню Пуск — виден в поиске Windows."""
    target = target or deploy_updater()
    ico = ensure_logo_ico()
    link = start_menu_programs_path() / SHORTCUT_NAME
    _create_shortcut(link, target, ico)
    return link


def create_desktop_shortcut(target: Path | None = None) -> Path:
    target = target or deploy_updater()
    ico = ensure_logo_ico()
    link = desktop_path() / SHORTCUT_NAME
    _create_shortcut(link, target, ico)
    return link


def write_marker() -> None:
    paths = get_paths()
    paths.root.mkdir(parents=True, exist_ok=True)
    paths.marker.write_text(str(paths.root) + "\n", encoding="utf-8")


def is_installed() -> bool:
    paths = get_paths()
    return paths.marker.is_file() and (paths.repo / "start.bat").is_file()


def path_has_spaces(path: Path | str) -> bool:
    return " " in str(path)
