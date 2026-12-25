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

WIDTH, HEIGHT, FPS, SAMPLE_RATE = 1920, 1080, 24, 48000
BLENDER_SHA = "c5907a884f93fb077567b5fc68e6cc62d9fdc5f9e44641331c033ec17e986f17"
GPU_BACKEND, GPU_DEVICE = "VULKAN", "10de/2520/0"
VULKAN_ICD = Path("/usr/share/vulkan/icd.d/nvidia_icd.json")
VULKAN_ICD_SHA = "c3d16065778dfd50812b3d51c15dfc8f8387c74260e621cdeb7ab8d148470b99"
MAX_OUTPUT_BYTES = 2_000_000_000
SOURCES = ("renderers/blender/practice_plan.py", "renderers/blender/practice_probe.py",
           "renderers/blender/practice_render.py", "renderers/blender/practice_scenes.py",
           "src/ocf_video/practice.py", "src/ocf_video/__init__.py",
           "src/ocf_video/providers/ffmpeg.py")

BOXES = ("energy_conversion_box", "transmutation_box")
COMPONENTS = (*BOXES, "rebal", "energy_ball")

def events(actions):
    result = []
    at = 0
    for i, (action, seconds) in enumerate(actions):
        dur = seconds * 1000
        result.append(dict(id=f"e{i+1}", at_ms=at, duration_ms=dur, action=action, parameters={}))
        at += dur
    return result

def authored(component, style=None):
    if component not in COMPONENTS:
        raise ValueError("Unknown practice proof component")
    if component in BOXES:
        params = {"style": style or ("wood" if component == BOXES[0] else "stone")}
        actions = events([("open", 3), ("settle", 1), ("place", 3), ("close", 3), ("settle", 2)])
        stills = {"open": 3, "place": 5, "placed": 7, "closed": 11}
        clips = {"complete": (0, 12), "guided": (0, 10), "placement": (2, 8)}
    else:
        params = {"style": style or ("silhouette" if component == "rebal" else "abstract"),
                  "flow_period_ms":12000, "minimum_scale":.2, "maximum_scale":1.1}
        if component == "rebal":
            actions = events([("expand", 4), ("circulate", 8), ("contract", 4), ("settle", 2)])
            stills = {"expand": 2, "expanded": 4, "circulate": 9, "closed": 17}
            clips = {"expansion-flow": (0, 12), "guided": (0, 10), "circulation": (4, 8), "return": (8, 8)}
        else:
            actions = events([("expand",3),("contract",3),("expand",3),("contract",3),("settle",2)])
            stills = {"expand-one":3, "contract-one":6, "expand-two":9, "contract-two":12}
            clips = {"two-expansions":(0,12)}
    validate(component, params, actions)
    duration_ms = actions[-1]["at_ms"]+actions[-1]["duration_ms"]
    return params, actions, duration_ms, stills, clips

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
    return {"source_frame":index,"source_time_ms":{"numerator":t.numerator,"denominator":t.denominator},
            "source_sample":index*(SAMPLE_RATE//FPS),
            "state":evaluate(component,params,actions,t,reduced_motion=reduced_motion)}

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
    s=frame["state"]
    def near(a,b): return type(a) in (int,float) and math.isfinite(a) and abs(a-b)<2e-5
    if pose.get("stage")!=s["stage"] or pose.get("event_id")!=s["event_id"]: raise ValueError("Actual stage differs")
    camera=pose.get("camera",{}); box=s["component"] in BOXES
    loc=(4.6,-6.8,5.8) if box else (3.1,-8.2,4.8)
    if len(camera.get("position",[]))!=3 or not all(near(a,b) for a,b in zip(camera["position"],loc)) or not near(camera.get("lens"),34 if box else (70 if s["component"]=="energy_ball" and s["style"]=="abstract" else 45)):
        raise ValueError("Camera differs from stable authored stage")
    target=(0,0,1.55) if box else (0,0,1.3)
    vector=tuple(b-a for a,b in zip(loc,target)); norm=math.sqrt(sum(v*v for v in vector))
    direction=camera.get("direction",[])
    if len(direction)!=3 or not all(near(a,b/norm) for a,b in zip(direction,vector)):
        raise ValueError("Camera direction differs from stable authored stage")
    if box:
        if not near(pose.get("hinge_x"),-1.7*s["lid_open"]) or pose.get("visible_items")!=s["items_placed"] or pose.get("moving_visible")!=(s["stage"]=="place" and s["phase"]=="active"):
            raise ValueError("Box articulation or item cue differs")
        p=s["item_travel"]; count=s["items_placed"]; tx=-1.13+(count%4)*.75; ty=.52-(count//4)*.5
        expected=(-2.5+(tx+2.5)*p,-.6+(ty+.6)*p,2.05*(1-p)+.865*p+.65*math.sin(math.pi*p))
        if len(pose.get("moving_xyz",[]))!=3 or not all(near(a,b) for a,b in zip(pose["moving_xyz"],expected)):
            raise ValueError("Moving item differs from authored placement")
    else:
        if len(pose.get("scale",[]))!=3 or not all(near(a,s["scale"]) for a in pose["scale"]): raise ValueError("Energy field scale differs")
        dots=pose.get("dots",[]); n=6 if s["component"]=="rebal" else 0
        if len(dots)!=n: raise ValueError("Unexpected circulation witnesses")
        for i,actual in enumerate(dots):
            a=math.pi*i/n; t=math.tau*(s["flow_phase"]+i/n)
            expect=(1.23*math.cos(a)*math.cos(t),1.23*math.sin(a)*math.cos(t),1.16*math.sin(t))
            if len(actual)!=3 or not all(near(a,b) for a,b in zip(actual,expect)): raise ValueError("Circulation witness differs")

def frame_receipt(job,index,pose,record):
    frame=job["frames"][index]; validate_pose(frame,pose)
    if record.get("name")!=f"frame-{index:06d}.png": raise ValueError("Frame filename differs")
    return {"schema_version":1,"job_sha256":job["job_sha256"],"source_manifest_sha256":job["source_manifest_sha256"],
            "plan_sha256":job["plan_sha256"],"frame":index,"source":frame,"pose":pose,"file":record}
