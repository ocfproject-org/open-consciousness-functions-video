# SPDX-License-Identifier: Apache-2.0
"""Plan or explicitly render bounded local river/cave proofs; default is no render."""
from __future__ import annotations

import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
import river_cave_plan as binding
import river_cave_scene as scenic
from ocf_video.providers.ffmpeg import atomic_output, executable, ffmpeg, probe


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe local receipt")
    return json.loads(path.read_text(encoding="utf-8"))


def atomic_json(path, data):
    partial = path.with_name(path.name + ".partial")
    if path.is_symlink() or partial.is_symlink():
        raise ValueError("Unsafe receipt path")
    with partial.open("wb") as stream:
        stream.write(binding.json_bytes(data) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(partial, path)


def prepare_output(job, resume):
    out = Path(job["output_root"])
    if out.is_symlink() or out.resolve() != out:
        raise ValueError("Unsafe output directory")
    if out.exists():
        if not resume or not out.is_dir():
            raise FileExistsError("Use a new private output or explicitly resume")
        if binding.json_bytes(read_json(out / "job.json")) != binding.json_bytes(job):
            raise ValueError("Resume job must match the exact plan, source, assets and renderer")
    else:
        if resume:
            raise FileNotFoundError("No existing proof to resume")
        out.mkdir(mode=0o700, parents=True)
        atomic_json(out / "job.json", job)
    if shutil.disk_usage(out).free < binding.MAX_OUTPUT_BYTES * 2:
        raise ValueError("Insufficient private proof storage reserve")
    return out


def verify_rendered(job, out):
    binding.validate_job(ROOT, job)
    result = read_json(out / "scene-receipt.json")
    expected = {"schema_version": 1, "job_sha256": job["job_sha256"],
                "source_manifest": job["source_manifest"],
                "source_manifest_sha256": job["source_manifest_sha256"],
                "plan_sha256": job["plan_sha256"], "asset_manifest_sha256": binding.MANIFEST,
                "render_engine": job["engine"], "samples": job["samples"],
                "dimensions": [binding.WIDTH, binding.HEIGHT], "fps": binding.FPS,
                "renderer_version": "5.2.6 LTS", "renderer_build": "7ff2de0bb2c1",
                "blender_sha256": job["blender_sha256"], "seed": job["seed"], "audio": False,
                "gpu_backend": job["gpu_backend"], "gpu_device": job["gpu_device"],
                "nvidia_icd_sha256": job["nvidia_icd_sha256"],
                "waterfall_color": job["plan"]["waterfall_color"]}
    if any(result.get(key) != value for key, value in expected.items()):
        raise ValueError("Rendered receipt does not bind the complete admitted job")
    if "RTX 3060" not in result.get("gpu_renderer", "") or "NVIDIA" not in result.get("gpu_vendor", ""):
        raise ValueError("Proof has no actual authorized GPU renderer")
    manifest = read_json(Path(job["asset_root"]) / "ASSET_MANIFEST.json")
    expected_credits = {name: manifest["assets"][name] for name in binding.CREDIT_IDS}
    used_textures = result.get("used_texture_paths")
    allowed_files = {row["relative_path"] for row in manifest["files"]}
    if (result.get("credits") != expected_credits or type(used_textures) is not list
            or not used_textures or any(type(v) is not str for v in used_textures)
            or used_textures != sorted(set(used_textures))
            or not set(used_textures) <= allowed_files):
        raise ValueError("Missing or mismatched asset provenance")
    if len(result.get("frames", [])) != len(job["frames"]):
        raise ValueError("Incomplete proof frame receipt")
    total_bytes = 0
    for index, receipt in enumerate(result["frames"]):
        file = binding.png_record(out / f"frame-{index:06d}.png")
        expected_frame = binding.frame_receipt(job, index, receipt["pose"], file)
        actual_frame = read_json(out / f"frame-{index:06d}.receipt.json")
        if (binding.json_bytes(receipt) != binding.json_bytes(expected_frame)
                or binding.json_bytes(actual_frame) != binding.json_bytes(expected_frame)):
            raise ValueError("Frame checkpoint differs from exact source, actual pose or PNG")
        total_bytes += file["bytes"]
    if total_bytes > job["max_output_bytes"]:
        raise ValueError("Rendered proof exceeded quota")
    atomic_json(out / "verified-receipt.json", result)
    return result


def verify_movie(movie, count):
    info = probe(movie, count_frames=True)
    streams = info["streams"]
    if len(streams) != 1 or streams[0]["codec_type"] != "video":
        raise ValueError("Silent proof must have exactly one video stream and no audio")
    stream = streams[0]
    if ((stream["width"], stream["height"]) != (binding.WIDTH, binding.HEIGHT)
            or stream.get("codec_name") != "h264"
            or int(stream["nb_read_frames"]) != count
            or Fraction(stream["avg_frame_rate"]) != binding.FPS
            or Fraction(stream["duration"]) != Fraction(count, binding.FPS)
            or stream.get("pix_fmt") != "yuv420p"
            or any(stream.get(key) != "bt709" for key in
                   ("color_space", "color_primaries", "color_transfer"))
            or stream.get("color_range") != "tv"):
        raise ValueError("Decoded silent proof dimensions, timing, or BT.709 metadata differ")
    return {"width": binding.WIDTH, "height": binding.HEIGHT, "fps": binding.FPS,
            "frame_count": count, "duration": str(Fraction(count, binding.FPS)),
            "audio_streams": 0, "codec": "h264", "color": "BT.709 limited",
            "bytes": movie.stat().st_size, "sha256": binding.digest(movie)}


def compose_clip(job, out):
    # Independently verify current source and every checkpoint immediately
    # before encode; the proof uses one contiguous exact scene-clock range.
    verify_rendered(job, out)
    frames = job["frames"]
    if (job["plan"]["kind"] != "clip" or
            [f["source_frame"] for f in frames] !=
            list(range(frames[0]["source_frame"], frames[0]["source_frame"] + len(frames)))):
        raise ValueError("Clip must represent one contiguous exact source-frame grid")
    movie = out / "silent-river-cave-proof.mp4"
    receipt_path = out / "motion-proof-receipt.json"
    def complete_receipt(path):
        return {"schema_version": 1, "job_sha256": job["job_sha256"],
                "source_manifest_sha256": job["source_manifest_sha256"],
                "plan_sha256": job["plan_sha256"], "first_source_frame": frames[0]["source_frame"],
                "scene_receipt_sha256": binding.digest(out / "scene-receipt.json"),
                "ffmpeg_sha256": binding.digest(Path(executable("ffmpeg")).resolve()),
                **verify_movie(path, len(frames))}
    if movie.exists() or movie.is_symlink():
        verified = complete_receipt(movie)
        if binding.json_bytes(read_json(receipt_path)) != binding.json_bytes(verified):
            raise ValueError("Existing movie not verified for this exact job; never overwrite it")
        return verified
    color = ("scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p,"
             "setsar=1,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    with atomic_output(movie) as temp:
        ffmpeg(["-y", "-threads", "4", "-filter_threads", "1",
                "-framerate", str(binding.FPS), "-start_number", "0",
                "-i", str(out / "frame-%06d.png"), "-map", "0:v:0", "-vf", color,
                "-frames:v", str(len(frames)), "-an", "-c:v", "libx264",
                "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                "-threads", "4",
                "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:fullrange=off",
                "-color_primaries", "bt709", "-color_trc", "bt709",
                "-colorspace", "bt709", "-color_range", "tv", "-movflags", "+faststart", str(temp)],
               timeout=600)
        verify_movie(temp, len(frames))
    receipt = complete_receipt(movie)
    atomic_json(receipt_path, receipt)
    return receipt


def gpu_state():
    result = subprocess.run(["nvidia-smi", "--query-gpu=name,temperature.gpu,memory.used,utilization.gpu",
                             "--format=csv,noheader,nounits"],
                            text=True, capture_output=True, timeout=8, check=True)
    rows = result.stdout.strip().splitlines()
    if len(rows) != 1 or "RTX 3060" not in rows[0]:
        raise RuntimeError("The sole authorized personal RTX 3060 is not available")
    name, temp, memory, utilization = map(str.strip, rows[0].split(","))
    return {"gpu": name, "temp_c": float(temp), "memory_mib": int(memory),
            "utilization_pct": int(utilization)}


def stop_owned(proc):
    # Never stop unrelated user or peer GPU tasks.
    if proc.poll() is not None:
        return
    os.killpg(proc.pid, signal.SIGINT)
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()


def gpu_command(job, output):
    return [job["blender_path"], "--background", "--factory-startup", "--disable-autoexec",
            "--threads", "4", "--gpu-backend", "vulkan", "--gpu-device", job["gpu_device"],
            "--gpu-device-no-fallback", "--python-exit-code", "1", "--python",
            str(HERE / "river_cave_render.py"), "--", str(output / "job.json")]


def launch_with_watchdog(job, out, resume):
    log = out / "blender.log"
    thermal = out / "gpu-thermal.jsonl"
    receipt = out / "run-receipt.json"
    if any(path.is_symlink() for path in (log, thermal, receipt)):
        raise ValueError("Unsafe local log or receipt")
    attempts = read_json(receipt)["attempts"] if resume and receipt.is_file() else []
    env = dict(os.environ)
    for key in ("VK_DRIVER_FILES", "VK_ADD_DRIVER_FILES", "VK_ICD_FILENAMES"):
        env.pop(key, None)
    env["VK_ICD_FILENAMES"] = str(binding.VULKAN_ICD)
    env["VK_DRIVER_FILES"] = str(binding.VULKAN_ICD)
    with thermal.open("a", encoding="utf-8") as telemetry:
        def record(state, event):
            telemetry.write(json.dumps({"wall_unix": time.time(), "event": event, **state}, sort_keys=True) + "\n")
            telemetry.flush()

        for attempt in range(4):
            cool_deadline = time.monotonic() + 300
            while True:
                state = gpu_state()
                record(state, "before_launch")
                if state["temp_c"] < 70.0:
                    break
                if time.monotonic() > cool_deadline:
                    raise RuntimeError("Personal GPU did not cool below 70 C")
                time.sleep(8)
            with log.open("a", encoding="utf-8") as stream:
                proc = subprocess.Popen(gpu_command(job, out), stdout=stream, stderr=subprocess.STDOUT,
                                        stdin=subprocess.DEVNULL, start_new_session=True, env=env)
                started = time.monotonic()
                hot_since = None
                thermal_stop = False
                peak, peak_memory = state["temp_c"], state["memory_mib"]
                try:
                    while proc.poll() is None:
                        time.sleep(3)
                        if proc.poll() is not None:
                            break
                        now = time.monotonic()
                        state = gpu_state()
                        record(state, "running")
                        peak = max(peak, state["temp_c"])
                        peak_memory = max(peak_memory, state["memory_mib"])
                        if state["temp_c"] >= 88.0:
                            if hot_since is None:
                                hot_since = now
                        else:
                            hot_since = None
                        if state["temp_c"] > 90.0 or (hot_since is not None and now - hot_since >= 15.0):
                            record(state, "thermal_stop")
                            thermal_stop = True
                            stop_owned(proc)
                            break
                        if now - started > 45 * 60:
                            raise RuntimeError("Owned render exceeded 45 minute bound")
                except BaseException:
                    stop_owned(proc)
                    raise
                finally:
                    if proc.poll() is None:
                        stop_owned(proc)
                attempts.append({"attempt": len(attempts)+1, "returncode": proc.returncode,
                                 "elapsed_s": round(time.monotonic() - started, 3),
                                 "peak_temp_c": peak, "peak_memory_mib": peak_memory,
                                 "thermal_stop": thermal_stop})
                atomic_json(receipt, {"job_sha256": job["job_sha256"], "attempts": attempts})
            if thermal_stop:
                # The next attempt waits for cooling and resumes only the
                # same bound job with existing verified frame checkpoints.
                continue
            if proc.returncode != 0:
                raise RuntimeError(f"Owned Blender render failed; inspect {log}")
            record(gpu_state(), "finished")
            return
    raise RuntimeError("Repeated thermal stops; identical checkpoint job retained")


def run(job, *, resume):
    out = prepare_output(job, resume)
    launch_with_watchdog(job, out, resume)
    result = verify_rendered(job, out)
    if job["plan"]["kind"] == "clip":
        return compose_clip(job, out)
    return {"job_sha256": job["job_sha256"], "frame_count": len(result["frames"]),
            "dimensions": result["dimensions"], "audio": False,
            "frame_files": [entry["file"] for entry in result["frames"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--stills", nargs="+", choices=list(binding.STILLS))
    selection.add_argument("--clip", choices=list(binding.CLIPS))
    parser.add_argument("--reduced-motion", action="store_true")
    parser.add_argument("--water-color",choices=scenic.WATER_COLOR_MODES,default="natural")
    parser.add_argument("--energy-hue-degrees",type=float,default=scenic.DEFAULT_ENERGY_HUE)
    parser.add_argument("--render", action="store_true", help="Explicit authorized local GPU lane only")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--blender", type=Path)
    parser.add_argument("--assets", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--engine", choices=("eevee", "cycles-optix"), default="eevee")
    parser.add_argument("--samples", type=int, default=16)
    args = parser.parse_args()
    kind = "clip" if args.clip else "stills"
    names = [args.clip] if args.clip else args.stills or ["river", "waterfall", "cave-entry"]
    plan = binding.make_plan(kind, names, reduced_motion=args.reduced_motion,
                             water_color_mode=args.water_color,energy_hue_degrees=args.energy_hue_degrees)
    if not args.render:
        if args.resume:
            parser.error("--resume requires explicit --render")
        sources = binding.source_manifest(ROOT)
        print(json.dumps({"plan": plan, "plan_sha256": binding.json_digest(plan),
                          "source_manifest": sources, "source_manifest_sha256": binding.json_digest(sources),
                          "rendered": False}, indent=2, sort_keys=True))
        return
    if not (args.blender and args.assets and args.output):
        parser.error("Explicit --render requires --blender, --assets, and --output")
    job = binding.make_job(ROOT, plan, blender=args.blender, assets=args.assets,
                           output=args.output, engine=args.engine, samples=args.samples)
    print(json.dumps(run(job, resume=args.resume), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
