"""Local, bounded FFmpeg/ffprobe subprocess interface; no shell or downloads."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from typing import Iterator


class MediaError(RuntimeError):
    """A validated local media operation failed."""


def executable(name: str) -> str:
    if name not in {"ffmpeg", "ffprobe"}:
        raise ValueError("unknown media tool")
    result = shutil.which(name)
    if not result:
        raise MediaError(f"{name} unavailable; install separately or use an existing binary")
    return result


def run(name: str, args: list[str], *, timeout: float = 180, binary: bool = False) -> bytes | str:
    try:
        result = subprocess.run([executable(name), *args], stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        raise subprocess.TimeoutExpired(name, timeout) from None
    if result.returncode:
        # In normal operation FFmpeg is set to error-only. Do not dump command
        # arguments or private paths into shared manifests.
        raise subprocess.CalledProcessError(result.returncode, name, stderr=result.stderr[-2000:])
    return result.stdout if binary else result.stdout.decode("utf-8", "replace")


def ffmpeg(args: list[str], *, timeout: float = 180, binary: bool = False) -> bytes | str:
    return run("ffmpeg", ["-hide_banner", "-nostdin", "-loglevel", "error", *args],
               timeout=timeout, binary=binary)


def probe(path: Path, *, count_frames: bool = False) -> dict:
    path = regular_input(path)
    args = ["-v", "error"]
    if count_frames:
        args += ["-count_frames"]
    args += ["-show_streams", "-show_format", "-of", "json", str(path)]
    result = json.loads(run("ffprobe", args, timeout=300 if count_frames else 60))
    if not isinstance(result, dict) or not isinstance(result.get("streams"), list):
        raise MediaError("invalid ffprobe response")
    return result


def regular_input(path: Path) -> Path:
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise MediaError("expected a local regular media input")
    path = path.resolve(strict=True)
    if any(ord(c) < 32 for c in str(path)):
        raise MediaError("control characters in local media path")
    return path


@contextmanager
def atomic_output(path: Path) -> Iterator[Path]:
    """Keep partial data beside its final path; rename only after success."""
    path = Path(path)
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise MediaError("output must be a regular local file")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=f".partial{path.suffix}", dir=path.parent)
    os.close(fd)
    temp = Path(name)
    try:
        yield temp
        if not temp.is_file() or temp.stat().st_size == 0:
            raise MediaError("media task produced no output")
        # The owned temporary file must have a writable descriptor for
        # Windows _commit; r+b flushes without truncation.
        with temp.open("r+b") as file:
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
