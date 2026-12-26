# SPDX-License-Identifier: Apache-2.0
"""CPU-only actual scene visibility check for a future uncut user-facing walk."""
from pathlib import Path
import json
import math
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"renderers/blender"))
import nature_scene as base
import river_cave_scene as scenic
import river_cave_plan as plan

def main():
    assets, _, expected = base.validate_assets(Path(sys.argv[sys.argv.index("--")+1]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.resolution_x=1920
    scene.render.resolution_y=1080
    scene.render.resolution_percentage=100
    scene.render.threads_mode="FIXED"
    scene.render.threads=2
    state=scenic.build_scene(assets,expected,9821,water_color_mode="rainbow")
    camera=bpy.data.objects.new("Journey admission camera",bpy.data.cameras.new("Journey admission camera"))
    scene.collection.objects.link(camera)
    camera.data.lens=32
    scene.camera=camera
    samples=[]
    for t in (199,220,240,250,259,264,270,282,283,286,300):
        frame=plan.frame_at(t*24,False,"rainbow")
        p=scenic.scenic_pose(frame)
        scenic.apply_frame(state,camera,frame)
        bpy.context.view_layer.update()
        graph=bpy.context.evaluated_depsgraph_get()
        origin=Vector(p.position)
        # True animated mesh surface points across the curtain, at multiple
        # elevations: require both in frame and first intersection water.
        seen=[]
        for u in (.25,.5,.75):
            for v in (.55,.65,.75):
                point=Vector(scenic.waterfall_point(u,v,t))
                screen=world_to_camera_view(scene,camera,point)
                if screen.z<=0 or not (0<=screen.x<=1 and 0<=screen.y<=1):
                    continue
                direction=point-origin
                ok,position,_,_,obj,_=scene.ray_cast(graph,origin,direction.normalized(),distance=direction.length+.20)
                if ok and obj==state["waterfall"]:
                    seen.append([u,v,round(screen.x,3),round(screen.y,3)])
        samples.append({"seconds":t,"source_frame":t*24,"position_m":list(p.position),
                        "screen_visible_water_samples":seen})
    print("OCF_JOURNEY_VISIBILITY "+json.dumps(samples,sort_keys=True),flush=True)
    # The front and side/back views are both demonstrably framed and
    # unobstructed; the last selected anchor is physically inside the cave.
    assert all(samples[i]["screen_visible_water_samples"] for i in (0,1,2,3,4,5)),samples
    assert samples[-1]["position_m"][1]>scenic.CAVE_START+3
    assert not samples[-1]["screen_visible_water_samples"]

if __name__=="__main__":
    main()
