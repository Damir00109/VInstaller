"""Оркестрация установки и обновления."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

from config import get_paths
from git_tools import clone_or_update_repo, pull_repo
from shortcut import (
    create_desktop_shortcut,
    create_start_menu_shortcut,
    deploy_updater,
    write_marker,
)
from winproc import hidden_popen, hidden_run

ProgressCb = Callable[[str, float | None], None]


def _map_progress(
    on_progress: ProgressCb | None,
    lo: float,
    hi: float,
) -> ProgressCb:
    def wrapped(msg: str, pct: float | None) -> None:
        if not on_progress:
            return
        if pct is None:
            on_progress(msg, None)
        else:
            on_progress(msg, lo + (hi - lo) * (pct / 100.0))

    return wrapped


def run_install(
    on_progress: ProgressCb | None = None,
    *,
    create_desktop: bool = True,
) -> Path:
    paths = get_paths()
    paths.root.mkdir(parents=True, exist_ok=True)

    def step(msg: str, pct: float | None = None) -> None:
        if on_progress:
            on_progress(msg, pct)

    step("Подготовка…", 3)
    clone_or_update_repo(_map_progress(on_progress, 5, 78))

    step("Развёртывание VUpdater…", 84)
    updater = deploy_updater()

    step("Ярлык в меню Пуск…", 90)
    create_start_menu_shortcut(updater)

    if create_desktop:
        step("Ярлык на рабочем столе…", 95)
        create_desktop_shortcut(updater)

    write_marker()
    from uninstall import save_last_install_path

    save_last_install_path(paths.root)
    step("Готово", 100)
    return paths.repo


def run_update_and_launch(on_progress: ProgressCb | None = None) -> None:
    pull_repo(on_progress)
    if on_progress:
        on_progress("Запуск…", 100)
    launch_start_bat()


def _find_python() -> str:
    if not getattr(sys, "frozen", False):
        py = sys.executable
        if py.lower().endswith("python.exe"):
            pyw = py[:-10] + "pythonw.exe"
            if Path(pyw).is_file():
                return pyw
        return py

    for candidate in ("pythonw.exe", "python.exe"):
        found = hidden_run(["where.exe", candidate])
        if found.returncode == 0 and found.stdout.strip():
            return found.stdout.strip().splitlines()[0].strip()
    return "pythonw.exe"


def launch_start_bat() -> None:
    """Запуск без окна cmd: pip тихо, затем pythonw."""
    repo = get_paths().repo
    main_py = repo / "main.py"
    req = repo / "requirements.txt"

    if not main_py.is_file():
        bat = repo / "start.bat"
        if not bat.is_file():
            raise FileNotFoundError(f"Не найден {main_py}")
        hidden_popen(["cmd.exe", "/c", str(bat)], cwd=str(repo))
        return

    py = _find_python()
    env = os.environ.copy()

    if req.is_file():
        pip_py = py
        if pip_py.lower().endswith("pythonw.exe"):
            alt = pip_py[:-11] + "python.exe"
            if Path(alt).is_file():
                pip_py = alt
        hidden_run(
            [pip_py, "-m", "pip", "install", "-r", str(req), "-q"],
            cwd=str(repo),
            env=env,
        )

    hidden_popen([py, str(main_py)], cwd=str(repo), env=env)
