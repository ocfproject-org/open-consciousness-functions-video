"""Actual Blender geometry-only verification; fixtures are NOT measured cue times."""
from pathlib import Path
import sys
import math
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"renderers/blender"))
from guided_energy_scene import *

def pose(phase,radius,turns=0,appearance="visible",color=(.18,.63,.54)):
    return {"phase":phase,"radius_personal":radius,"rotation_phase_turns":turns,
            "appearance":appearance,"color_rgb":color}

def near(a,b): return abs(a-b)<1e-5

for style in ("silhouette","abstract"):
    for maximum in (1.,1.4,2.0):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene=build_guided_energy(style,maximum)
        apply_guided_pose(scene,pose("heart-seed",.08))
        initial=actual_pose(scene)
        assert all(near(a,b) for a,b in zip(initial["heart_center"],HEART_CENTER)) and initial["seed_visible"] and not initial["shell_visible"]
        apply_guided_pose(scene,pose("forming",.5))
        middle=actual_pose(scene)
        assert middle["shell_visible"] and middle["shell_radius"]<PERSONAL_RADIUS
        assert middle["shell_visibility_gain"]>0
        apply_guided_pose(scene,pose("established",1,.25))
        full=actual_pose(scene)
        assert all(near(a,b) for a,b in zip(full["shell_center"],PERSON_CENTER))
        assert near(full["shell_radius"],PERSONAL_RADIUS) and near(full["shell_rotation_z"],math.pi/2)
        bpy.context.view_layer.update()
        subject=bpy.data.objects.get('Continuous original seated sculpture') or bpy.data.objects.get('optional center shape')
        farthest=max((subject.matrix_world@v.co-Vector(PERSON_CENTER)).length for v in subject.data.vertices)
        assert farthest < PERSONAL_RADIUS,(style,farthest)
        apply_guided_pose(scene,pose("established",maximum,.75))
        bpy.context.view_layer.update()
        shell=scene["shell"]; camera=scene["camera"]
        # actual sphere vertices, not bounding cube corners
        for vert in shell.data.vertices:
            pos=world_to_camera_view(bpy.context.scene,camera,shell.matrix_world@vert.co)
            assert .005<pos.x<.995 and .005<pos.y<.995 and pos.z>0,(style,maximum,list(pos))
        assert shell.location.z-shell.scale.z>scene["floor"].location.z+.08
        retained=actual_pose(scene)
        apply_guided_pose(scene,pose("established",maximum,.75,"transparent"))
        assert actual_pose(scene)["shell_visibility_gain"]<retained["shell_visibility_gain"]
        apply_guided_pose(scene,pose("established",maximum,.75,"none"))
        hidden=actual_pose(scene)
        assert not hidden["shell_visible"] and not hidden["seed_visible"] and near(hidden["shell_radius"],retained["shell_radius"])
        apply_guided_pose(scene,pose("withdrawing",.5,1.25))
        inward=actual_pose(scene); assert inward["shell_radius"]<full["shell_radius"]
        apply_guided_pose(scene,pose("withdrawn",0,1.25))
        end=actual_pose(scene); assert not end["shell_visible"] and not end["seed_visible"]
        apply_guided_pose(scene,pose("established",1,.25))
        assert actual_pose(scene)==full
        apply_guided_pose(scene,pose("established",1,None))
        assert near(actual_pose(scene)["shell_rotation_z"],0)
        assert not any(im.source=='FILE' for im in bpy.data.images)
        print("GUIDED_ENERGY_GEOMETRY_PASS",style,maximum,round(farthest,4),flush=True)
print("GUIDED_ENERGY_SMOKE_PASS zero renders")
