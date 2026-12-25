"""Assemble a bounded silent Blender proof with the compiled in-range dissolve."""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
from pathlib import Path

from ocf_video.compiler import canonical_json, frame_time_ms
from .blender_nature import camera_frames, png_integrity
from .ffmpeg import atomic_output, ffmpeg, probe


def plan_clip(compiled: dict, start_ms: int, duration_ms: int) -> dict:
    """Select an aligned 8–15s proof, preserving the original source clock."""
    if type(start_ms) is not int or type(duration_ms) is not int:
        raise ValueError("Clip bounds must be integer milliseconds")
    if not 8000 <= duration_ms <= 15000 or not 0 <= start_ms < compiled["duration_ms"]:
        raise ValueError("Proof is bounded to an 8–15 second source interval")
    if start_ms + duration_ms > compiled["duration_ms"]:
        raise ValueError("Proof interval exceeds source duration")
    fps_raw = compiled["render"]["fps"]
    fps = Fraction(fps_raw["numerator"], fps_raw["denominator"])
    if fps not in (24, 30):
        raise ValueError("Only exact 24/30 FPS proof grids are admitted")
    first = Fraction(start_ms, 1000) * fps
    count = Fraction(duration_ms, 1000) * fps
    if first.denominator != 1 or count.denominator != 1 or count > 360:
        raise ValueError("Proof bounds must align to the frame grid and quota")
    first, count = int(first), int(count)
    positions = [frame_time_ms(i, fps) for i in range(first, first + count)]
    transitions = []
    for scene in compiled["scenes"]:
        transition = scene["transition"]
        if not transition["duration_ms"]:
            continue
        boundary = scene["start_ms"]
        end = boundary + transition["duration_ms"]
        if boundary < start_ms + duration_ms and end > start_ms:
            if transition["type"] != "crossfade" or boundary <= start_ms:
                raise ValueError("Proof must contain the previous endpoint before its one in-range crossfade")
            transitions.append({
                "start_ms": boundary, "duration_ms": transition["duration_ms"],
                "previous_frame": scene["start_frame"] - first - 1,
            })
    if len(transitions) > 1:
        raise ValueError("At most one authored crossfade per proof")
    return {
        "first_source_frame": first, "frame_count": count, "fps": int(fps),
        "start_ms": start_ms, "duration_ms": duration_ms, "positions_ms": positions,
        "transition": transitions[0] if transitions else None,
    }


def compose_clip(output: Path, compiled: dict, plan: dict, receipt: dict) -> dict:
    """FFmpeg silently composites an exact source-clock clip, using endpoint hold.

    The incoming render frames are genuine Blender frames. The outgoing
    frame during the authored dissolve is the exact last preceding frame,
    with the same smoothstep in-range blending used by the CPU renderer.
    """
    output = Path(output).resolve(strict=True)
    if receipt["compiled_timeline_sha256"] != hashlib.sha256(canonical_json(compiled).encode()).hexdigest():
        raise ValueError("Render receipt differs from compiled timeline")
    count, fps = plan["frame_count"], plan["fps"]
    frames = receipt["frame_integrity"]
    expected_poses = camera_frames(compiled, plan["positions_ms"])
    if len(frames) != count or len(receipt["frames"]) != count:
        raise ValueError("Incomplete rendered sequence")
    for i, (record, pose) in enumerate(zip(frames, expected_poses)):
        path = output / f"frame-{i:06d}.png"
        if record != png_integrity(path, 1920, 1080):
            raise ValueError("Rendered sequence integrity mismatch")
        if any(receipt["frames"][i][key] != value for key, value in pose.items()):
            raise ValueError("Frame camera state differs from source clock")

    movie = output / "silent-nature-proof.mp4"
    if movie.exists() or movie.is_symlink():
        raise FileExistsError("Do not overwrite a verified proof")
    # Explicit still/frame input sequence and exact output frame count.
    args = [
        "-y", "-filter_complex_threads", "1", "-threads", "4",
        "-framerate", str(fps), "-start_number", "0", "-i", str(output / "frame-%06d.png"),
    ]
    color = (
        "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
        "setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    transition = plan["transition"]
    if transition is not None:
        prior_index = transition["previous_frame"]
        if not 0 <= prior_index < count:
            raise ValueError("Dissolve endpoint is absent from rendered source frames")
        previous = output / f"frame-{prior_index:06d}.png"
        args += ["-loop", "1", "-framerate", str(fps), "-i", str(previous)]
        start = (transition["start_ms"] - plan["start_ms"]) / 1000
        duration = transition["duration_ms"] / 1000
        end = start + duration
        # Source timestamps are known bounded numbers, never user-injected
        # filter strings. T is clip-relative frame time.
        progress = f"((T-{start:.6f})/{duration:.6f})"
        eased = f"({progress}*{progress}*(3-2*{progress}))"
        expr = f"if(lt(T,{start:.6f}),A,if(gte(T,{end:.6f}),A,A*{eased}+B*(1-{eased})))"
        args += [
            "-filter_complex",
            f"[0:v]format=gbrp[a];[1:v]format=gbrp[b];"
            f"[a][b]blend=all_expr='{expr}':shortest=1,{color}[out]",
            "-map", "[out]",
        ]
    else:
        args += ["-map", "0:v:0", "-vf", color]
    args += [
        "-frames:v", str(count), "-an", "-c:v", "libx264", "-preset", "medium",
        "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "4",
        "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-colorspace", "bt709", "-color_range", "tv", "-movflags", "+faststart",
    ]
    with atomic_output(movie) as temp:
        ffmpeg([*args, str(temp)], timeout=600)
        info = probe(temp, count_frames=True)
        streams = info["streams"]
        if len(streams) != 1 or streams[0]["codec_type"] != "video":
            raise ValueError("Unexpected audio or non-video stream in silent proof")
        stream = streams[0]
        if (
            (stream["width"], stream["height"]) != (1920, 1080)
            or int(stream["nb_read_frames"]) != count
            or Fraction(stream["avg_frame_rate"]) != fps
            or Fraction(stream["duration"]) != Fraction(count, fps)
            or stream.get("color_space") != "bt709"
            or stream.get("color_primaries") != "bt709"
            or stream.get("color_transfer") != "bt709"
            or stream.get("color_range") != "tv"
        ):
            raise ValueError("Encoded motion proof timing or color metadata differed")
    result = {
        "source_start_ms": plan["start_ms"], "source_duration_ms": plan["duration_ms"],
        "first_source_frame": plan["first_source_frame"], "frame_count": count, "fps": fps,
        "transition": transition, "width": 1920, "height": 1080, "audio_streams": 0,
        "codec": "h264", "color": "BT.709 limited",
        "sha256": hashlib.sha256(movie.read_bytes()).hexdigest(), "bytes": movie.stat().st_size,
        "render_engine": receipt["render_engine"], "samples": receipt["samples"],
        "scene_receipt": "verified-receipt.json",
    }
    (output / "motion-proof-receipt.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    return result
