"""Удаление VLauncher: ярлыки + папка установки."""

from __future__ import annotations

import os
import shutil
import stat
import time
from pathlib import Path
from typing import Callable

from config import APP_NAME, DEFAULT_INSTALL_ROOT, SHORTCUT_NAME, set_install_root
from shortcut import desktop_path, start_menu_programs_path


# Фиксированный указатель — чтобы находить кастомную папку при повторном запуске
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VLauncherSetup"
LAST_INSTALL_FILE = STATE_DIR / "install_path.txt"


def save_last_install_path(root: Path | str) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    LAST_INSTALL_FILE.write_text(str(Path(root).resolve()) + "\n", encoding="utf-8")


def clear_last_install_path() -> None:
    try:
        if LAST_INSTALL_FILE.is_file():
            LAST_INSTALL_FILE.unlink()
    except OSError:
        pass


def read_last_install_path() -> Path | None:
    if not LAST_INSTALL_FILE.is_file():
        return None
    try:
        text = LAST_INSTALL_FILE.read_text(encoding="utf-8").strip()
        if text:
            return Path(text)
    except OSError:
        pass
    return None


def _looks_installed(root: Path) -> bool:
    if not root.is_dir():
        return False
    marker = root / ".installed"
    if marker.is_file():
        return True
    if (root / "repo" / "start.bat").is_file():
        return True
    if (root / "VUpdater").is_dir() and (root / "repo").is_dir():
        return True
    return False


def find_existing_install() -> Path | None:
    """Ищет уже установленный VLauncher."""
    candidates: list[Path] = []

    last = read_last_install_path()
    if last is not None:
        candidates.append(last)

    candidates.append(DEFAULT_INSTALL_ROOT)

    # путь из .installed (первая строка = root)
    for base in (DEFAULT_INSTALL_ROOT, last):
        if base is None:
            continue
        marker = Path(base) / ".installed"
        if marker.is_file():
            try:
                line = marker.read_text(encoding="utf-8").strip().splitlines()
                if line:
                    candidates.append(Path(line[0].strip()))
            except OSError:
                pass

    seen: set[str] = set()
    for cand in candidates:
        try:
            resolved = cand.expanduser().resolve()
        except OSError:
            resolved = cand
        key = str(resolved).lower()
        if key in seen:
            continue
        seen.add(key)
        if _looks_installed(resolved):
            return resolved
    return None


def remove_shortcuts() -> list[str]:
    removed: list[str] = []
    for link in (
        desktop_path() / SHORTCUT_NAME,
        start_menu_programs_path() / SHORTCUT_NAME,
    ):
        try:
            if link.is_file():
                link.unlink()
                removed.append(str(link))
        except OSError:
            pass
    return removed


def _clear_readonly(path: Path) -> None:
    """Снимает read-only с файла/папки (.git pack часто такой)."""
    try:
        if path.exists():
            os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def _force_writable_tree(root: Path) -> None:
    """Рекурсивно снимает read-only перед удалением."""
    if not root.exists():
        return
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            _clear_readonly(Path(dirpath) / name)
        _clear_readonly(Path(dirpath))
    _clear_readonly(root)
    # запасной вариант Windows
    try:
        from winproc import hidden_run

        hidden_run(["attrib", "-R", f"{root}\\*", "/S", "/D"], timeout=60)
    except Exception:
        pass


def _rmtree_onexc(func, path, exc_info=None):  # noqa: ANN001
    """Обработчик ошибок shutil.rmtree: снять read-only и повторить."""
    p = Path(path)
    _clear_readonly(p)
    try:
        func(path)
    except OSError:
        # последняя попытка — удалить файл напрямую
        try:
            if p.is_file() or p.is_symlink():
                p.unlink(missing_ok=True)
            elif p.is_dir():
                p.rmdir()
        except OSError:
            raise


def _rmtree_retry(path: Path, attempts: int = 8) -> None:
    last_err: Exception | None = None
    for i in range(attempts):
        try:
            if not path.exists():
                return
            _force_writable_tree(path)
            # Python 3.12+ — onexc; старые — onerror
            try:
                shutil.rmtree(path, onexc=_rmtree_onexc)
            except TypeError:
                shutil.rmtree(path, onerror=lambda f, p, e: _rmtree_onexc(f, p, e))
            if not path.exists():
                return
        except OSError as exc:
            last_err = exc
            time.sleep(0.4 * (i + 1))
    if path.exists() and last_err is not None:
        raise RuntimeError(f"Не удалось удалить {path}: {last_err}") from last_err
    if path.exists():
        raise RuntimeError(f"Не удалось удалить {path}: доступ запрещён или файлы заняты.")


def run_uninstall(
    root: Path | str | None = None,
    on_progress: Callable[[str, float | None], None] | None = None,
) -> Path:
    """
    Удаляет ярлыки и папку установки.
    Возвращает удалённый корень.
    """
    found = Path(root) if root else find_existing_install()
    if found is None:
        raise FileNotFoundError(f"{APP_NAME} не найден на этом компьютере.")

    root_path = found.resolve()
    set_install_root(root_path)

    def step(msg: str, pct: float | None = None) -> None:
        if on_progress:
            on_progress(msg, pct)

    step("Удаление ярлыков…", 20)
    remove_shortcuts()

    step("Удаление файлов…", 55)
    _rmtree_retry(root_path)

    step("Очистка…", 90)
    clear_last_install_path()

    step("Удаление завершено", 100)
    return root_path


def uninstall_cli() -> int:
    """Консольный / тихий режим для uninstall.bat."""
    try:
        root = find_existing_install()
        if root is None:
            print(f"{APP_NAME} не установлен.")
            return 1
        print(f"Удаление: {root}")
        run_uninstall(root)
        print("Готово.")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"Ошибка: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(uninstall_cli())
