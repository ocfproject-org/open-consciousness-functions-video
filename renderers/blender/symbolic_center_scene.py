# SPDX-License-Identifier: Apache-2.0
"""Original native symbolic center geometry, separate from Energy Ball and REBAL.

Conceptual selection markers, not anatomical or measured energy objects.
The only clock is an explicitly declared CenterSequence visual hold.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import bpy
from mathutils import Vector
from practice_scenes import build_energy
from ocf_video.symbolic_centers import CenterSequence, CENTERS

REFERENCE_CENTER=(0,0,1.30)
REFERENCE_HALF_HEIGHT=1.10
VIEWER_OFFSET=.40
NEUTRAL_RGB=(.66,.72,.68)
GLOW={"neutral":.68,"translucent":.95,"soft-light":1.22}

@dataclass(frozen=True)
class CenterPresentation:
    subject_style: str="silhouette"
    gentle_motion: bool=False
    reduced_motion: bool=False
    def __post_init__(self):
        if self.subject_style not in ("silhouette","abstract") or type(self.gentle_motion) is not bool or type(self.reduced_motion) is not bool:
            raise ValueError("Unknown symbolic presentation option")

def conceptual_anchor(center_id):
    x,y,z=CENTERS[center_id].position
    return (REFERENCE_HALF_HEIGHT*x,-REFERENCE_HALF_HEIGHT*y,REFERENCE_CENTER[2]+REFERENCE_HALF_HEIGHT*z)

def halo_material(spec):
    mat=bpy.data.materials.new("Original soft symbolic center")
    mat.use_nodes=True
    mat.surface_render_method="BLENDED"
    nodes=mat.node_tree.nodes; nodes.clear(); links=mat.node_tree.links
    uv=nodes.new("ShaderNodeTexCoord")
    dist=nodes.new("ShaderNodeVectorMath"); dist.operation="DISTANCE"
    dist.inputs[1].default_value=(.5,.5,0)
    links.new(uv.outputs["UV"],dist.inputs[0])
    fade=nodes.new("ShaderNodeMapRange")
    fade.interpolation_type="SMOOTHERSTEP"; fade.clamp=True
    fade.inputs["From Min"].default_value=0; fade.inputs["From Max"].default_value=.49
    fade.inputs["To Min"].default_value=1; fade.inputs["To Max"].default_value=0
    links.new(dist.outputs["Value"],fade.inputs["Value"])
    profile=nodes.new("ShaderNodeMath"); profile.operation="POWER"
    profile.inputs[1].default_value=1.25+1.5*spec.roughness
    links.new(fade.outputs["Result"],profile.inputs[0])
    alpha=nodes.new("ShaderNodeMath"); alpha.name="Chosen symbolic visibility"; alpha.operation="MULTIPLY"
    alpha.inputs[1].default_value=spec.opacity*.88
    links.new(profile.outputs[0],alpha.inputs[0])
    intensity=nodes.new("ShaderNodeEmission"); intensity.name="Chosen symbolic color and glow"
    intensity.inputs["Color"].default_value=(*(spec.color_rgb or NEUTRAL_RGB),1)
    intensity.inputs["Strength"].default_value=GLOW[spec.material]
    # Optional texture remains static, low-contrast and within the soft halo.
    if spec.texture!="smooth" and spec.texture_strength>0:
        pattern=nodes.new("ShaderNodeTexNoise" if spec.texture=="soft-flow" else "ShaderNodeTexWave")
        pattern.inputs["Scale"].default_value=5 if spec.texture=="soft-flow" else 7
        links.new(uv.outputs["UV"],pattern.inputs["Vector"])
        mult=nodes.new("ShaderNodeMapRange")
        mult.inputs["To Min"].default_value=GLOW[spec.material]*(1-.16*spec.texture_strength)
        mult.inputs["To Max"].default_value=GLOW[spec.material]
        links.new(pattern.outputs["Fac"],mult.inputs["Value"]); links.new(mult.outputs["Result"],intensity.inputs["Strength"])
    transparent=nodes.new("ShaderNodeBsdfTransparent"); mix=nodes.new("ShaderNodeMixShader")
    links.new(alpha.outputs[0],mix.inputs[0]); links.new(transparent.outputs[0],mix.inputs[1]); links.new(intensity.outputs[0],mix.inputs[2])
    out=nodes.new("ShaderNodeOutputMaterial"); links.new(mix.outputs[0],out.inputs["Surface"])
    return mat

def build_symbolic_centers(sequence, presentation=CenterPresentation()):
    if not isinstance(sequence,CenterSequence) or not isinstance(presentation,CenterPresentation): raise ValueError("Typed symbolic sequence and presentation required")
    studio=build_energy(presentation.subject_style,True)
    for obj,_ in studio["loops"]: bpy.data.objects.remove(obj,do_unlink=True)
    for obj in studio["dots"]: bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(studio["field"],do_unlink=True)
    subject=bpy.data.objects.get("Continuous original seated sculpture")
    if presentation.subject_style=="abstract":
        abstract=bpy.data.objects.get("optional center shape")
        if abstract is not None: bpy.data.objects.remove(abstract,do_unlink=True)
        subject=None
    camera=studio["camera"]
    camera.location=(0,-8.8,4.4)
    camera.rotation_euler=(Vector(REFERENCE_CENTER)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=41
    floor=bpy.data.objects.get("floor"); floor.scale.x=floor.scale.y=8.
    objects={}; materials={}
    for selection in sequence.centers:
        ident=selection.center_id; spec=selection.appearance.spec
        anchor=conceptual_anchor(ident)
        # The display marker is projected forward for visibility; its exact
        # conceptual anchor remains independent and recorded. Not anatomy.
        visible_xyz=(anchor[0],anchor[1]-VIEWER_OFFSET,anchor[2])
        bpy.ops.mesh.primitive_plane_add(size=1,location=visible_xyz)
        obj=bpy.context.object; obj.name="Symbolic center "+ident
        obj.rotation_euler=camera.rotation_euler
        obj.scale=(.55,.55,.55)
        mat=halo_material(spec); obj.data.materials.append(mat)
        obj["ocf_object_id"]=ident; obj["ocf_appearance_sha256"]=selection.appearance.fingerprint
        obj["ocf_conceptual_anchor"]=anchor
        obj.hide_render=obj.hide_viewport=True
        objects[ident]=obj; materials[ident]=mat
    return {"sequence":sequence,"selection":sequence.to_dict(),"presentation":presentation,
            "markers":objects,"materials":materials,"subject":subject,"camera":camera,"floor":floor}

def apply_symbolic_center(scene, *, index=None, source_ms=None):
    sequence=scene["sequence"]; presentation=scene["presentation"]
    if (index is None)==(source_ms is None): raise ValueError("Select explicit index OR authored source time")
    if scene["selection"]!=sequence.to_dict(): raise ValueError("Sequence selection changed after preview")
    state=sequence.state_at_index(index) if source_ms is None else sequence.state_at_ms(source_ms)
    ident=state["center_id"]; chosen=sequence.centers[state["index"]]
    if any(scene["markers"][x.center_id].get("ocf_object_id")!=x.center_id or scene["markers"][x.center_id].get("ocf_appearance_sha256")!=x.appearance.fingerprint for x in sequence.centers):
        raise ValueError("Native symbolic center selection differs")
    no_image=chosen.appearance.spec.opacity==0
    # Optional 12-second, ±3% decorative size drift is chosen by provider
    # presentation and only uses explicit authored visual hold time. No
    # timing inferred from cues, labels, no clock or breathing sensor.
    factor=1.
    if source_ms is not None and presentation.gentle_motion and not presentation.reduced_motion and not no_image:
        local=source_ms-state["start_ms"]; factor=1+.03*math.sin(math.tau*local/12000)
    for marker_id,obj in scene["markers"].items():
        visible=marker_id==ident and not no_image
        obj.hide_render=obj.hide_viewport=not visible
        obj.scale=(.55*factor,)*3 if marker_id==ident else (.55,)*3
    if scene["subject"] is not None:
        scene["subject"].hide_render=scene["subject"].hide_viewport=no_image
    return state

def actual_pose(scene,state):
    ident=state["center_id"]; obj=scene["markers"][ident]; mat=scene["materials"][ident]
    return {"symbolic_only":True,"center_id":ident,"object_id":obj["ocf_object_id"],
            "appearance_sha256":obj["ocf_appearance_sha256"],
            "conceptual_anchor":list(obj["ocf_conceptual_anchor"]),"display_position":list(obj.location),
            "visible_centers":[k for k,v in scene["markers"].items() if not v.hide_render],
            "subject_visible":scene["subject"] is not None and not scene["subject"].hide_render,
            "display_scale":float(obj.scale.x),
            "color_rgb":list(mat.node_tree.nodes["Chosen symbolic color and glow"].inputs["Color"].default_value)[:3],
            "opacity_gain":float(mat.node_tree.nodes["Chosen symbolic visibility"].inputs[1].default_value)}
