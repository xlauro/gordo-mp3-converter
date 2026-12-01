from __future__ import annotations

import concurrent.futures
import contextlib
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path

SUPPORTED_EXTS: frozenset[str] = frozenset(
    {
        ".ogg",
        ".opus",
        ".m4a",
        ".aac",
        ".amr",
        ".3gp",
        ".wav",
        ".flac",
        ".wma",
        ".aiff",
        ".aif",
        ".mp3",
        ".mp4",
        ".webm",
        ".mov",
    }
)

_FOLDERID_DESKTOP = uuid.UUID("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}").bytes_le


def _config_file() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "Converter MP3" / "pasta.txt"
    return Path.home() / ".config" / "converter-mp3" / "pasta.txt"


def is_writable_dir(path: Path) -> bool:
    try:
        with tempfile.TemporaryFile(dir=path):
            return True
    except OSError:
        return False


def default_output_dir() -> Path:
    if sys.platform == "win32":
        # Windows often moves Desktop into OneDrive; SHGetKnownFolderPath finds the real one.
        with contextlib.suppress(OSError, AttributeError):
            guid = ctypes.create_string_buffer(_FOLDERID_DESKTOP, 16)
            ptr = ctypes.c_void_p()
            sh_proto = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.c_uint32,
                ctypes.c_void_p,
                ctypes.POINTER(ctypes.c_void_p),
            )
            sh = sh_proto(("SHGetKnownFolderPath", ctypes.windll.shell32))
            if sh(ctypes.byref(guid), 0, None, ctypes.byref(ptr)) == 0 and ptr.value:
                try:
                    return Path(ctypes.wstring_at(ptr.value)) / "Audios_MP3"
                finally:
                    free_proto = ctypes.WINFUNCTYPE(None, ctypes.c_void_p)
                    free = free_proto(("CoTaskMemFree", ctypes.windll.ole32))
                    free(ptr)
    return Path.home() / "Desktop" / "Audios_MP3"


def load_output_dir() -> Path:
    with contextlib.suppress(OSError, UnicodeDecodeError, ValueError):
        text = _config_file().read_text(encoding="utf-8").strip()
        if text:
            saved = Path(text)
            if saved.is_absolute():
                saved.mkdir(parents=True, exist_ok=True)
                if is_writable_dir(saved):
                    return saved
    default = default_output_dir()
    default.mkdir(parents=True, exist_ok=True)
    return default


def save_output_dir(path: Path) -> None:
    cfg = _config_file()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(str(Path(path)), encoding="utf-8")


def collect_inputs(paths: Iterable[str | os.PathLike[str]], output_dir: Path) -> list[Path]:
    out_res = Path(output_dir).resolve()
    seen: set[Path] = set()
    result: list[Path] = []

    def add(p: Path) -> None:
        try:
            res = p.resolve()
        except OSError:
            res = p.absolute()
        if p.suffix.lower() == ".mp3" and res.is_relative_to(out_res):
            return
        if res not in seen:
            seen.add(res)
            result.append(p)

    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            for root, dirs, names in os.walk(p):
                dirs.sort()
                names.sort()
                for name in names:
                    candidate = Path(root) / name
                    if candidate.suffix.lower() in SUPPORTED_EXTS and candidate.is_file():
                        add(candidate)
        elif p.is_file():
            add(p)

    return result


def ffmpeg_exe() -> str:
    meipass: object = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and isinstance(meipass, str):
        return str(Path(meipass) / "ffmpeg.exe")
    exe = shutil.which("ffmpeg")
    if not exe:
        raise FileNotFoundError("ffmpeg não encontrado no PATH")
    return exe


def _move_unique(tmp: Path, output_dir: Path, stem: str) -> Path:
    n = 0
    while True:
        name = f"{stem}.mp3" if n == 0 else f"{stem} ({n}).mp3"
        dest = output_dir / name
        if not os.path.lexists(dest):
            with contextlib.suppress(FileExistsError):
                os.rename(tmp, dest)
                return dest
        n += 1


def convert_all(
    files: Iterable[str | os.PathLike[str]],
    output_dir: Path,
    on_progress: Callable[[int, int, str], None] | None,
    cancel: threading.Event,
) -> tuple[list[Path], list[Path]]:
    inputs = [Path(f) for f in files]
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if not inputs or cancel.is_set():
        return [], []

    exe = ffmpeg_exe()
    # PyInstaller --noconsole has no standard handles; CREATE_NO_WINDOW hides console flashes.
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

    total = len(inputs)
    workers = max(1, min(os.cpu_count() or 1, total))
    # Avoid thread oversubscription when decoding several videos in parallel.
    thread_args = ["-threads", "1"] if workers > 1 else []

    done = 0
    current_name = ""
    state_lock = threading.Lock()
    procs_lock = threading.Lock()
    rename_lock = threading.Lock()
    active_procs: set[subprocess.Popen[bytes]] = set()

    def convert_one(src: Path) -> tuple[str, Path]:
        nonlocal done, current_name
        if cancel.is_set():
            return ("cancel", src)

        with state_lock:
            current_name = src.name
            if on_progress:
                on_progress(done, total, current_name)

        tmp = output_dir / f"_{uuid.uuid4().hex}.part"
        cmd = [
            exe,
            "-hide_banner",
            "-nostdin",
            "-loglevel",
            "error",
            *thread_args,
            "-i",
            os.path.abspath(src),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "2",
            "-ar",
            "44100",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            "-f",
            "mp3",
            "-n",
            str(tmp),
        ]

        proc: subprocess.Popen[bytes] | None = None
        rc = -1
        try:
            with procs_lock:
                if cancel.is_set():
                    return ("cancel", src)
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                active_procs.add(proc)
            rc = proc.wait()
        except OSError:
            rc = -1
        finally:
            if proc is not None:
                with procs_lock:
                    active_procs.discard(proc)

        try:
            if cancel.is_set():
                return ("cancel", src)
            if rc == 0 and tmp.exists() and tmp.stat().st_size > 0:
                with rename_lock:
                    dest = _move_unique(tmp, output_dir, src.stem or "audio")
                result: tuple[str, Path] = ("ok", dest)
            else:
                result = ("fail", src)
        finally:
            with contextlib.suppress(OSError):
                tmp.unlink(missing_ok=True)

        if not cancel.is_set():
            with state_lock:
                done += 1
                if on_progress:
                    on_progress(done, total, current_name)

        return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        ordered = [pool.submit(convert_one, src) for src in inputs]
        pending: set[concurrent.futures.Future[tuple[str, Path]]] = set(ordered)
        while pending:
            if cancel.is_set():
                for fut in list(pending):
                    fut.cancel()
                with procs_lock:
                    for proc in list(active_procs):
                        if proc.poll() is None:
                            with contextlib.suppress(OSError):
                                proc.kill()
            _, pending = concurrent.futures.wait(
                pending, timeout=0.05, return_when=concurrent.futures.FIRST_COMPLETED
            )

    saved: list[Path] = []
    failed: list[Path] = []
    for fut in ordered:
        if fut.cancelled():
            continue
        status, path = fut.result()
        if status == "ok":
            saved.append(path)
        elif status == "fail":
            failed.append(path)
    return saved, failed
