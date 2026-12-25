"""Local-only orchestration for the original Blender nature composition."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess

from ocf_video.compiler import canonical_json, compile_session
from ocf_video.registry import evaluate


ASSET_MANIFEST_SHA256 = "846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c"


def camera_frames(compiled: dict, positions_ms: list[Fraction]) -> list[dict]:
    """Use exact declared scene clock and registry state, never wall-clock motion."""
    frames = []
    for t in positions_ms:
        t = Fraction(t)
        if not 0 <= t < compiled["duration_ms"]:
            raise ValueError("Proof time is outside compiled session")
        scene = next(s for s in compiled["scenes"] if s["start_ms"] <= t < s["end_ms"])
        if scene["id"] not in {"forest", "meadow", "return"} or len(scene["layers"]) != 1:
            raise ValueError("The nature scene supports only its authored single-layer composition")
        layer = scene["layers"][0]
        s = evaluate(
            layer["component"], layer["parameters"],
            [event for event in scene["events"] if event["layer"] == layer["id"]],
            t - scene["start_ms"], compiled["render"]["seed"],
            reduced_motion=compiled["accessibility"]["reduced_motion"],
        )
        frames.append({
            "scene_id": scene["id"],
            "source_ms": float(t),
            "source_time_ms": {"numerator": t.numerator, "denominator": t.denominator},
            "source_sample": int(t * Fraction(compiled["clock"]["sample_rate"], 1000)),
            "component": s["component"], "component_version": s["component_version"],
            "camera_distance_m": s["camera_distance_m"],
            "motion_scale": s["motion_scale"],
            "reduced_motion": s["reduced_motion"],
        })
    return frames


def run(
    blender: Path, assets: Path, session: Path, locale: Path,
    output: Path, *, times_ms: list[Fraction], samples: int, engine: str,
    script: Path,
) -> dict:
    if not 1 <= samples <= 256 or not times_ms or len(times_ms) > 360:
        raise ValueError("Proof sample/frame quota exceeded")
    blender = blender.resolve(strict=True)
    assets = assets.resolve(strict=True)
    script = script.resolve(strict=True)
    manifest_path = assets / "ASSET_MANIFEST.json"
    if hashlib.sha256(manifest_path.read_bytes()).hexdigest() != ASSET_MANIFEST_SHA256:
        raise ValueError("Unapproved asset manifest")
    compiled = compile_session(session, locale)
    selected = camera_frames(compiled, times_ms)
    fps = compiled["render"]["fps"]
    if fps["denominator"] != 1 or fps["numerator"] not in (24, 30):
        raise ValueError("This 1080p proof renderer supports 24/30 fps")
    if (compiled["render"]["width"], compiled["render"]["height"]) != (1920, 1080):
        raise ValueError("Use the explicit 1920x1080 cinematic preview session")
    if output.exists() or output.is_symlink():
        raise FileExistsError("Use a fresh, private output directory")
    output = output.resolve()
    output.mkdir(parents=True, mode=0o700)
    job = {
        "width": 1920, "height": 1080, "fps": fps["numerator"],
        "frames": selected, "seed": compiled["render"]["seed"],
        "timeline_sha256": hashlib.sha256(canonical_json(compiled).encode("utf-8")).hexdigest(),
        "asset_root": str(assets), "output_root": str(output),
        "engine": engine, "samples": samples,
    }
    job_path = output / "job.json"
    job_path.write_text(json.dumps(job, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (output / "blender.log").open("w", encoding="utf-8") as log:
        subprocess.run(
            [str(blender), "--background", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python", str(script), "--", str(job_path)],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60 * 45,
        )
    result = json.loads((output / "scene-receipt.json").read_text())
    result["frame_integrity"] = []
    for index in range(len(selected)):
        frame = output / f"frame-{index:06d}.png"
        with frame.open("rb") as stream:
            sha = hashlib.file_digest(stream, "sha256").hexdigest()
        result["frame_integrity"].append({
            "name": frame.name, "bytes": frame.stat().st_size, "sha256": sha,
        })
    (output / "verified-receipt.json").write_text(
        json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8",
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--locale", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--still-ms", type=int, nargs="+", default=[2000, 60000])
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--engine", choices=["eevee", "cycles-optix"], default="eevee")
    args = parser.parse_args()
    result = run(
        args.blender, args.assets, args.session, args.locale, args.output,
        times_ms=[Fraction(t) for t in args.still_ms], samples=args.samples,
        engine=args.engine, script=args.script,
    )
    print(json.dumps({
        "dimensions": result["dimensions"], "render_engine": result["render_engine"],
        "frames": result["frame_integrity"],
    }, indent=2))


if __name__ == "__main__":
    main()
