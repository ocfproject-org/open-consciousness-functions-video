"""Actual CPU-only Blender construction against exact #7 CenterSequence."""
from pathlib import Path
import math,sys
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT/'renderers/blender')]
from ocf_video.appearance import AppearanceSpec
from ocf_video.symbolic_centers import CenterSequence,CenterSelection,ORDER
from symbolic_center_scene import CenterPresentation,build_symbolic_centers,apply_symbolic_center,actual_pose,conceptual_anchor

def near(a,b): return abs(a-b)<1e-5
def framed(scene,obj):
    bpy.context.view_layer.update()
    for v in obj.data.vertices:
        p=world_to_camera_view(bpy.context.scene,scene['camera'],obj.matrix_world@v.co)
        assert .005<p.x<.995 and .005<p.y<.995 and p.z>0,(obj.name,list(p))
def new(): bpy.ops.wm.read_factory_settings(use_empty=True)
def at(scene,**kw): return actual_pose(scene,apply_symbolic_center(scene,**kw))

for ident in ORDER:
    new()
    sequence=CenterSequence.individual(ident)
    scene=build_symbolic_centers(sequence,CenterPresentation('silhouette',True,False))
    pose=at(scene,index=0)
    assert pose['visible_centers']==[ident] and pose['subject_visible']
    assert all(near(a,b) for a,b in zip(pose['conceptual_anchor'],conceptual_anchor(ident)))
    assert near(pose['display_scale'],.55)
    assert scene['markers'][ident]['ocf_appearance_sha256']==sequence.centers[0].appearance.fingerprint
    framed(scene,scene['markers'][ident])
    camera=scene['camera']; marker=scene['markers'][ident]; ray=marker.location-camera.location
    hit=bpy.context.scene.ray_cast(bpy.context.evaluated_depsgraph_get(),camera.location,ray.normalized(),distance=ray.length+1e-4)
    assert not hit[0] or hit[4].name==marker.name,(ident,hit[4].name if hit[0] else None)
    assert not any(im.source=='FILE' for im in bpy.data.images)
    print('SYMBOLIC_CENTER_INDIVIDUAL_PASS',ident,flush=True)

colors=((.8,.12,.15),(.85,.4,.1),(.8,.65,.12),(.15,.75,.35),(.14,.5,.8),(.4,.3,.75),(.75,.65,.85))
items=[]
for i,ident in enumerate(ORDER):
    material=('neutral','translucent','soft-light')[i%3]; texture=('smooth','soft-flow','subtle-rays')[i%3]
    spec=AppearanceSpec('energy','abstract-field',material,texture,colors[i],0 if ident=='chakra-throat' else .65,.5,.6)
    items.append(CenterSelection.default(ident).with_appearance(spec))
sequence=CenterSequence('progressive',tuple(items),(2000,)*7)
for style in ('silhouette','abstract'):
    for reduced in (False,True):
        new(); scene=build_symbolic_centers(sequence,CenterPresentation(style,True,reduced))
        pointers={k:o.as_pointer() for k,o in scene['markers'].items()}
        previous_z=-100
        for i,ident in enumerate(ORDER):
            start=at(scene,source_ms=i*2000)
            after=at(scene,source_ms=i*2000+1900)
            assert start['center_id']==ident and start['conceptual_anchor'][2]>previous_z
            previous_z=start['conceptual_anchor'][2]
            assert start['appearance_sha256']==items[i].appearance.fingerprint
            assert all(near(a,b) for a,b in zip(start['color_rgb'],colors[i]))
            no_image=ident=='chakra-throat'
            assert start['visible_centers']==([] if no_image else [ident])
            assert start['subject_visible']==(style=='silhouette' and not no_image)
            if reduced or no_image: assert after==start
            else: assert after['display_scale']>start['display_scale']
            assert at(scene,source_ms=i*2000)==start
            assert at(scene,index=i)==start
            framed(scene,scene['markers'][ident])
        assert pointers=={k:o.as_pointer() for k,o in scene['markers'].items()}
        assert not any(im.source=='FILE' for im in bpy.data.images)
        scene['markers'][ORDER[0]]['ocf_appearance_sha256']='invalid'
        try: at(scene,index=0)
        except ValueError: pass
        else: raise AssertionError('native identity mismatch accepted')
        print('SYMBOLIC_CENTER_PROGRESSIVE_PASS',style,'reduced' if reduced else 'animated',flush=True)
print('SYMBOLIC_CENTER_NATIVE_SMOKE_PASS no renders')
