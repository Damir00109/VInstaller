"""UI установщика в стиле классического мастера Windows."""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, ttk
from typing import Callable

from config import COLORS, DEFAULT_INSTALL_ROOT, WINDOW_TITLE, set_install_root
from shortcut import path_has_spaces
from uninstall import find_existing_install, run_uninstall


def _set_window_icon(root: tk.Tk) -> None:
    candidates = [Path(__file__).resolve().parent / "logo.ico"]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "logo.ico")
    for candidate in candidates:
        if candidate.is_file():
            try:
                root.iconbitmap(default=str(candidate))
            except tk.TclError:
                pass
            return


class InstallerApp(tk.Tk):
    """Мастер: Приветствие → Папка → Готовность → Установка → Готово."""

    def __init__(self, on_install: Callable[..., None]):
        super().__init__()
        self._on_install = on_install
        self._page = "welcome"
        self._busy = False
        self._error: str | None = None
        self._install_path = str(DEFAULT_INSTALL_ROOT)
        self._create_desktop = True
        self._warned_about_change = False
        self._mode = "install"

        self.title(WINDOW_TITLE)
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        _set_window_icon(self)

        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        elif "xpnative" in style.theme_names():
            style.theme_use("xpnative")
        elif "winnative" in style.theme_names():
            style.theme_use("winnative")

        self._fonts()
        self._build_shell()

        existing = find_existing_install()
        if existing is not None:
            self._install_path = str(existing)
            set_install_root(existing)
            self._show_existing(existing)
        else:
            self._show_welcome()
        self._center(520, 400)

    def _fonts(self) -> None:
        body = "Segoe UI" if "Segoe UI" in tkfont.families() else "Tahoma"
        self.font_title = tkfont.Font(family=body, size=12, weight="bold")
        self.font_body = tkfont.Font(family=body, size=9)
        self.font_banner = tkfont.Font(family=body, size=11, weight="bold")

    def _center(self, w: int, h: int) -> None:
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 3)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _build_shell(self) -> None:
        c = COLORS

        self.footer = tk.Frame(self, bg=c["bg"], height=52)
        self.footer.pack(side="bottom", fill="x")
        self.footer.pack_propagate(False)

        tk.Frame(self.footer, bg=c["separator"], height=1).pack(fill="x", side="top")

        btns = tk.Frame(self.footer, bg=c["bg"])
        btns.pack(side="right", padx=12, pady=10)

        self.btn_back = ttk.Button(btns, text="< Назад", width=12, command=self._on_back)
        self.btn_back.pack(side="left", padx=(0, 6))

        self.btn_next = ttk.Button(btns, text="Далее >", width=12, command=self._on_next)
        self.btn_next.pack(side="left", padx=(0, 6))

        self.btn_cancel = ttk.Button(btns, text="Отмена", width=12, command=self._on_cancel)
        self.btn_cancel.pack(side="left")

        main = tk.Frame(self, bg=c["bg"])
        main.pack(fill="both", expand=True)

        self.banner = tk.Canvas(main, width=140, highlightthickness=0, bg=c["banner"])
        self.banner.pack(side="left", fill="y")
        self.banner.bind("<Configure>", self._paint_banner)

        right = tk.Frame(main, bg=c["content"])
        right.pack(side="left", fill="both", expand=True)

        self.header = tk.Frame(right, bg=c["header"], height=64)
        self.header.pack(fill="x")
        self.header.pack_propagate(False)
        tk.Frame(self.header, bg=c["border"], height=1).pack(side="bottom", fill="x")

        hdr_inner = tk.Frame(self.header, bg=c["header"])
        hdr_inner.pack(fill="both", expand=True, padx=18, pady=10)

        self.hdr_title = tk.Label(
            hdr_inner, text="", font=self.font_title, fg=c["text"], bg=c["header"], anchor="w"
        )
        self.hdr_title.pack(fill="x")
        self.hdr_sub = tk.Label(
            hdr_inner, text="", font=self.font_body, fg=c["text_muted"], bg=c["header"], anchor="w"
        )
        self.hdr_sub.pack(fill="x")

        self.content = tk.Frame(right, bg=c["content"])
        self.content.pack(fill="both", expand=True, padx=18, pady=14)

    def _paint_banner(self, _event=None) -> None:
        c = self.banner
        c.delete("all")
        w = c.winfo_width() or 140
        h = c.winfo_height() or 300
        for i in range(h):
            t = i / max(h, 1)
            r = int(0x00 + (0x1a - 0x00) * t)
            g = int(0x33 + (0x4d - 0x33) * t)
            b = int(0x99 + (0xb3 - 0x99) * t)
            c.create_line(0, i, w, i, fill=f"#{r:02x}{g:02x}{b:02x}")
        c.create_text(w // 2, 36, text="VLauncher", fill="#ffffff", font=self.font_banner)
        c.create_text(w // 2, 58, text="Setup", fill="#cce0ff", font=self.font_body)
        c.create_rectangle(12, h - 80, w - 12, h - 72, fill="#ffffff", outline="")
        c.create_rectangle(12, h - 64, w - 12, h - 58, fill="#99bbff", outline="")
        c.create_rectangle(12, h - 50, w - 12, h - 46, fill="#6688cc", outline="")

    def _clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()

    def _set_header(self, title: str, subtitle: str) -> None:
        self.hdr_title.configure(text=title)
        self.hdr_sub.configure(text=subtitle)

    def _set_buttons(
        self,
        *,
        back: str | None = "< Назад",
        next_: str | None = "Далее >",
        cancel: str | None = "Отмена",
        back_state: str = "disabled",
        next_state: str = "normal",
        cancel_state: str = "normal",
    ) -> None:
        self.btn_back.configure(text=back or "< Назад", state=back_state)
        self.btn_next.configure(text=next_ or "Далее >", state=next_state)
        self.btn_cancel.configure(text=cancel or "Отмена", state=cancel_state)

    # --- pages ---

    def _show_existing(self, root: Path) -> None:
        self._page = "existing"
        self._clear_content()
        self._set_header(
            "VLauncher уже установлен",
            "Выберите действие.",
        )
        # Удалить | Переустановить | Отмена
        self._set_buttons(
            back="Удалить",
            next_="Переустановить",
            cancel="Отмена",
            back_state="normal",
            next_state="normal",
            cancel_state="normal",
        )

        tk.Label(
            self.content,
            text=(
                "На этом компьютере уже есть VLauncher.\n\n"
                f"Папка установки:\n{root}\n\n"
                "• Переустановить — обновить файлы\n"
                "• Удалить — полностью убрать программу и ярлыки\n"
                "• Отмена — закрыть мастер"
            ),
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True, anchor="nw")

    def _show_welcome(self) -> None:
        self._page = "welcome"
        self._clear_content()
        self._set_header(
            "Вас приветствует установщик VLauncher",
            "Этот мастер установит VLauncher на ваш компьютер.",
        )
        self._set_buttons(back_state="disabled", next_="Далее >", cancel="Отмена")

        tk.Label(
            self.content,
            text=(
                "Будет установлено:\n\n"
                "  • Программа VLauncher\n"
                "  • Компонент обновления VUpdater\n\n"
                "Нажмите «Далее», чтобы продолжить."
            ),
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True, anchor="nw")

    def _show_location(self) -> None:
        self._page = "location"
        self._clear_content()
        self._set_header(
            "Выбор папки установки",
            "Укажите, куда установить VLauncher.",
        )
        self._set_buttons(back_state="normal", next_="Далее >", cancel="Отмена")

        tk.Label(
            self.content,
            text="Папка установки:",
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            anchor="w",
        ).pack(fill="x")

        row = tk.Frame(self.content, bg=COLORS["content"])
        row.pack(fill="x", pady=(4, 0))

        self.path_var = tk.StringVar(value=self._install_path)
        self.path_entry = ttk.Entry(row, textvariable=self.path_var)
        self.path_entry.pack(side="left", fill="x", expand=True)
        self.path_var.trace_add("write", lambda *_: self._on_path_edited())

        ttk.Button(row, text="Обзор…", width=10, command=self._browse_folder).pack(
            side="left", padx=(6, 0)
        )

        self.path_hint = tk.Label(
            self.content,
            text="",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="w",
            justify="left",
            wraplength=320,
        )
        self.path_hint.pack(fill="x", pady=(8, 0))

        self.desktop_var = tk.BooleanVar(value=self._create_desktop)
        ttk.Checkbutton(
            self.content,
            text="Создать ярлык на рабочем столе",
            variable=self.desktop_var,
        ).pack(anchor="w", pady=(18, 0))

        tk.Label(
            self.content,
            text="Ярлык в меню «Пуск» (поиск Windows) создаётся всегда.",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

        self._refresh_path_validation()

    def _show_ready(self) -> None:
        self._page = "ready"
        self._clear_content()
        self._set_header(
            "Всё готово к установке",
            "Мастер готов начать установку VLauncher.",
        )
        self._set_buttons(back_state="normal", next_="Установить", cancel="Отмена")

        desk = "да" if self._create_desktop else "нет"
        tk.Label(
            self.content,
            text=(
                f"Папка установки:\n{self._install_path}\n\n"
                f"Ярлык на рабочем столе: {desk}\n"
                "Ярлык в меню «Пуск»: да\n\n"
                "Нажмите «Установить», чтобы начать."
            ),
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            justify="left",
            anchor="nw",
        ).pack(fill="both", expand=True, anchor="nw")

    def _show_progress(self) -> None:
        self._page = "progress"
        self._clear_content()
        self._set_header(
            "Установка VLauncher",
            "Подождите, пока мастер установит VLauncher.",
        )
        self._set_buttons(back_state="disabled", next_state="disabled", cancel_state="disabled")

        tk.Label(
            self.content,
            text="Состояние:",
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            anchor="w",
        ).pack(fill="x", pady=(8, 4))

        self.status = tk.Label(
            self.content,
            text="Подготовка…",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="w",
        )
        self.status.pack(fill="x", pady=(0, 12))

        self.progress = ttk.Progressbar(self.content, mode="determinate", maximum=100, value=0)
        self.progress.pack(fill="x", pady=(0, 8))

        self.pct_label = tk.Label(
            self.content,
            text="0%",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="e",
        )
        self.pct_label.pack(fill="x")

    def _show_finish(self, error: str | None = None) -> None:
        self._page = "finish"
        self._error = error
        self._clear_content()

        if error:
            title = (
                "Удаление не завершено"
                if getattr(self, "_mode", "") == "uninstall"
                else "Установка не завершена"
            )
            self._set_header(title, "Мастер столкнулся с ошибкой.")
            self._set_buttons(back_state="disabled", next_="Закрыть", cancel_state="disabled")
            tk.Label(
                self.content,
                text=f"Ошибка:\n\n{error}\n\nНажмите «Закрыть», чтобы выйти.",
                font=self.font_body,
                fg=COLORS["error"],
                bg=COLORS["content"],
                justify="left",
                anchor="nw",
                wraplength=320,
            ).pack(fill="both", expand=True, anchor="nw")
            return

        if getattr(self, "_mode", "") == "uninstall":
            self._set_header(
                "Удаление завершено",
                "VLauncher удалён с вашего компьютера.",
            )
            self._set_buttons(back_state="disabled", next_="Готово", cancel_state="disabled")
            tk.Label(
                self.content,
                text=(
                    "Программа, компоненты обновления и ярлыки удалены.\n\n"
                    "Нажмите «Готово», чтобы закрыть мастер."
                ),
                font=self.font_body,
                fg=COLORS["text"],
                bg=COLORS["content"],
                justify="left",
                anchor="nw",
                wraplength=320,
            ).pack(fill="x", anchor="nw")
            self.launch_var = tk.BooleanVar(value=False)
            return

        self._set_header(
            "Завершение работы мастера установки VLauncher",
            "VLauncher успешно установлен на ваш компьютер.",
        )
        self._set_buttons(back_state="disabled", next_="Готово", cancel_state="disabled")

        shortcut_note = (
            "Ярлык добавлен в меню «Пуск» (поиск Windows)."
            + (" На рабочем столе также создан ярлык." if self._create_desktop else "")
        )
        self.launch_var = tk.BooleanVar(value=True)
        tk.Label(
            self.content,
            text=(
                "Мастер установки завершил установку VLauncher.\n\n"
                f"{shortcut_note}\n\n"
                "Нажмите «Готово», чтобы выйти из мастера."
            ),
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            justify="left",
            anchor="nw",
            wraplength=320,
        ).pack(fill="x", anchor="nw")

        ttk.Checkbutton(
            self.content,
            text="Запустить VLauncher",
            variable=self.launch_var,
        ).pack(anchor="w", pady=(16, 0))

    # --- path validation ---

    def _normalized_default(self) -> str:
        return str(DEFAULT_INSTALL_ROOT.resolve())

    def _current_path(self) -> str:
        if hasattr(self, "path_var"):
            return self.path_var.get().strip()
        return self._install_path.strip()

    def _refresh_path_validation(self) -> None:
        path = self._current_path()
        if not path:
            self.path_hint.configure(
                text="Укажите папку установки.",
                fg=COLORS["error"],
            )
            self.btn_next.configure(state="disabled")
            return

        if path_has_spaces(path):
            self.path_hint.configure(
                text="В пути нельзя использовать пробелы. Выберите другую папку.",
                fg=COLORS["error"],
            )
            self.btn_next.configure(state="disabled")
            return

        default = self._normalized_default()
        try:
            same = Path(path).resolve() == Path(default)
        except OSError:
            same = path.lower() == default.lower()

        if same:
            self.path_hint.configure(
                text="Рекомендуемая папка. Менять её не нужно.",
                fg=COLORS["success"],
            )
        else:
            self.path_hint.configure(
                text="Менять папку не рекомендуется. Оставьте путь по умолчанию, если можете.",
                fg=COLORS["warn"],
            )
        self.btn_next.configure(state="normal")

    def _on_path_edited(self) -> None:
        if self._page != "location":
            return
        self._refresh_path_validation()

    def _discourage_change(self) -> bool:
        """True = пользователь согласился продолжить смену пути."""
        if self._warned_about_change:
            return True
        ok = messagebox.askyesno(
            WINDOW_TITLE,
            "Менять папку установки не рекомендуется.\n\n"
            "Оставьте путь по умолчанию, если это возможно.\n\n"
            "Всё равно выбрать другую папку?",
            parent=self,
            icon="warning",
        )
        if ok:
            self._warned_about_change = True
        return ok

    def _browse_folder(self) -> None:
        if not path_has_spaces(self._current_path() or self._normalized_default()):
            if not self._discourage_change():
                # вернуть к умолчанию, если ещё не меняли
                if not self._warned_about_change:
                    self.path_var.set(str(DEFAULT_INSTALL_ROOT))
                return

        chosen = filedialog.askdirectory(
            parent=self,
            title="Папка установки VLauncher",
            initialdir=self._current_path() or str(DEFAULT_INSTALL_ROOT),
        )
        if not chosen:
            return

        # если выбрали каталог без имени VLauncher — добавим
        path = Path(chosen)
        if path.name.lower() != "vlauncher":
            path = path / "VLauncher"

        if path_has_spaces(path):
            messagebox.showerror(
                WINDOW_TITLE,
                "В пути нельзя использовать пробелы.\nВыберите другую папку.",
                parent=self,
            )
            return

        self.path_var.set(str(path))
        self._refresh_path_validation()

    def _commit_location(self) -> bool:
        path = self._current_path()
        if not path or path_has_spaces(path):
            messagebox.showerror(
                WINDOW_TITLE,
                "В пути установки не должно быть пробелов.\nИзмените папку.",
                parent=self,
            )
            return False

        default = self._normalized_default()
        try:
            same = Path(path).resolve() == Path(default)
        except OSError:
            same = False

        if not same and not self._warned_about_change:
            if not self._discourage_change():
                self.path_var.set(str(DEFAULT_INSTALL_ROOT))
                self._refresh_path_validation()
                return False

        self._install_path = str(Path(path).expanduser())
        self._create_desktop = bool(self.desktop_var.get())
        set_install_root(self._install_path)
        return True

    # --- navigation ---

    def _on_back(self) -> None:
        if self._page == "existing":
            self._confirm_uninstall()
        elif self._page == "location":
            if hasattr(self, "path_var"):
                self._install_path = self.path_var.get().strip() or self._install_path
                self._create_desktop = bool(self.desktop_var.get())
            existing = find_existing_install()
            if existing is not None:
                self._show_existing(existing)
            else:
                self._show_welcome()
        elif self._page == "ready":
            self._show_location()

    def _on_next(self) -> None:
        if self._page == "existing":
            # Переустановить
            self._mode = "reinstall"
            self._show_location()
        elif self._page == "welcome":
            self._show_location()
        elif self._page == "location":
            if self._commit_location():
                self._show_ready()
        elif self._page == "ready":
            self._start_install()
        elif self._page == "finish":
            if (
                not self._error
                and getattr(self, "_mode", "") != "uninstall"
                and getattr(self, "launch_var", None)
                and self.launch_var.get()
            ):
                try:
                    from install_flow import launch_start_bat

                    launch_start_bat()
                except Exception:
                    pass
            self.destroy()

    def _on_cancel(self) -> None:
        if self._busy:
            return
        self.destroy()

    def _confirm_uninstall(self) -> None:
        ok = messagebox.askyesno(
            WINDOW_TITLE,
            "Удалить VLauncher полностью?\n\n"
            "Будут удалены программа, VUpdater и ярлыки.\n"
            "Это действие нельзя отменить.",
            parent=self,
            icon="warning",
        )
        if not ok:
            return
        self._mode = "uninstall"
        self._busy = True
        self._show_progress_uninstall()
        threading.Thread(target=self._uninstall_worker, daemon=True).start()

    def _show_progress_uninstall(self) -> None:
        self._page = "progress"
        self._clear_content()
        self._set_header(
            "Удаление VLauncher",
            "Подождите, пока мастер удалит VLauncher.",
        )
        self._set_buttons(back_state="disabled", next_state="disabled", cancel_state="disabled")

        tk.Label(
            self.content,
            text="Состояние:",
            font=self.font_body,
            fg=COLORS["text"],
            bg=COLORS["content"],
            anchor="w",
        ).pack(fill="x", pady=(8, 4))

        self.status = tk.Label(
            self.content,
            text="Подготовка…",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="w",
        )
        self.status.pack(fill="x", pady=(0, 12))

        self.progress = ttk.Progressbar(self.content, mode="determinate", maximum=100, value=0)
        self.progress.pack(fill="x", pady=(0, 8))

        self.pct_label = tk.Label(
            self.content,
            text="0%",
            font=self.font_body,
            fg=COLORS["text_muted"],
            bg=COLORS["content"],
            anchor="e",
        )
        self.pct_label.pack(fill="x")

    def _uninstall_worker(self) -> None:
        try:
            run_uninstall(self._install_path, on_progress=self._report)
            self.after(0, lambda: self._finish(None))
        except Exception as exc:  # noqa: BLE001
            self.after(0, lambda: self._finish(str(exc)))

    def _start_install(self) -> None:
        set_install_root(self._install_path)
        self._mode = "install"
        self._busy = True
        self._show_progress()
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        try:
            self._on_install(self._report, create_desktop=self._create_desktop)
            self.after(0, lambda: self._finish(None))
        except Exception as exc:  # noqa: BLE001
            self.after(0, lambda: self._finish(str(exc)))

    def _report(self, message: str, percent: float | None) -> None:
        def ui() -> None:
            if hasattr(self, "status"):
                self.status.configure(text=message)
            if percent is not None and hasattr(self, "progress"):
                val = max(0.0, min(100.0, percent))
                self.progress["value"] = val
                self.pct_label.configure(text=f"{int(val)}%")

        self.after(0, ui)

    def _finish(self, error: str | None) -> None:
        self._busy = False
        self._show_finish(error)


class UpdateSplash(tk.Tk):
    """Небольшое окно обновления в стиле Windows."""

    def __init__(self, on_update: Callable[[Callable[[str, float | None], None]], None]):
        super().__init__()
        self._on_update = on_update
        self.title("VLauncher")
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        _set_window_icon(self)

        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")

        self.update_idletasks()
        w, h = 360, 140
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 3
        self.geometry(f"{w}x{h}+{x}+{y}")

        tk.Label(
            self,
            text="VLauncher",
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["text"],
            bg=COLORS["bg"],
        ).pack(anchor="w", padx=16, pady=(16, 4))

        self.status = tk.Label(
            self,
            text="Проверка обновлений…",
            font=("Segoe UI", 9),
            fg=COLORS["text_muted"],
            bg=COLORS["bg"],
            anchor="w",
        )
        self.status.pack(fill="x", padx=16)

        self.bar = ttk.Progressbar(self, mode="indeterminate")
        self.bar.pack(fill="x", padx=16, pady=(12, 16))
        self.bar.start(12)

        self.after(80, self._go)

    def _go(self) -> None:
        def work() -> None:
            try:
                self._on_update(self._report)
                self.after(0, self.destroy)
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda: self._fail(str(exc)))

        threading.Thread(target=work, daemon=True).start()

    def _report(self, message: str, _percent: float | None) -> None:
        self.after(0, lambda: self.status.configure(text=message))

    def _fail(self, msg: str) -> None:
        self.bar.stop()
        self.status.configure(text=msg, fg=COLORS["error"])
        self.after(3500, self.destroy)
