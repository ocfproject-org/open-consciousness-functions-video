# SPDX-License-Identifier: Apache-2.0
"""Distinct, source-bound REBAL geometry; not the canonical heart-centered ball."""
from __future__ import annotations
import math
import bpy
from mathutils import Vector
from practice_scenes import build_energy, line_loop, ball, material
from guided_energy_scene import PERSON_CENTER
from ocf_video.rebal_visual import RebalChoices, rebal_pose, rebal_path_point
from ocf_video.appearance import AppearanceSelection

def xyz(p,choices,azimuth=0):
    q=rebal_path_point(p,choices); c=math.cos(azimuth); s=math.sin(azimuth)
    return (1.2*(c*q['x']+s*q['y']),-1.2*(-s*q['x']+c*q['y']),PERSON_CENTER[2]+1.12*q['z'])

def build_directed_rebal(selection,choices,style='silhouette'):
    if not isinstance(selection,AppearanceSelection) or not isinstance(choices,RebalChoices) or choices.appearance!=selection.spec:
        raise ValueError("REBAL preview must use exact selected appearance")
    studio=build_energy(style,True)
    for obj,_ in studio['loops']: bpy.data.objects.remove(obj,do_unlink=True)
    for obj in studio['dots']: bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(studio['field'],do_unlink=True)
    spec=selection.spec; color=choices.color or (.19,.62,.58)
    mat=material('Selected gentle REBAL flow',color,spec.roughness,0,.7)
    mat.surface_render_method='BLENDED'
    nodes=mat.node_tree.nodes; nodes.clear(); links=mat.node_tree.links
    trans=nodes.new('ShaderNodeBsdfTransparent'); emission=nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value=(*color,1)
    emission.inputs['Strength'].default_value={'translucent':1.1,'soft-light':1.6,'neutral':.8}[spec.material]
    mix=nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value=.16*spec.opacity
    links.new(trans.outputs[0],mix.inputs[1]); links.new(emission.outputs[0],mix.inputs[2])
    output=nodes.new('ShaderNodeOutputMaterial'); links.new(mix.outputs[0],output.inputs['Surface'])
    marker=material('Slow selected circulation witness',color,spec.roughness,0,.65)
    marker.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=spec.opacity
    marker.surface_render_method='BLENDED'
    strands=[]; markers=[]
    thickness=.006+.002*spec.texture_strength if spec.texture!='smooth' else .006
    for i in range(3):
        angle=math.tau*i/3
        obj=line_loop('Outside downward spiral',[xyz(.9*j/192,choices,angle) for j in range(193)],thickness,mat)
        obj.data.splines[0].use_cyclic_u=False
        # Fade the fine geometric witness at the authored segment junctions,
        # rather than inventing a different smooth path for the marker.
        for j,point in enumerate(obj.data.splines[0].points):
            p=.9*j/192
            distance=min(abs(p-k) for k in (0,.15,.75,.9))
            u=min(1,distance/.05); point.radius=.10+.90*u*u*(3-2*u)
        strands.append(obj)
        markers.append(ball('Slow crown-to-feet witness',xyz(0,choices,angle),(.038,)*3,marker))
    # One shared inside return, so no overlapping/cage-like duplicate lines.
    spine=line_loop('Single inner return',[xyz(.9+.1*j/24,choices) for j in range(25)],thickness,mat)
    spine.data.splines[0].use_cyclic_u=False; strands.append(spine)
    floor=bpy.data.objects.get('floor'); floor.location.z=PERSON_CENTER[2]-1.12*choices.radius_personal*1.15-.4
    floor.scale.x=floor.scale.y=8.0
    camera=studio['camera']; camera.location=(0,-9.2*choices.radius_personal,PERSON_CENTER[2]+3.4*choices.radius_personal)
    camera.rotation_euler=(Vector(PERSON_CENTER)-camera.location).to_track_quat('-Z','Y').to_euler(); camera.data.lens=39
    for obj in strands+markers:
        obj['ocf_object_id']=selection.object_id; obj['ocf_appearance_sha256']=selection.fingerprint
        obj.hide_render=obj.hide_viewport=spec.opacity==0
    return {'selection':selection,'choices':choices,'strands':strands,'markers':markers,'camera':camera,'floor':floor}

def apply_directed_rebal(obj,source_ms,reduced_motion=False):
    selection=obj['selection']; choices=obj['choices']
    if any(o.get('ocf_object_id')!=selection.object_id or o.get('ocf_appearance_sha256')!=selection.fingerprint for o in obj['strands']+obj['markers']):
        raise ValueError('Native selected REBAL identity differs')
    state=rebal_pose(source_ms,choices,reduced_motion=reduced_motion)
    for i,marker in enumerate(obj['markers']):
        phase=(state['flow_phase']+i/3)%1
        marker.location=xyz(phase,choices,math.tau*i/3)
    return state
