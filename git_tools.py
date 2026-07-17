"""Скачивание MinGit, clone и pull репозитория."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

from config import MINGIT_API, MINGIT_FALLBACK_URL, REPO_URL, get_paths
from winproc import hidden_run

ProgressCb = Callable[[str, float | None], None]


def _http_get(url: str, timeout: int = 60) -> bytes:
    req = Request(
        url,
        headers={"User-Agent": "VLauncher-Installer/1.0"},
    )
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_download(
    url: str,
    dest: Path,
    on_progress: ProgressCb | None = None,
    label: str = "Загрузка…",
) -> None:
    req = Request(url, headers={"User-Agent": "VLauncher-Installer/1.0"})
    with urlopen(req, timeout=120) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        dest.parent.mkdir(parents=True, exist_ok=True)
        downloaded = 0
        chunk = 256 * 1024
        with open(dest, "wb") as f:
            while True:
                data = resp.read(chunk)
                if not data:
                    break
                f.write(data)
                downloaded += len(data)
                if on_progress:
                    pct = (downloaded / total * 100) if total else None
                    on_progress(label, pct)


def resolve_mingit_url() -> str:
    try:
        raw = _http_get(MINGIT_API, timeout=20)
        data = json.loads(raw.decode("utf-8"))
        for asset in data.get("assets", []):
            name = asset.get("name", "")
            if name.startswith("MinGit-") and name.endswith("-64-bit.zip"):
                if "busybox" in name.lower():
                    continue
                return asset["browser_download_url"]
    except (URLError, TimeoutError, json.JSONDecodeError, KeyError, OSError):
        pass
    return MINGIT_FALLBACK_URL


def git_exe() -> Path:
    mingit = get_paths().mingit
    # mingw*\bin\git.exe — без cmd-обёртки (меньше вспышек консоли)
    for candidate in (
        mingit / "mingw64" / "bin" / "git.exe",
        mingit / "mingw32" / "bin" / "git.exe",
        mingit / "cmd" / "git.exe",
    ):
        if candidate.is_file():
            return candidate
    found = list(mingit.rglob("git.exe"))
    if found:
        # предпочитаем bin\git.exe
        for f in found:
            if f.parent.name.lower() == "bin":
                return f
        return found[0]
    raise FileNotFoundError("git.exe не найден в MinGit")


def ensure_mingit(on_progress: ProgressCb | None = None) -> Path:
    mingit = get_paths().mingit
    try:
        git_exe()
        if on_progress:
            on_progress("Portable Git уже установлен", 100.0)
        return git_exe()
    except FileNotFoundError:
        pass

    if on_progress:
        on_progress("Поиск Portable Git…", None)

    url = resolve_mingit_url()
    mingit.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="vlauncher_mingit_") as tmp:
        zip_path = Path(tmp) / "mingit.zip"
        _http_download(
            url,
            zip_path,
            on_progress=on_progress,
            label="Скачивание Portable Git…",
        )
        if on_progress:
            on_progress("Распаковка Portable Git…", None)
        extract_to = Path(tmp) / "extracted"
        extract_to.mkdir()
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_to)

        entries = list(extract_to.iterdir())
        source = entries[0] if len(entries) == 1 and entries[0].is_dir() else extract_to

        if mingit.exists():
            shutil.rmtree(mingit, ignore_errors=True)
        shutil.copytree(source, mingit)

    if on_progress:
        on_progress("Portable Git готов", 100.0)
    return git_exe()


def _run_git(args: list[str], cwd: Path | None = None) -> None:
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "never"
    env["TERM"] = "dumb"
    result = hidden_run(
        [str(git_exe()), *args],
        cwd=str(cwd) if cwd else None,
        env=env,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "").strip()
        raise RuntimeError(err or f"git {' '.join(args)} failed ({result.returncode})")


def clone_or_update_repo(on_progress: ProgressCb | None = None) -> Path:
    ensure_mingit(on_progress)
    repo = get_paths().repo
    repo.parent.mkdir(parents=True, exist_ok=True)

    git_dir = repo / ".git"
    if git_dir.is_dir():
        if on_progress:
            on_progress("Обновление репозитория…", None)
        _run_git(["-C", str(repo), "fetch", "--all", "--prune"])
        try:
            _run_git(["-C", str(repo), "reset", "--hard", "origin/main"])
        except RuntimeError:
            _run_git(["-C", str(repo), "reset", "--hard", "origin/master"])
        if on_progress:
            on_progress("Репозиторий обновлён", 100.0)
        return repo

    if repo.exists():
        shutil.rmtree(repo, ignore_errors=True)

    if on_progress:
        on_progress("Клонирование VLauncher…", None)
    try:
        _run_git(
            [
                "clone",
                "--depth",
                "1",
                "--branch",
                "main",
                REPO_URL,
                str(repo),
            ]
        )
    except RuntimeError:
        if repo.exists():
            shutil.rmtree(repo, ignore_errors=True)
        _run_git(["clone", "--depth", "1", REPO_URL, str(repo)])
    if on_progress:
        on_progress("Репозиторий готов", 100.0)
    return repo


def pull_repo(on_progress: ProgressCb | None = None) -> Path:
    """Быстрый update для режима ярлыка."""
    ensure_mingit(on_progress)
    repo = get_paths().repo
    if not (repo / ".git").is_dir():
        return clone_or_update_repo(on_progress)

    if on_progress:
        on_progress("Проверка обновлений…", None)
    try:
        _run_git(["-C", str(repo), "fetch", "--all", "--prune"])
        _run_git(["-C", str(repo), "pull", "--ff-only", "origin", "main"])
    except RuntimeError:
        try:
            _run_git(["-C", str(repo), "reset", "--hard", "origin/main"])
        except RuntimeError:
            _run_git(["-C", str(repo), "reset", "--hard", "origin/master"])
    if on_progress:
        on_progress("Актуально", 100.0)
    return repo
