"""
VLauncher Installer / VUpdater

Режимы:
  (по умолчанию)  — мастер установки
  --update        — обновить репо и запустить start.bat
  --uninstall     — удалить VLauncher
  --root PATH     — корень установки (для кастомной папки)
"""

from __future__ import annotations

import sys
from pathlib import Path


def _parse_root(argv: list[str]) -> Path | None:
    for i, arg in enumerate(argv):
        if arg == "--root" and i + 1 < len(argv):
            return Path(argv[i + 1])
        if arg.startswith("--root="):
            return Path(arg.split("=", 1)[1])
    return None


def _resolve_install_root() -> None:
    from config import set_install_root

    root = _parse_root(sys.argv)
    if root is not None:
        set_install_root(root)
        return

    exe = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()
    if exe.parent.name.lower() == "vupdater":
        set_install_root(exe.parent.parent)


def main() -> int:
    if "--uninstall" in sys.argv:
        from uninstall import uninstall_cli

        return uninstall_cli()

    update_mode = "--update" in sys.argv or "-u" in sys.argv

    exe = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()
    if exe.parent.name.lower() == "vupdater":
        update_mode = True

    _resolve_install_root()

    if update_mode:
        from install_flow import run_update_and_launch
        from ui import UpdateSplash

        app = UpdateSplash(run_update_and_launch)
        app.mainloop()
        return 0

    from install_flow import run_install
    from ui import InstallerApp

    app = InstallerApp(run_install)
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
