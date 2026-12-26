"""Geometry-only Blender smoke. No GPU render, image, music or hardware."""
import sys
from pathlib import Path
import bpy
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'src'));sys.path.insert(0,str(root/'renderers/blender'))
from ocf_video.practice import evaluate
from practice_scenes import build_box,build_energy,apply_frame

def event(i,at,action): return {'id':f'e{i}','at_ms':at,'duration_ms':4000,'action':action,'parameters':{}}
bpy.ops.wm.read_factory_settings(use_empty=True)
b=build_box('wood'); ev=[event(1,0,'open'),event(2,4000,'place'),event(3,8000,'close')]
for t in (2000,6000,10000,12000,6000):
    apply_frame(b,evaluate('energy_conversion_box',{'style':'wood'},ev,t)); bpy.context.view_layer.update()
    if t==6000: assert not b['moving'].hide_render and abs(b['hinge'].rotation_euler.x+1.70)<1e-5
assert len(b['tokens'])==12 and b['camera']==bpy.context.scene.camera
print('BOX GEOMETRY / SEEK PASS')
p={'style':'silhouette','flow_period_ms':12000,'minimum_scale':.2,'maximum_scale':1.1}; ev=[event(1,0,'expand'),event(2,4000,'circulate'),event(3,8000,'contract')]
bpy.ops.wm.read_factory_settings(use_empty=True)
r=build_energy('silhouette',True)
apply_frame(r,evaluate('rebal',p,ev,6000)); first=tuple(r['dots'][0].location)
apply_frame(r,evaluate('rebal',p,ev,7000)); assert tuple(r['dots'][0].location)!=first
apply_frame(r,evaluate('rebal',p,ev,6000)); assert tuple(r['dots'][0].location)==first
apply_frame(r,evaluate('rebal',p,ev,5000,reduced_motion=True)); x=tuple(r['dots'][0].location)
apply_frame(r,evaluate('rebal',p,ev,7000,reduced_motion=True)); assert tuple(r['dots'][0].location)==x
assert len(r['loops'])==6
bpy.ops.wm.read_factory_settings(use_empty=True)
e=build_energy('abstract',False); ev=[event(1,0,'expand'),event(2,4000,'contract')]
apply_frame(e,evaluate('energy_ball',{**p,'style':'abstract'},ev,4000)); assert abs(e['field'].scale.x-1.1)<1e-5 and not e['dots']
print('REBAL / ENERGY BALL GEOMETRY / SEEK PASS; zero renders')
