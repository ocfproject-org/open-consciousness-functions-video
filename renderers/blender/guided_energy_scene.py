# SPDX-License-Identifier: Apache-2.0
"""Original visual-only whole-body Energy Ball for OCF's approved lesson.

Geometry is separate from historical generic practice previews. A caller
supplies canonical lesson pose state, not recorded audio, cue detection,
wall-clock time, or a simulation of physical energy.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Vector
from practice_scenes import ball, build_energy, material

HEART_CENTER=(0.0,-.28,1.56)
PERSON_CENTER=(0.0,0.0,1.30)
PERSONAL_RADIUS=1.50
SEED_RADIUS_PERSONAL=.08
DEFAULT_COLOR=(.18,.63,.54)
PHASES=frozenset(("heart-seed","forming","established","withdrawing","withdrawn"))
APPEARANCES=frozenset(("visible","transparent","none"))

def number(value,lo,hi,name):
    if type(value) not in (float,int) or not math.isfinite(value) or not lo<=value<=hi:
        raise ValueError(f"Invalid {name}")
    return float(value)

def shell_material(spec=None):
    mat=bpy.data.materials.new("Original smooth translucent Energy Ball shell")
    mat.use_nodes=True
    mat.surface_render_method='BLENDED'
    nodes=mat.node_tree.nodes; nodes.clear()
    links=mat.node_tree.links
    coord=nodes.new('ShaderNodeTexCoord')
    mapping=nodes.new('ShaderNodeMapping')
    mapping.inputs['Rotation'].default_value=(.47,.34,.19)
    mapping.inputs['Scale'].default_value=(1.0,1.4,.7)
    wave=nodes.new('ShaderNodeTexWave'); wave.wave_type='BANDS'; wave.bands_direction='X'
    wave.inputs['Scale'].default_value=2.4; wave.inputs['Distortion'].default_value=5.6
    wave.inputs['Detail'].default_value=2.0
    if spec is not None and spec.texture=='subtle-rays': wave.inputs['Scale'].default_value=4.0
    # Broad, softly flowing bands belong to the whole rotating surface.
    # No independently orbiting wires, lights, particles, or internal clocks.
    links.new(coord.outputs['Generated'],mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'],wave.inputs['Vector'])
    fresnel=nodes.new('ShaderNodeFresnel'); fresnel.inputs['IOR'].default_value=1.11
    rim=nodes.new('ShaderNodeMath'); rim.operation='MULTIPLY'; rim.inputs[1].default_value=.58
    links.new(fresnel.outputs['Fac'],rim.inputs[0])
    band=nodes.new('ShaderNodeMath'); band.operation='MULTIPLY'; band.inputs[1].default_value=.065 if spec is None else (.025 if spec.texture=='smooth' else .10*spec.texture_strength)
    links.new(wave.outputs['Fac'],band.inputs[0])
    sum_=nodes.new('ShaderNodeMath'); sum_.operation='ADD'; links.new(rim.outputs[0],sum_.inputs[0]); links.new(band.outputs[0],sum_.inputs[1])
    base=nodes.new('ShaderNodeMath'); base.operation='ADD'; base.inputs[1].default_value=.018
    links.new(sum_.outputs[0],base.inputs[0])
    density=nodes.new('ShaderNodeMath'); density.name="Choice visibility and density"; density.operation='MULTIPLY'; density.use_clamp=True
    links.new(base.outputs[0],density.inputs[0]); density.inputs[1].default_value=1
    transparent=nodes.new('ShaderNodeBsdfTransparent')
    emission=nodes.new('ShaderNodeEmission'); emission.name="Chosen shell color"
    emission.inputs['Color'].default_value=(*DEFAULT_COLOR,1); emission.inputs['Strength'].default_value=1.6 if spec is None else {'translucent':1.6,'soft-light':2.,'neutral':1.15}[spec.material]
    mix=nodes.new('ShaderNodeMixShader'); links.new(density.outputs[0],mix.inputs[0]); links.new(transparent.outputs[0],mix.inputs[1]); links.new(emission.outputs[0],mix.inputs[2])
    output=nodes.new('ShaderNodeOutputMaterial'); links.new(mix.outputs[0],output.inputs['Surface'])
    return mat

def build_guided_energy(style="silhouette",max_radius_personal=1,selection=None):
    """Build only owned geometry in a disposable empty scene.

    Preframe the largest chosen visual extent, with no chase/zoom during
    the exercise. Native scene units are illustrative, never measurements.
    """
    maximum=number(max_radius_personal,1,4,"max_radius_personal")
    if style not in ("silhouette","abstract"): raise ValueError("Unknown visual style")
    spec=None
    if selection is not None:
        from ocf_video.appearance import AppearanceSelection
        if not isinstance(selection,AppearanceSelection) or (selection.spec.kind,selection.spec.style)!=('energy','surrounding-sphere'): raise ValueError('Expected selected surrounding-sphere')
        spec=selection.spec
    studio=build_energy(style,True)
    # Retain original neutral figure and soft studio. Remove only the legacy
    # generic locally built field geometry, never another scene's assets.
    for obj,_ in studio['loops']: bpy.data.objects.remove(obj,do_unlink=True)
    for obj in studio['dots']: bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(studio['field'],do_unlink=True)
    floor=bpy.data.objects.get("floor")
    floor.location.z=PERSON_CENTER[2]-PERSONAL_RADIUS*maximum-.38
    smat=shell_material(spec)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=96,ring_count=48,radius=1,location=HEART_CENTER)
    shell=bpy.context.object; shell.name="Whole-body Energy Ball shell"
    shell.data.materials.append(smat)
    for poly in shell.data.polygons: poly.use_smooth=True
    sunmat=material("Small gathered heart-center sun",(.94,.58,.20),.40,0,.6)
    seed=ball("Heart-center small sun",HEART_CENTER,(.11,.11,.11),sunmat)
    camera=studio["camera"]
    target=Vector(PERSON_CENTER); old=Vector(camera.location)
    direction=(old-target).normalized()
    distance=(old-target).length * max(1,maximum*.99)
    camera.location=target+direction*distance
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=39.0
    if selection is not None:
        for obj in (shell,seed):
            obj["ocf_object_id"]=selection.object_id; obj["ocf_appearance_sha256"]=selection.fingerprint
    return {"selection":selection,"shell":shell,"seed":seed,"shell_material":smat,"sun_material":sunmat,
            "camera":camera,"max_radius_personal":maximum,"style":style,"floor":floor}

def apply_guided_pose(scene,state):
    """Apply visual pose without accumulated state or audio-driven effects.

    Radius .08 is a chest sun; 1 surrounds the whole figure. Missing explicit
    authored rotation phase means static, and no-image keeps underlying
    symbolic state unchanged. Reduced motion is evaluated by the source.
    """
    phase=state["phase"]; appearance=state["appearance"]
    if phase not in PHASES or appearance not in APPEARANCES: raise ValueError("Unknown lesson phase/appearance")
    radius=number(state["radius_personal"],0,scene["max_radius_personal"],"radius_personal")
    selection=scene['selection']; spec=None if selection is None else selection.spec
    if selection is not None and any(obj.get('ocf_object_id')!=selection.object_id or obj.get('ocf_appearance_sha256')!=selection.fingerprint for obj in (scene['shell'],scene['seed'])): raise ValueError('Native selected sphere identity differs')
    color=state.get("color_rgb")
    if color is None and spec is not None: color=spec.color_rgb
    if color is None: color=DEFAULT_COLOR
    if not isinstance(color,(tuple,list)) or len(color)!=3: raise ValueError("Invalid color")
    color=tuple(number(v,0,1,"color channel") for v in color)
    turns=state.get("rotation_phase_turns")
    if turns is None: turns=0
    turns=number(turns,0,1_001_000,"authored rotation turns")
    t=min(1,max(0,(radius-SEED_RADIUS_PERSONAL)/(1-SEED_RADIUS_PERSONAL)))
    t=t*t*(3-2*t)
    center=tuple(a+(b-a)*t for a,b in zip(HEART_CENTER,PERSON_CENTER))
    shell=scene["shell"]; seed=scene["seed"]
    shell.location=center
    shell.scale=(PERSONAL_RADIUS*radius,)*3
    shell.rotation_euler=(0,0,math.tau*(turns%1))
    none=appearance=="none" or phase=="withdrawn" or radius==0 or (spec is not None and spec.opacity==0)
    shell.hide_render=shell.hide_viewport=(none or radius<=SEED_RADIUS_PERSONAL)
    seed.hide_render=seed.hide_viewport=none
    seed.location=HEART_CENTER
    seed_scale=min(1,radius/SEED_RADIUS_PERSONAL)*(.108-.064*t)
    seed.scale=(seed_scale,)*3
    mat=scene["shell_material"].node_tree.nodes
    mat["Chosen shell color"].inputs['Color'].default_value=(*color,1)
    visual_density=min(1.3,max(.30,1/max(radius,.77)))
    gain=t*visual_density*(.37 if appearance=="transparent" else 1.0)*(1 if spec is None else spec.opacity)
    mat["Choice visibility and density"].inputs[1].default_value=gain
    p=scene["sun_material"].node_tree.nodes.get("Principled BSDF")
    sun=tuple(.60*v+.40*warm for v,warm in zip(color,(.95,.61,.23)))
    p.inputs['Base Color'].default_value=(*sun,1)
    p.inputs['Emission Color'].default_value=(*sun,1)
    p.inputs['Emission Strength'].default_value=.48*(1-.55*t)
    if spec is not None:
        p.inputs['Roughness'].default_value=spec.roughness; p.inputs['Alpha'].default_value=spec.opacity
        if spec.opacity<1: scene['sun_material'].surface_render_method='BLENDED'

def actual_pose(scene):
    """Actual Blender values for later source-bound frame receipts."""
    shell=scene["shell"]; seed=scene["seed"]
    return {"shell_center":list(shell.location),"shell_radius":float(shell.scale.x),
            "shell_rotation_z":float(shell.rotation_euler.z),"shell_visible":not shell.hide_render,
            "heart_center":list(seed.location),"seed_radius":float(seed.scale.x),
            "seed_visible":not seed.hide_render,
            "shell_color":list(scene["shell_material"].node_tree.nodes["Chosen shell color"].inputs['Color'].default_value),
            "shell_visibility_gain":float(scene["shell_material"].node_tree.nodes["Choice visibility and density"].inputs[1].default_value)}
