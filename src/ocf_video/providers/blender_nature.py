"""Local-only orchestration for the original Blender nature composition."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import shutil
import struct

from ocf_video.compiler import canonical_json, compile_session
from ocf_video.registry import evaluate


ASSET_MANIFEST_SHA256 = "846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c"
OUTPUT_QUOTA_BYTES = 2_000_000_000
MAX_AUXILIARY_MODULES = 32
MAX_AUXILIARY_SOURCE_BYTES = 2 * 1024 * 1024
_PROVIDER_FILES = (
    "__init__.py", "compiler.py", "registry.py", "schemas/session-v1.json",
    "schemas/locale-v1.json", "providers/blender_nature.py",
    "providers/nature_motion.py", "providers/ffmpeg.py",
)


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _provider_identity() -> dict:
    """Record the exact local host implementation and compiler dependencies."""
    root = Path(__file__).resolve().parents[1]
    return {
        "python": platform.python_version(),
        "packages": {name: importlib.metadata.version(name) for name in ("PyYAML", "jsonschema")},
        "source_sha256": {name: _digest(root / name) for name in _PROVIDER_FILES},
    }


def auxiliary_source_identity(script: Path, modules: tuple[Path, ...]) -> dict[str, str]:
    """Hash explicitly declared local scene helper modules before Blender runs.

    Only regular Python source under the selected scene script directory is
    accepted. This is a fingerprint, not an executable module loader; no
    helper path is taken from authored session YAML.
    """
    if len(modules) > MAX_AUXILIARY_MODULES:
        raise ValueError("Too many auxiliary scene modules")
    script = script.resolve(strict=True)
    root = script.parent
    result = {}
    total_bytes = 0
    for item in modules:
        path = Path(item).absolute()
        candidate = path.resolve(strict=True)
        if (".." in path.parts or not candidate.is_relative_to(root) or candidate == script
                or not candidate.is_file() or candidate.suffix != ".py"):
            raise ValueError("Auxiliary source must be a local, regular Python module under the scene root")
        # Reject links *within* the scene tree, while allowing platform
        # aliases above it (e.g. macOS /var -> /private/var temporary paths).
        cursor = path
        while True:
            if cursor.is_symlink():
                raise ValueError("Auxiliary source contains a symbolic link within the scene root")
            if cursor.resolve(strict=True) == root:
                break
            if cursor.parent == cursor:
                raise ValueError("Auxiliary source path does not lead through the scene root")
            cursor = cursor.parent
        relative = candidate.relative_to(root).as_posix()
        size = candidate.stat().st_size
        total_bytes += size
        if relative in result or size <= 0 or total_bytes > MAX_AUXILIARY_SOURCE_BYTES:
            raise ValueError("Duplicate or oversized auxiliary scene module")
        result[relative] = _digest(candidate)
    return dict(sorted(result.items()))


def _blender_revision(executable: Path) -> dict[str, str]:
    """Read only the explicit local executable's version/build; no scene setup."""
    result = subprocess.run(
        [str(executable), "--version"], capture_output=True, text=True,
        check=True, timeout=10, stdin=subprocess.DEVNULL,
    )
    lines = result.stdout.splitlines()
    version = re.fullmatch(r"Blender ([0-9]+\.[0-9]+\.[0-9]+(?: [A-Za-z0-9 ._-]+)?)", lines[0]) if lines else None
    build = re.search(r"^\s*build hash:\s*([0-9a-f]{7,64})\s*$", result.stdout, re.MULTILINE)
    if version is None or build is None or len(version.group(1)) > 128:
        raise ValueError("Expected an explicit Blender version and build hash")
    return {"version": version.group(1), "build_hash": build.group(1)}


def png_integrity(path: Path, width: int, height: int) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe rendered PNG")
    with path.open("rb") as stream:
        header = stream.read(24)
        if (len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or
                header[12:16] != b"IHDR" or struct.unpack(">II", header[16:24]) != (width, height)):
            raise ValueError("Rendered PNG dimensions or signature mismatch")
        stream.seek(0)
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha}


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
    script: Path, resume: bool = False, auxiliary_sources: tuple[Path, ...] = (),
) -> dict:
    if not 1 <= samples <= 256 or not times_ms or len(times_ms) > 360:
        raise ValueError("Proof sample/frame quota exceeded")
    blender = blender.resolve(strict=True)
    if not blender.is_file():
        raise ValueError("Expected an explicit local Blender executable")
    # A same-path executable replacement must not admit old frame hashes.
    # The local tool itself is separate from both source and asset identity.
    blender_executable_sha256 = _digest(blender)
    assets = assets.resolve(strict=True)
    script = script.resolve(strict=True)
    auxiliary_identity = auxiliary_source_identity(script, auxiliary_sources)
    provider_identity = _provider_identity()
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
    if output.is_symlink() or (output.exists() and not resume):
        raise FileExistsError("Use a fresh, private output directory, or explicitly resume the identical job")
    if resume and not output.is_dir():
        raise ValueError("No existing output job to resume")
    output = output.resolve()
    if not output.exists():
        output.mkdir(parents=True, mode=0o700)
    if shutil.disk_usage(output).free < OUTPUT_QUOTA_BYTES * 2:
        raise ValueError("Not enough local disk reserve for bounded preview")
    job = {
        "width": 1920, "height": 1080, "fps": fps["numerator"],
        "frames": selected, "seed": compiled["render"]["seed"],
        "timeline_sha256": hashlib.sha256(canonical_json(compiled).encode("utf-8")).hexdigest(),
        "asset_root": str(assets), "output_root": str(output),
        "engine": engine, "samples": samples,
        "scene_script_sha256": _digest(script),
        "auxiliary_source_sha256": auxiliary_identity,
        "provider_identity": provider_identity,
        "blender_executable_sha256": blender_executable_sha256,
        "max_output_bytes": OUTPUT_QUOTA_BYTES,
    }
    job_path = output / "job.json"
    if job_path.is_symlink():
        raise ValueError("Unsafe existing render job")
    previous_text = None
    mismatch = "Resume requires identical source, asset, timing and renderer controls"
    if resume:
        if not job_path.is_file() or job_path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError(mismatch)
        previous_text = job_path.read_text(encoding="utf-8")
        try:
            previous = json.loads(previous_text)
            # Compare binary hash and every dependency/state field first.
            # Never probe or start an unrecognized replacement executable.
            if not isinstance(previous, dict):
                raise ValueError(mismatch)
            previous_revision = previous.pop("blender_revision", None)
        except (ValueError, TypeError):
            raise ValueError(mismatch) from None
        if previous != job or not isinstance(previous_revision, dict):
            raise ValueError(mismatch)
    blender_revision = _blender_revision(blender)
    job["blender_revision"] = blender_revision
    serialized = json.dumps(job, indent=2, sort_keys=True) + "\n"
    if resume:
        if previous_text != serialized:
            raise ValueError(mismatch)
    else:
        job_path.write_text(serialized, encoding="utf-8")
    with (output / "blender.log").open("a" if resume else "w", encoding="utf-8") as log:
        subprocess.run(
            [str(blender), "--background", "--factory-startup", "--disable-autoexec",
             "--python-exit-code", "1", "--python", str(script), "--", str(job_path)],
            stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60 * 45,
        )
    # Verify actual Blender revision and ensure the exact inputs were not
    # replaced while the renderer was active. Do not admit mismatched frames.
    result = json.loads((output / "scene-receipt.json").read_text())
    if (
        result.get("renderer_version") != blender_revision["version"]
        or result.get("renderer_build") != blender_revision["build_hash"]
        or result.get("scene_script_sha256") != job["scene_script_sha256"]
        or _digest(blender) != blender_executable_sha256
        or _digest(script) != job["scene_script_sha256"]
        or auxiliary_source_identity(script, auxiliary_sources) != auxiliary_identity
        or _provider_identity() != provider_identity
    ):
        raise ValueError("Blender revision or renderer source changed during the proof")
    result["blender_executable_sha256"] = blender_executable_sha256
    result["blender_revision"] = blender_revision
    result["auxiliary_source_sha256"] = auxiliary_identity
    result["provider_identity"] = provider_identity
    result["frame_integrity"] = []
    for index in range(len(selected)):
        frame = output / f"frame-{index:06d}.png"
        result["frame_integrity"].append(png_integrity(frame, 1920, 1080))
    if sum(entry["bytes"] for entry in result["frame_integrity"]) > OUTPUT_QUOTA_BYTES:
        raise ValueError("Rendered proof exceeded output quota")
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
    parser.add_argument("--aux-source", type=Path, action="append", default=[],
                        help="explicit local scene Python helper to fingerprint, without loading it")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--still-ms", type=int, nargs="+")
    group.add_argument("--clip-ms", type=int, nargs=2, metavar=("START", "DURATION"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--engine", choices=["eevee", "cycles-optix"], default="eevee")
    args = parser.parse_args()
    if args.clip_ms:
        from .nature_motion import plan_clip, compose_clip
        compiled = compile_session(args.session, args.locale)
        plan = plan_clip(compiled, *args.clip_ms)
        times = plan["positions_ms"]
    else:
        times = [Fraction(t) for t in (args.still_ms or [2000, 60000])]
    result = run(
        args.blender, args.assets, args.session, args.locale, args.output,
        times_ms=times, samples=args.samples,
        engine=args.engine, script=args.script, resume=args.resume,
        auxiliary_sources=tuple(args.aux_source),
    )
    if args.clip_ms:
        compose_clip(args.output, compiled, plan, result)
    print(json.dumps({
        "dimensions": result["dimensions"], "render_engine": result["render_engine"],
        "frames": result["frame_integrity"],
    }, indent=2))


if __name__ == "__main__":
    main()
