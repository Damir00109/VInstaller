"""Подготовка _tcl_data / _tk_data для PyInstaller (Python 3.15 + Tcl/Tk 9)."""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path


def _python_tcl_dir() -> Path:
    return Path(sys.base_prefix) / "tcl"


def prepare(out_dir: Path) -> tuple[Path, Path]:
    tcl_root = _python_tcl_dir()
    if not tcl_root.is_dir():
        raise SystemExit(f"Не найдена папка tcl: {tcl_root}")

    out_dir = out_dir.resolve()
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    tcl_data = out_dir / "_tcl_data"
    tk_data = out_dir / "_tk_data"

    tcl_zip = next(tcl_root.glob("libtcl*.zip"), None)
    tk_zip = next(tcl_root.glob("libtk*.zip"), None)

    if tcl_zip is None:
        raise SystemExit(f"Не найден libtcl*.zip в {tcl_root}")

    _extract_library_zip(tcl_zip, tcl_data, "tcl_library")

    if tk_zip is not None:
        _extract_library_zip(tk_zip, tk_data, "tk_library")
    else:
        # fallback: диск tk9.0
        disk_tk = next(tcl_root.glob("tk9.*"), None) or next(tcl_root.glob("tk8.*"), None)
        if disk_tk is None or not disk_tk.is_dir():
            raise SystemExit("Не найдены данные Tk")
        shutil.copytree(disk_tk, tk_data)

    # доп. пакеты рядом с tcl (dde/registry) — не обязательны для UI
    print(f"TCL -> {tcl_data} ({_count_files(tcl_data)} files)")
    print(f"TK  -> {tk_data} ({_count_files(tk_data)} files)")
    return tcl_data, tk_data


def _extract_library_zip(zip_path: Path, dest: Path, prefix: str) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            if not name.startswith(prefix + "/"):
                continue
            rel = name[len(prefix) + 1 :]
            if not rel or info.is_dir():
                continue
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def _count_files(root: Path) -> int:
    return sum(1 for p in root.rglob("*") if p.is_file())


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    prepare(root / "build_tcl")
