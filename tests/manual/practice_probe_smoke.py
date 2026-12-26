"""Geometry-only actual Blender probe check, no render or GPU init."""
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"renderers/blender"))
import practice_plan as binding
from practice_render import build,pose_at

for component in binding.COMPONENTS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    params, actions, length, stills, clips=binding.authored(component)
    plan=binding.make_plan(component,"stills",list(stills))
    objects=build({"plan":plan,"samples":16})
    first=pose_at(objects,plan["frames"][0])
    for frame in plan["frames"]:
        pose=pose_at(objects,frame)
        if objects["kind"]=="box":
            names=[objects["moving"]] if pose["moving_visible"] else []
            names.extend([o for o in bpy.data.objects if o.name.startswith(("lid panel","side wall","end wall"))])
        else:
            names=[o for o,_ in objects["loops"]]
        bpy.context.view_layer.update()
        for o in names:
            coords=[world_to_camera_view(bpy.context.scene,objects["camera"],o.matrix_world@Vector(v)) for v in o.bound_box]
            if min(v.x for v in coords)<0 or max(v.x for v in coords)>1 or min(v.y for v in coords)<0 or max(v.y for v in coords)>1:
                raise AssertionError(("FRAMING",component,frame["state"]["stage"],o.name))
    # Additional every quarter-second sample for motion extrema.
    for i in range(0,plan["clock"]["total_source_frames"],6):
        frame=binding.frame_at(component,params,actions,length,i,False)
        pose=pose_at(objects,frame)
        active=[objects["moving"]] if objects["kind"]=="box" and pose["moving_visible"] else []
        active += ([o for o in bpy.data.objects if o.name.startswith(("lid panel","side wall","end wall"))] if objects["kind"]=="box" else [o for o,_ in objects["loops"]])
        for o in active:
            vertices=[world_to_camera_view(bpy.context.scene,objects["camera"],o.matrix_world@Vector(v)) for v in o.bound_box]
            assert all(.01<=v.x<=.99 and .01<=v.y<=.99 and v.z>0 for v in vertices),(component,i,o.name)
    assert pose_at(objects,plan["frames"][0])==first
    reduced=binding.make_plan(component,"stills",list(stills),reduced_motion=True)
    for frame in reduced["frames"]: pose_at(objects,frame)
    print("M2_GEOMETRY_PASS",component,len(plan["frames"]),flush=True)
print("M2_PROBE_SMOKE_PASS zero renders")
