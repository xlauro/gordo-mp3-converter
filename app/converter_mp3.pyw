"""Interface simples para transformar áudios e vídeos em MP3."""

from __future__ import annotations

import contextlib
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, ttk
from tkinter import font as tkfont
from types import TracebackType
from typing import TYPE_CHECKING, Protocol, cast

import core
from tkinterdnd2 import DND_FILES, TkinterDnD

if TYPE_CHECKING:
    from tkinterdnd2 import DnDEvent, DnDWidget

APP_DIR = Path(__file__).resolve().parent
DEST_SEP = "\u203a"

# Paleta de alto contraste (fundo claro, texto escuro, ações bem distintas)
BG_MAIN = "#F7F8FA"
BG_CARD = "#FFFFFF"
BG_DROP_ACTIVE = "#DBEAFE"
BORDER_DROP = "#3B82F6"
BORDER_DROP_ACTIVE = "#1D4ED8"

TEXT_PRIMARY = "#111827"
TEXT_SECONDARY = "#374151"
TEXT_MUTED = "#4B5563"

BLUE_BG = "#1D4ED8"
BLUE_HOVER = "#1E40AF"
GREEN_BG = "#15803D"
GREEN_HOVER = "#166534"
RED_BG = "#B91C1C"
RED_HOVER = "#991B1B"

SEC_BG = "#E5E7EB"
SEC_HOVER = "#D1D5DB"
SEC_BORDER = "#9CA3AF"

WARN_BG = "#FEF3C7"
WARN_LIST_BG = "#FFFBEB"
WARN_BORDER = "#D97706"
WARN_TEXT = "#78350F"

type _FontSpec = tuple[str, int] | tuple[str, int, str]


class _IconBitmapWindow(Protocol):
    def iconbitmap(self, bitmap: str) -> object: ...


class _SplitListTk(Protocol):
    def splitlist(self, arg: str) -> tuple[str, ...]: ...


class _LiftableWindow(Protocol):
    def lift(self) -> None: ...


class _YScrollable(Protocol):
    def yview(self, *args: object) -> tuple[float, float] | None: ...


@dataclass(frozen=True, slots=True)
class _ProgressMsg:
    done: int
    total: int
    current_name: str


@dataclass(frozen=True, slots=True)
class _DoneMsg:
    saved: list[Path]
    failed: list[Path]


@dataclass(frozen=True, slots=True)
class _ErrorMsg:
    pass


type _QueueMsg = _ProgressMsg | _DoneMsg | _ErrorMsg


def _enable_dpi_awareness() -> None:
    if sys.platform == "win32":
        with contextlib.suppress(AttributeError, OSError):
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)


def _icon_path() -> Path | None:
    meipass = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and isinstance(meipass, str):
        candidate = Path(meipass) / "icone.ico"
    else:
        candidate = APP_DIR / "icone.ico"
    return candidate if candidate.is_file() else None


def _pick_font_family(root: tk.Misc) -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    available = set(tkfont.families(root))
    for name in ("Segoe UI", "Noto Sans", "DejaVu Sans", "Liberation Sans"):
        if name in available:
            return name
    return "TkDefaultFont"


def _is_default_dir(path: Path) -> bool:
    default_dir = core.default_output_dir()
    try:
        return path.resolve() == default_dir.resolve()
    except OSError:
        return path == default_dir


def _friendly_dest(path: Path, sep: str = DEST_SEP) -> str:
    if _is_default_dir(path):
        return f"Área de Trabalho {sep} {path.name}"
    return str(path)


def _truncate_name(name: str, max_len: int = 46) -> str:
    if len(name) <= max_len:
        return name
    keep_end = 14
    keep_start = max_len - keep_end - 3
    return f"{name[:keep_start]}...{name[-keep_end:]}"


def _make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], object],
    font: _FontSpec,
    bg: str,
    hover_bg: str,
    fg: str,
    padx: int = 24,
    pady: int = 14,
    border_color: str | None = None,
) -> tk.Button:
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        font=font,
        bg=bg,
        fg=fg,
        activebackground=hover_bg,
        activeforeground=fg,
        disabledforeground="#6B7280",
        relief="flat",
        bd=0,
        padx=padx,
        pady=pady,
        cursor="hand2",
        highlightthickness=1 if border_color else 2,
        highlightbackground=border_color or bg,
        highlightcolor=hover_bg,
    )

    def _on_enter(_event: tk.Event[tk.Button]) -> None:
        if str(btn["state"]) == "normal":
            btn.configure(bg=hover_bg)

    def _on_leave(_event: tk.Event[tk.Button]) -> None:
        if str(btn["state"]) == "normal":
            btn.configure(bg=bg)

    btn.bind("<Enter>", _on_enter)
    btn.bind("<Leave>", _on_leave)
    return btn


class ConverterApp:
    def __init__(self, root: TkinterDnD.Tk) -> None:
        self.root = root
        self.root.title("Converter MP3")
        self.root.configure(bg=BG_MAIN)
        self.root.report_callback_exception = self._handle_tk_exception
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        icon = _icon_path()
        if icon is not None:
            with contextlib.suppress(tk.TclError):
                cast(_IconBitmapWindow, self.root).iconbitmap(str(icon))

        family = _pick_font_family(root)
        self.f_title: _FontSpec = (family, 24, "bold")
        self.f_subtitle: _FontSpec = (family, 16)
        self.f_drop: _FontSpec = (family, 18, "bold")
        self.f_body: _FontSpec = (family, 16)
        self.f_body_bold: _FontSpec = (family, 16, "bold")
        self.f_btn_main: _FontSpec = (family, 18, "bold")
        self.f_btn_sec: _FontSpec = (family, 13, "bold")
        self.f_small: _FontSpec = (family, 13)
        self.f_list: _FontSpec = (family, 14)
        self._dest_sep = (
            DEST_SEP
            if tkfont.Font(root=root, font=self.f_small).measure(DEST_SEP) > 0
            else ">"
        )

        self.style = ttk.Style(root)
        with contextlib.suppress(tk.TclError):
            self.style.theme_use("clam")
        self.style.configure(
            "Converter.Horizontal.TProgressbar",
            thickness=28,
            background=GREEN_BG,
            troughcolor=SEC_BG,
            bordercolor=SEC_BORDER,
            lightcolor=GREEN_BG,
            darkcolor=GREEN_BG,
        )

        self.output_dir: Path = core.load_output_dir()
        self.converting = False
        self.closing_requested = False
        self._current_screen = 1
        self._drop_leave_job: str | None = None
        self._poll_job: str | None = None
        self._cancel_wait_job: str | None = None
        self._queue: queue.Queue[_QueueMsg] = queue.Queue()
        self._cancel_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._close_dialog: tk.Toplevel | None = None
        self._close_label: tk.Label | None = None
        self._close_buttons: list[tk.Button] = []
        self._wrap_labels: list[tuple[tk.Label, int]] = []

        self.container = tk.Frame(root, bg=BG_MAIN)
        self.container.pack(fill="both", expand=True)
        self.container.bind("<Configure>", self._on_resize)

        self._build_screen_start()
        self._build_screen_progress()
        self._build_screen_done()

        self.show_start()
        self._configure_initial_geometry()

    def _configure_initial_geometry(self) -> None:
        self.root.update_idletasks()
        req_w = self.root.winfo_reqwidth()
        req_h = self.root.winfo_reqheight()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()

        width = min(max(req_w + 48, 760), max(500, screen_w - 60))
        height = min(max(req_h + 44, 600), max(460, screen_h - 80))
        min_w = min(max(req_w, 600), width)
        min_h = min(max(req_h, 500), height)

        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.root.minsize(min_w, min_h)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _register_wrap(self, label: tk.Label, margin: int = 80) -> None:
        self._wrap_labels.append((label, margin))

    def _on_resize(self, event: tk.Event[tk.Frame]) -> None:
        if event.width < 200:
            return
        for label, margin in self._wrap_labels:
            if label.winfo_exists():
                label.configure(wraplength=max(260, event.width - margin))

    # ------------------------------------------------------------------
    # Tela 1: Início
    # ------------------------------------------------------------------
    def _build_screen_start(self) -> None:
        frame = tk.Frame(self.container, bg=BG_MAIN, padx=28, pady=24)
        self.screen_start = frame

        title = tk.Label(
            frame,
            text="Transformar Áudio em MP3",
            font=self.f_title,
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            justify="center",
        )
        title.pack(fill="x", pady=(0, 6))
        self._register_wrap(title, 64)

        subtitle = tk.Label(
            frame,
            text="Funciona com áudios do WhatsApp, gravações do celular e músicas.",
            font=self.f_subtitle,
            bg=BG_MAIN,
            fg=TEXT_SECONDARY,
            justify="center",
        )
        subtitle.pack(fill="x", pady=(0, 14))
        self._register_wrap(subtitle, 64)

        # Aviso discreto (ex.: pasta sem áudios)
        self.notice_frame = tk.Frame(
            frame,
            bg=WARN_BG,
            highlightthickness=2,
            highlightbackground=WARN_BORDER,
            padx=16,
            pady=10,
        )
        self.notice_label = tk.Label(
            self.notice_frame,
            text="",
            font=self.f_body,
            bg=WARN_BG,
            fg=WARN_TEXT,
            justify="center",
        )
        self.notice_label.pack(fill="x")
        self._register_wrap(self.notice_label, 110)

        # Rodapé: empacotado antes da área de soltura para nunca sumir em 150% DPI
        footer = tk.Frame(frame, bg=BG_MAIN)
        footer.pack(fill="x", side="bottom")

        self.dest_label = tk.Label(
            footer,
            text="",
            font=self.f_small,
            bg=BG_MAIN,
            fg=TEXT_SECONDARY,
            justify="center",
        )
        self.dest_label.pack(fill="x", pady=(0, 10))
        self._register_wrap(self.dest_label, 64)

        sec_row = tk.Frame(footer, bg=BG_MAIN)
        sec_row.pack()

        self.btn_open_start = _make_button(
            sec_row,
            text="ABRIR PASTA DOS MP3 SALVOS",
            command=self._open_output_dir,
            font=self.f_btn_sec,
            bg=SEC_BG,
            hover_bg=SEC_HOVER,
            fg=TEXT_PRIMARY,
            padx=16,
            pady=10,
            border_color=SEC_BORDER,
        )
        self.btn_open_start.pack(side="left", padx=(0, 10))

        self.btn_change_dir = _make_button(
            sec_row,
            text="TROCAR PASTA ONDE SALVAR",
            command=self._change_output_dir,
            font=self.f_btn_sec,
            bg=SEC_BG,
            hover_bg=SEC_HOVER,
            fg=TEXT_PRIMARY,
            padx=16,
            pady=10,
            border_color=SEC_BORDER,
        )
        self.btn_change_dir.pack(side="left")

        # Área grande de arrastar e soltar
        self.drop_box = tk.Frame(
            frame,
            bg=BG_CARD,
            highlightthickness=3,
            highlightbackground=BORDER_DROP,
            highlightcolor=BORDER_DROP_ACTIVE,
            padx=24,
            pady=24,
        )
        self.drop_box.pack(fill="both", expand=True, pady=(6, 16))

        self.drop_inner = tk.Frame(self.drop_box, bg=BG_CARD)
        self.drop_inner.pack(expand=True, fill="x", pady=16)

        self.drop_hint = tk.Label(
            self.drop_inner,
            text="Arraste e solte seus áudios aqui",
            font=self.f_drop,
            bg=BG_CARD,
            fg=BLUE_HOVER,
            justify="center",
        )
        self.drop_hint.pack(pady=(0, 8))
        self._register_wrap(self.drop_hint, 130)

        self.drop_or = tk.Label(
            self.drop_inner,
            text="ou clique no botão abaixo:",
            font=self.f_body,
            bg=BG_CARD,
            fg=TEXT_MUTED,
            justify="center",
        )
        self.drop_or.pack(pady=(0, 18))

        self.btn_choose = _make_button(
            self.drop_inner,
            text="ESCOLHER ÁUDIOS",
            command=self._choose_files,
            font=self.f_btn_main,
            bg=BLUE_BG,
            hover_bg=BLUE_HOVER,
            fg="#FFFFFF",
            padx=34,
            pady=18,
        )
        self.btn_choose.pack()

        # Toda a tela inicial aceita arrastar e soltar (título, aviso, caixa e rodapé)
        self._bind_dnd_tree(frame)

    def _bind_dnd_tree(self, widget: tk.Misc) -> None:
        self._bind_dnd(widget)
        for child in widget.winfo_children():
            self._bind_dnd_tree(child)

    def _bind_dnd(self, widget: tk.Misc) -> None:
        target = cast("DnDWidget", widget)
        target.drop_target_register(DND_FILES)
        target.dnd_bind("<<DropEnter>>", self._on_drop_enter)
        target.dnd_bind("<<DropLeave>>", self._on_drop_leave)
        target.dnd_bind("<<Drop>>", self._on_drop)

    def _set_drop_highlight(self, active: bool) -> None:
        bg = BG_DROP_ACTIVE if active else BG_CARD
        border = BORDER_DROP_ACTIVE if active else BORDER_DROP
        hint = (
            "Pode soltar os áudios aqui!"
            if active
            else "Arraste e solte seus áudios aqui"
        )
        self.drop_box.configure(bg=bg, highlightbackground=border)
        self.drop_inner.configure(bg=bg)
        self.drop_hint.configure(bg=bg, text=hint)
        self.drop_or.configure(bg=bg)

    def _on_drop_enter(self, _event: DnDEvent | None = None) -> None:
        if self.converting or self._current_screen != 1:
            return
        if self._drop_leave_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._drop_leave_job)
            self._drop_leave_job = None
        self._set_drop_highlight(True)

    def _on_drop_leave(self, _event: DnDEvent | None = None) -> None:
        if self._drop_leave_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._drop_leave_job)
        self._drop_leave_job = self.root.after(60, self._clear_drop_highlight)

    def _clear_drop_highlight(self) -> None:
        self._drop_leave_job = None
        self._set_drop_highlight(False)

    def _on_drop(self, event: DnDEvent) -> None:
        if self._drop_leave_job is not None:
            with contextlib.suppress(tk.TclError):
                self.root.after_cancel(self._drop_leave_job)
            self._drop_leave_job = None
        self._set_drop_highlight(False)
        if self.converting or self._current_screen != 1:
            return
        raw_paths = cast(_SplitListTk, self.root.tk).splitlist(event.data)
        self._handle_selected_paths(raw_paths)

    def _show_notice(self, message: str) -> None:
        self.notice_label.configure(text=message)
        if not self.notice_frame.winfo_ismapped():
            self.notice_frame.pack(fill="x", before=self.drop_box, pady=(0, 10))

    def _hide_notice(self) -> None:
        if self.notice_frame.winfo_ismapped():
            self.notice_frame.pack_forget()

    def _update_dest_label(self) -> None:
        self.dest_label.configure(
            text=f"Os MP3 vão para: {_friendly_dest(self.output_dir, self._dest_sep)}"
        )

    # ------------------------------------------------------------------
    # Tela 2: Conversão (progresso)
    # ------------------------------------------------------------------
    def _build_screen_progress(self) -> None:
        frame = tk.Frame(self.container, bg=BG_MAIN, padx=36, pady=36)
        self.screen_progress = frame

        center = tk.Frame(frame, bg=BG_MAIN)
        center.pack(fill="x", expand=True)

        self.progress_title = tk.Label(
            center,
            text="Convertendo 0 de 0...",
            font=self.f_title,
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            justify="center",
        )
        self.progress_title.pack(fill="x", pady=(0, 22))
        self._register_wrap(self.progress_title, 90)

        self.progress_bar = ttk.Progressbar(
            center,
            orient="horizontal",
            mode="determinate",
            style="Converter.Horizontal.TProgressbar",
        )
        self.progress_bar.pack(fill="x", padx=16, pady=(0, 24))

        file_box = tk.Frame(
            center,
            bg=BG_CARD,
            highlightthickness=1,
            highlightbackground=SEC_BORDER,
            padx=20,
            pady=14,
        )
        file_box.pack(fill="x", padx=16, pady=(0, 26))

        self.progress_file = tk.Label(
            file_box,
            text="",
            font=self.f_body_bold,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            justify="center",
        )
        self.progress_file.pack(fill="x")
        self._register_wrap(self.progress_file, 140)

        calm = tk.Label(
            center,
            text="Por favor, aguarde um momento.\nNão feche esta janela até terminar.",
            font=self.f_body,
            bg=BG_MAIN,
            fg=TEXT_SECONDARY,
            justify="center",
        )
        calm.pack(fill="x")
        self._register_wrap(calm, 90)

    # ------------------------------------------------------------------
    # Tela 3: Conclusão
    # ------------------------------------------------------------------
    def _build_screen_done(self) -> None:
        frame = tk.Frame(self.container, bg=BG_MAIN, padx=28, pady=24)
        self.screen_done = frame

        # Ações empacotadas antes do conteúdo para nunca sumirem em 150% DPI
        self.done_actions = tk.Frame(frame, bg=BG_MAIN)
        self.done_actions.pack(fill="x", side="bottom", pady=(14, 0))

        self.btn_open_done = _make_button(
            self.done_actions,
            text="ABRIR PASTA DOS ÁUDIOS",
            command=self._open_output_dir,
            font=self.f_btn_main,
            bg=GREEN_BG,
            hover_bg=GREEN_HOVER,
            fg="#FFFFFF",
            padx=32,
            pady=16,
        )

        self.btn_more_secondary = _make_button(
            self.done_actions,
            text="CONVERTER MAIS ÁUDIOS",
            command=self.show_start,
            font=self.f_btn_sec,
            bg=SEC_BG,
            hover_bg=SEC_HOVER,
            fg=TEXT_PRIMARY,
            padx=24,
            pady=12,
            border_color=SEC_BORDER,
        )

        self.btn_more_primary = _make_button(
            self.done_actions,
            text="CONVERTER MAIS ÁUDIOS",
            command=self.show_start,
            font=self.f_btn_main,
            bg=BLUE_BG,
            hover_bg=BLUE_HOVER,
            fg="#FFFFFF",
            padx=32,
            pady=16,
        )

        self.done_content = tk.Frame(frame, bg=BG_MAIN)
        self.done_content.pack(fill="both", expand=True)

        self.done_spacer_top = tk.Frame(self.done_content, bg=BG_MAIN)

        self.done_check_badge = tk.Canvas(
            self.done_content,
            width=92,
            height=92,
            bg=BG_MAIN,
            highlightthickness=0,
            bd=0,
        )
        self.done_check_badge.create_oval(
            4, 4, 88, 88, fill=GREEN_BG, outline=GREEN_BG
        )
        self.done_check_badge.create_line(
            [26, 48, 41, 63, 67, 32],
            fill="#FFFFFF",
            width=9,
            capstyle="round",
            joinstyle="round",
        )

        self.done_headline = tk.Label(
            self.done_content,
            text="",
            font=self.f_title,
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            justify="center",
        )
        self._register_wrap(self.done_headline, 72)

        self.done_subpath = tk.Label(
            self.done_content,
            text="",
            font=self.f_small,
            bg=BG_MAIN,
            fg=TEXT_MUTED,
            justify="center",
        )
        self._register_wrap(self.done_subpath, 72)

        self.done_spacer_bot = tk.Frame(self.done_content, bg=BG_MAIN)

        # Caixa amarela de avisos (falhas parciais ou totais)
        self.warn_box = tk.Frame(
            self.done_content,
            bg=WARN_BG,
            highlightthickness=2,
            highlightbackground=WARN_BORDER,
            padx=18,
            pady=14,
        )
        self.warn_title = tk.Label(
            self.warn_box,
            text="",
            font=self.f_body_bold,
            bg=WARN_BG,
            fg=WARN_TEXT,
            justify="left",
            anchor="w",
        )
        self.warn_title.pack(fill="x", pady=(0, 4))
        self._register_wrap(self.warn_title, 120)

        self.warn_hint = tk.Label(
            self.warn_box,
            text="",
            font=self.f_small,
            bg=WARN_BG,
            fg=WARN_TEXT,
            justify="left",
            anchor="w",
        )
        self._register_wrap(self.warn_hint, 120)

        list_wrap = tk.Frame(self.warn_box, bg=WARN_LIST_BG)
        list_wrap.pack(fill="both", expand=True, pady=(8, 0))

        self.warn_scroll = ttk.Scrollbar(list_wrap, orient="vertical")
        self.warn_text = tk.Text(
            list_wrap,
            font=self.f_list,
            bg=WARN_LIST_BG,
            fg=WARN_TEXT,
            relief="flat",
            bd=0,
            padx=10,
            pady=8,
            wrap="word",
            height=2,
            cursor="arrow",
            yscrollcommand=self.warn_scroll.set,
        )
        self.warn_scroll.configure(
            command=cast(_YScrollable, self.warn_text).yview
        )
        self.warn_text.pack(side="left", fill="both", expand=True)
        self.warn_scroll.pack(side="right", fill="y")

    # ------------------------------------------------------------------
    # Navegação entre telas
    # ------------------------------------------------------------------
    def _switch_screen(self, screen: tk.Frame, number: int) -> None:
        for f in (self.screen_start, self.screen_progress, self.screen_done):
            f.pack_forget()
        self._current_screen = number
        screen.pack(fill="both", expand=True)

    def show_start(self, notice: str | None = None) -> None:
        self.output_dir = core.load_output_dir()
        self._update_dest_label()
        self._set_drop_highlight(False)
        if notice:
            self._show_notice(notice)
        else:
            self._hide_notice()
        self._switch_screen(self.screen_start, 1)

    def show_progress(self, total: int, first_name: str = "") -> None:
        self.progress_bar.configure(maximum=max(total, 1), value=0)
        self.progress_title.configure(text=f"Convertendo 0 de {total}...")
        display = _truncate_name(first_name) if first_name else "Preparando..."
        self.progress_file.configure(text=display)
        self._switch_screen(self.screen_progress, 2)

    def show_done(self, saved: list[Path], failed: list[Path]) -> None:
        for w in (
            self.done_spacer_top,
            self.done_check_badge,
            self.done_headline,
            self.done_subpath,
            self.done_spacer_bot,
            self.warn_box,
        ):
            w.pack_forget()
        for b in (
            self.btn_open_done,
            self.btn_more_secondary,
            self.btn_more_primary,
        ):
            b.pack_forget()

        failed_names = [p.name for p in failed]
        n_saved = len(saved)
        n_failed = len(failed_names)

        if n_saved > 0:
            is_default = _is_default_dir(self.output_dir)
            folder_name = self.output_dir.name or str(self.output_dir)
            place = (
                f"na pasta {folder_name} na Área de Trabalho."
                if is_default
                else f"na pasta {folder_name}."
            )
            if n_saved == 1:
                headline = f"1 áudio foi salvo {place}"
            else:
                headline = f"{n_saved} áudios foram salvos {place}"

            if n_failed == 0:
                self.done_actions.pack_configure(pady=(14, 24))
                self.done_spacer_top.pack(fill="both", expand=True)
                self.done_check_badge.pack(pady=(0, 18))
            else:
                self.done_actions.pack_configure(pady=(14, 0))
                self.done_check_badge.pack(pady=(4, 10))

            self.done_headline.configure(text=headline)
            self.done_headline.pack(fill="x", pady=(0, 6))

            if not is_default:
                self.done_subpath.configure(text=str(self.output_dir))
                self.done_subpath.pack(fill="x", pady=(0, 10))

            if n_failed == 0:
                self.done_spacer_bot.pack(fill="both", expand=True)
            else:
                if n_failed == 1:
                    w_title = "1 arquivo não pôde ser convertido:"
                else:
                    w_title = f"{n_failed} arquivos não puderam ser convertidos:"
                self._populate_warning_box(w_title, "", failed_names)
                self.warn_box.pack(fill="both", expand=True, pady=(8, 0))

            self.btn_open_done.pack(pady=(0, 12))
            self.btn_more_secondary.pack()
        else:
            self.done_actions.pack_configure(pady=(14, 0))
            if n_failed == 1:
                w_title = "Não foi possível converter este arquivo."
                w_hint = (
                    "Ele pode não ter som ou estar com defeito. "
                    "Seu arquivo original não foi alterado."
                )
            else:
                w_title = "Não foi possível converter estes arquivos."
                w_hint = (
                    "Eles podem não ter som ou estar com defeito. "
                    "Seus arquivos originais não foram alterados."
                )
            self._populate_warning_box(w_title, w_hint, failed_names)
            self.warn_box.pack(fill="both", expand=True, pady=(10, 0))
            self.btn_more_primary.pack()

        self._switch_screen(self.screen_done, 3)

    def _populate_warning_box(
        self, title: str, hint: str, names: list[str]
    ) -> None:
        self.warn_title.configure(text=title)
        if hint:
            self.warn_hint.configure(text=hint)
            self.warn_hint.pack(fill="x", pady=(2, 0), after=self.warn_title)
        else:
            self.warn_hint.pack_forget()

        lines = [f"- {name}" for name in names]
        self.warn_text.configure(state="normal", height=2)
        self.warn_text.delete("1.0", "end")
        self.warn_text.insert("1.0", "\n".join(lines))
        self.warn_text.configure(state="disabled")

    # ------------------------------------------------------------------
    # Ações do usuário
    # ------------------------------------------------------------------
    def _choose_files(self) -> None:
        if self.converting:
            return
        patterns = " ".join(f"*{ext}" for ext in sorted(core.SUPPORTED_EXTS))
        filetypes = [
            ("Áudios e vídeos", patterns),
            ("Todos os arquivos", "*.*"),
        ]
        paths = filedialog.askopenfilenames(
            parent=self.root,
            title="Escolher áudios para transformar em MP3",
            filetypes=filetypes,
        )
        if not paths:
            return
        self._handle_selected_paths(paths)

    def _change_output_dir(self) -> None:
        if self.converting:
            return
        initial = (
            str(self.output_dir)
            if self.output_dir.exists()
            else str(Path.home())
        )
        chosen = filedialog.askdirectory(
            parent=self.root,
            title="Escolher pasta onde salvar os MP3",
            initialdir=initial,
        )
        if not chosen:
            return
        new_dir = Path(chosen)
        if not core.is_writable_dir(new_dir):
            self._show_friendly_error(
                "Não tenho permissão para salvar arquivos nessa pasta. "
                "Escolha outra pasta."
            )
            return
        try:
            core.save_output_dir(new_dir)
        except OSError:
            self._show_friendly_error(
                "Não consegui salvar a escolha dessa pasta. "
                "Escolha outra pasta."
            )
            return
        self.output_dir = new_dir
        self._update_dest_label()
        self._hide_notice()

    def _open_output_dir(self) -> None:
        self.output_dir = core.load_output_dir()
        self._update_dest_label()
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                os.startfile(str(self.output_dir))
            else:
                subprocess.Popen(
                    ["xdg-open", str(self.output_dir)],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
        except OSError:
            self._show_friendly_error(
                "Não consegui abrir a pasta dos MP3.\n"
                "Verifique se o local escolhido ainda está disponível."
            )

    def _handle_selected_paths(self, raw_paths: Sequence[str | Path]) -> None:
        if self.converting:
            return
        self.output_dir = core.load_output_dir()
        self._update_dest_label()

        files = core.collect_inputs(list(raw_paths), self.output_dir)
        if not files:
            self._show_notice(
                "Não encontrei áudios nessa seleção. "
                "Escolha ou arraste áudios, gravações ou vídeos."
            )
            return

        self._hide_notice()
        self.start_conversion(files)

    # ------------------------------------------------------------------
    # Conversão em segundo plano
    # ------------------------------------------------------------------
    def start_conversion(self, files: list[Path]) -> None:
        self.converting = True
        self.closing_requested = False
        self._cancel_event = threading.Event()
        self._queue = queue.Queue()

        first_name = files[0].name if files else ""
        self.show_progress(len(files), first_name)

        output_dir = self.output_dir
        cancel_event = self._cancel_event
        msg_queue = self._queue

        def _on_progress(done: int, total: int, current_name: str) -> None:
            msg_queue.put(_ProgressMsg(done, total, current_name))

        def _worker() -> None:
            try:
                saved, failed = core.convert_all(
                    files, output_dir, _on_progress, cancel_event
                )
                msg_queue.put(_DoneMsg(saved, failed))
            except Exception:  # noqa: BLE001 - top-level worker boundary shows friendly UI error
                msg_queue.put(_ErrorMsg())

        self._worker_thread = threading.Thread(target=_worker, daemon=True)
        self._worker_thread.start()
        self._poll_job = self.root.after(50, self._poll_queue)

    def _poll_queue(self) -> None:
        self._poll_job = None
        if not self.root.winfo_exists():
            return
        finished = False
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break

            if isinstance(item, _ProgressMsg):
                self.progress_bar.configure(
                    maximum=max(item.total, 1), value=item.done
                )
                self.progress_title.configure(
                    text=f"Convertendo {item.done} de {item.total}..."
                )
                if item.current_name:
                    self.progress_file.configure(
                        text=_truncate_name(item.current_name)
                    )
            elif isinstance(item, _DoneMsg):
                finished = True
                self.converting = False
                if self.closing_requested:
                    self._destroy_root()
                    return
                self._destroy_close_dialog()
                self.show_done(item.saved, item.failed)
                return
            else:
                finished = True
                self.converting = False
                if self.closing_requested:
                    self._destroy_root()
                    return
                self._destroy_close_dialog()
                self.show_start()
                self._show_friendly_error(
                    "Aconteceu um problema inesperado ao converter os áudios.\n"
                    "Seus arquivos originais continuam salvos.\n\n"
                    "Tente novamente."
                )
                return

        if not finished and self.converting:
            self._poll_job = self.root.after(50, self._poll_queue)

    # ------------------------------------------------------------------
    # Fechar janela durante conversão
    # ------------------------------------------------------------------
    def _cancel_pending_jobs(self) -> None:
        for job in (
            self._poll_job,
            self._cancel_wait_job,
            self._drop_leave_job,
        ):
            if job is not None:
                with contextlib.suppress(tk.TclError):
                    self.root.after_cancel(job)
        self._poll_job = None
        self._cancel_wait_job = None
        self._drop_leave_job = None

    def _destroy_root(self) -> None:
        self.converting = False
        self._cancel_pending_jobs()
        self._destroy_close_dialog()
        if self.root.winfo_exists():
            self.root.destroy()

    def _on_close(self) -> None:
        if not self.converting:
            self._destroy_root()
            return
        if self._close_dialog is not None and self._close_dialog.winfo_exists():
            cast(_LiftableWindow, self._close_dialog).lift()
            self._close_dialog.focus_force()
            return
        self._open_close_dialog()

    def _open_close_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Parar conversão?")
        dlg.configure(bg=BG_MAIN)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        self._close_dialog = dlg

        body = tk.Frame(dlg, bg=BG_MAIN, padx=28, pady=24)
        body.pack(fill="both", expand=True)

        lbl = tk.Label(
            body,
            text="Ainda estou convertendo.\nQuer parar?",
            font=(self.f_title[0], 18, "bold"),
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            justify="center",
        )
        lbl.pack(pady=(0, 22))
        self._close_label = lbl

        btn_row = tk.Frame(body, bg=BG_MAIN)
        btn_row.pack()

        btn_continue = _make_button(
            btn_row,
            text="CONTINUAR",
            command=self._dismiss_close_dialog,
            font=(self.f_btn_main[0], 16, "bold"),
            bg=GREEN_BG,
            hover_bg=GREEN_HOVER,
            fg="#FFFFFF",
            padx=26,
            pady=14,
        )
        btn_continue.pack(side="left", padx=(0, 14))

        btn_stop = _make_button(
            btn_row,
            text="PARAR",
            command=self._confirm_stop,
            font=(self.f_btn_main[0], 16, "bold"),
            bg=RED_BG,
            hover_bg=RED_HOVER,
            fg="#FFFFFF",
            padx=26,
            pady=14,
        )
        btn_stop.pack(side="left")
        self._close_buttons = [btn_continue, btn_stop]

        dlg.protocol("WM_DELETE_WINDOW", self._dismiss_close_dialog)
        dlg.bind("<Escape>", lambda _e: self._dismiss_close_dialog())
        dlg.bind("<Return>", lambda _e: self._dismiss_close_dialog())

        self._center_dialog(dlg)
        dlg.grab_set()
        btn_continue.focus_set()

    def _center_dialog(self, dlg: tk.Toplevel) -> None:
        dlg.update_idletasks()
        dw = dlg.winfo_reqwidth()
        dh = dlg.winfo_reqheight()
        rx = self.root.winfo_rootx()
        ry = self.root.winfo_rooty()
        rw = self.root.winfo_width()
        rh = self.root.winfo_height()
        x = max(0, rx + (rw - dw) // 2)
        y = max(0, ry + (rh - dh) // 2)
        dlg.geometry(f"+{x}+{y}")

    def _dismiss_close_dialog(self) -> None:
        if self.closing_requested:
            return
        self._destroy_close_dialog()

    def _destroy_close_dialog(self) -> None:
        if self._close_dialog is not None and self._close_dialog.winfo_exists():
            with contextlib.suppress(tk.TclError):
                self._close_dialog.grab_release()
            self._close_dialog.destroy()
        self._close_dialog = None
        self._close_label = None
        self._close_buttons = []

    def _confirm_stop(self) -> None:
        self.closing_requested = True
        self._cancel_event.set()
        if self._close_label is not None and self._close_label.winfo_exists():
            self._close_label.configure(text="Parando, aguarde um instante...")
        for btn in self._close_buttons:
            if btn.winfo_exists():
                btn.configure(state="disabled")
        self._wait_cancel_and_destroy()

    def _wait_cancel_and_destroy(self) -> None:
        self._cancel_wait_job = None
        if self._worker_thread is not None and self._worker_thread.is_alive():
            self._cancel_wait_job = self.root.after(
                50, self._wait_cancel_and_destroy
            )
            return
        self._destroy_root()

    # ------------------------------------------------------------------
    # Mensagem amigável para qualquer erro inesperado
    # ------------------------------------------------------------------
    def _show_friendly_error(self, message: str) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("Aviso")
        dlg.configure(bg=BG_MAIN)
        dlg.resizable(False, False)
        dlg.transient(self.root)

        body = tk.Frame(dlg, bg=BG_MAIN, padx=28, pady=24)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=message,
            font=self.f_body,
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            justify="center",
            wraplength=420,
        ).pack(pady=(0, 20))

        btn_ok = _make_button(
            body,
            text="ENTENDI",
            command=dlg.destroy,
            font=(self.f_btn_main[0], 16, "bold"),
            bg=BLUE_BG,
            hover_bg=BLUE_HOVER,
            fg="#FFFFFF",
            padx=28,
            pady=12,
        )
        btn_ok.pack()
        dlg.bind("<Return>", lambda _e: dlg.destroy())
        dlg.bind("<Escape>", lambda _e: dlg.destroy())
        self._center_dialog(dlg)
        dlg.grab_set()
        btn_ok.focus_set()

    def _handle_tk_exception(
        self,
        _exc_type: type[BaseException],
        _exc_value: BaseException,
        _exc_tb: TracebackType | None,
    ) -> None:
        if not self.root.winfo_exists():
            return
        self._show_friendly_error(
            "Aconteceu um problema inesperado.\n"
            "Seus arquivos originais não foram alterados.\n\n"
            "Feche este aviso e tente novamente."
        )


def main() -> None:
    _enable_dpi_awareness()
    root = TkinterDnD.Tk()
    ConverterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
