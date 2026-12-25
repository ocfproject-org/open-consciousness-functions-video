# SPDX-License-Identifier: Apache-2.0
"""Native original box appearance provider. Preview and frame updates share one object."""
from __future__ import annotations
import math
import bpy
from practice_scenes import ball, cuboid, material, stage

# width, depth, wall thickness, rounded edge, lid thickness
STYLES={
    "classic-chest":(3.30,2.16,.18,.055,.20),
    "simple-box":(2.85,2.55,.18,.035,.18),
    "stone-coffer":(3.55,2.30,.24,.065,.27),
}
COLORS={"wood":(.29,.10,.048),"stone":(.23,.27,.29),"metal":(.23,.27,.30),"neutral":(.17,.24,.22)}
TEXTURES={
    "wood-grain":((1.,10.,2.),4.,.026),
    "stone-grain":((1.,1.,1.),8.,.021),
    "brushed":((1.,24.,2.),12.,.009),
    "matte":((1.,1.,1.),35.,.006),
}

def selected(selection):
    # Import only the known typed source module. No executable appearance
    # paths, shader imports, or arbitrary file names are accepted.
    from ocf_video.appearance import AppearanceSelection
    if not isinstance(selection,AppearanceSelection) or selection.spec.kind!="box":
        raise ValueError("Expected typed box appearance selection")
    return selection.spec

def selected_material(spec):
    color=spec.color_rgb if spec.color_rgb is not None else COLORS[spec.material]
    mat=material("Selected original box surface",color,spec.roughness,.7 if spec.material=="metal" else 0.)
    nodes=mat.node_tree.nodes; p=nodes.get('Principled BSDF')
    p.inputs['Alpha'].default_value=spec.opacity
    if spec.opacity<1: mat.surface_render_method='BLENDED'
    if spec.texture!="smooth" and spec.texture_strength>0:
        scale,frequency,bump_depth=TEXTURES[spec.texture]
        links=mat.node_tree.links
        coord=nodes.new('ShaderNodeTexCoord'); mapping=nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value=scale
        noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=frequency
        noise.inputs['Detail'].default_value=3.
        links.new(coord.outputs['Generated'],mapping.inputs['Vector'])
        links.new(mapping.outputs['Vector'],noise.inputs['Vector'])
        ramp=nodes.new('ShaderNodeValToRGB')
        strength=spec.texture_strength
        ramp.color_ramp.elements[0].color=(*(v*(1-.44*strength) for v in color),1)
        ramp.color_ramp.elements[1].color=(*(min(1,v*(1+.38*strength)) for v in color),1)
        links.new(noise.outputs['Fac'],ramp.inputs[0]); links.new(ramp.outputs['Color'],p.inputs['Base Color'])
        bump=nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.16*strength; bump.inputs['Distance'].default_value=bump_depth
        links.new(noise.outputs['Fac'],bump.inputs['Height']); links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return mat

def build_selected_box(selection):
    """Build a strong, close-fitting lid and same logical instance for preview.

    Changing appearance is an explicit editor selection; a shape change
    requires a newly previewed native instantiation of the same logical ID.
    Once admitted, preview, seek and motion use precisely this instance and
    fingerprint. No authored action changes the selected appearance.
    """
    spec=selected(selection)
    w,d,wall,bevel,lidthick=STYLES[spec.style]
    body=selected_material(spec)
    dark=material("Inset velvet",(.036,.045,.041),.83)
    # Hardware remains coherent with chosen opacity; decorative accents are
    # distinct from body material and never change on animation.
    hardware=material("Subtle secure hardware",(.43,.27,.095),.33,.65)
    hardware.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].default_value=spec.opacity
    if spec.opacity<1: hardware.surface_render_method='BLENDED'
    floor=material("Muted stage stone",(.055,.070,.076),.89)
    tokenmat=material("Optional symbolic concern",(.36,.64,.52),.40,0,.10)
    existing=set(bpy.data.objects)
    cuboid("floor",(0,0,-.12),(200,200,.2),floor,.015)
    pedestal=cuboid("selected pedestal",(0,0,.14),(w+1.1,d+1.1,.28),floor,.1)
    cuboid("box bottom",(0,0,.40),(w,d,.24),body,bevel)
    cuboid("inset base",(0,0,.71),(w-2*wall,d-2*wall,.10),dark,.023)
    for x in (-w/2+wall/2,w/2-wall/2): cuboid("box side",(x,0,.94),(wall,d,.92),body,.03)
    for y in (-d/2+wall/2,d/2-wall/2): cuboid("box end",(0,y,.94),(w-2*wall,wall,.92),body,.03)
    hinge=bpy.data.objects.new("selected box hinge",None); bpy.context.scene.collection.objects.link(hinge)
    hinge.location=(0,d/2-.055,1.39)
    # Thickness touches or slightly overlaps the top of the walls at closed,
    # with overhang on every side; the rigid lid is hinged at its rear edge.
    lid=cuboid("selected rigid heavy lid",(0,-d/2+.055,lidthick/2-.045),(w+.04,d+.035,lidthick),body,bevel,parent=hinge)
    for x in (-w*.29,w*.29):
        cuboid("rear hinge hardware",(x,d/2-.015,1.28),(.30,.12,.20),hardware,.025)
    cuboid("front secure latch",(0,-d/2-.015,1.20),(.32,.045,.29),hardware,.035)
    if spec.style!="simple-box":
        cuboid("front inset hardware band",(0,-d/2-.012,.62),(w-2*wall,.035,.07),hardware,.014)
        cuboid("lid secure lip",(0,-d+.18,-.04),(w-2*wall,.14,.10),hardware,.025,parent=hinge)
    width=w-2*wall; depth=d-2*wall
    def token_target(index):
        if type(index) is not int or not 0<=index<=12: raise ValueError("Invalid object placement")
        # The thirteenth target is never rendered; clamp only for the
        # inapplicable hidden moving-object pose after twelve placements.
        i=min(index,11)
        return (-width*.36+(i%4)*width*.24,depth*.30-(i//4)*depth*.28,.865)
    tokens=[ball(f"selected symbol {i+1}",token_target(i),(.135,)*3,tokenmat) for i in range(12)]
    moving_start=(-w*.78,-d*.25,2.12)
    moving=ball("moving optional symbol",moving_start,(.18,)*3,tokenmat)
    camera=stage((0,0,1.65),(4.8,-7.8,6.2),32)
    owned=set(bpy.data.objects)-existing
    for obj in owned:
        obj["ocf_object_id"]=selection.object_id
        obj["ocf_appearance_sha256"]=selection.fingerprint
    return {"object_id":selection.object_id,"appearance_sha256":selection.fingerprint,
            "selection":selection.to_dict(),"owned":tuple(owned),"lid":lid,"hinge":hinge,
            "tokens":tokens,"moving":moving,"moving_start":moving_start,
            "token_target":token_target,"camera":camera,"body":body,"pedestal":pedestal,
            "dimensions":(w,d,wall,lidthick)}

def apply_selected_box(objects,state,selection):
    selected(selection)
    if objects["object_id"]!=selection.object_id or objects["appearance_sha256"]!=selection.fingerprint or objects["selection"]!=selection.to_dict():
        raise ValueError("Appearance differs from the admitted selected box preview")
    if any(o.get("ocf_object_id")!=selection.object_id or o.get("ocf_appearance_sha256")!=selection.fingerprint for o in objects["owned"]):
        raise ValueError("Native object identity differs")
    lid=state["lid_open"]; count=state["items_placed"]; p=state["item_travel"]
    if type(lid) not in (int,float) or not math.isfinite(lid) or not 0<=lid<=1 or type(p) not in (int,float) or not math.isfinite(p) or not 0<=p<=1 or type(count) is not int or not 0<=count<=12:
        raise ValueError("Invalid typed box action pose")
    objects["hinge"].rotation_euler.x=-1.70*lid
    for i,token in enumerate(objects["tokens"]): token.hide_render=token.hide_viewport=(i>=count)
    moving=objects["moving"]
    show=state["stage"]=="place" and state["phase"]=="active"
    moving.hide_render=moving.hide_viewport=not show
    if show and count==12: raise ValueError("Too many symbolic concerns")
    a=objects["moving_start"]; b=objects["token_target"](count)
    moving.location=tuple(x+(y-x)*p for x,y in zip(a,b))
    moving.location.z+=.85*math.sin(math.pi*p)
    moving.scale=(.18*(1-p)+.135*p,)*3

def actual_pose(objects):
    return {"object_id":objects["object_id"],"appearance_sha256":objects["appearance_sha256"],
            "lid_rotation_x":float(objects["hinge"].rotation_euler.x),
            "visible_items":sum(not o.hide_render for o in objects["tokens"]),
            "moving_visible":not objects["moving"].hide_render,
            "moving_xyz":list(objects["moving"].location),
            "body_material":objects["body"].name,
            "dimensions":list(objects["dimensions"])}
