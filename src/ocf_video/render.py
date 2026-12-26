"""M1 CPU-safe original procedural renderer and stereo test-fixture compositor.

This is a deterministic, caption-only engineering pilot. It neither renders
actual Focus profiles nor supplies narration/music. It does not use a GPU.
"""
from __future__ import annotations

from array import array
from bisect import bisect_right
from fractions import Fraction
import hashlib
import html
import importlib.metadata
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import threading
import wave

from .providers.ffmpeg import MediaError, atomic_output, executable, ffmpeg, probe, regular_input

FIXTURE_LEFT_HZ, FIXTURE_RIGHT_HZ = 431, 613
FIXTURE_LEVEL = .025
SAMPLE_RATE = 48_000


CINEMATIC_STYLE = "cinematic-matte-v1"
CINEMATIC_DEPS = {"numpy": "2.5.4", "Pillow": "13.0.0"}


def cinematic_support() -> dict:
    versions = {}
    for name in CINEMATIC_DEPS:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return {"style": CINEMATIC_STYLE, "dependencies": versions,
            "ready": sys.version_info >= (3, 12) and versions == CINEMATIC_DEPS}


def validate_render_style(compiled: dict) -> str:
    style = compiled["render"].get("style", "m1-simple-v1")
    if style == CINEMATIC_STYLE:
        if _dimensions(compiled) not in {(1280, 720), (1920, 1080)}:
            raise MediaError("cinematic-matte-v1 requires native 1280x720 or 1920x1080")
        if not cinematic_support()["ready"]:
            raise MediaError("cinematic-matte-v1 requires existing Python 3.12+, NumPy 2.5.4 and Pillow 13.0.0; no automatic install or downgrade")
    elif style != "m1-simple-v1":
        raise MediaError("unsupported render style; no silent fallback")
    return style


def _fps(compiled: dict) -> Fraction:
    data = compiled["render"]["fps"]
    value = Fraction(data["numerator"], data["denominator"])
    if value <= 0 or value > 60:
        raise MediaError("M1 CPU renderer supports FPS in (0, 60]")
    return value


def _clock(compiled: dict) -> tuple[int, int, Fraction]:
    fps = _fps(compiled)
    frames = compiled["clock"]["frame_count"]
    samples = compiled["clock"]["sample_count"]
    if (type(frames) is not int or type(samples) is not int or frames < 1 or
            samples < 1 or compiled["clock"]["sample_rate"] != SAMPLE_RATE):
        raise MediaError("invalid compiled clock")
    duration_ms = compiled["duration_ms"]
    if type(duration_ms) is not int or duration_ms < 1 or duration_ms > 1_800_000:
        raise MediaError("M1 CPU renderer duration must be within 1 ms and 30 minutes")
    if frames != math.ceil(Fraction(duration_ms, 1000) * fps) or samples != duration_ms * 48:
        raise MediaError("compiled frame/sample clock differs from absolute authored duration")
    return frames, samples, fps


def _dimensions(compiled: dict) -> tuple[int, int]:
    width, height = compiled["render"]["width"], compiled["render"]["height"]
    if (type(width) is not int or type(height) is not int or width % 2 or height % 2
            or not 64 <= width <= 1920 or not 64 <= height <= 1080):
        raise MediaError("M1 H.264 renderer needs even dimensions within 64×64 and 1920×1080")
    return width, height


def _color(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = min(1., max(0., t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


class _Canvas:
    """Original dependency-free scanline raster; only built once per backdrop."""
    def __init__(self, width: int, height: int, top: tuple, bottom: tuple):
        self.width, self.height = width, height
        self.data = bytearray().join(bytes(_color(top, bottom, y / max(height - 1, 1))) * width
                                    for y in range(height))

    def span(self, y: int, x0: int, x1: int, rgb: tuple) -> None:
        if not 0 <= y < self.height:
            return
        x0, x1 = max(0, x0), min(self.width, x1)
        if x1 <= x0:
            return
        start = (y * self.width + x0) * 3
        self.data[start:start + (x1 - x0) * 3] = bytes(rgb) * (x1 - x0)

    def polygon(self, points: list[tuple[float, float]], rgb: tuple) -> None:
        """Normalized points, even-odd rasterization at pixel centres."""
        pts = [(x * self.width, y * self.height) for x, y in points]
        for row in range(max(0, math.floor(min(y for _, y in pts))),
                         min(self.height, math.ceil(max(y for _, y in pts)))):
            y = row + .5
            crosses = []
            for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
                if min(y0, y1) <= y < max(y0, y1):
                    crosses.append(x0 + (x1 - x0) * (y - y0) / (y1 - y0))
            crosses.sort()
            for x0, x1 in zip(crosses[0::2], crosses[1::2]):
                self.span(row, math.ceil(x0 - .5), math.ceil(x1 - .5), rgb)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, rgb: tuple) -> None:
        x, y, a, b = cx * self.width, cy * self.height, rx * self.width, ry * self.height
        if a <= 0 or b <= 0:
            return
        for row in range(max(0, math.floor(y - b)), min(self.height, math.ceil(y + b))):
            dy = (row + .5 - y) / b
            if abs(dy) < 1:
                dx = a * math.sqrt(1 - dy * dy)
                self.span(row, math.ceil(x - dx - .5), math.ceil(x + dx - .5), rgb)


def _ridge(canvas: _Canvas, y: float, amp: float, seed: int, rgb: tuple) -> None:
    rng = random.Random(seed)
    phase = rng.uniform(0, math.tau)
    points = [(-.02, 1), (-.02, y)]
    for n in range(65):
        x = n / 64
        dy = amp * (.6 * math.sin(x * math.tau * 1.25 + phase)
                    + .28 * math.sin(x * math.tau * 2.6 + phase * .4)
                    + .12 * math.sin(x * math.tau * 4.2 - phase))
        points.append((x, y + dy))
    points.extend([(1.02, y), (1.02, 1)])
    canvas.polygon(points, rgb)


def _pine(canvas: _Canvas, x: float, foot: float, h: float, rng: random.Random,
          color: tuple[int, int, int]) -> None:
    spread = h * rng.uniform(.24, .37) * canvas.height / canvas.width
    lean = spread * rng.uniform(-.12, .12)
    trunk = _color(color, (83, 67, 51), .37)
    canvas.polygon([(x - spread * .07, foot), (x + spread * .08, foot),
                    (x + lean + spread * .03, foot - h * .83),
                    (x + lean - spread * .03, foot - h * .83)], trunk)
    for tier in reversed(range(4)):
        top = foot - h + tier * h * .15
        half = spread * (.48 + tier * .17)
        bottom = min(foot - h * .11, top + h * .39)
        off = lean * max(.12, 1 - tier * .18)
        shade = _color(color, (117, 155, 116), max(0, .13 - tier * .026))
        canvas.polygon([(x + off, top), (x - half, bottom - h * .025),
                        (x - half * .46, bottom), (x + half * .48, bottom - h * .015),
                        (x + half, bottom - h * .045)], shade)
        canvas.polygon([(x + off, top), (x + half, bottom - h * .045),
                        (x + half * .48, bottom - h * .015), (x + off, bottom)],
                       _color(shade, (21, 58, 54), .14))


def _landscape(width: int, height: int, seed: int, forest: bool) -> bytes:
    """Original landscape art, all shapes authored here; no external assets."""
    rng = random.Random(seed + (101 if forest else 227))
    canvas = _Canvas(width, height, (40, 86, 112), (240, 224, 181))
    # Diffused, non-flashing warm sun and thin hand-drawn wisps.
    for radius, rgb in [(.088, (157, 180, 175)), (.061, (192, 199, 160)),
                        (.038, (229, 216, 167)), (.027, (245, 227, 178))]:
        canvas.ellipse(.70, .20, radius * height / width, radius, rgb)
    for j in range(6):
        x, y = rng.uniform(.08, .90), rng.uniform(.13, .34)
        canvas.ellipse(x, y, rng.uniform(.035, .095), rng.uniform(.006, .014),
                       (161 + j * 3, 188 + j * 2, 182 + j * 2))
    _ridge(canvas, .52, .075, seed + 1, (107, 151, 150))
    _ridge(canvas, .57, .065, seed + 2, (74, 123, 124))
    _ridge(canvas, .63, .042, seed + 3, (70, 111, 99))
    for j in range(34 if forest else 23):
        x = (j + rng.random()) / (34 if forest else 23)
        _pine(canvas, x, rng.uniform(.63, .69), rng.uniform(.085, .175), rng, (53, 97, 85))
    _ridge(canvas, .68, .045, seed + 17, (91, 132, 104))
    _ridge(canvas, .76, .045, seed + 31, (81, 119, 85))
    _ridge(canvas, .91, .038, seed + 47, (64, 105, 83))
    if forest:
        # Winding way into the clearing: several smooth perspective bands.
        canvas.polygon([(.51, .635), (.54, .642), (.55, .68), (.54, .72), (.56, .78),
                        (.64, .86), (.80, 1), (.24, 1), (.40, .87), (.49, .78),
                        (.51, .72), (.52, .68)], (116, 125, 91))
        canvas.polygon([(.523, .64), (.536, .644), (.544, .68), (.532, .72), (.55, .78),
                        (.61, .86), (.72, 1), (.31, 1), (.43, .87), (.50, .78),
                        (.519, .72), (.527, .68)], (178, 166, 116))
        for side in (0, 1):
            for i in range(9):
                x = rng.uniform(-.02, .36)
                if side:
                    x = 1 - x
                foot = rng.uniform(.76, .98)
                _pine(canvas, x, foot, rng.uniform(.30, .62), rng, (42, 89, 68))
        for x, foot, tree_h in [(.045, 1.02, .96), (.20, 1.01, .82), (.88, 1.03, .90), (.985, 1.0, .76)]:
            _pine(canvas, x, foot, tree_h, rng, (30, 70, 57))
    # Calming low-contrast meadow/forest grasses; original seeded shapes.
    for _ in range(170 if forest else 260):
        y = rng.uniform(.70, .995)
        x = rng.random()
        if forest and .33 < x < .70 and y > .83:
            continue
        depth = (y - .64) / .36
        h = rng.uniform(.008, .031) * depth
        w = rng.uniform(.0015, .0042) * depth
        lean = rng.uniform(-.015, .015) * depth
        shade = rng.choice([(70, 110, 82), (104, 142, 96), (137, 158, 107), (51, 92, 74)])
        canvas.polygon([(x - w, y), (x + lean, y - h), (x + w, y)], shade)
        if not forest and depth > .30 and rng.random() < .20:
            canvas.ellipse(x + lean, y - h, w * .8, h * .1, (211, 189, 131))
    return bytes(canvas.data)


def _evaluate_state(layer: dict, events: list[dict], scene_time_ms: float,
                    seed: int, reduced_motion: bool) -> dict:
    # Registry is owned by the compiler lane. Import lazily so independent
    # raster/FFmpeg tests can exercise with an explicitly injected evaluator.
    from .registry import evaluate
    return evaluate(layer["component"], layer["parameters"], events, scene_time_ms,
                    seed, reduced_motion=reduced_motion)


def _smooth(t: float) -> float:
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


class SceneRenderer:
    """Absolute-frame, deterministic original backgrounds; no accumulated clock."""
    def __init__(self, compiled: dict):
        self.compiled = compiled
        self.style=validate_render_style(compiled)
        self.width, self.height = _dimensions(compiled)
        self.total, _, self.fps = _clock(compiled)
        self.scenes = compiled["scenes"]
        self.starts = [scene["start_frame"] for scene in self.scenes]
        if (not self.scenes or self.starts[0] != 0 or self.scenes[-1]["end_frame"] != self.total
                or any(a["end_frame"] != b["start_frame"] for a, b in zip(self.scenes, self.scenes[1:]))):
            raise MediaError("compiled scene frame coverage is not contiguous")
        self.seed = compiled["render"]["seed"]
        self.reduced_motion = bool(compiled.get("accessibility", {}).get("reduced_motion", False))
        self.margin = max(4, self.width // 24)
        self.world_width = self.width + self.margin * 2
        self._worlds: dict[bool, bytes] = {}
        self._previous_picture: tuple[int, bytes] | None = None
        size = self.width * self.height * 3
        self._even_mask = int.from_bytes((b"\xff\x00" * ((size + 1) // 2))[:size], "little")
        self._blend_round = self._even_mask // 255 * 128
        self._size = size

    def _scene_frame(self, index: int, frame: int) -> bytes:
        scene = self.scenes[index]
        if len(scene["layers"]) != 1:
            raise MediaError("M1 scenic renderer supports exactly one registered scenery layer per scene")
        layer = scene["layers"][0]
        component = layer["component"]
        if component not in {"nature_journey", "environment_rest", "return_grounding"}:
            raise MediaError("unsupported M1 scenery component")
        forest = component == "nature_journey"
        ms = max(Fraction(0), Fraction(frame * 1000, 1) / self.fps - scene["start_ms"])
        ms = min(ms, scene["duration_ms"])
        state = _evaluate_state(layer, [e for e in scene["events"] if e["layer"] == layer["id"]],
                                ms, self.seed, self.reduced_motion)
        if self.style == CINEMATIC_STYLE:
            from .cinematic import scenic_matte
            matte = scenic_matte(self.width,self.height,self.seed,forest)
            return matte.frame(float(state["camera_distance_m"]),float(state["motion_scale"]),float(ms)/1000)
        if forest not in self._worlds:
            self._worlds[forest] = _landscape(self.world_width, self.height, self.seed, forest)
        offset = self.margin
        # The registry's normalized, absolute-state component values determine
        # camera drift. Never use an accumulated time or introduce sudden cuts.
        if component == "nature_journey":
            # Distance already accounts for authored action pauses and the
            # registry reduced-motion scale. Map metres to a small camera pan.
            distance = max(0., float(state["camera_distance_m"]))
            offset += round(self.margin * (1 - math.exp(-distance / 6)))
        elif component in {"environment_rest", "return_grounding"}:
            motion = float(state["motion_scale"])
            offset += round(self.margin * min(1., max(0., motion)) * math.sin(float(ms) / 1000 * math.tau / 22))
        # Return shares the meadow geometry; the registry settles its motion
        # to zero, and the pilot sets its authored motion scale to zero.
        offset = max(0, min(2 * self.margin, offset))
        backdrop = self._worlds[forest]
        stride, row_bytes = self.world_width * 3, self.width * 3
        begin = offset * 3
        return b"".join(backdrop[y * stride + begin:y * stride + begin + row_bytes] for y in range(self.height))

    def _blend(self, a: bytes, b: bytes, t: float) -> bytes:
        """Round per channel with packed 16-bit lanes, no per-pixel Python loop."""
        weight = round(256 * max(0., min(1., t)))
        if weight == 0:
            return a
        if weight == 256:
            return b
        x, y = int.from_bytes(a, "little"), int.from_bytes(b, "little")
        mask, bias = self._even_mask, self._blend_round
        lo = (((x & mask) * (256 - weight) + (y & mask) * weight + bias) >> 8) & mask
        hi = ((((x >> 8) & mask) * (256 - weight) + ((y >> 8) & mask) * weight + bias) >> 8) & mask
        return (lo | (hi << 8)).to_bytes(self._size, "little")

    def frame(self, index: int) -> bytes:
        if type(index) is not int or not 0 <= index < self.total:
            raise MediaError("frame index outside compiled clock")
        current = bisect_right(self.starts, index) - 1
        scene = self.scenes[current]
        picture = self._scene_frame(current, index)
        transition = scene.get("transition", {})
        duration = transition.get("duration_ms", 0)
        local = float(Fraction(index * 1000, 1) / self.fps) - scene["start_ms"]
        if duration > 0 and local < duration:
            kind = transition.get("type")
            if current and kind in {"crossfade", "fade"}:
                if self._previous_picture is None or self._previous_picture[0] != current:
                    self._previous_picture = (current,self._scene_frame(current - 1, scene["start_frame"] - 1))
                previous = self._previous_picture[1]
            elif not current and kind in {"fade", "crossfade"}:
                # Begin from a nonblack muted teal still rather than flash.
                previous = bytes((39, 70, 77)) * (self.width * self.height)
            else:
                return picture
            picture = self._blend(previous, picture, _smooth(local / duration))
        return picture


def _chunk_receipt(compiled: dict, start: int, end: int) -> str:
    canonical = json.dumps(compiled, ensure_ascii=False, separators=(",", ":"), sort_keys=True, allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"ocf-video-m1:{digest}:{start}:{end}"


def render_chunk(compiled: dict, start_frame: int, end_frame: int, path: Path) -> Path:
    renderer = SceneRenderer(compiled)
    if (type(start_frame) is not int or type(end_frame) is not int or
            not 0 <= start_frame < end_frame <= renderer.total):
        raise MediaError("invalid half-open chunk frame range")
    # Bounded memory: stream raw RGB frames to a local encoder; no raw frame
    # cache or full-session memory buffer. A watchdog terminates a hung child.
    with atomic_output(Path(path)) as temp, tempfile.TemporaryFile() as error:
        fps = f"{renderer.fps.numerator}/{renderer.fps.denominator}"
        count = end_frame - start_frame
        command = [executable("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "error", "-y",
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{renderer.width}x{renderer.height}",
                   "-framerate", fps, "-i", "pipe:0", "-filter_threads", "2", "-map", "0:v:0", "-an", "-frames:v", str(count),
                   "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,setsar=1,"
                          "setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
                   "-c:v", "libx264",
                   "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off",
                   "-preset", "veryfast", "-crf", "19", "-profile:v", "main", "-threads", "2",
                   "-g", str(max(1, round(float(renderer.fps) * 2))), "-bf", "0", "-pix_fmt", "yuv420p",
                   "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
                   "-video_track_timescale", str(renderer.fps.numerator),
                   "-metadata", "comment=" + _chunk_receipt(compiled, start_frame, end_frame), "-f", "mp4", str(temp)]
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=error)
        timeout = max(90., count / float(renderer.fps) * 15 + 30)
        timed_out = threading.Event()

        def stop_hung_encoder():
            timed_out.set()
            process.kill()

        timer = threading.Timer(timeout, stop_hung_encoder)
        timer.daemon = True
        timer.start()
        try:
            assert process.stdin is not None
            for index in range(start_frame, end_frame):
                process.stdin.write(renderer.frame(index))
            process.stdin.close()
            code = process.wait()
        except (BrokenPipeError, OSError):
            process.kill()
            process.wait()
            if timed_out.is_set():
                raise subprocess.TimeoutExpired("ffmpeg chunk", timeout) from None
            error.seek(0)
            raise subprocess.CalledProcessError(process.returncode or 1, "ffmpeg chunk", stderr=error.read()[-2000:]) from None
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.stdin is not None and not process.stdin.closed:
                try:
                    process.stdin.close()
                except OSError:
                    pass
        if timed_out.is_set():
            raise subprocess.TimeoutExpired("ffmpeg chunk", timeout)
        if code:
            error.seek(0)
            raise subprocess.CalledProcessError(code, "ffmpeg chunk", stderr=error.read()[-2000:])
        info = probe(temp)
        _check_video(info, compiled, count)
        if info.get("format", {}).get("tags", {}).get("comment") != _chunk_receipt(compiled, start_frame, end_frame):
            raise MediaError("chunk provenance receipt missing")
    return Path(path)


def _fixture_cycle() -> array:
    result = array("h")
    amplitude = FIXTURE_LEVEL * 32767
    for i in range(SAMPLE_RATE):
        result.extend((round(amplitude * math.sin(math.tau * FIXTURE_LEFT_HZ * i / SAMPLE_RATE)),
                       round(amplitude * math.sin(math.tau * FIXTURE_RIGHT_HZ * i / SAMPLE_RATE))))
    return result


def render_audio(compiled: dict, path: Path) -> Path:
    """Distinct quiet synthetic calibration sine waves, NOT a Focus profile."""
    _, samples, _ = _clock(compiled)
    audio = compiled.get("audio", {})
    if (audio.get("provider") != "fixture" or audio.get("preset_ref") != "stereo-test-tone"
            or audio.get("channels") != 2 or audio.get("sample_rate") != SAMPLE_RATE):
        raise MediaError("M1 accepts only its explicit synthetic stereo-test-tone fixture")
    cycle = _fixture_cycle()
    ramp = min(SAMPLE_RATE // 10, samples // 2)
    with atomic_output(Path(path)) as temp, wave.open(str(temp), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.setnframes(samples)
        for start in range(0, samples, SAMPLE_RATE):
            n = min(SAMPLE_RATE, samples - start)
            values = cycle[:n * 2]
            # Absolute start/end, no changing phase across block boundaries.
            if ramp:
                for low, high in [(start, min(start + n, ramp)),
                                  (max(start, samples - ramp), start + n)]:
                    for i in range(low, high):
                        gain = min(1., i / ramp, (samples - 1 - i) / ramp)
                        k = (i - start) * 2
                        values[k] = round(values[k] * gain)
                        values[k + 1] = round(values[k + 1] * gain)
            if sys.byteorder != "little":
                values.byteswap()
            out.writeframesraw(values.tobytes())
    return Path(path)


def _streams(info: dict, kind: str) -> list[dict]:
    return [v for v in info["streams"] if v.get("codec_type") == kind]


def _stream_duration(stream: dict) -> Fraction:
    try:
        return Fraction(int(stream["duration_ts"])) * Fraction(stream["time_base"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise MediaError("missing/invalid exact MP4 stream duration") from exc


def _check_video(info: dict, compiled: dict, frames: int) -> dict:
    videos = _streams(info, "video")
    width, height = _dimensions(compiled)
    fps = _fps(compiled)
    if len(videos) != 1:
        raise MediaError("expected exactly one video stream")
    video = videos[0]
    expected = {"codec_name": "h264", "width": width, "height": height,
                "pix_fmt": "yuv420p", "frame_count": frames, "avg_frame_rate": fps,
                "color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709",
                "color_range": "tv", "sample_aspect_ratio": "1:1"}
    actual = {key: video.get(key) for key in expected}
    actual["frame_count"] = video.get("nb_read_frames", video.get("nb_frames"))
    for field, convert in (("frame_count", int), ("avg_frame_rate", Fraction)):
        try:
            actual[field] = convert(actual[field])
        except (TypeError, ValueError, ZeroDivisionError):
            pass  # missing or malformed metadata must fail closed
    mismatches = [f"{key}: expected {value}, got {actual[key]}" for key, value in expected.items()
                  if actual[key] != value]
    if mismatches:
        raise MediaError("invalid video metadata: " + "; ".join(mismatches))
    duration, start = _stream_duration(video), Fraction(video.get("start_time", "0"))
    if duration != Fraction(frames) / fps or start != 0:
        raise MediaError(f"video presentation: expected duration {Fraction(frames) / fps}, start 0; "
                         f"got duration {duration}, start {start}")
    return video


def _wave_info(path: Path, samples: int) -> None:
    with wave.open(str(regular_input(path)), "rb") as inp:
        if (inp.getnchannels(), inp.getsampwidth(), inp.getframerate(), inp.getnframes(), inp.getcomptype()) != (2, 2, SAMPLE_RATE, samples, "NONE"):
            raise MediaError("source WAV does not match exact stereo sample clock")
        inp.setpos(samples - 1)
        if len(inp.readframes(1)) != 4:
            raise MediaError("source WAV ends before its declared sample count")


def _concat_quote(path: Path) -> str:
    # FFmpeg concat demuxer has its own (not shell) single-quote syntax.
    text = str(regular_input(path))
    return "'" + text.replace("'", "'\\''") + "'"


def compose(compiled: dict, chunks: list[Path], audio: Path, output: Path) -> Path:
    frames, samples, fps = _clock(compiled)
    if not chunks:
        raise MediaError("no completed chunks to compose")
    _wave_info(Path(audio), samples)
    total = 0
    manifest = []
    seen = set()
    for path in chunks:
        local = regular_input(path)
        if local in seen:
            raise MediaError("duplicate chunk path")
        seen.add(local)
        info = probe(local)
        videos = _streams(info, "video")
        if len(info["streams"]) != 1 or len(videos) != 1:
            raise MediaError("chunk has unexpected audio or ancillary streams")
        count = int(videos[0].get("nb_frames", 0))
        if count <= 0:
            raise MediaError("empty chunk")
        _check_video(info, compiled, count)
        if info.get("format", {}).get("tags", {}).get("comment") != _chunk_receipt(compiled, total, total + count):
            raise MediaError("chunk provenance or ordered frame range does not match compiled source")
        total += count
        manifest.append("file " + _concat_quote(local))
    if total != frames:
        raise MediaError(f"chunk coverage {total} frames != compiled {frames}")
    output = Path(output)
    if output.resolve() in seen or output.resolve() == regular_input(audio):
        raise MediaError("composition output overlaps an input media file")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".concat-", suffix=".ffconcat", dir=output.parent)
    os.close(fd)
    concat = Path(name)
    try:
        concat.write_text("ffconcat version 1.0\n" + "\n".join(manifest) + "\n", encoding="utf-8")
        with atomic_output(output) as temp:
            ffmpeg(["-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-i", str(regular_input(audio)),
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", str(SAMPLE_RATE), "-ac", "2", "-threads", "2", "-video_track_timescale", str(fps.numerator),
                    "-movflags", "+faststart", "-metadata", "title=OCF M1 procedural engineering pilot",
                    "-metadata", "comment=Synthetic stereo calibration fixture; not Focus or meditation audio; captions only.",
                    "-f", "mp4", str(temp)], timeout=300)
            info = probe(temp)
            _check_video(info, compiled, frames)
            _check_audio_stream(info, samples)
    finally:
        concat.unlink(missing_ok=True)
    return output


def _check_audio_stream(info: dict, samples: int) -> dict:
    audios = _streams(info, "audio")
    if len(audios) != 1 or len(info["streams"]) != 2:
        raise MediaError("expected only the selected stereo audio and video streams")
    audio = audios[0]
    if (audio.get("codec_name") != "aac" or audio.get("channels") != 2 or audio.get("channel_layout") != "stereo" or
            int(audio.get("sample_rate", 0)) != SAMPLE_RATE or Fraction(audio.get("start_time", "0")) != 0
            or _stream_duration(audio) != Fraction(samples, SAMPLE_RATE)):
        raise MediaError("AAC presentation sample clock or stereo identity is incorrect")
    return audio


def _stamp(ms: int, separator: str) -> str:
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{millis:03d}"


def write_captions(compiled: dict, srt_path: Path, vtt_path: Path) -> tuple[Path, Path]:
    if Path(srt_path).resolve() == Path(vtt_path).resolve():
        raise MediaError("caption outputs must be distinct files")
    srt, vtt = [], ["WEBVTT\n"]
    previous_end = 0
    for n, item in enumerate(compiled["captions"], 1):
        start, end = item["start_ms"], item["end_ms"]
        if type(start) is not int or type(end) is not int or not previous_end <= start < end <= compiled["duration_ms"]:
            raise MediaError("caption interval outside compiled ordered timeline")
        previous_end = end
        body = item["text"].replace("\r\n", "\n").replace("\r", "\n")
        if not body.strip() or any(not line.strip() for line in body.split("\n")) or any(ord(c) < 32 and c not in "\n\t" for c in body):
            raise MediaError("caption contains unsafe control characters or blank lines")
        body = html.escape(body, quote=False)
        srt.append(f"{n}\n{_stamp(start, ',')} --> {_stamp(end, ',')}\n{body}\n")
        vtt.append(f"{item['id']}\n{_stamp(start, '.')} --> {_stamp(end, '.')}\n{body}\n")
    for content, path in [(srt, srt_path), (vtt, vtt_path)]:
        with atomic_output(Path(path)) as temp:
            temp.write_text("\n".join(content) + "\n", encoding="utf-8")
    return Path(srt_path), Path(vtt_path)


def _pcm_metrics(path: Path, samples: int, *, raw: bool) -> dict:
    """Measure full peaks and three independent channel-selective windows."""
    peaks = [0, 0]
    # 100 ms ramps are excluded; sufficiently long fixtures have multiple
    # one-second windows. For tiny fixtures use the central half.
    width = min(SAMPLE_RATE, max(1, samples // 2))
    starts = sorted({max(0, min(samples - width, p))
                     for p in (samples // 8, (samples - width) // 2, samples - width - samples // 8)})
    if raw:
        handle = Path(path).open("rb")
        count = Path(path).stat().st_size // 4
        if Path(path).stat().st_size % 4 or not samples <= count < samples + 1024:
            handle.close()
            raise MediaError("decoded AAC physical sample count is short or excessive")
        reader = lambda n: handle.read(n * 4)
        seek = lambda n: handle.seek(n * 4)
    else:
        handle = wave.open(str(path), "rb")
        count = handle.getnframes()
        reader = handle.readframes
        seek = handle.setpos
    try:
        read_count = 0
        while True:
            data = reader(32768)
            if not data:
                break
            values = array("h")
            values.frombytes(data)
            if sys.byteorder != "little":
                values.byteswap()
            if len(values) % 2:
                raise MediaError("misaligned decoded stereo PCM")
            read_count += len(values) // 2
            for channel in (0, 1):
                selected = values[channel::2]
                peak = max(abs(min(selected)), abs(max(selected)))
                peaks[channel] = max(peaks[channel], peak)
        if read_count != count:
            raise MediaError("decoded PCM length differs from stream count")
        if max(peaks) >= 32760 or min(peaks) < 100 or max(peaks) > 1300:
            raise MediaError("synthetic calibration signal clipping or unexpected level")
        results = []
        for start in starts:
            seek(start)
            block = array("h")
            block.frombytes(reader(width))
            if sys.byteorder != "little":
                block.byteswap()
            if len(block) != width * 2:
                raise MediaError("decoded spectral measurement window incomplete")
            one_window, phase_errors = [], []
            for channel in (0, 1):
                amplitudes, phases = [], []
                for hz in (FIXTURE_LEFT_HZ, FIXTURE_RIGHT_HZ):
                    # Remove spectral leakage from window endpoints using a
                    # Hann taper, normalized to report sine peak amplitude.
                    sine = cosine = weight_sum = 0.
                    for i, value in enumerate(block[channel::2]):
                        weight = .5 - .5 * math.cos(math.tau * i / max(1, width - 1))
                        phase = math.tau * hz * i / SAMPLE_RATE
                        sine += value * weight * math.sin(phase)
                        cosine += value * weight * math.cos(phase)
                        weight_sum += weight
                    amplitudes.append(2 * math.hypot(sine, cosine) / max(1., weight_sum) / 32768)
                    phases.append(math.atan2(cosine, sine))
                correct, other = amplitudes[channel], amplitudes[1 - channel]
                if not .012 <= correct <= .035 or other > .0015 or other > correct * .06:
                    raise MediaError("synthetic stereo calibration channel routing/spectrum failed")
                hz = (FIXTURE_LEFT_HZ, FIXTURE_RIGHT_HZ)[channel]
                reference_phase = math.tau * ((hz * start) % SAMPLE_RATE) / SAMPLE_RATE
                phase_error = math.remainder(phases[channel] - reference_phase, math.tau)
                if abs(phase_error) > (.15 if raw else .02):
                    raise MediaError("synthetic stereo calibration channel phase failed")
                one_window.append([round(v, 7) for v in amplitudes])
                phase_errors.append(round(phase_error, 7))
            results.append({"start_sample": start, "left_amplitudes": one_window[0], "right_amplitudes": one_window[1],
                            "phase_error_rad_by_channel": phase_errors})
    finally:
        handle.close()
    return {"physical_sample_count_per_channel": count,
            "peak_by_channel": [round(p / 32768, 7) for p in peaks], "windows": results,
            "window_samples": width}


def _visual_metrics(compiled: dict, video_path: Path) -> dict:
    width, height = _dimensions(compiled)
    frames = compiled["clock"]["frame_count"]
    scene_starts = [s["start_frame"] for s in compiled["scenes"][1:]]
    indices = sorted({0, frames - 1, frames // 2, *[i for b in scene_starts for i in (b - 1, b)]})
    # Decode the actual H.264 stream, not source raster snapshots.
    select = "+".join(f"eq(n\\,{i})" for i in indices)
    data = ffmpeg(["-i", str(regular_input(video_path)), "-map", "0:v:0", "-vf", "select=" + select,
                    "-fps_mode", "vfr", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"], timeout=300, binary=True)
    frame_bytes = width * height * 3
    if len(data) != len(indices) * frame_bytes:
        raise MediaError("decoded visual QA frame sampling did not match requested indices")
    pictures = {index: data[i * frame_bytes:(i + 1) * frame_bytes] for i, index in enumerate(indices)}
    brightness = [round(sum(pictures[i]) / frame_bytes, 2) for i in indices]
    if min(brightness) < 15 or max(brightness) > 245:
        raise MediaError("unexpected essentially black/white sampled procedural frame")
    boundary_deltas = []
    for scene in compiled["scenes"][1:]:
        b = scene["start_frame"]
        mean = sum(abs(a - c) for a, c in zip(pictures[b - 1], pictures[b])) / frame_bytes
        boundary_deltas.append({"frame": b, "mean_rgb_change": round(mean, 4)})
        transition = scene.get("transition", {})
        if transition.get("type") in {"fade", "crossfade"} and transition.get("duration_ms", 0) > 0 and mean > 12:
            raise MediaError("discontinuous decoded frame at an authored fade boundary")
    return {"sampled_frames": indices, "mean_rgb_by_frame": brightness,
            "transition_boundary_changes": boundary_deltas,
            "scope": "sampled first/last/middle and exact scene-boundary frames; not a full optical-flow or medical safety assessment"}


def _true_peak_db(path: Path) -> float:
    """FFmpeg ebur128 true-peak measurement, on the actual local audio stream."""
    command = [executable("ffmpeg"), "-hide_banner", "-nostdin", "-loglevel", "info",
               "-i", str(regular_input(path)), "-map", "0:a:0", "-af",
               "ebur128=peak=true:framelog=verbose", "-f", "null", "-"]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, timeout=300, check=False)
    except subprocess.TimeoutExpired:
        raise subprocess.TimeoutExpired("ffmpeg true-peak scan", 300) from None
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, "ffmpeg true-peak scan")
    match = re.search(r"True peak:\s*Peak:\s*(-?\d+(?:\.\d+)?)\s+dBFS", result.stderr.decode("utf-8", "replace"))
    if not match:
        raise MediaError("missing explicit FFmpeg true-peak measurement")
    peak = float(match.group(1))
    if not math.isfinite(peak) or peak > -1:
        raise MediaError("true peak exceeded delivery headroom")
    return peak


def verify(compiled: dict, audio_path: Path, video_path: Path) -> dict:
    """End-to-end media acceptance receipt; raises on failed timing or routing."""
    frames, samples, fps = _clock(compiled)
    _wave_info(Path(audio_path), samples)
    info = probe(Path(video_path), count_frames=True)
    video = _check_video(info, compiled, frames)
    audio = _check_audio_stream(info, samples)
    source_metrics = _pcm_metrics(Path(audio_path), samples, raw=False)
    source_metrics["true_peak_dbtp"] = _true_peak_db(Path(audio_path))
    with tempfile.TemporaryDirectory(prefix=".decoded-qa-", dir=Path(video_path).parent) as directory:
        raw = Path(directory) / "decoded.s16le"
        ffmpeg(["-y", "-i", str(regular_input(video_path)), "-map", "0:a:0",
                "-c:a", "pcm_s16le", "-f", "s16le", str(raw)], timeout=300)
        encoded_metrics = _pcm_metrics(raw, samples, raw=True)
    encoded_metrics["true_peak_dbtp"] = _true_peak_db(Path(video_path))
    for source, decoded in zip(source_metrics["windows"], encoded_metrics["windows"]):
        for channel, key in enumerate(("left_amplitudes", "right_amplitudes")):
            gain = decoded[key][channel] / source[key][channel]
            if not .90 <= gain <= 1.10:
                raise MediaError("AAC calibration gain changed beyond the measured tolerance")
    visual_metrics = _visual_metrics(compiled, Path(video_path))
    return {"status": "passed", "fixture": "synthetic stereo-test-tone, not Focus or meditation audio",
            "frequency_hz_by_channel": [FIXTURE_LEFT_HZ, FIXTURE_RIGHT_HZ],
            "frames": frames, "fps": {"numerator": fps.numerator, "denominator": fps.denominator},
            "video_codec": video["codec_name"], "audio_codec": audio["codec_name"],
            "video_duration_seconds": str(_stream_duration(video)),
            "source_samples_per_channel": samples, "aac_presentation_samples_per_channel": samples,
            "sample_rate": SAMPLE_RATE, "channels": audio["channels"],
            "source_pcm": source_metrics, "aac_decoded": encoded_metrics,
            "aac_trailing_codec_padding_samples_per_channel": encoded_metrics["physical_sample_count_per_channel"] - samples,
            "visual": visual_metrics}
