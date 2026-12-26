"""CPU-only actual Blender construction, exact frozen canonical source on sys.path."""
import sys, os, math
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'renderers/blender'),os.environ['OCF_CANONICAL_SRC']]
from ocf_video.appearance import AppearanceSpec,AppearanceSelection
from ocf_video.ocf_energy_ball import LESSON,LessonChoices,BallChoices,lesson_pose
from ocf_video.practice import evaluate
from ocf_video.rebal_visual import RebalChoices
import guided_energy_scene as energy
import custom_box_scene as box
import directed_rebal_scene as rebal
from bpy_extras.object_utils import world_to_camera_view
def near(a,b): return abs(a-b)<1e-5
def framed(o,camera):
    bpy.context.view_layer.update()
    for v in o.data.vertices:
        p=world_to_camera_view(bpy.context.scene,camera,o.matrix_world@v.co)
        assert .002<p.x<.998 and .002<p.y<.998 and p.z>0,(o.name,list(p))
for maximum in (1,2,4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    select=AppearanceSelection('heart-sphere',AppearanceSpec('energy','surrounding-sphere','soft-light','soft-flow',(.22,.4,.7),.8,.4,.5))
    obj=energy.build_guided_energy('silhouette',maximum,select)
    ch=LessonChoices(healing=BallChoices(maximum,'visible',(.5,.3,.7)))
    first=lesson_pose('detailed',0,ch)
    energy.apply_guided_pose(obj,first)
    assert energy.actual_pose(obj)['seed_visible'] and not energy.actual_pose(obj)['shell_visible']
    for step in LESSON:
        for p in (0,.2,.7,1):
            state=lesson_pose(step.id,p,ch,visual_stage_duration_ms=10000)
            energy.apply_guided_pose(obj,state)
    final=energy.actual_pose(obj); assert final['shell_visible'] and near(final['shell_radius'],1.5*maximum)
    framed(obj['shell'],obj['camera'])
    for p in (.2,.7):
        state=lesson_pose('healing-2',p,ch,reduced_motion=True)
        energy.apply_guided_pose(obj,state)
        if p==.2: static=energy.actual_pose(obj)
        else: assert energy.actual_pose(obj)==static
    for p in (0,.5,1):
        state=lesson_pose('withdrawal',p,LessonChoices(healing=ch.healing,withdraw_between=True))
        energy.apply_guided_pose(obj,state)
    assert not energy.actual_pose(obj)['shell_visible'] and not energy.actual_pose(obj)['seed_visible']
    print("CANONICAL_NATIVE_PASS",maximum,flush=True)
events=[dict(id=s,at_ms=i*2000,duration_ms=2000,action=s,parameters={}) for i,s in enumerate(['open','place','close','settle'])]
for style,material,texture in (('classic-chest','wood','wood-grain'),('simple-box','metal','brushed'),('stone-coffer','stone','stone-grain'),('simple-box','neutral','matte'),('classic-chest','wood','smooth')):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    selection=AppearanceSelection('selected-box',AppearanceSpec('box',style,material,texture,(.45,.31,.12),1,.7,.8))
    obj=box.build_selected_box(selection); pointer=obj['lid'].as_pointer()
    def apply(t,reduced=False):
        state=evaluate('transmutation_box',{'style':'wood'},events,t,reduced_motion=reduced)
        box.apply_selected_box(obj,state,selection); return box.actual_pose(obj)
    closed=apply(0); assert near(closed['lid_rotation_x'],0)
    opened=apply(2000); assert near(opened['lid_rotation_x'],-1.7)
    moving=apply(3000); assert moving['moving_visible']
    assert apply(4200)['visible_items']==1
    assert near(apply(8000)['lid_rotation_x'],0)
    assert apply(3000)==moving and obj['lid'].as_pointer()==pointer
    assert apply(2200,True)==apply(3600,True)
    try: box.apply_selected_box(obj,evaluate('transmutation_box',{'style':'wood'},events,3000),selection.with_spec(AppearanceSpec('box',style,material,texture,(.1,.3,.1))))
    except ValueError: pass
    else: raise AssertionError('selection mismatch admitted')
    print("SELECTED_BOX_NATIVE_PASS",style,material,texture,flush=True)
for direction,purpose,color in (('right-to-left','protection',None),('left-to-right','healing',None),('right-to-left','neutral',(.1,.5,.3))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    spec=AppearanceSpec('energy','abstract-field','translucent','soft-flow',color,.8,.4,.5)
    selection=AppearanceSelection('rebal-field',spec)
    choice=RebalChoices(purpose,spec,direction)
    obj=rebal.build_directed_rebal(selection,choice)
    state=rebal.apply_directed_rebal(obj,2400)
    assert state['color_rgb']==list(choice.color)
    assert (obj['markers'][0].location-Vector(rebal.xyz(.2,choice))).length<1e-5
    if direction=='right-to-left': assert obj['markers'][0].location.x<0
    else: assert obj['markers'][0].location.x>0
    rebal.apply_directed_rebal(obj,9000,True); static=[tuple(o.location) for o in obj['markers']]
    rebal.apply_directed_rebal(obj,3000,True); assert static==[tuple(o.location) for o in obj['markers']]
    print("DIRECTED_REBAL_NATIVE_PASS",direction,purpose,flush=True)
print("SELECTED_PRACTICE_NATIVE_PASS NO RENDERS")
