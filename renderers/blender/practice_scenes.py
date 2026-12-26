"""Original silent M2 scene geometry. Host supplies validated practice state.

No downloads or authored-code execution. Call in a disposable empty scene.
All movement is evaluated from a complete absolute practice state, not frames.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Vector


def material(name, color, roughness=.5, metal=0.0, emission=0.0, texture=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = roughness
    p.inputs['Metallic'].default_value = metal
    p.inputs['Emission Color'].default_value = (*color, 1)
    p.inputs['Emission Strength'].default_value = emission
    if texture:
        nodes = m.node_tree.nodes
        tex = nodes.new('ShaderNodeTexNoise'); tex.inputs['Scale'].default_value = 4.0
        tex.inputs['Detail'].default_value = 3.0
        coord = nodes.new('ShaderNodeTexCoord'); mapping = nodes.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = (1.0, 10.0, 2.0)
        ramp = nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position=.22
        ramp.color_ramp.elements[0].color=(*(v*.52 for v in color),1)
        ramp.color_ramp.elements[1].position=.82
        ramp.color_ramp.elements[1].color=(*(min(1,v*1.35) for v in color),1)
        bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=.14; bump.inputs['Distance'].default_value=.025
        links=m.node_tree.links
        links.new(coord.outputs['Generated'],mapping.inputs['Vector']); links.new(mapping.outputs['Vector'],tex.inputs['Vector'])
        links.new(tex.outputs['Fac'],ramp.inputs[0]); links.new(ramp.outputs['Color'],p.inputs['Base Color'])
        links.new(tex.outputs['Fac'],bump.inputs['Height']); links.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m


def cuboid(name, loc, dims, mat, bevel=.04, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b=o.modifiers.new('Rounded craftsmanship','BEVEL'); b.width=bevel; b.segments=3
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    o.data.materials.append(mat)
    if parent is not None:
        o.parent=parent; o.location=loc
    return o


def ball(name, loc, dims, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=loc)
    o=bpy.context.object; o.name=name; o.scale=dims; o.data.materials.append(mat)
    for f in o.data.polygons: f.use_smooth=True
    return o


def line_loop(name, points, thickness, mat):
    curve=bpy.data.curves.new(name,'CURVE'); curve.dimensions='3D'; curve.resolution_u=12
    curve.bevel_depth=thickness; curve.bevel_resolution=3
    spl=curve.splines.new('POLY'); spl.points.add(len(points)-1)
    for p, xyz in zip(spl.points, points): p.co=(*xyz,1)
    spl.use_cyclic_u=True
    obj=bpy.data.objects.new(name,curve); bpy.context.scene.collection.objects.link(obj)
    curve.materials.append(mat)
    return obj


def stage(target, location, lens=48):
    scene=bpy.context.scene
    if scene.world is None: scene.world=bpy.data.worlds.new("M2 gentle world")
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value=(.08,.11,.14,1)
    background.inputs["Strength"].default_value=.35
    scene.render.resolution_x=1920; scene.render.resolution_y=1080; scene.render.resolution_percentage=100
    scene.render.fps=24
    bpy.ops.object.camera_add(location=location); camera=bpy.context.object
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler(); camera.data.lens=lens; scene.camera=camera
    for name, loc, color, energy, size in (
        ('Warm soft key',(1,-4,6),(1,.78,.57),850,6),
        ('Blue soft fill',(-4,-1,3),(.57,.72,.88),300,5),
        ('Gentle rim',(0,4,6),(.76,.84,1),720,5),
    ):
        bpy.ops.object.light_add(type='AREA',location=loc); lamp=bpy.context.object; lamp.name=name
        lamp.data.energy=energy; lamp.data.color=color; lamp.data.shape='DISK'; lamp.data.size=size
        lamp.rotation_euler=(Vector(target)-lamp.location).to_track_quat('-Z','Y').to_euler()
    return camera


def build_box(style='wood'):
    if style not in ('wood','stone','neutral'): raise ValueError('unknown box style')
    wood=material('box body', {'wood':(.29,.10,.048),'stone':(.26,.30,.32),'neutral':(.19,.27,.25)}[style],.46,texture=True)
    dark=material('inside velvet',(.036,.045,.041),.83)
    brass=material('subtle brass',(.43,.27,.095),.33,.65)
    floor=material('stage stone',(.055,.070,.076),.89)
    tokenmat=material('symbolic object',(.36,.64,.52),.40,0,.10)
    cuboid('floor',(0,0,-.12),(200,200,.2),floor,.015)
    cuboid('low pedestal',(0,0,.14),(4.8,3.5,.28),floor,.10)
    cuboid('box bottom',(0,0,.40),(3.3,2.16,.24),wood,.055)
    cuboid('inside base',(0,0,.71),(2.94,1.80,.10),dark,.025)
    for x in (-1.56,1.56): cuboid('side wall',(x,0,.94),(.18,2.12,.92),wood,.03)
    for y in (-.97,.97): cuboid('end wall',(0,y,.94),(3.08,.18,.92),wood,.03)
    cuboid('front band',(0,-1.07,.62),(3.12,.035,.07),brass,.014)
    hinge=bpy.data.objects.new('lid hinge',None); bpy.context.scene.collection.objects.link(hinge); hinge.location=(0,1.025,1.39)
    cuboid('lid panel',(0,-1.03,.06),(3.34,2.14,.20),wood,.055,parent=hinge)
    cuboid('lid lip',(0,-1.98,-.04),(3.11,.14,.10),brass,.025,parent=hinge)
    cuboid('latch plate',(0,-1.08,1.20),(.32,.045,.29),brass,.035)
    for x in (-.97,.97): cuboid('rear hinge fitting',(x,1.065,1.28),(.30,.12,.20),brass,.025)
    tokens=[]
    for i in range(12):
        o=ball(f'placed symbolic object {i+1}',(-1.13+(i%4)*.75,.52-(i//4)*.5,.865),(.135,.135,.135),tokenmat)
        tokens.append(o)
    moving=ball('moving symbolic object',(-2.5,-.6,2.05),(.18,.18,.18),tokenmat)
    camera=stage((0,0,1.55),(4.6,-6.8,5.8),34)
    return {'kind':'box','hinge':hinge,'tokens':tokens,'moving':moving,'camera':camera}


def build_energy(style='abstract',rebal=True):
    if style not in ('abstract','silhouette'): raise ValueError('unknown energy visual style')
    floor=material('dark neutral floor',(.026,.037,.047),.88)
    base=material('calm silhouette',(.075,.16,.18),.57)
    accent=material('subtle luminous field',(.055,.39,.32),.47,0,.65)
    pale=material('soft outer contour',(.06,.24,.38),.49,0,.45)
    # A field line is an emissive, partially transparent witness rather than
    # an opaque wire casting bars across the seated sculpture.
    for mat,color in ((accent,(.075,.52,.40)),(pale,(.09,.30,.54))):
        mat.surface_render_method='BLENDED'
        nodes=mat.node_tree.nodes; nodes.clear()
        transparent=nodes.new('ShaderNodeBsdfTransparent')
        emission=nodes.new('ShaderNodeEmission'); emission.inputs['Color'].default_value=(*color,1)
        emission.inputs['Strength'].default_value=1.8
        mix=nodes.new('ShaderNodeMixShader'); mix.inputs[0].default_value=.62
        nodes.new('ShaderNodeOutputMaterial')
        links=mat.node_tree.links
        links.new(transparent.outputs[0],mix.inputs[1]); links.new(emission.outputs[0],mix.inputs[2])
        links.new(mix.outputs[0],nodes.get('Material Output').inputs['Surface'])
    marker=material('slow circulation witness',(.67,.49,.20),.46,0,.35)
    cuboid('floor',(0,0,-.08),(100,100,.15),floor,.01)
    if style=='silhouette':
        pieces=[]
        def form(name,loc,dims):
            o=ball(name,loc,dims,base); pieces.append(o); return o
        def limb(name,a,b,width,depth):
            a,b=Vector(a),Vector(b); delta=b-a
            o=form(name,tuple((a+b)*.5),(width,depth,delta.length*.5+width*.62))
            o.rotation_euler=delta.to_track_quat('Z','Y').to_euler()
        form('head',(0,0,2.10),(.23,.21,.285))
        form('neck',(0,0,1.89),(.13,.13,.22))
        form('upper body',(0,0,1.43),(.37,.25,.56))
        form('shoulder',(0,0,1.71),(.50,.225,.20))
        form('hips',(0,0,.96),(.38,.32,.30))
        for side in (-1,1):
            limb('upper arm',(side*.36,0,1.68),(side*.49,-.09,1.13),.13,.145)
            limb('forearm',(side*.49,-.09,1.13),(side*.20,-.36,.86),.105,.125)
            form('hand',(side*.19,-.36,.86),(.12,.09,.10))
            limb('folded upper leg',(side*.20,0,.91),(side*.59,-.06,.55),.22,.24)
            limb('folded lower leg',(side*.59,-.06,.55),(-side*.17,-.34,.40),.16,.18)
        form('seated base',(0,-.1,.35),(.46,.35,.16))
        bpy.ops.object.select_all(action='DESELECT')
        for o in pieces: o.select_set(True)
        bpy.context.view_layer.objects.active=pieces[0]
        bpy.ops.object.join()
        sculpture=bpy.context.object; sculpture.name='Continuous original seated sculpture'
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        remesh=sculpture.modifiers.new('Continuous soft silhouette','REMESH'); remesh.mode='VOXEL'; remesh.voxel_size=.035
        bpy.ops.object.modifier_apply(modifier=remesh.name)
        smooth=sculpture.modifiers.new('Soft sculptural contour','SMOOTH'); smooth.factor=.9; smooth.iterations=5
        bpy.ops.object.modifier_apply(modifier=smooth.name)
        for face in sculpture.data.polygons: face.use_smooth=True
    elif rebal:
        ball('optional center shape',(0,0,1.27),(.22,.22,.42),base)
    field=bpy.data.objects.new('field root',None); bpy.context.scene.collection.objects.link(field)
    field.location=(0,0,1.30 if rebal else 1.28)
    if not rebal:
        if style=='silhouette': field.location.y=-.52
        orbmat=material('original energy ball surface',(.025,.10,.12),.27,0,.15)
        nodes=orbmat.node_tree.nodes; p=nodes.get('Principled BSDF'); links=orbmat.node_tree.links
        lw=nodes.new('ShaderNodeLayerWeight'); ramp=nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].color=(.015,.08,.09,1); ramp.color_ramp.elements[1].color=(.12,.56,.49,1)
        links.new(lw.outputs['Facing'],ramp.inputs[0]); links.new(ramp.outputs['Color'],p.inputs['Base Color']); links.new(ramp.outputs['Color'],p.inputs['Emission Color'])
        p.inputs['Emission Strength'].default_value=.55
        orb=ball('gently luminous energy ball',(0,0,0),(.46,.46,.46),orbmat); orb.parent=field; orb.location=(0,0,0)
    loops=[]; dots=[]
    for i in range(6 if rebal else 3):
        az=math.pi*i/(6 if rebal else 3)
        shape= (1.23,1.16) if rebal else (.54,.54)
        def xyz(t, a=az, sh=shape): return (sh[0]*math.cos(a)*math.cos(t),sh[0]*math.sin(a)*math.cos(t),sh[1]*math.sin(t))
        contour=line_loop(f'field contour {i}',[xyz(math.tau*j/128) for j in range(128)],.0085 if rebal else .0095,accent if i%2==0 else pale)
        contour.parent=field; loops.append((contour,xyz))
        if rebal:
            dot=ball('slow witness',(0,0,0),(.039,.039,.039),marker); dot.parent=field; dots.append(dot)
    camera=stage((0,0,1.3),(3.1,-8.2,4.8),45 if rebal or style=='silhouette' else 70)
    return {'kind':'energy','rebal':rebal,'field':field,'loops':loops,'dots':dots,'camera':camera}


def apply_frame(objects, state):
    """Set every state-dependent property; previous call has no influence."""
    if objects['kind']=='box':
        objects['hinge'].rotation_euler.x=-1.70*state['lid_open']
        count=state['items_placed']
        for i, token in enumerate(objects['tokens']): token.hide_render=token.hide_viewport=(i>=count)
        moving=objects['moving']; show=state['stage']=='place' and state['phase']=='active'
        moving.hide_render=moving.hide_viewport=not show
        p=state['item_travel']; tx=-1.13+(count%4)*.75; ty=.52-(count//4)*.5
        moving.location=(-2.5+(tx+2.5)*p, -.6+(ty+.6)*p, 2.05*(1-p)+.865*p+.65*math.sin(math.pi*p))
        moving.scale=(.18*(1-p)+.135*p,)*3
    elif objects['kind']=='energy':
        objects['field'].scale=(state['scale'],)*3
        for i,dot in enumerate(objects['dots']):
            dot.location=objects['loops'][i][1](math.tau*(state['flow_phase']+i/len(objects['dots'])))
    else: raise ValueError('unknown practice scene')
