# SPDX-License-Identifier: Apache-2.0
"""Exact authored proof timelines and local renderer identity for M2."""
from __future__ import annotations
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from ocf_video.practice import evaluate, validate
from ocf_video.ocf_energy_ball import lesson_pose, LessonChoices, BallChoices
from ocf_video.appearance import AppearanceSpec, AppearanceSelection
from ocf_video.rebal_visual import RebalChoices, rebal_pose, rebal_path_point

WIDTH, HEIGHT, FPS, SAMPLE_RATE = 1920, 1080, 24, 48000
BLENDER_SHA = "c5907a884f93fb077567b5fc68e6cc62d9fdc5f9e44641331c033ec17e986f17"
GPU_BACKEND, GPU_DEVICE = "VULKAN", "10de/2520/0"
VULKAN_ICD = Path("/usr/share/vulkan/icd.d/nvidia_icd.json")
VULKAN_ICD_SHA = "c3d16065778dfd50812b3d51c15dfc8f8387c74260e621cdeb7ab8d148470b99"
MAX_OUTPUT_BYTES = 2_000_000_000
SOURCES = ("renderers/blender/guided_plan.py","renderers/blender/guided_probe.py","renderers/blender/guided_render.py",
 "renderers/blender/guided_energy_scene.py","renderers/blender/custom_box_scene.py","renderers/blender/directed_rebal_scene.py","renderers/blender/practice_scenes.py",
 "src/ocf_video/ocf_energy_ball.py","src/ocf_video/rebal_visual.py","src/ocf_video/appearance.py","src/ocf_video/practice.py","src/ocf_video/__init__.py","src/ocf_video/providers/ffmpeg.py")
COMPONENTS=("canonical-ball","custom-box","directed-rebal")
BOXES=("custom-box",)
def selection(component,style=None):
    if component=="canonical-ball":
        return AppearanceSelection("heart-ball",AppearanceSpec("energy","surrounding-sphere","soft-light","soft-flow",(.28,.70,.64),1,.5,.9))
    if component=="custom-box":
        return AppearanceSelection("selected-box",AppearanceSpec("box","classic-chest","wood","wood-grain",(.31,.145,.058),1,.58,.75))
    if component=="directed-rebal":
        return AppearanceSelection("rebal-field",AppearanceSpec("energy","abstract-field","translucent","soft-flow",None,1,.5,.70))
    raise ValueError("unknown proof")
def rebal_choices():
    return RebalChoices("healing",selection("directed-rebal").spec,"right-to-left",1,12000,1,True)
def authored(component,style=None):
    if style is not None: raise ValueError("Fixed reviewed appearance")
    params={"style":None,"selection":selection(component).to_dict(),"appearance_sha256":selection(component).fingerprint}
    if component=="canonical-ball":
        events=[{"id":k,"duration_ms":d} for k,d in [("detailed",1000),("healing-2",3500),("healing-4",3500),("healing-start",2000)]]
        return params,events,10000,{"seed":0,"forming":3,"surround":5,"rotating":8,"retained":9},{"guided":(0,10)}
    if component=="custom-box":
        events=[dict(id=n,at_ms=i*2500,duration_ms=2500,action=n,parameters={}) for i,n in enumerate(("open","place","close","settle"))]
        return params,events,10000,{"closed":0,"open":3,"placed":5,"retained":9},{"guided":(0,10)}
    return params,[],12000,{"crown":0,"down":4,"feet":9,"return":11},{"guided":(0,10)}
def digest(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file(): raise ValueError("Expected regular non-symlink file")
    h=hashlib.sha256()
    with path.open("rb") as stream:
        while chunk:=stream.read(1024*1024): h.update(chunk)
    return h.hexdigest()

def json_bytes(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def json_digest(obj): return hashlib.sha256(json_bytes(obj)).hexdigest()

def source_manifest(root):
    root=Path(root).resolve(strict=True)
    result={}
    for rel in SOURCES:
        p=root/rel
        if p.resolve(strict=True)!=p: raise ValueError("Source path symlink or escape")
        result[rel]=digest(p)
    return result

def frame_at(component, params, actions, duration_ms, index, reduced_motion):
    if type(index) is not int or not 0 <= index < duration_ms*FPS//1000: raise ValueError("Frame outside exact timeline")
    if type(reduced_motion) is not bool: raise ValueError("Explicit motion boolean required")
    t=Fraction(index*1000,FPS)
    if component=="canonical-ball":
        choices=LessonChoices(healing=BallChoices(1,"transparent",None,2.0),initial_appearance="transparent")
        origin=0.; start=0
        for ev in actions:
            duration=ev["duration_ms"]
            if t<start+duration:
                pose=lesson_pose(ev["id"],(t-start)/duration,choices,reduced_motion=reduced_motion,visual_stage_duration_ms=duration,rotation_origin_turns=origin); break
            origin=lesson_pose(ev["id"],1,choices,reduced_motion=reduced_motion,visual_stage_duration_ms=duration,rotation_origin_turns=origin)["rotation_phase_turns"]; start+=duration
    elif component=="custom-box":
        pose=evaluate("transmutation_box",{"style":"wood"},actions,t,reduced_motion=reduced_motion)
    else: pose=rebal_pose(t,rebal_choices(),reduced_motion=reduced_motion)
    return {"source_frame":index,"source_time_ms":{"numerator":t.numerator,"denominator":t.denominator},
            "source_sample":index*(SAMPLE_RATE//FPS),"state":pose,"component":component,
            "appearance_sha256":params["appearance_sha256"],"object_id":params["selection"]["object_id"],
            "timing_scope":"compact silent illustrative proof; not measured narration or full lesson"}

def make_plan(component, kind, selections, *, style=None, reduced_motion=False):
    if type(reduced_motion) is not bool: raise ValueError("Explicit motion boolean required")
    if type(selections) is not list or not selections or any(type(s) is not str for s in selections) or len(set(selections))!=len(selections):
        raise ValueError("Choose distinct allowlisted proof selections")
    params, actions, duration, stills, clips=authored(component,style)
    if kind=="stills" and all(s in stills for s in selections):
        indices=[stills[s]*FPS for s in selections]
    elif kind=="clip" and len(selections)==1 and selections[0] in clips:
        start, span=clips[selections[0]]
        indices=list(range(start*FPS,(start+span)*FPS))
    else: raise ValueError("Unknown or invalid proof selection")
    return {"schema_version":1,"component":component,"kind":kind,"selections":selections,
            "parameters":params,"events":actions,"source_duration_ms":duration,
            "clock":{"fps":FPS,"sample_rate":SAMPLE_RATE,"total_source_frames":duration*FPS//1000,
                     "total_source_samples":duration*SAMPLE_RATE//1000},
            "dimensions":[WIDTH,HEIGHT],"reduced_motion":reduced_motion,"audio":False,
            "encoded_color":"BT.709 limited",
            "frames":[frame_at(component,params,actions,duration,i,reduced_motion) for i in indices]}

def validate_plan(plan):
    if not isinstance(plan,dict): raise ValueError("Invalid plan")
    expected=make_plan(plan.get("component"),plan.get("kind"),plan.get("selections"),
                       style=plan.get("parameters",{}).get("style"),reduced_motion=plan.get("reduced_motion"))
    if json_bytes(plan)!=json_bytes(expected): raise ValueError("Plan differs from authored exact source")
    return expected

def make_job(root,plan,*,blender,output,engine,samples):
    validate_plan(plan)
    if engine!="eevee" or type(samples) is not int or not 1<=samples<=64: raise ValueError("Choose admitted EEVEE samples 1–64")
    def exact(p,exists):
        p=Path(p).absolute()
        if p.is_symlink() or p.resolve(strict=exists)!=p: raise ValueError("Expected exact non-symlink path")
        return p
    blender=exact(blender,True); out=exact(output,False)
    if digest(blender)!=BLENDER_SHA or digest(VULKAN_ICD)!=VULKAN_ICD_SHA: raise ValueError("Admitted Blender or local NVIDIA Vulkan ICD differs")
    src=source_manifest(root)
    job={"schema_version":1,"width":WIDTH,"height":HEIGHT,"fps":FPS,"frames":plan["frames"],
         "engine":engine,"samples":samples,"output_root":str(out),"max_output_bytes":MAX_OUTPUT_BYTES,
         "blender_path":str(blender),"blender_sha256":BLENDER_SHA,"gpu_backend":GPU_BACKEND,
         "gpu_device":GPU_DEVICE,"nvidia_icd_sha256":VULKAN_ICD_SHA,"source_manifest":src,
         "source_manifest_sha256":json_digest(src),"plan":plan,"plan_sha256":json_digest(plan)}
    job["job_sha256"]=json_digest(job)
    return job

def validate_job(root,job):
    if not isinstance(job,dict): raise ValueError("Invalid job")
    wanted=make_job(root,job.get("plan"),blender=job.get("blender_path"),output=job.get("output_root"),
                    engine=job.get("engine"),samples=job.get("samples"))
    if json_bytes(job)!=json_bytes(wanted): raise ValueError("Exact source or job identity changed")
    return wanted

def png_record(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file(): raise ValueError("Unsafe PNG")
    with path.open("rb") as s: header=s.read(24)
    if len(header)!=24 or header[:8]!=b"\x89PNG\r\n\x1a\n" or header[12:16]!=b"IHDR" or struct.unpack(">II",header[16:24])!=(WIDTH,HEIGHT):
        raise ValueError("Expected native 1080p PNG")
    return {"name":path.name,"sha256":digest(path),"bytes":path.stat().st_size}

def validate_pose(frame,pose):
    """Exact fixed compact-proof geometry; fail closed on missing pose vectors.

    Historical reviewed proof source remains in ancestor commits. This guard
    changes the new job source identity; never resume a historical job with it.
    """
    s=frame["state"]; c=frame["component"]
    def near(a,b): return type(a) in (int,float) and math.isfinite(a) and abs(a-b)<3e-5
    def vector(actual,expected):
        return isinstance(actual,(list,tuple)) and len(actual)==len(expected) and all(near(a,b) for a,b in zip(actual,expected))
    if not isinstance(pose,dict) or pose.get("object_id")!=frame["object_id"] or pose.get("appearance_sha256")!=frame["appearance_sha256"]:
        raise ValueError("Native selection identity differs")
    camera_specs={"canonical-ball":((3.1,-8.2,4.8),(0,0,1.30),39),
                  "custom-box":((4.8,-7.8,6.2),(0,0,1.65),32),
                  "directed-rebal":((0,-9.2,4.7),(0,0,1.30),39)}
    if c not in camera_specs: raise ValueError("Unknown native proof component")
    position,target,lens=camera_specs[c]
    direction=tuple(b-a for a,b in zip(position,target)); length=math.sqrt(sum(x*x for x in direction))
    camera=pose.get("camera")
    if (not isinstance(camera,dict) or not vector(camera.get("position"),position)
            or not vector(camera.get("direction"),tuple(x/length for x in direction)) or not near(camera.get("lens"),lens)):
        raise ValueError("Native fixed proof camera differs")
    if c=="canonical-ball":
        r=s["radius_personal"]; t=min(1,max(0,(r-.08)/.92)); t=t*t*(3-2*t)
        color=s.get("color_rgb") or selection(c).spec.color_rgb
        gain=t*min(1.3,max(.30,1/max(r,.77)))*(.37 if s["appearance"]=="transparent" else 1.0)
        if (not near(pose.get("shell_radius"),r*1.5) or not near(pose.get("shell_rotation_z"),math.tau*(s["rotation_phase_turns"]%1))
                or type(pose.get("shell_visible")) is not bool or pose["shell_visible"]!=(r>.08)
                or pose.get("seed_visible") is not True or not vector(pose.get("shell_center"),(0,-.28+.28*t,1.56-.26*t))
                or not vector(pose.get("heart_center"),(0,-.28,1.56)) or not near(pose.get("seed_radius"),min(1,r/.08)*(.108-.064*t))
                or not vector(pose.get("shell_color"),(*color,1)) or not near(pose.get("shell_visibility_gain"),gain)):
            raise ValueError("Native sphere pose differs")
    elif c=="custom-box":
        count=s["items_placed"]; progress=s["item_travel"]; i=min(count,11); width=3.30-2*.18; depth=2.16-2*.18
        start=(-3.30*.78,-2.16*.25,2.12); target=(-width*.36+(i%4)*width*.24,depth*.30-(i//4)*depth*.28,.865)
        moving=tuple(a+(b-a)*progress for a,b in zip(start,target)); moving=(*moving[:2],moving[2]+.85*math.sin(math.pi*progress))
        if (not near(pose.get("lid_rotation_x"),-1.70*s["lid_open"]) or type(pose.get("visible_items")) is not int or pose["visible_items"]!=count
                or type(pose.get("moving_visible")) is not bool or pose["moving_visible"]!=(s["stage"]=="place" and s["phase"]=="active")
                or not vector(pose.get("moving_xyz"),moving) or not vector(pose.get("dimensions"),(3.30,2.16,.18,.20))
                or pose.get("body_material")!="Selected original box surface"):
            raise ValueError("Native box pose differs")
    else:
        markers=pose.get("markers")
        if (pose.get("direction")!=s["direction"] or not near(pose.get("flow_phase"),s["flow_phase"])
                or not isinstance(markers,(list,tuple)) or len(markers)!=3):
            raise ValueError("Native direction/phase or marker count differs")
        for i,p in enumerate(markers):
            q=rebal_path_point((s["flow_phase"]+i/3)%1,rebal_choices()); a=math.tau*i/3
            expect=(1.2*(math.cos(a)*q["x"]+math.sin(a)*q["y"]),-1.2*(-math.sin(a)*q["x"]+math.cos(a)*q["y"]),1.30+1.12*q["z"])
            if not vector(p,expect): raise ValueError("Native REBAL marker differs")
def frame_receipt(job,index,pose,record):
    frame=job["frames"][index]; validate_pose(frame,pose)
    if record.get("name")!=f"frame-{index:06d}.png": raise ValueError("Frame filename differs")
    return {"schema_version":1,"job_sha256":job["job_sha256"],"source_manifest_sha256":job["source_manifest_sha256"],
            "plan_sha256":job["plan_sha256"],"frame":index,"source":frame,"pose":pose,"file":record}
