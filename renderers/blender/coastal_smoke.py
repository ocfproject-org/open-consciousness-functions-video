# SPDX-License-Identifier: Apache-2.0
"""Opt-in Blender scene-construction check, intentionally never renders."""
from array import array
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coastal_scene as coast


def frame(ms, distance, reduced=False):
    return {"source_time_ms":{"numerator":ms,"denominator":1},
            "camera_distance_m":distance,"reduced_motion":reduced}


def proof(coastal, camera, value):
    pose=coast.update(coastal,camera,value)
    mesh=coastal["water"].data
    co=array('f',[0.0])*(3*len(mesh.vertices))
    foam=array('f',[0.0])*len(mesh.vertices)
    mesh.vertices.foreach_get("co",co)
    mesh.attributes["ocf_coastal_foam"].data.foreach_get("value",foam)
    return pose, hashlib.sha256(co.tobytes()+foam.tobytes()).hexdigest()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coastal=coast.build(20261225)
    camera=coast.create_camera()
    initial=proof(coastal,camera,frame(0,0.0))
    next_pose=proof(coastal,camera,frame(8250,1.815))
    assert next_pose[0]!=initial[0] and next_pose[1]!=initial[1]
    assert proof(coastal,camera,frame(0,0.0))==initial, "seek reconstructed different state"
    reduced=proof(coastal,camera,frame(0,0.0,True))
    assert proof(coastal,camera,frame(8250,1.815,True))==reduced
    assert reduced[1]==initial[1]
    assert len(bpy.data.images)==0 or not any(i.source=='FILE' for i in bpy.data.images)
    water=coastal["water"].data
    assert water.polygons[0].normal.z>0.5
    assert 15000 < len(water.vertices) < 50000
    assert len(bpy.data.materials)==3
    assert len(bpy.data.lights)==1
    assert camera.data.clip_end==2400
    print("OCF_COASTAL_CONSTRUCTION_ONLY",json.dumps({"renderer":bpy.app.version_string,
            "counts":coastal["counts"],"initial":initial,"walk":next_pose,
            "reduced":reduced,"meshes":len(bpy.data.meshes),"materials":len(bpy.data.materials),
            "rendered_frames":0},sort_keys=True),flush=True)


if __name__=="__main__":
    main()
