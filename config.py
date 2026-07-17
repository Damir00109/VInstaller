"""Константы и пути установки VLauncher."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "VLauncher"
SHORTCUT_NAME = "VLauncher.lnk"
REPO_URL = "https://github.com/Damir00109/VLauncher.git"
REPO_RAW_ICO = (
    "https://raw.githubusercontent.com/Damir00109/VLauncher/main/logo.ico"
)

DEFAULT_INSTALL_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home())) / APP_NAME

MINGIT_FALLBACK_URL = (
    "https://github.com/git-for-windows/git/releases/download/"
    "v2.47.1.windows.2/MinGit-2.47.1.2-64-bit.zip"
)
MINGIT_API = (
    "https://api.github.com/repos/git-for-windows/git/releases/latest"
)

WINDOW_TITLE = "Установка VLauncher"

COLORS = {
    "bg": "#f0f0f0",
    "header": "#ffffff",
    "content": "#ffffff",
    "banner": "#003399",
    "banner_mid": "#1a4db3",
    "banner_light": "#4d7ad1",
    "border": "#dfdfdf",
    "separator": "#a0a0a0",
    "text": "#000000",
    "text_muted": "#404040",
    "link": "#0066cc",
    "error": "#c00000",
    "success": "#006600",
    "warn": "#8a5a00",
}

UPDATER_EXE_NAME = "VUpdater.exe"


class InstallPaths:
    def __init__(self, root: Path) -> None:
        self.root = Path(root).expanduser().resolve()

    @property
    def repo(self) -> Path:
        return self.root / "repo"

    @property
    def tools(self) -> Path:
        return self.root / "tools"

    @property
    def mingit(self) -> Path:
        return self.tools / "mingit"

    @property
    def updater(self) -> Path:
        return self.root / "VUpdater"

    @property
    def marker(self) -> Path:
        return self.root / ".installed"


_paths = InstallPaths(DEFAULT_INSTALL_ROOT)

# Алиасы (обновляются в set_install_root)
INSTALL_ROOT = _paths.root
REPO_DIR = _paths.repo
TOOLS_DIR = _paths.tools
MINGIT_DIR = _paths.mingit
UPDATER_DIR = _paths.updater
MARKER_FILE = _paths.marker


def get_paths() -> InstallPaths:
    return _paths


def set_install_root(root: Path | str) -> InstallPaths:
    global _paths, INSTALL_ROOT, REPO_DIR, TOOLS_DIR, MINGIT_DIR, UPDATER_DIR, MARKER_FILE
    _paths = InstallPaths(Path(root))
    INSTALL_ROOT = _paths.root
    REPO_DIR = _paths.repo
    TOOLS_DIR = _paths.tools
    MINGIT_DIR = _paths.mingit
    UPDATER_DIR = _paths.updater
    MARKER_FILE = _paths.marker
    return _paths
