# SPDX-License-Identifier: Apache-2.0
"""Blender-side local renderer for the admitted river/cave proof only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

import bpy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import nature_scene as base
import river_cave_plan as binding
import river_cave_scene as scenic


def render(job_path):
    if bpy.app.version_string != "5.2.6 LTS" or bpy.app.build_hash.decode("ascii") != "7ff2de0bb2c1":
        raise ValueError("Use the previously admitted exact Blender build")
    job_path = Path(job_path)
    if job_path.is_symlink() or not job_path.is_file():
        raise ValueError("Unsafe local job")
    job = binding.validate_job(ROOT, json.loads(job_path.read_text(encoding="utf-8")))
    out = Path(job["output_root"])
    if out.is_symlink() or out.resolve(strict=True) != out or job_path.resolve() != out / "job.json":
        raise ValueError("Job location differs from its actual output directory")
    assets, manifest, expected = base.validate_assets(Path(job["asset_root"]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import gpu
    gpu.init()
    backend, renderer, vendor = (gpu.platform.backend_type_get(), gpu.platform.renderer_get(),
                                 gpu.platform.vendor_get())
    if backend != job["gpu_backend"] or "RTX 3060" not in renderer or "NVIDIA" not in vendor:
        raise ValueError("Unexpected GPU backend or renderer; refusing fallback")
    print("OCF_RIVER_CAVE_GPU", backend, renderer, vendor, flush=True)
    color = job["plan"]["waterfall_color"]
    state = scenic.build_scene(assets, expected, job["seed"],
                               water_color_mode=color["mode"],
                               energy_hue_degrees=color["energy_hue_degrees"])
    camera = base.render_configuration(job)
    textures = set()
    for img in bpy.data.images:
        if img.source == "FILE":
            path = Path(bpy.path.abspath(img.filepath)).resolve(strict=True)
            if path not in expected:
                raise ValueError("Texture after scene construction escaped approved cache")
            textures.add(path.relative_to(assets).as_posix())
    print("OCF_RIVER_CAVE_SCENE_READY", json.dumps(state["instance_counts"]), flush=True)
    receipts = []
    bytes_written = sum(p.stat().st_size for p in out.iterdir()
                        if not p.is_symlink() and p.is_file() and ".png" in p.name)
    for index, frame in enumerate(job["frames"]):
        output = out / f"frame-{index:06d}.png"
        partial = out / f"frame-{index:06d}.partial.png"
        checkpoint = out / f"frame-{index:06d}.receipt.json"
        if any(p.is_symlink() for p in (output, partial, checkpoint)):
            raise ValueError("Unsafe frame checkpoint path")
        pose = scenic.apply_frame(state, camera, frame)
        if output.is_file() and checkpoint.is_file():
            try:
                record = binding.png_record(output)
                wanted = binding.frame_receipt(job, index, pose, record)
                previous = json.loads(checkpoint.read_text(encoding="utf-8"))
                if binding.json_bytes(previous) == binding.json_bytes(wanted):
                    receipts.append(wanted)
                    print("OCF_FRAME_REUSED", index, output.name, flush=True)
                    continue
            except (ValueError, OSError, json.JSONDecodeError):
                pass
        # Retain existing orphaned owned outputs; do not overwrite an
        # incomplete or differently sourced frame or count it as verified.
        for path in (output, partial, checkpoint):
            base.quarantine(path)
        if bytes_written >= job["max_output_bytes"]:
            raise ValueError("Proof output quota reached")
        bpy.context.scene.render.filepath = str(partial)
        bpy.ops.render.render(write_still=True)
        record = binding.png_record(partial)
        if bytes_written + record["bytes"] > job["max_output_bytes"]:
            raise ValueError("Proof output quota exceeded")
        os.replace(partial, output)
        record["name"] = output.name
        receipt = binding.frame_receipt(job, index, pose, record)
        base.atomic_json(checkpoint, receipt)
        receipts.append(receipt)
        bytes_written += record["bytes"]
        print("OCF_FRAME", index, output.name, flush=True)
    # Verify live source identity again before assigning any completion claim.
    binding.validate_job(ROOT, job)
    result = {"schema_version": 1, "job_sha256": job["job_sha256"],
              "source_manifest": job["source_manifest"],
              "source_manifest_sha256": job["source_manifest_sha256"],
              "plan_sha256": job["plan_sha256"], "asset_manifest_sha256": binding.MANIFEST,
              "render_engine": job["engine"], "samples": job["samples"],
              "dimensions": [binding.WIDTH, binding.HEIGHT], "fps": binding.FPS,
              "renderer_version": bpy.app.version_string,
              "renderer_build": bpy.app.build_hash.decode("ascii"),
              "blender_sha256": job["blender_sha256"], "seed": job["seed"],
              "gpu_backend": backend, "gpu_device": job["gpu_device"],
              "gpu_renderer": renderer, "gpu_vendor": vendor,
              "nvidia_icd_sha256": job["nvidia_icd_sha256"],
              "used_texture_paths": sorted(textures),
              "imported_mesh_inventory": state["inventory"],
              "instance_counts": state["instance_counts"],
              "credits": {name: manifest["assets"][name] for name in base.USED_ASSETS},
              "frames": receipts, "audio": False, "waterfall_color": color}
    base.atomic_json(out / "scene-receipt.json", result)


if __name__ == "__main__":
    if "--" not in sys.argv or len(sys.argv[sys.argv.index("--") + 1:]) != 1:
        raise ValueError("Pass only the verified local job path")
    render(Path(sys.argv[sys.argv.index("--") + 1]))
