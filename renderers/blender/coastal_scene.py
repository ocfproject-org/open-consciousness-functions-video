# SPDX-License-Identifier: Apache-2.0
"""Original, procedural sunset coast for the optional Blender renderer.

No image textures, downloads, audio, random-per-frame events or external model
files. Coordinates are metres; the beach runs in the positive Y direction,
with the ocean to the west (negative X). Pure geometry and clock helpers can
be tested with normal Python; Blender is imported only when building/updating.
"""
from __future__ import annotations

from fractions import Fraction
import math
import random

EYE_HEIGHT_M = 1.60
LENS_MM = 32.0
MAX_WALK_M = 120.0
WALK_SETBACK_M = 5.5
SUN_ELEVATION_DEG = 8.0
SUN_AZIMUTH_DEG = 142.0  # measured counterclockwise from +X, over the sea
TAU = math.tau


def smoothstep(lo, hi, value):
    t = max(0.0, min(1.0, (value - lo) / (hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def shoreline_x(y):
    """Long, irregular shoreline. Low curvature avoids camera yaw pulses."""
    return 2.0 * math.sin(y / 25.0) + 0.65 * math.sin(y / 9.5 + 0.8)


def sand_height(x, y):
    """Continuous metric slope through the intertidal bed and coastal dunes."""
    d = x - shoreline_x(y)
    wet = 0.085 * d
    dry = max(0.0, d - 3.0)
    dune = smoothstep(8.0, 21.0, d) * (
        0.95 + 0.55 * math.sin(y / 12.0 + d * 0.13)
        + 0.40 * math.cos(d * 0.27 - y / 23.0)
    )
    # Low, broad headland behind the far beach adds a natural silhouette.
    headland = smoothstep(125.0, 250.0, y) * smoothstep(8.0, 40.0, d) * (
        6.5 + 2.5 * math.sin(y * 0.021 + d * 0.052)
    )
    granular = smoothstep(1.5, 5.0, d) * 0.013 * math.sin(3.3 * x + 2.7 * y)
    return wet - 0.066 * dry + dune + headland + granular


def wave_phases(seed):
    """Scene-global seeded phase choices; not sampled again per frame."""
    if type(seed) is not int:
        raise ValueError("Coastal seed must be an integer")
    rng = random.Random(seed ^ 0x7A457)
    return tuple(rng.uniform(0.0, TAU) for _ in range(5))


def sun_vector():
    elevation = math.radians(SUN_ELEVATION_DEG)
    azimuth = math.radians(SUN_AZIMUTH_DEG)
    return (math.cos(elevation) * math.cos(azimuth),
            math.cos(elevation) * math.sin(azimuth), math.sin(elevation))


def source_seconds(frame):
    """Read the exact rational source clock admitted by blender_nature.py.

    Reduced motion freezes water as well as camera; normal rendering has no
    dependence on frame ordering, wall time, playback history, or clip start.
    """
    rational = frame["source_time_ms"]
    num, den = rational["numerator"], rational["denominator"]
    if type(num) is not int or type(den) is not int or den <= 0 or num < 0:
        raise ValueError("Coastal source clock must be a nonnegative rational")
    time = Fraction(num, den * 1000)
    if time > 86400:
        raise ValueError("Coastal source clock exceeds one day")
    if type(frame["reduced_motion"]) is not bool:
        raise ValueError("Reduced motion must be a boolean")
    return 0.0 if frame["reduced_motion"] else float(time)


def _swash(y, t, phase):
    # A complete run-up/retreat cycle every 8.8 seconds; slightly irregular
    # phase along the shore makes the waterline drift without hard resets.
    return (0.22 + 0.73 * math.sin(TAU * (t / 8.8 - y / 102.0) + phase[0])
            + 0.16 * math.sin(TAU * (t / 13.7 + y / 61.0) + phase[1]))


def water_sample(distance, y, t, phase):
    """Return x, z, foam, shallow-water factor for offshore distance >= 0.

    The grid moves continuously with run-up. Longer waves travel shoreward,
    approach ~0.45 m crest-to-trough at the breaker, dissipate at the waterline,
    and carry a smaller oblique swell. Foam is bounded and narrow at the shore
    and on smooth crest masks. No surface flashes, particles or clipping.
    """
    if distance < 0 or not all(math.isfinite(v) for v in (distance, y, t)):
        raise ValueError("Invalid coastal sample coordinates")
    swash = _swash(y, t, phase)
    # Decouple the edge from the distant sea; only the narrow nearshore grid
    # moves laterally. Distance parameter remains monotonic in world X.
    edge_reach = math.exp(-distance / 12.0)
    x = shoreline_x(y) - distance + swash * edge_reach
    wave1 = TAU * (distance / 13.8 + t / 7.2 - y / 118.0) + phase[2]
    wave2 = TAU * (distance / 24.0 + t / 10.4 + y / 72.0) + phase[3]
    sine1 = math.sin(wave1)
    # The dense geometry grid ends well before the horizon, so fade high
    # frequency deformation into the far ocean material rather than alias.
    fine = 1.0 - smoothstep(78.0, 145.0, distance)
    y_fine = 1.0 - smoothstep(125.0, 205.0, abs(y - 40.0))
    breaker = math.exp(-((distance - 9.0) / 7.0) ** 2)
    amplitude = (0.085 + 0.105 * breaker) * fine * y_fine
    free_z = (-0.018 + amplitude * sine1 + 0.047 * fine * y_fine * math.sin(wave2)
              + 0.040 * fine * y_fine * math.sin(TAU * (distance / 38.0 + t / 14.0 + y / 180.0) + phase[4]))
    # Real sand and water meshes share the edge coordinate; a small overlap
    # across the intertidal slope avoids a dry seam at low tide.
    edge_z = sand_height(x, y) + 0.009
    z = lerp(edge_z, free_z, smoothstep(0.0, 2.8, distance))
    # Only shoreward crests in shallow water produce appreciable foam.
    crest = smoothstep(0.63, 0.97, sine1)
    longitudinal = 0.76 + 0.24 * math.sin(y * 0.31 + t * 0.21 + phase[4])
    swash_foam = 0.60 * (1.0 - smoothstep(0.06, 1.15, distance))
    breaker_foam = 0.73 * breaker * crest * longitudinal * fine * y_fine
    foam = max(0.0, min(0.86, swash_foam + breaker_foam))
    shallow = 1.0 - smoothstep(1.0, 32.0, distance)
    return x, z, foam, shallow


def camera_state(frame):
    """Metric eye-height path with a fixed seaward gaze, never handheld bob."""
    t = source_seconds(frame)
    distance = frame["camera_distance_m"]
    if type(distance) not in (int, float) or not math.isfinite(distance) or distance < 0:
        raise ValueError("Invalid coastal camera distance")
    # Freeze from the initial anchor rather than scaling the cumulative walk.
    d = 0.0 if frame["reduced_motion"] else float(distance)
    if d > MAX_WALK_M:
        raise ValueError("Coastal camera exceeds authored route")
    y = -4.0 + d
    x = shoreline_x(y) + WALK_SETBACK_M
    z = sand_height(x, y) + EYE_HEIGHT_M
    # Aim ahead and a little out over the surf. Gentle coast-following changes
    # are driven by the same distance; horizon stays level. No arbitrary pan.
    target_y = y + 16.0
    target_x = shoreline_x(target_y) - 13.0
    return {"source_seconds": t, "position_m": (x, y, z),
            "target_m": (target_x, target_y, 0.91), "eye_height_m": EYE_HEIGHT_M,
            "lens_mm": LENS_MM, "reduced_motion": frame["reduced_motion"]}


def _axis(start, end, step):
    count = int(round((end - start) / step))
    return [start + i * (end - start) / count for i in range(count + 1)]


def _segments(*segments):
    values = []
    for start, end, step in segments:
        part = _axis(start, end, step)
        if values and abs(values[-1] - part[0]) < 1e-8:
            part = part[1:]
        values.extend(part)
    return values


def water_grid():
    # Near surf receives ~0.45 m grid, then increasingly coarse sea to the
    # horizon. Y extends beyond the actual route and FOV; no flat edge near it.
    offshore = _segments((0, 28, .45), (28, 75, 1.4), (75, 150, 4.0),
                         (150, 420, 25), (420, 1800, 90))
    along = _segments((-1800, -300, 100), (-300, -100, 10), (-100, 180, 1.5),
                      (180, 360, 8), (360, 1800, 100))
    return offshore, along


def _quad_faces(nx, ny, *, reverse):
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            # Water has decreasing X, sand increasing X; normals upward.
            yield (a, a+nx, a+nx+1, a+1) if reverse else (a, a+1, a+nx+1, a+nx)


def _mesh_object(bpy, name, vertices, faces, collection):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    for face in mesh.polygons:
        face.use_smooth = True
    return obj


def _attribute(mesh, name, values):
    attr = mesh.attributes.new(name=name, type="FLOAT", domain="POINT")
    attr.data.foreach_set("value", values)
    return attr


def _material(bpy, name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    return mat, nodes, links, shader


def _ramp(nodes, links, fac, low, high):
    node = nodes.new("ShaderNodeValToRGB")
    node.color_ramp.elements[0].color = low
    node.color_ramp.elements[1].color = high
    links.new(fac, node.inputs["Fac"])
    return node.outputs["Color"]


def _attr_node(nodes, name):
    node = nodes.new("ShaderNodeAttribute")
    node.attribute_name = name
    return node.outputs["Fac"]


def _mix(nodes, links, fac, a, b, *, mode="MIX"):
    node = nodes.new("ShaderNodeMixRGB")
    node.blend_type = mode
    if hasattr(fac, "node"):
        links.new(fac, node.inputs[0])
    else:
        node.inputs[0].default_value = fac
    for slot, value in [(1, a), (2, b)]:
        if hasattr(value, "node"):
            links.new(value, node.inputs[slot])
        else:
            node.inputs[slot].default_value = value
    return node.outputs[0]


def sand_material(bpy):
    mat, nodes, links, shader = _material(bpy, "Warm sand with finer wet intertidal grains")
    geo = nodes.new("ShaderNodeNewGeometry")
    coarse = nodes.new("ShaderNodeTexNoise")
    coarse.inputs["Scale"].default_value = 3.5
    coarse.inputs["Detail"].default_value = 2.0
    links.new(geo.outputs["Position"], coarse.inputs["Vector"])
    dry = _ramp(nodes, links, coarse.outputs["Fac"], (0.32,0.19,0.095,1), (0.70,0.49,0.29,1))
    wet = _ramp(nodes, links, coarse.outputs["Fac"], (0.10,0.060,0.032,1), (0.34,0.22,0.105,1))
    wetness = _attr_node(nodes, "ocf_coastal_wetness")
    color = _mix(nodes, links, wetness, dry, wet)
    links.new(color, shader.inputs["Base Color"])
    rough = _ramp(nodes, links, wetness, (0.83,0.83,0.83,1), (0.29,0.29,0.29,1))
    links.new(rough, shader.inputs["Roughness"])
    shader.inputs["Specular IOR Level"].default_value = 0.30
    grain = nodes.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 180.0
    grain.inputs["Detail"].default_value = 1.5
    links.new(geo.outputs["Position"], grain.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.24
    bump.inputs["Distance"].default_value = 0.0045
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def ocean_material(bpy):
    mat, nodes, links, shader = _material(bpy, "Sunset sea with geometry-driven shore foam")
    geo = nodes.new("ShaderNodeNewGeometry")
    shallow = _attr_node(nodes, "ocf_coastal_shallow")
    foam = _attr_node(nodes, "ocf_coastal_foam")
    sea = _ramp(nodes, links, shallow, (0.013,0.062,0.093,1), (0.042,0.23,0.20,1))
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.5
    noise.inputs["Detail"].default_value = 2.0
    links.new(geo.outputs["Position"], noise.inputs["Vector"])
    # Foam is broken by fine static world-space variation; its geometric mask
    # moves advectively with the regular waves, never randomized per frame.
    granular_foam = _ramp(nodes, links, noise.outputs["Fac"], (0.42,0.49,0.46,1), (0.91,0.91,0.80,1))
    links.new(_mix(nodes, links, foam, sea, granular_foam), shader.inputs["Base Color"])
    rough = _ramp(nodes, links, foam, (0.19,0.19,0.19,1), (0.73,0.73,0.73,1))
    links.new(rough, shader.inputs["Roughness"])
    transmission = _ramp(nodes, links, foam, (0.14,0.14,0.14,1), (0.0,0.0,0.0,1))
    links.new(transmission, shader.inputs["Transmission Weight"])
    shader.inputs["IOR"].default_value = 1.333
    shader.inputs["Specular IOR Level"].default_value = 0.47
    # Restrained water-ripple surface normals; large waves are actual geometry.
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.026
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def _dune_grass(bpy, target, seed):
    rng = random.Random(seed ^ 0xBC18)
    verts, faces = [], []
    # Sparse clumps only above tidal sand, framing the walk without filling
    # or cross-blocking it. No high-cost grass field, no imported assets.
    for _ in range(220):
        y = rng.uniform(-18.0, 130.0)
        x = shoreline_x(y) + rng.uniform(8.3, 25.0)
        for _ in range(rng.randint(8, 19)):
            px, py = x + rng.uniform(-.22,.22), y + rng.uniform(-.22,.22)
            z = sand_height(px, py)
            a, height = rng.uniform(0, TAU), rng.uniform(0.16,0.48)
            ca, sa = math.cos(a), math.sin(a)
            width, bend = rng.uniform(.006,.014), rng.uniform(.08,.22)
            start = len(verts)
            for t, taper in ((0,.75),(.48,1.0),(.86,.34)):
                bx, by, bz = px+ca*bend*t*t, py+sa*bend*t*t, z+height*(t-.16*t*t)
                verts.extend(((bx-sa*width*taper,by+ca*width*taper,bz),
                              (bx+sa*width*taper,by-ca*width*taper,bz)))
            verts.append((px+ca*bend, py+sa*bend, z+.84*height))
            faces.extend(((start,start+1,start+3,start+2),
                          (start+2,start+3,start+5,start+4), (start+4,start+5,start+6)))
    grass = _mesh_object(bpy, "Original shore dune grass", verts, faces, target)
    mat, _, _, shader = _material(bpy, "Warm windswept dune grass")
    shader.inputs["Base Color"].default_value = (0.155,0.20,0.054,1)
    shader.inputs["Roughness"].default_value = .86
    grass.data.materials.append(mat)
    return len(faces) // 3


def _sunset(bpy):
    from mathutils import Vector
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Original softly warm maritime sunset")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_elevation = math.radians(SUN_ELEVATION_DEG)
    sky.sun_rotation = math.radians(SUN_AZIMUTH_DEG)
    sky.sun_size = math.radians(1.15)  # soften harsh point highlights
    sky.sun_intensity = 0.65
    sky.altitude = 0.0
    sky.air_density = 1.15
    sky.aerosol_density = 1.55
    sky.ozone_density = 1.15
    background = nodes.new("ShaderNodeBackground")
    background.inputs["Strength"].default_value = 0.32
    links.new(sky.outputs["Color"], background.inputs["Color"])
    out = nodes.new("ShaderNodeOutputWorld")
    links.new(background.outputs["Background"], out.inputs["Surface"])
    # An explicit diffuse sunlight key receives the same direction as the
    # visible atmospheric sun; intentionally moderate to avoid abrasive glare.
    sun = bpy.data.lights.new("Soft sunset directional key", "SUN")
    sun.energy = 1.8
    sun.color = (1.0, .61, .32)
    sun.angle = math.radians(2.0)
    obj = bpy.data.objects.new("Soft sunset key", sun)
    scene.collection.objects.link(obj)
    obj.rotation_euler = (-Vector(sun_vector())).to_track_quat("-Z", "Y").to_euler()


def build(seed):
    """Construct reusable scene in the active empty Blender scene, no render.

    Returns only local mesh handles and bounded geometry counts. The caller
    owns engine selection, camera, output, quota, receipt, and compositing.
    """
    import bpy
    phase = wave_phases(seed)
    target = bpy.data.collections.new("Procedural OCF coastal walk")
    bpy.context.scene.collection.children.link(target)
    # Sand covers the submerged margin and extends over the distant dunes.
    offsets = _segments((-12, 14, .4), (14, 70, 1.5), (70, 260, 8))
    along = _segments((-340, -70, 5), (-70, 170, .9), (170, 620, 5))
    vertices, wetness = [], []
    for y in along:
        for d in offsets:
            x = shoreline_x(y)+d
            vertices.append((x,y,sand_height(x,y)))
            wetness.append(1.0-smoothstep(1.0,4.5,d))
    sand = _mesh_object(bpy, "Sloping intertidal beach and dune surface", vertices,
                        list(_quad_faces(len(offsets),len(along),reverse=False)), target)
    _attribute(sand.data, "ocf_coastal_wetness", wetness)
    sand.data.materials.append(sand_material(bpy))
    offshore, water_along = water_grid()
    grid = [(d,y) for y in water_along for d in offshore]
    sample = [water_sample(d,y,0.0,phase) for d,y in grid]
    water = _mesh_object(bpy, "Continuous animated ocean surface", [(x,y,z) for (d,y),(x,z,_,_) in zip(grid,sample)],
                         list(_quad_faces(len(offshore),len(water_along),reverse=True)), target)
    _attribute(water.data, "ocf_coastal_foam", [row[2] for row in sample])
    _attribute(water.data, "ocf_coastal_shallow", [row[3] for row in sample])
    water.data.materials.append(ocean_material(bpy))
    blades = _dune_grass(bpy, target, seed)
    _sunset(bpy)
    return {"water":water,"grid":grid,"phase":phase,
            "counts":{"sand_vertices":len(vertices),"water_vertices":len(grid),
                      "dune_grass_blades":blades,"external_assets":0}}


def create_camera():
    import bpy
    data = bpy.data.cameras.new("Quiet coastal eye-height camera")
    data.lens = LENS_MM
    data.sensor_width = 36.0
    data.clip_end = 2400.0
    data.dof.use_dof = False
    camera = bpy.data.objects.new("Coastal walking camera", data)
    bpy.context.scene.collection.objects.link(camera)
    bpy.context.scene.camera = camera
    return camera


def update(coastal, camera, frame):
    """Place camera and animate surf at the exact input source timestamp.

    Return JSON-compatible pose info for the caller's per-frame receipt. Repeated
    calls or out-of-order seeks reconstruct identical geometry and camera state.
    """
    from mathutils import Vector
    state = camera_state(frame)
    t = state["source_seconds"]
    coords, foam = [], []
    for d,y in coastal["grid"]:
        x,z,f,_ = water_sample(d,y,t,coastal["phase"])
        coords.extend((x,y,z))
        foam.append(f)
    mesh = coastal["water"].data
    mesh.vertices.foreach_set("co", coords)
    mesh.attributes["ocf_coastal_foam"].data.foreach_set("value", foam)
    mesh.update()
    camera.location = state["position_m"]
    camera.rotation_euler = (Vector(state["target_m"]) - camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.lens = LENS_MM
    camera.data.clip_end = 2400.0
    return {"position_m":[round(float(v),7) for v in camera.location],
            "euler_rad":[round(float(v),7) for v in camera.rotation_euler],
            "eye_height_m":EYE_HEIGHT_M,"lens_mm":LENS_MM,
            "water_clock_seconds":t,"source_clock_frozen":state["reduced_motion"]}
