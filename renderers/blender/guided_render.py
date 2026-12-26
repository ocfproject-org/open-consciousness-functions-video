# SPDX-License-Identifier: Apache-2.0
"""Blender-side M2 proof. Entry point requires an exact local job."""
from __future__ import annotations
import json
import os
from pathlib import Path
import sys
import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
import guided_plan as binding
import guided_energy_scene as energy
import custom_box_scene as box
import directed_rebal_scene as rebal

def atomic_json(path,obj):
    partial=path.with_name(path.name+".partial")
    if path.is_symlink() or partial.is_symlink(): raise ValueError("Unsafe receipt path")
    with partial.open("wb") as stream:
        stream.write(binding.json_bytes(obj)+b"\n")
        stream.flush(); os.fsync(stream.fileno())
    os.replace(partial,path)

def quarantine(path):
    if path.is_symlink(): raise ValueError("Unsafe checkpoint path")
    if path.exists():
        for i in range(1000):
            dest=path.with_name(f"{path.name}.orphan-{i}")
            if not dest.exists() and not dest.is_symlink():
                path.rename(dest); return
        raise ValueError("Too many checkpoint orphans")

def build(job):
    p=job["plan"]; component=p["component"]; selection=binding.selection(component)
    if component=="canonical-ball": objects=energy.build_guided_energy("silhouette",1,selection)
    elif component=="custom-box": objects=box.build_selected_box(selection)
    else: objects=rebal.build_directed_rebal(selection,binding.rebal_choices())
    objects["component"]=component
    scene=bpy.context.scene
    scene.render.engine="BLENDER_EEVEE"
    scene.render.resolution_x=binding.WIDTH; scene.render.resolution_y=binding.HEIGHT
    scene.render.resolution_percentage=100; scene.render.fps=binding.FPS
    scene.render.image_settings.file_format="PNG"; scene.render.image_settings.color_mode="RGB"
    scene.render.image_settings.color_depth="8"; scene.render.film_transparent=False
    scene.view_settings.view_transform="AgX"; scene.view_settings.look="AgX - Medium High Contrast"
    scene.view_settings.exposure=0.0
    scene.eevee.taa_render_samples=job["samples"]
    scene.eevee.use_shadows=True
    scene.eevee.use_raytracing=True
    scene.eevee.ray_tracing_method="SCREEN"
    return objects

def pose_at(objects,frame):
    state=frame["state"]; component=objects["component"]; selection=binding.selection(component)
    if component=="canonical-ball":
        energy.apply_guided_pose(objects,state); pose=energy.actual_pose(objects)
        pose.update(object_id=objects["shell"]["ocf_object_id"],appearance_sha256=objects["shell"]["ocf_appearance_sha256"])
    elif component=="custom-box":
        box.apply_selected_box(objects,state,selection); pose=box.actual_pose(objects)
    else:
        from fractions import Fraction
        t=frame["source_time_ms"]; actual=rebal.apply_directed_rebal(objects,Fraction(t["numerator"],t["denominator"]),state["reduced_motion"])
        pose=dict(object_id=objects["markers"][0]["ocf_object_id"],appearance_sha256=objects["markers"][0]["ocf_appearance_sha256"],direction=actual["direction"],flow_phase=actual["flow_phase"],markers=[list(o.location) for o in objects["markers"]])
    bpy.context.view_layer.update()
    c=objects["camera"]; pose["camera"]={"position":list(c.location),"lens":float(c.data.lens),"direction":list(c.matrix_world.to_quaternion()@Vector((0,0,-1)))}
    binding.validate_pose(frame,pose)
    return pose

def render(job_path):
    if bpy.app.version_string!="5.2.6 LTS" or bpy.app.build_hash.decode("ascii")!="7ff2de0bb2c1":
        raise ValueError("Use exact approved Blender build")
    job_path=Path(job_path)
    if job_path.is_symlink() or not job_path.is_file(): raise ValueError("Unsafe job")
    job=binding.validate_job(ROOT,json.loads(job_path.read_text("utf-8")))
    out=Path(job["output_root"])
    if out.is_symlink() or out.resolve(strict=True)!=out or job_path.resolve()!=out/"job.json": raise ValueError("Unexpected job/output location")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import gpu
    gpu.init()
    backend,renderer,vendor=gpu.platform.backend_type_get(),gpu.platform.renderer_get(),gpu.platform.vendor_get()
    if backend!=job["gpu_backend"] or "RTX 3060" not in renderer or "NVIDIA" not in vendor:
        raise ValueError("Refusing fallback or nonauthorized GPU")
    print("OCF_PRACTICE_GPU",backend,renderer,vendor,flush=True)
    objects=build(job)
    if any(i.source=="FILE" for i in bpy.data.images): raise ValueError("Unexpected external image asset")
    receipts=[]
    bytes_written=sum(p.stat().st_size for p in out.iterdir() if not p.is_symlink() and p.is_file() and ".png" in p.name)
    for index,frame in enumerate(job["frames"]):
        png=out/f"frame-{index:06d}.png"; part=out/f"frame-{index:06d}.partial.png"; check=out/f"frame-{index:06d}.receipt.json"
        if any(p.is_symlink() for p in (png,part,check)): raise ValueError("Unsafe checkpoint")
        pose=pose_at(objects,frame)
        if png.is_file() and check.is_file():
            try:
                wanted=binding.frame_receipt(job,index,pose,binding.png_record(png))
                if binding.json_bytes(json.loads(check.read_text("utf-8")))==binding.json_bytes(wanted):
                    receipts.append(wanted); print("OCF_FRAME_REUSED",index,flush=True); continue
            except (ValueError,OSError,json.JSONDecodeError):
                pass
        for path in (png,part,check): quarantine(path)
        if bytes_written>=job["max_output_bytes"]: raise ValueError("Proof exceeded quota")
        bpy.context.scene.render.filepath=str(part)
        bpy.ops.render.render(write_still=True)
        record=binding.png_record(part)
        if bytes_written+record["bytes"]>job["max_output_bytes"]: raise ValueError("Proof exceeded quota")
        os.replace(part,png); record["name"]=png.name
        receipt=binding.frame_receipt(job,index,pose,record)
        atomic_json(check,receipt); receipts.append(receipt); bytes_written+=record["bytes"]
        print("OCF_FRAME",index,flush=True)
    binding.validate_job(ROOT,job)
    result={"schema_version":1,"job_sha256":job["job_sha256"],
            "source_manifest":job["source_manifest"],"source_manifest_sha256":job["source_manifest_sha256"],
            "plan_sha256":job["plan_sha256"],"render_engine":job["engine"],"samples":job["samples"],
            "dimensions":[binding.WIDTH,binding.HEIGHT],"fps":binding.FPS,
            "renderer_version":bpy.app.version_string,"renderer_build":bpy.app.build_hash.decode("ascii"),
            "blender_sha256":job["blender_sha256"],"gpu_backend":backend,"gpu_device":job["gpu_device"],
            "gpu_renderer":renderer,"gpu_vendor":vendor,"nvidia_icd_sha256":job["nvidia_icd_sha256"],
            "used_external_assets":[],"frames":receipts,"audio":False}
    atomic_json(out/"scene-receipt.json",result)

if __name__=="__main__":
    if "--" not in sys.argv or len(sys.argv[sys.argv.index("--")+1:])!=1: raise ValueError("Pass only exact local job path")
    render(sys.argv[sys.argv.index("--")+1])
