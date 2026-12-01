from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import core


@dataclass(frozen=True)
class _StreamInfo:
    codec_type: str
    codec_name: str
    sample_rate: int
    channels: int
    bit_rate: int


def _run_ffmpeg(*args: str) -> None:
    subprocess.run(
        [core.ffmpeg_exe(), "-hide_banner", "-nostdin", "-loglevel", "error", "-y", *args],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _ffprobe_streams(path: Path) -> list[_StreamInfo]:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(path)],
        stdin=subprocess.DEVNULL,
        text=True,
    )
    parsed: object = json.loads(out)
    assert isinstance(parsed, dict)
    data = cast(dict[str, object], parsed)
    raw_streams = data.get("streams")
    assert isinstance(raw_streams, list)
    streams: list[_StreamInfo] = []
    for item in cast(list[object], raw_streams):
        assert isinstance(item, dict)
        entry = cast(dict[str, object], item)
        codec_type = entry.get("codec_type")
        codec_name = entry.get("codec_name")
        sample_rate = entry.get("sample_rate")
        channels = entry.get("channels")
        bit_rate = entry.get("bit_rate")
        assert isinstance(codec_type, str)
        assert isinstance(codec_name, str)
        assert isinstance(sample_rate, str)
        assert isinstance(channels, int)
        assert isinstance(bit_rate, str)
        streams.append(
            _StreamInfo(
                codec_type=codec_type,
                codec_name=codec_name,
                sample_rate=int(sample_rate),
                channels=channels,
                bit_rate=int(bit_rate),
            )
        )
    return streams


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_ogg_opus(dest: Path, duration: float = 0.4) -> Path:
    _run_ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={duration}",
        "-c:a", "libopus", "-ar", "16000", "-ac", "1", str(dest),
    )
    return dest


def _make_amr(dest: Path, duration: float = 0.4) -> Path:
    _run_ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency=500:duration={duration}",
        "-c:a", "libopencore_amrnb", "-ar", "8000", "-ac", "1", "-b:a", "12.2k", str(dest),
    )
    return dest


def _make_wav(dest: Path, duration: float = 0.4) -> Path:
    _run_ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency=600:duration={duration}",
        str(dest),
    )
    return dest


def _make_mp4_with_video(dest: Path, duration: float = 0.4) -> Path:
    _run_ffmpeg(
        "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=64x64:rate=10",
        "-f", "lavfi", "-i", f"sine=frequency=700:duration={duration}",
        "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(dest),
    )
    return dest


def _make_silent_mp4(dest: Path, duration: float = 0.4) -> Path:
    _run_ffmpeg(
        "-f", "lavfi", "-i", f"testsrc=duration={duration}:size=64x64:rate=10",
        "-c:v", "mpeg4", "-an", str(dest),
    )
    return dest


def test_convert_mixed_formats_unicode_and_bad_file(tmp_path: Path) -> None:
    src_dir = tmp_path / "inputs"
    out_dir = tmp_path / "out"
    src_dir.mkdir()

    ogg = _make_ogg_opus(src_dir / "whatsapp.ogg")
    amr = _make_amr(src_dir / "gravacao.amr")
    wav = _make_wav(src_dir / "musica.wav")
    mp4 = _make_mp4_with_video(src_dir / "video.mp4")
    unicode_ogg = _make_ogg_opus(src_dir / "Áudio da Vovó 🎵 fim.ogg")
    bad_jpg = src_dir / "foto.jpg"
    bad_jpg.write_bytes(b"\xff\xd8\xff\xe0not-an-audio-file")

    inputs = [ogg, amr, wav, mp4, unicode_ogg, bad_jpg]
    hashes_before = {p: _sha256(p) for p in inputs}

    events: list[tuple[int, int, str]] = []
    saved, failed = core.convert_all(
        inputs, out_dir, lambda d, t, n: events.append((d, t, n)), threading.Event()
    )

    assert len(saved) == 5
    assert failed == [bad_jpg]
    assert list(out_dir.glob("*.part")) == []

    for mp3 in saved:
        streams = _ffprobe_streams(mp3)
        assert len(streams) == 1
        st = streams[0]
        assert st.codec_type == "audio"
        assert st.codec_name == "mp3"
        assert st.sample_rate == 44100
        assert st.channels == 2
        assert 180_000 <= st.bit_rate <= 205_000

    assert (out_dir / "Áudio da Vovó 🎵 fim.mp3").exists()

    # Originals must never be modified.
    for p, h in hashes_before.items():
        assert _sha256(p) == h

    assert events[-1][0] == len(inputs)
    assert events[-1][1] == len(inputs)
    assert any(name == unicode_ogg.name for _, _, name in events)


def test_duplicate_stems_never_overwrite(tmp_path: Path) -> None:
    d1 = tmp_path / "d1"
    d2 = tmp_path / "d2"
    out_dir = tmp_path / "out"
    d1.mkdir()
    d2.mkdir()
    out_dir.mkdir()

    existing = out_dir / "audio.mp3"
    sentinel = b"already-here-do-not-overwrite"
    existing.write_bytes(sentinel)

    f1 = _make_wav(d1 / "audio.wav")
    f2 = _make_ogg_opus(d2 / "audio.ogg")

    saved, failed = core.convert_all([f1, f2], out_dir, None, threading.Event())
    assert failed == []
    assert sorted(p.name for p in saved) == ["audio (1).mp3", "audio (2).mp3"]
    assert existing.read_bytes() == sentinel


def test_collect_inputs_recursive_filtering_dedupe_and_skip_output_mp3(tmp_path: Path) -> None:
    out_dir = tmp_path / "Audios_MP3"
    out_dir.mkdir()
    already_done = out_dir / "ja_salvo.mp3"
    already_done.write_bytes(b"mp3")
    ogg_in_out = out_dir / "dentro.ogg"
    ogg_in_out.write_bytes(b"ogg")

    folder = tmp_path / "pasta"
    sub = folder / "sub"
    sub.mkdir(parents=True)
    nested_ogg = sub / "Voz.OGG"
    nested_ogg.write_bytes(b"ogg")
    nested_jpg = sub / "foto_na_pasta.jpg"
    nested_jpg.write_bytes(b"jpg")
    external_mp3 = folder / "fora.mp3"
    external_mp3.write_bytes(b"mp3")

    loose_jpg = tmp_path / "solta.jpg"
    loose_jpg.write_bytes(b"jpg")

    collected = core.collect_inputs(
        [loose_jpg, folder, nested_ogg, already_done, out_dir],
        out_dir,
    )
    assert collected == [loose_jpg, external_mp3, nested_ogg, ogg_in_out]


def test_output_dir_persistence_and_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))

    # Missing config -> default created
    default = core.load_output_dir()
    assert default == core.default_output_dir()
    assert default == tmp_path / "Desktop" / "Audios_MP3"
    assert default.is_dir()

    # Save & reload custom folder
    custom = tmp_path / "Minhas_Musicas"
    core.save_output_dir(custom)
    assert core.load_output_dir() == custom
    assert custom.is_dir()

    # Uncreatable saved path (child of a regular file) -> fallback to default
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    core.save_output_dir(blocker / "sub")
    assert core.load_output_dir() == core.default_output_dir()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX chmod 0o555")
def test_load_output_dir_falls_back_on_readonly_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if sys.platform != "win32" and os.geteuid() == 0:
        pytest.skip("root ignores directory permissions")
    monkeypatch.setenv("HOME", str(tmp_path))
    readonly = tmp_path / "readonly"
    readonly.mkdir()
    readonly.chmod(0o555)
    try:
        assert not core.is_writable_dir(readonly)
        core.save_output_dir(readonly)
        assert core.load_output_dir() == core.default_output_dir()
    finally:
        readonly.chmod(0o755)


def test_silent_mp4_fails_cleanly(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    silent = _make_silent_mp4(tmp_path / "mudo.mp4")

    saved, failed = core.convert_all([silent], out_dir, None, threading.Event())
    assert saved == []
    assert failed == [silent]
    assert list(out_dir.glob("*.mp3")) == []
    assert list(out_dir.glob("*.part")) == []


def test_zero_byte_input_fails_cleanly(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    empty = tmp_path / "vazio.ogg"
    empty.write_bytes(b"")

    saved, failed = core.convert_all([empty], out_dir, None, threading.Event())
    assert saved == []
    assert failed == [empty]
    assert list(out_dir.glob("*.mp3")) == []
    assert list(out_dir.glob("*.part")) == []


def test_ffmpeg_exe_frozen(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Path(core.ffmpeg_exe()).exists()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", "/bundle/root", raising=False)
    assert core.ffmpeg_exe() == "/bundle/root/ffmpeg.exe"


def test_cancel_stops_ffmpeg_and_cleans_part_files(tmp_path: Path) -> None:
    src_dir = tmp_path / "long"
    out_dir = tmp_path / "out"
    src_dir.mkdir()

    # Long WAV inputs so ffmpeg stays busy long enough to be interrupted mid-encode.
    files = [_make_wav(src_dir / f"long_{i}.wav", duration=120.0) for i in range(6)]
    cancel = threading.Event()
    started = threading.Event()

    def on_progress(done: int, total: int, name: str) -> None:
        del done, total, name
        started.set()

    def trigger_cancel() -> None:
        started.wait(timeout=5.0)
        time.sleep(0.15)
        cancel.set()

    t = threading.Thread(target=trigger_cancel, daemon=True)
    t.start()
    t0 = time.monotonic()
    saved, failed = core.convert_all(files, out_dir, on_progress, cancel)
    elapsed = time.monotonic() - t0
    t.join(timeout=5.0)

    assert cancel.is_set()
    assert failed == []
    assert len(saved) < len(files)
    assert elapsed < 5.0
    assert list(out_dir.glob("*.part")) == []
