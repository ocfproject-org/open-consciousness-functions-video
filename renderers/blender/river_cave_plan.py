# SPDX-License-Identifier: Apache-2.0
"""Deterministic local proof clock and source/job/receipt binding (no Blender)."""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct

import river_cave_scene as scenic

WIDTH, HEIGHT, FPS, SAMPLE_RATE = 1920, 1080, 24, 48000
SEED = 9821
MANIFEST = "846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c"
# SHA-256 of the verified executable extracted from the approved local
# Blender 5.2.6 archive; other builds require separate admission.
BLENDER_SHA = "c5907a884f93fb077567b5fc68e6cc62d9fdc5f9e44641331c033ec17e986f17"
GPU_BACKEND = "VULKAN"
GPU_DEVICE = "10de/2520/0"
VULKAN_ICD = Path("/usr/share/vulkan/icd.d/nvidia_icd.json")
VULKAN_ICD_SHA = "c3d16065778dfd50812b3d51c15dfc8f8387c74260e621cdeb7ab8d148470b99"
MAX_OUTPUT_BYTES = 2_000_000_000
CREDIT_IDS = ("fir_tree_01", "pine_sapling_small", "fern_02", "grass_bermuda_01",
              "rock_moss_set_01", "flower_gazania", "dead_tree_trunk",
              "forest_ground_05", "stony_dirt_path", "leafy_grass", "alps_field")
# Full distances take approximately 0.22 m/s; exact integer frame spans
# align every region boundary with the source clock. No authored audio.
DURATION_S = {scene: math.ceil(scenic.route_length(scene)/0.22) for scene in scenic.SCENE_IDS}
START_FRAME = {scene: sum(DURATION_S[s] for s in scenic.SCENE_IDS[:i])*FPS
               for i,scene in enumerate(scenic.SCENE_IDS)}
TOTAL_FRAMES = sum(DURATION_S.values()) * FPS
# Actual local relative seconds, in the scene family's single full journey.
STILLS = {"river": ("river", 36), "waterfall": ("waterfall", 14),
          "behind-waterfall": ("waterfall", 74), "gallery-center": ("waterfall", 92),
          "cave-entry": ("cave", 5), "cave-interior": ("cave", 40)}
CLIPS = {"river": ("river", 36, 8), "waterfall": ("waterfall", 14, 8),
         "behind-waterfall": ("waterfall", 81, 8),
         # Contiguous trajectory through the actual cave entrance. No cut,
         # crossfade, teleport or second landscape at the region boundary.
         "gallery-to-cave": ("waterfall", DURATION_S["waterfall"]-7, 12),
         "cave": ("cave", 0, 8), "cave-interior": ("cave", 40, 8)}
SOURCES = ("renderers/blender/nature_scene.py",
           "renderers/blender/river_cave_scene.py",
           "renderers/blender/river_cave_plan.py",
           "renderers/blender/river_cave_render.py",
           "renderers/blender/river_cave_probe.py",
           "src/ocf_video/__init__.py",
           "src/ocf_video/providers/ffmpeg.py")


def digest(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a regular non-symlink file")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def json_digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def source_manifest(root):
    root = Path(root).resolve(strict=True)
    manifest = {}
    for rel in SOURCES:
        path = root / rel
        if path.resolve(strict=True) != path:
            raise ValueError("Source path escaped or used a symlink")
        manifest[rel] = digest(path)
    return manifest


def frame_at(index, reduced_motion=False, water_color_mode="natural",
             energy_hue_degrees=scenic.DEFAULT_ENERGY_HUE):
    if type(index) is not int or not 0 <= index < TOTAL_FRAMES:
        raise ValueError("Source frame outside authored journey")
    if type(reduced_motion) is not bool:
        raise ValueError("Explicit reduced-motion boolean required")
    color = scenic.waterfall_color_settings(water_color_mode,energy_hue_degrees)
    scene_id = next(s for s in reversed(scenic.SCENE_IDS) if START_FRAME[s] <= index)
    local_index = index - START_FRAME[scene_id]
    local_count = DURATION_S[scene_id] * FPS
    time = Fraction(index * 1000, FPS)
    return {"scene_id": scene_id, "source_frame": index,
            "source_time_ms": {"numerator": time.numerator, "denominator": time.denominator},
            "source_sample": index * (SAMPLE_RATE // FPS),
            "camera_distance_m": scenic.route_length(scene_id) * Fraction(local_index, local_count),
            "reduced_motion": reduced_motion, "water_color_mode": color["mode"],
            "energy_hue_degrees": color["energy_hue_degrees"]}


def make_plan(kind, selections, *, reduced_motion=False, water_color_mode="natural",
              energy_hue_degrees=scenic.DEFAULT_ENERGY_HUE):
    if type(reduced_motion) is not bool:
        raise ValueError("Explicit reduced-motion boolean required")
    if (type(selections) is not list or not selections or any(type(v) is not str for v in selections)
            or len(set(selections)) != len(selections)):
        raise ValueError("Explicit, distinct, allowlisted proof selections required")
    if kind == "stills":
        if any(s not in STILLS for s in selections):
            raise ValueError("Unknown still selection")
        indices = [START_FRAME[STILLS[s][0]] + STILLS[s][1] * FPS for s in selections]
    elif kind == "clip":
        if len(selections) != 1 or selections[0] not in CLIPS:
            raise ValueError("One bounded scene clip per proof")
        scene, seconds, span = CLIPS[selections[0]]
        start = START_FRAME[scene] + seconds * FPS
        indices = list(range(start, start + span * FPS))
    else:
        raise ValueError("Unknown proof kind")
    color = scenic.waterfall_color_settings(water_color_mode,energy_hue_degrees)
    frames = [frame_at(index, reduced_motion,color["mode"],color["energy_hue_degrees"])
              for index in indices]
    return {"schema_version": 1, "kind": kind, "selections": selections,
            "clock": {"fps": FPS, "sample_rate": SAMPLE_RATE,
                      "total_source_frames": TOTAL_FRAMES,
                      "total_source_samples": TOTAL_FRAMES * (SAMPLE_RATE // FPS)},
            "dimensions": [WIDTH, HEIGHT], "seed": SEED, "reduced_motion": reduced_motion,
            "waterfall_color": color, "frames": frames, "audio": False, "encoded_color": "BT.709 limited"}


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError("Invalid proof plan")
    color = plan.get("waterfall_color")
    if not isinstance(color, dict):
        raise ValueError("Explicit waterfall color settings required")
    expected = make_plan(plan.get("kind"), plan.get("selections"),
                         reduced_motion=plan.get("reduced_motion"),
                         water_color_mode=color.get("mode"),energy_hue_degrees=color.get("energy_hue_degrees"))
    if json_bytes(plan) != json_bytes(expected):
        raise ValueError("Proof plan differs from the exact authored source clock")
    return expected


def make_job(root, plan, *, blender, assets, output, engine, samples):
    validate_plan(plan)
    if engine not in ("eevee", "cycles-optix"):
        raise ValueError("Unsupported approved renderer lane")
    if type(samples) is not int or not 1 <= samples <= 64:
        raise ValueError("Bounded sample count required (1–64)")
    def exact_path(path, *, existing):
        path = Path(path).absolute()
        if path.is_symlink() or path.resolve(strict=existing) != path:
            raise ValueError("Expected an exact non-symlink path")
        return path
    blender = exact_path(blender, existing=True)
    assets = exact_path(assets, existing=True)
    output = exact_path(output, existing=False)
    if digest(assets / "ASSET_MANIFEST.json") != MANIFEST:
        raise ValueError("Unapproved asset manifest")
    blender_sha = digest(blender)
    if blender_sha != BLENDER_SHA:
        raise ValueError("Only the exact admitted portable Blender executable is supported")
    if digest(VULKAN_ICD) != VULKAN_ICD_SHA:
        raise ValueError("The admitted local NVIDIA Vulkan ICD changed")
    sources = source_manifest(root)
    job = {"schema_version": 1, "width": WIDTH, "height": HEIGHT, "fps": FPS,
           "frames": plan["frames"], "seed": SEED, "engine": engine, "samples": samples,
           "asset_root": str(assets), "output_root": str(output),
           "asset_manifest_sha256": MANIFEST, "max_output_bytes": MAX_OUTPUT_BYTES,
           "blender_path": str(blender), "blender_sha256": blender_sha,
           "gpu_backend": GPU_BACKEND, "gpu_device": GPU_DEVICE,
           "nvidia_icd_sha256": VULKAN_ICD_SHA,
           "source_manifest": sources, "source_manifest_sha256": json_digest(sources),
           "plan": plan, "plan_sha256": json_digest(plan)}
    job["job_sha256"] = json_digest(job)
    return job


def validate_job(root, job):
    if not isinstance(job, dict):
        raise ValueError("Invalid local job")
    expected = make_job(root, job.get("plan"), blender=job.get("blender_path"),
                        assets=job.get("asset_root"), output=job.get("output_root"),
                        engine=job.get("engine"), samples=job.get("samples"))
    if json_bytes(job) != json_bytes(expected):
        raise ValueError("Render job changed: exact clock, module sources or admitted files differ")
    return expected


def png_record(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a real local PNG")
    with path.open("rb") as stream:
        header = stream.read(24)
    if (header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR"
            or len(header) != 24 or struct.unpack(">II", header[16:24]) != (WIDTH, HEIGHT)):
        raise ValueError("Expected native 1920x1080 PNG")
    return {"name": path.name, "sha256": digest(path), "bytes": path.stat().st_size}


def validate_pose(frame, pose):
    # Compare geometry directly to the pure authored route. The Blender
    # Euler rotation is additionally preserved (not recomputed in host Python).
    expected = scenic.scenic_pose(frame)
    def near(a, b):
        return type(a) in (int, float) and math.isfinite(a) and abs(a - b) < 2e-5
    if pose.get("waterfall_color") != scenic.waterfall_color_state(frame,expected.water_seconds):
        raise ValueError("Actual waterfall color/phase differs from source-clock plan")
    position = pose.get("position_m", [])
    euler = pose.get("euler_rad", [])
    if (len(position) != 3 or not all(near(a, b) for a, b in zip(position, expected.position))
            or pose.get("eye_height_m") != scenic.EYE_HEIGHT_M or pose.get("lens_mm") != 32.0
            or not near(pose.get("water_clock_seconds"), expected.water_seconds)
            or not near(pose.get("route_y_m"), expected.scene_y)
            or len(euler) != 3 or any(type(v) not in (int, float) or not math.isfinite(v) for v in euler)):
        raise ValueError("Actual Blender pose differs from authored source frame")
    # Blender camera looks down local -Z; XYZ Euler rotation sends that
    # axis to the rail's authored world-space look direction.
    x, y, z = euler
    axis = (-math.sin(y) * math.cos(x) * math.cos(z) - math.sin(x) * math.sin(z),
            -math.sin(y) * math.cos(x) * math.sin(z) + math.sin(x) * math.cos(z),
            -math.cos(y) * math.cos(x))
    direction = tuple(b - a for a, b in zip(expected.position, expected.target))
    length = math.sqrt(sum(v * v for v in direction))
    if sum(a * b / length for a, b in zip(axis, direction)) < 1.0 - 2e-7:
        raise ValueError("Actual Blender orientation differs from authored source frame")


def frame_receipt(job, index, pose, record):
    source = job["frames"][index]
    validate_pose(source, pose)
    if record.get("name") != f"frame-{index:06d}.png":
        raise ValueError("Frame file name mismatch")
    return {"schema_version": 1, "job_sha256": job["job_sha256"],
            "source_manifest_sha256": job["source_manifest_sha256"],
            "plan_sha256": job["plan_sha256"], "frame": index,
            "source": source, "pose": pose, "file": record}
