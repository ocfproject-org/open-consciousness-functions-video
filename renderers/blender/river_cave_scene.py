# SPDX-License-Identifier: Apache-2.0
"""Original, deterministic river valley, waterfall and walk-through cave.

Scene construction and time evaluation are deliberately separate from I/O,
rendering, camera-clock compilation and encoding.  The existing provider owns
asset admission, frame receipts, and the exact video clock.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
import colorsys
import math
import random

SCENE_IDS = ("river", "waterfall", "cave")
# All three views occupy one continuous metric landscape.
ROUTE_BOUNDS = {"river": (0.0, 40.0), "waterfall": (40.0, 57.4), "cave": (57.4, 87.0)}
EYE_HEIGHT_M = 1.6
CAVE_START, CAVE_END = 57.6, 84.0
GALLERY_START, GALLERY_END = 54.5, 60.5
WATER_COLOR_MODES = ("natural", "energy", "rainbow")
DEFAULT_ENERGY_HUE = 195.0
RAINBOW_CYCLE_SECONDS = 24.0
WATER_LEVEL = 0.0
FALL_Y = 54.0
FALL_HEIGHT = 6.0
FLOW_SPEED = 0.68
MAX_TIME_MS = 24 * 60 * 60 * 1000
FOAM_PATCHES = 180


def smooth(a, b, value):
    t = max(0.0, min(1.0, (value - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def river_x(y):
    return 1.4 * math.sin(y / 10.0) + 0.48 * math.sin(y / 4.3)


def river_half_width(y):
    return 2.55 + 0.40 * math.sin(y / 8.0) + 1.65 * math.exp(-((y - 50.0) / 5.5) ** 2)


def east_bank(y):
    return river_x(y) + river_half_width(y)


def path_x(y):
    beside = east_bank(y) + 2.15 + 0.31 * math.sin(y / 3.6)
    # Approach stays east of the actual river until the stream ends, then
    # rounds the curtain's eastern edge, crosses the dry recessed gallery
    # behind its falling water, and enters a cave under the rock overhang.
    cave = river_x(FALL_Y) - 0.35 + 0.50 * math.sin((y - CAVE_START) / 7.5)
    blend = smooth(54.2, 58.3, y)
    return beside * (1.0 - blend) + cave * blend


def path_clearance(x, y):
    # Transverse distance to the local centerline. Widen the world-X cut
    # when the path bends sharply so its minimum perpendicular width stays
    # stable and its geometry remains physically walkable.
    slope = (path_x(y + .035) - path_x(y - .035)) / .07
    return abs(x - path_x(y)) / math.sqrt(1.0 + slope*slope)


def gallery_opening(x, y, z):
    if not 57.0 <= y <= 61.8:
        return False
    dx = abs(x - path_x(max(CAVE_START, y)))
    dz = z - path_floor(max(CAVE_START, y)) + .18
    radius = 3.10 + 0.90 * (1 - smooth(CAVE_START, CAVE_START+3.4, max(CAVE_START,y)))
    return dx < radius and -0.25 <= dz <= radius * 1.19 * math.sqrt(max(0.0, 1 - (dx/radius)**2))


def waterfall_color_settings(mode="natural", hue=DEFAULT_ENERGY_HUE):
    if mode not in WATER_COLOR_MODES:
        raise ValueError("Unknown waterfall visual color mode")
    if type(hue) not in (int,float) or not math.isfinite(hue) or not 0 <= hue < 360:
        raise ValueError("Energy hue must be finite degrees in [0,360)")
    return {"mode": mode, "energy_hue_degrees": float(hue)}


def waterfall_color_state(frame, seconds):
    settings = waterfall_color_settings(frame.get("water_color_mode", "natural"),
                                        frame.get("energy_hue_degrees", DEFAULT_ENERGY_HUE))
    # Exactly one slow 24-second rainbow cycle, downward in world Z. The
    # phase is source clock dependent and reduced motion freezes it at zero.
    phase = (seconds / RAINBOW_CYCLE_SECONDS) % 1.0 if settings["mode"] == "rainbow" else 0.0
    return {**settings, "rainbow_phase": phase}


def energy_palette(hue):
    waterfall_color_settings("energy", hue)
    h = hue / 360.0
    return tuple(colorsys.hsv_to_rgb(h, sat, value)
                 for sat, value in ((0.54, 0.30), (0.48, 0.67), (0.22, 0.91)))


def path_floor(y):
    return 0.96 + 0.17 * math.sin(y / 7.4) + 0.06 * math.sin(y / 2.2)


def terrain_height(x, y):
    d = abs(x - river_x(y)) - river_half_width(y)
    bank = -0.72 + 1.58 * smooth(-0.55, 1.30, d)
    rough = smooth(1.0, 2.9, d) * (
        0.26 * math.sin(x * 0.48 + y * 0.21)
        + 0.13 * math.cos(y * 0.65 - x * 0.23)
    )
    upland = smooth(4.0, 16.0, d) * (1.85 + 0.82 * math.sin(x * 0.12 + y * 0.18))
    # The water terminates at the cascade; upstream scenery actually rises.
    upstream = 5.6 * smooth(60.9, 66.0, y) * (1.0 - smooth(4.3, 7.1, x))
    # The dry ledge behind the plunge is held above the pool and joins
    # the actual cave floor rather than crossing the falling sheet.
    shelf_weight = smooth(54.3,55.2,y) * (1.0 - smooth(60.2,63.0,y))
    shelf_weight *= 1.0 - smooth(3.0,5.0,abs(x-river_x(FALL_Y)))
    # Keep the true rock face in front of the hill, and provide a wooded
    # distant ridge beyond the cave exit rather than the bare terrain edge.
    ridge = smooth(92, 143, y) * (7.0 + 3.1 * math.sin(x * 0.095 + 0.7)
                                      + 1.6 * math.cos(y * 0.14 + x * 0.11))
    raw = bank + rough + upland + upstream + ridge
    raw += max(0.0,0.78-raw)*shelf_weight
    # Excavate the actual interior floor across the full shell, not just
    # the walking line. The upstream hillside may surround the rock cave,
    # but must never fill the interior with a steep artificial dirt wall.
    interior_y = smooth(56.1, CAVE_START, y) * (1-smooth(CAVE_END,85.7,y))
    ext = abs(x-path_x(y))
    mouth_extra=.70*(1-smooth(CAVE_START,CAVE_START+3.4,max(y,CAVE_START)))
    excavation = interior_y * (1-smooth(2.65+mouth_extra,3.75+mouth_extra,ext))
    cave_floor = path_floor(y)+0.055*math.sin(y*.8+x*1.1)*smooth(.85,2.1,ext)
    raw = raw*(1-excavation)+cave_floor*excavation
    # A continuous, slowly graded path, including the cave floor. Avoid
    # invisible ramps or floating scenery even as the route leaves the bank.
    clear = (1.0 - smooth(1.15, 2.85, path_clearance(x,y))) * (1.0 - smooth(91, 118, y))
    return raw * (1.0 - clear) + path_floor(y) * clear


def ground_weights(x, y):
    d = path_clearance(x,y)
    rough_edge = 0.06 * math.sin(y * 3.5 + x)
    trail = 1.0 - smooth(0.70, 1.22, d + rough_edge)
    moss = 0.38 + 0.18 * math.sin(y * 0.34 + x * 0.62)
    moss *= 1.0 - smooth(54.0, 60.0, y) * (1.0 - smooth(80, 84, y))
    return trail, max(0.0, min(1.0, moss))


def river_surface_z(x, y, seconds):
    """Low-amplitude waves move downstream (negative y) without simulation state."""
    phase = y + FLOW_SPEED * seconds
    shore = smooth(0.0, 0.65, river_half_width(y) - abs(x - river_x(y)))
    return WATER_LEVEL + shore * (
        0.019 * math.sin(phase * 2.4 + x * 1.4 + 0.5 * math.sin(x * 3.2))
        + 0.011 * math.sin(phase * 4.1 - x * 1.7)
        + 0.006 * math.sin(phase * 7.3 + x * 4.4)
    )


def waterfall_point(u, v, seconds):
    """A gravity-fed curtain: v=0 at crest, v=1 in the pool."""
    angle = 6.0 * u - 7.0 * v + 2.8 * seconds
    edge = 0.10 * math.sin(10.2 * v + 1.5 * seconds) * math.sin(math.pi * v)
    x = river_x(FALL_Y) + (u * 2.0 - 1.0) * (1.50 + 0.29 * v + edge)
    x += (0.045 * math.sin(angle) + 0.031 * math.sin(31 * u + v * 15 - seconds * 3)) * math.sin(math.pi * v)
    # Stagger narrow falling streams across the real curved surface.
    y = FALL_Y + 2.0 * (1.0 - v**0.50) + 0.055 * math.cos(angle)
    y += (0.06 * math.sin(40.8 * u + 3.0 * v - 1.9 * seconds)
          + 0.031 * math.sin(83 * u - 11 * v + 2.5 * seconds)) * math.sin(math.pi * v)
    z = FALL_HEIGHT * (1.0 - v**1.60) + 0.01
    return x, y, z


def cave_radius(y, theta):
    # Larger fractures and fine, irregular ribs in a continuous shell;
    # clamp the inner radius to a generous walking passage.
    mouth_extra = .72 * (1-smooth(CAVE_START,CAVE_START+3.4,y))
    return max(2.48, (2.92 + mouth_extra + 0.20 * math.sin(y * 0.61 + theta * 3.0)
                     + 0.13 * math.sin(y * 1.23 - theta * 5.0)
                     + 0.11 * math.sin(y * 2.3 + theta * 9.0)
                     + 0.067 * math.cos(y * 3.7 - theta * 14.0)))


def cave_vertex(y, theta, *, outer=False):
    radius = cave_radius(y, theta)
    # Irregular crown and substantial shell thickness, with an open mouth
    # and walk-through exit. Bottom edges are embedded below the path.
    rad = radius + (1.65 + 0.85 * (0.5 + 0.5 * math.sin(y * 0.37 + theta * 3.1)) if outer else 0.0)
    z = path_floor(y) - 0.18 + (rad * 1.19) * math.sin(theta)
    x = path_x(y) + rad * math.cos(theta)
    return x, y, z


def _route_table(start, stop, step=0.10):
    count = math.ceil((stop - start) / step)
    ys = [start + (stop - start) * i / count for i in range(count + 1)]
    distances = [0.0]
    for a, b in zip(ys, ys[1:]):
        distances.append(distances[-1] + math.hypot(path_x(b) - path_x(a), b - a))
    return ys, distances


_ROUTE_TABLES = {scene: _route_table(*bounds) for scene, bounds in ROUTE_BOUNDS.items()}


def route_y(scene_id, distance_m, *, hold=False):
    """Distance along the authored path, not a parameter-dependent camera speed."""
    if scene_id not in _ROUTE_TABLES:
        raise ValueError("Unknown river valley scene")
    if type(distance_m) not in (int, float) or not math.isfinite(distance_m) or distance_m < 0:
        raise ValueError("Invalid camera distance")
    ys, ds = _ROUTE_TABLES[scene_id]
    distance_m = 0.0 if hold else min(distance_m, ds[-1])
    index = min(len(ys) - 2, bisect_right(ds, distance_m) - 1)
    t = (distance_m - ds[index]) / (ds[index + 1] - ds[index])
    return ys[index] + t * (ys[index + 1] - ys[index])


def route_length(scene_id):
    return _ROUTE_TABLES[scene_id][1][-1]


def journey_distance_at_y(y):
    distance=0.0
    for name in SCENE_IDS:
        ys,ds=_ROUTE_TABLES[name]
        if y>=ys[-1]:
            distance+=ds[-1]
            continue
        if y<=ys[0]:
            return distance
        i=min(len(ys)-2,bisect_right(ys,y)-1)
        t=(y-ys[i])/(ys[i+1]-ys[i])
        return distance + ds[i]+t*(ds[i+1]-ds[i])
    return distance


@dataclass(frozen=True)
class ScenicPose:
    position: tuple
    target: tuple
    water_seconds: float
    scene_y: float


def _view_target(x, y):
    # Look along the curving route instead of cutting across the rock
    # overhang. In the gallery a spatially eased glance reveals the falling
    # curtain from the side/back, then returns toward the cave passage.
    look_ahead = 6.2 - 3.6 * smooth(48.0,54.0,y) + 2.5 * smooth(59.0,65.0,y)
    look_y = min(92.0, y + look_ahead)
    look_x = 0.88 * path_x(look_y) + 0.12 * x
    # Beside the valley, a mild, fixed leftward view reveals actual water;
    # it eases back to the trail direction before entering the cave.
    glimpse = (1.0 - smooth(42.0, 55.0, y)) * 1.65
    reveal = 0.76 * smooth(25.0, 38.0, y) * (1.0 - smooth(46.0, 55.0, y))
    look_x -= glimpse
    target_z = path_floor(look_y) + 1.53
    # Deliberate gentle glance along the river at its cascade; weight
    # transitions in *space*, not at the scene cut. Return to the portal
    # direction before entering the cave, without a sudden whip pan.
    look_x = look_x * (1.0 - reveal) + river_x(FALL_Y) * reveal
    look_y = look_y * (1.0 - reveal) + (FALL_Y + 0.4) * reveal
    target_z = target_z * (1.0 - reveal) + 2.9 * reveal
    gallery_glance = 0.62 * smooth(50.0,55.3,y) * (1.0 - smooth(55.6,58.9,y))
    if gallery_glance:
        # Blend unit view directions, avoiding a close-aim singularity as
        # the walk approaches the gallery and looks through the flowing sheet.
        eye_z = path_floor(y) + EYE_HEIGHT_M
        a = (look_x-x, look_y-y, target_z-eye_z)
        b = (river_x(FALL_Y)-x, FALL_Y+.15-y, 2.9-eye_z)
        la,lb = math.sqrt(sum(q*q for q in a)),math.sqrt(sum(q*q for q in b))
        v = tuple((1-gallery_glance)*aa/la + gallery_glance*bb/lb for aa,bb in zip(a,b))
        look_x,look_y,target_z = (x+5.0*v[0], y+5.0*v[1], eye_z+5.0*v[2])
    return look_x, look_y, target_z


def scenic_pose(frame):
    """Evaluate directly from a verified source frame; seek/resume is deterministic."""
    if type(frame.get("reduced_motion")) is not bool:
        raise ValueError("Expected explicit reduced-motion state")
    reduced = frame["reduced_motion"]
    stamp = frame["source_time_ms"]
    if (type(stamp.get("numerator")) is not int or type(stamp.get("denominator")) is not int
            or stamp["denominator"] <= 0):
        raise ValueError("Expected exact rational source timestamp")
    ms = Fraction(stamp["numerator"], stamp["denominator"])
    if not 0 <= ms <= MAX_TIME_MS:
        raise ValueError("Scene timestamp outside supported bound")
    scene = frame["scene_id"]
    y = route_y(scene, frame["camera_distance_m"], hold=reduced)
    x = path_x(y)
    eye_z = path_floor(y) + EYE_HEIGHT_M
    target = _view_target(x, y)
    if y > 55.3:
        # Rotate along a generous physical arc rather than at the steep
        # bend or region boundary. The observer can see the side/back of
        # the water and then face into the cave before crossing its arch.
        ay=55.3
        ax=path_x(ay)
        anchor=_view_target(ax,ay)
        a_yaw=math.atan2(anchor[0]-ax,anchor[1]-ay)
        a_pitch=math.atan2(anchor[2]-(path_floor(ay)+EYE_HEIGHT_M),math.hypot(anchor[0]-ax,anchor[1]-ay))
        ahead_y=y+4.5
        dx=path_x(ahead_y)-x
        dyaw=math.atan2(dx,ahead_y-y)
        dpitch=math.atan2(path_floor(ahead_y)+1.53-eye_z,math.hypot(dx,ahead_y-y))
        blend=smooth(journey_distance_at_y(ay),journey_distance_at_y(59.1),journey_distance_at_y(y))
        yaw,pitch=a_yaw*(1-blend)+dyaw*blend,a_pitch*(1-blend)+dpitch*blend
        target=(x+5*math.cos(pitch)*math.sin(yaw),y+5*math.cos(pitch)*math.cos(yaw),eye_z+5*math.sin(pitch))
    return ScenicPose((x, y, eye_z), target, 0.0 if reduced else float(ms / 1000), y)


def _mesh(name, target, vertices, faces, material=None):
    import bpy
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    target.objects.link(obj)
    if material is not None:
        data.materials.append(material)
    for face in data.polygons:
        face.use_smooth = True
    return obj


def _grid_faces(nx, ny):
    return [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
            for j in range(ny - 1) for i in range(nx - 1)]


def _terrain(root, expected, target):
    from nature_scene import textured_ground
    nx, ny, step = 185, 330, 0.55
    verts = [(-50.6 + i * step, -17.0 + j * step, 0.0)
             for j in range(ny) for i in range(nx)]
    verts = [(x, y, terrain_height(x, y)) for x, y, _ in verts]
    obj = _mesh("Continuous river valley terrain and trail", target, verts, _grid_faces(nx, ny),
                textured_ground(root, expected))
    mesh = obj.data
    colors = mesh.color_attributes.new(name="ocf_cover", type="FLOAT_COLOR", domain="POINT")
    colors.data.foreach_set("color", [c for x, y, _ in verts for c in (*ground_weights(x, y), 0.0, 1.0)])
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [c for loop in mesh.loops
                               for c in (verts[loop.vertex_index][0] / 2.5,
                                         verts[loop.vertex_index][1] / 2.5)])
    return obj


def _material(name, color, roughness, *, metallic=0.0, transmission=0.0, bump=0.0,
              water=False, cascade=False):
    import bpy
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, links = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    shader = n.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = (*color, 1.0)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Transmission Weight"].default_value = transmission
    if water:
        shader.inputs["IOR"].default_value = 1.333
    out = n.new("ShaderNodeOutputMaterial")
    links.new(shader.outputs["BSDF"], out.inputs["Surface"])
    if bump:
        tex = n.new("ShaderNodeTexCoord")
        mapping = n.new("ShaderNodeMapping")
        mapping.name = "OCF source clock offset"
        links.new(tex.outputs["Object"], mapping.inputs["Vector"])
        mapping.inputs["Scale"].default_value = ((9.0, 2.0, 0.45) if cascade else
                                                     (1.7, 1.05, 1.3) if water else (0.6, 0.6, 1.4))
        noise = n.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 5.4 if water else 3.4
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.63
        links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        bump_node = n.new("ShaderNodeBump")
        bump_node.inputs["Strength"].default_value = 0.16 if water else 0.5
        bump_node.inputs["Distance"].default_value = bump
        links.new(noise.outputs["Fac"], bump_node.inputs["Height"])
        links.new(bump_node.outputs["Normal"], shader.inputs["Normal"])
        ramp = n.new("ShaderNodeValToRGB")
        if cascade:
            ramp.color_ramp.elements[0].position = 0.22
            ramp.color_ramp.elements[0].color = (0.19, 0.36, 0.34, 1)
            ramp.color_ramp.elements[1].position = 0.78
            ramp.color_ramp.elements[1].color = (0.86, 0.92, 0.87, 1)
            ramp.color_ramp.elements.new(0.53).color = (0.53, 0.72, 0.68, 1)
        elif water:
            ramp.color_ramp.elements[0].color = (0.025, 0.085, 0.071, 1)
            ramp.color_ramp.elements[1].color = (0.075, 0.18, 0.135, 1)
        else:
            # Broad limestone strata, rather than high-contrast speckle.
            ramp.color_ramp.elements[0].color = (0.115, 0.128, 0.099, 1)
            ramp.color_ramp.elements[1].color = (0.28, 0.26, 0.205, 1)
        links.new(noise.outputs["Fac"], ramp.inputs[0])
        links.new(ramp.outputs[0], shader.inputs["Base Color"])
    return mat


def _configure_waterfall_color(material, mode, hue):
    """Customize only cascade shading, retaining its actual flowing mesh."""
    settings = waterfall_color_settings(mode, hue)
    if mode == "natural":
        return
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    natural = next(n for n in nodes if n.type == "VALTORGB")
    if mode == "energy":
        stops = energy_palette(hue)
        for element, rgb in zip(sorted(natural.color_ramp.elements,key=lambda e:e.position),stops):
            element.color = (*rgb,1.0)
        links.new(natural.outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = 0.065
        return
    geometry = nodes.new("ShaderNodeNewGeometry")
    separate = nodes.new("ShaderNodeSeparateXYZ")
    links.new(geometry.outputs["Position"],separate.inputs["Vector"])
    vertical = nodes.new("ShaderNodeMath")
    vertical.operation = "MULTIPLY"
    vertical.inputs[1].default_value = 1.0/FALL_HEIGHT
    links.new(separate.outputs["Z"],vertical.inputs[0])
    phase = nodes.new("ShaderNodeValue")
    phase.name = "OCF waterfall rainbow phase"
    phase.outputs[0].default_value = 0.0
    add = nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    links.new(vertical.outputs[0],add.inputs[0])
    links.new(phase.outputs[0],add.inputs[1])
    wrap = nodes.new("ShaderNodeMath")
    wrap.operation = "FRACT"
    links.new(add.outputs[0],wrap.inputs[0])
    rainbow = nodes.new("ShaderNodeValToRGB")
    rainbow.name = "Soft continuous waterfall rainbow"
    ramp = rainbow.color_ramp
    ramp.interpolation = "EASE"
    # Muted, luminous tint instead of a saturated neon surface or flashes.
    stops = [(*colorsys.hsv_to_rgb(i/6, 0.60, 0.86),1.0) for i in range(6)]
    ramp.elements[0].color = stops[0]
    ramp.elements[1].color = stops[0]
    for i in range(1,6):
        ramp.elements.new(i/6).color = stops[i]
    links.new(wrap.outputs[0],rainbow.inputs[0])
    mix = nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MIX"
    mix.inputs[0].default_value = 0.75
    links.new(natural.outputs["Color"],mix.inputs[1])
    links.new(rainbow.outputs["Color"],mix.inputs[2])
    links.new(mix.outputs[0],shader.inputs["Base Color"])
    links.new(mix.outputs[0],shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = 0.045


def _river_vertices(seconds):
    nx, ny = 33, 286
    return [(x, y, river_surface_z(x, y, seconds))
            for j in range(ny)
            for y in [-16.5 + (FALL_Y + 16.5) * j / (ny - 1)]
            for i in range(nx)
            for x in [river_x(y) + (2 * i / (nx - 1) - 1) * (river_half_width(y) + 0.06)]]


def _fall_vertices(seconds):
    return [waterfall_point(i / 32, j / 46, seconds)
            for j in range(47) for i in range(33)]


def _headwater_vertices(seconds):
    # Meet the moving crest exactly, then continue upstream across the rock
    # shelf. A waterfall is not a floating curtain disconnected from water.
    verts = []
    for j in range(41):
        t = j / 40
        for i in range(33):
            x, y, z = waterfall_point(i / 32, 0.0, seconds)
            y += 12.0 * t
            x += 0.32 * math.sin(t * math.pi) * (2.0 * i / 32 - 1.0)
            z += 0.014 * math.sin(t * 17.0 + seconds * 1.8 + x) * math.sin(t * math.pi)
            verts.append((x, y, z))
    return verts


def _cliff_profile(x):
    # Vary the real skyline, easing the ridge into the valley on both sides.
    middle = (6.48 + 0.35 * math.sin(x * 0.45 + 0.7)
              + 0.20 * math.sin(x * 1.63))
    center = river_x(FALL_Y)
    notch = 0.77 * math.exp(-((x - center) / 1.72) ** 4)
    left = smooth(-24.5, -18.0, x)
    right = 1.0 - smooth(3.8, 5.6, x)
    return 1.0 + (middle - notch - 1.0) * left * right


def _cliff_front_point(x, t):
    z = -0.48 + (_cliff_profile(x) + 0.48) * t
    facet = (0.34 * math.sin(x * 0.78 + z * 1.7)
             + 0.18 * math.cos(x * 1.7 - z * 1.1)
             + 0.07 * math.sin(x * 5.2 + z * 3.8))
    center = river_x(FALL_Y)
    # Overhanging bedrock at the waterfall crest remains where the
    # headwater meets it. Its lower face is recessed into a dry gallery.
    recessed = (0.60 + 3.85*(1.0-smooth(.69,.96,t))) * math.exp(-((x-center)/3.9)**4)
    y = 55.15 + 0.82*t + recessed + facet * (1.0 - 0.42*min(1.0,recessed))
    return x, y, z


def _ledge(target, rock):
    # Connect the cliff's actual upper edge to a solid bedrock shelf. The
    # channel directly beneath the crest sits slightly lower than water.
    nx, ny = 111, 43
    verts = []
    center = river_x(FALL_Y)
    for j in range(ny):
        t = j / (ny - 1)
        for i in range(nx):
            x = -24.5 + i * 30.1 / (nx - 1)
            _, y0, z0 = _cliff_front_point(x, 1.0)
            y = y0 + 13.0 * t
            channel = 1 - smooth(1.45, 2.4, abs(x - center))
            flank = smooth(-24.5, -18.0, x) * (1 - smooth(3.8, 5.6, x))
            high = 5.82 + 0.72 * (1 - channel) + 0.18 * math.sin(x * 0.6 + y * 0.4)
            destination = high * flank + terrain_height(x, y) * (1-flank)
            z = z0 * (1-t) + destination * t
            z = z * (1 - channel * smooth(0, 0.13, t)) + 5.82 * channel * smooth(0, 0.13, t)
            verts.append((x, y, z))
    return _mesh("Joined natural bedrock shelf", target, verts, _grid_faces(nx, ny), rock)

def _foam_vertices(seconds, seed):
    # Broken frothy ribbons hugging the actual plunge pool, with small
    # irregular stable patches rather than circular bright coin shapes.
    rng = random.Random(seed ^ 0xDAF2)
    verts = []
    for i in range(FOAM_PATCHES):
        ox = rng.uniform(-1.77, 1.77)
        baseline = (rng.uniform(FALL_Y - 0.60, FALL_Y - 0.12) if i < 70 else
                    rng.uniform(FALL_Y - 3.8, FALL_Y - 0.12))
        phase = rng.uniform(0, math.tau) + seconds * 0.85
        x = river_x(baseline) + ox + 0.10 * math.sin(phase)
        y = baseline + 0.15 * math.sin(phase + 0.5)
        rx = rng.uniform(0.035, 0.17)
        ry = rng.uniform(0.015, 0.055)
        jitter = rng.uniform(0, math.tau)
        for k in range(8):
            angle = math.tau * k / 8
            ragged = 0.84 + 0.14 * math.sin(angle * 3 + jitter)
            px, py = x + ragged * rx * math.cos(angle), y + ragged * ry * math.sin(angle)
            verts.append((px, py, river_surface_z(px, py, seconds) + 0.010))
    return verts


def _cliff(target, rock):
    nx, nz = 111, 44
    verts = [_cliff_front_point(-24.5 + i * 30.1 / (nx - 1), j / (nz - 1))
             for j in range(nz) for i in range(nx)]
    # Carve the actual open arched portal through the recessed rock face.
    # Preserve the overhanging crest and the adjoining headwater shelf.
    faces = []
    for face in _grid_faces(nx, nz):
        center = tuple(sum(verts[i][axis] for i in face)/4 for axis in range(3))
        if gallery_opening(*center) or any(gallery_opening(*verts[i]) for i in face):
            continue
        faces.append(face)
    return _mesh("Joined waterfall bedrock cliff with rear cave opening", target, verts, faces, rock)


def _cave(target, rock):
    # Mesh both inner and outer curved shells and close the open edges at the
    # rim only. The arched portal itself remains unobstructed.
    ntheta, ny = 61, 128
    ys = [CAVE_START + (CAVE_END - CAVE_START) * j / (ny - 1) for j in range(ny)]
    angles = [math.pi * i / (ntheta - 1) for i in range(ntheta)]
    layer_size = ny * ntheta
    verts = [cave_vertex(y, theta, outer=outer)
             for outer in (False, True) for y in ys for theta in angles]
    # Increasing angle then y gives an inward radial normal, i.e. facing
    # the open passage. Reverse the outer layer for the exposed rock face.
    inner_faces = _grid_faces(ntheta, ny)
    faces = list(inner_faces)
    faces.extend(tuple(v + layer_size for v in reversed(f)) for f in inner_faces)
    for j in (0, ny - 1):
        for i in range(ntheta - 1):
            a, b = j * ntheta + i, j * ntheta + i + 1
            rim = (a, b, b + layer_size, a + layer_size)
            faces.append(rim if j == 0 else tuple(reversed(rim)))
    for i in (0, ntheta - 1):
        for j in range(ny - 1):
            a, b = j * ntheta + i, (j + 1) * ntheta + i
            faces.append((a, b, b + layer_size, a + layer_size))
    return _mesh("Irregular open-ended limestone cave shell", target, verts, faces, rock)


def _scatter(prototypes, target, seed):
    import bpy
    from mathutils import Quaternion, Vector
    rng = random.Random(seed ^ 0xA63D)
    counts = {"fir": 0, "fern": 0, "rock": 0, "sapling": 0}
    tree_pts = []
    z_axis = Vector((0, 0, 1))

    def allowed(x, y, clearance):
        return (abs(x - river_x(y)) > river_half_width(y) + 0.48 + clearance
                and path_clearance(x,y) > 1.20 + clearance
                and not (54 < y < 86 and path_clearance(x,y) < 4.95 + clearance)
                and not (54.2 < y < 60 and x < 5.5))

    def add(key, src, x, y, scale, embed):
        rotation = Quaternion(z_axis, rng.uniform(0, math.tau)) @ src.rotation_euler.to_quaternion()
        scales = Vector(tuple(v * scale for v in src.scale))
        bounds = [rotation @ Vector(tuple(c * s for c, s in zip(co, scales)))
                  for co in src.bound_box]
        footprint = max(math.hypot(v.x, v.y) for v in bounds)
        # The mature-tree canopy may extend harmlessly high above the trail.
        # Ground-level scans cannot overlap the actual walking corridor.
        if key != "fir" and not allowed(x, y, min(2.5, footprint)):
            return
        obj = bpy.data.objects.new(f"Valley {key} {counts[key]:03d}", src.data)
        target.objects.link(obj)
        min_z = min(v.z for v in bounds)
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion, obj.scale = rotation, scales
        obj.location = (x, y, terrain_height(x, y) - min_z - embed)
        counts[key] += 1

    # Close, irregular mature trees and a denser distant grove.
    for i in range(3200):
        if counts["fir"] >= 265:
            break
        y = rng.uniform(-9, 148)
        x = rng.uniform(-33, 37)
        if not allowed(x, y, 1.05) or any((x - a)**2 + (y - b)**2 < 3.25**2 for a, b in tree_pts):
            continue
        near = abs(x - path_x(y)) < 11 and y < 55
        lod, variant = (1 if near else 2), rng.choice("abc")
        add("fir", prototypes[f"fir_tree_01_{variant}_LOD{lod}"], x, y, rng.uniform(0.65, 1.19), 0.08)
        tree_pts.append((x, y))
    for i in range(620):
        y = rng.uniform(-3, 87)
        x = path_x(y) + rng.choice((-1, 1)) * rng.uniform(1.75, 6.5)
        if not allowed(x, y, 0.18):
            continue
        if i % 16 == 0 and counts["sapling"] < 22 and allowed(x, y, 0.65):
            add("sapling", prototypes[f"pine_sapling_small_{rng.choice('abc')}"], x, y,
                rng.uniform(0.72, 1.16), 0.03)
        elif i % 5 == 0:
            add("rock", prototypes[f"rock_moss_set_01_rock{rng.randint(1,6):02}"], x, y,
                rng.uniform(0.13, 0.46), 0.09)
        else:
            add("fern", prototypes[f"fern_02_{rng.choice('abcd')}"], x, y,
                rng.uniform(0.58, 1.15), 0.015)
    # Irregular forest edge near both sides of the river, not evenly
    # planted rows, with low mossy rocks at the actual bank line.
    for i in range(250):
        y = rng.uniform(-2, 54)
        side = rng.choice((-1, 1))
        x = river_x(y) + side * (river_half_width(y) + rng.uniform(0.45, 1.6))
        if path_clearance(x,y) < 1.15 or terrain_height(x, y) < 0.05:
            continue
        if i % 4 == 0:
            add("rock", prototypes[f"rock_moss_set_01_rock{rng.randint(1,6):02}"],
                x, y, rng.uniform(0.12, 0.35), 0.085)
        else:
            add("fern", prototypes[f"fern_02_{rng.choice('abcd')}"], x, y,
                rng.uniform(0.55, 1.07), 0.015)
    # Lower foliage beyond the shoreline grass makes the young forest
    # edge feel layered while keeping the actual trail clear.
    for i in range(250):
        y = rng.uniform(-3, 54)
        x = river_x(y) + rng.choice((-1,1))*(river_half_width(y)+rng.uniform(2.9,10.2))
        if not allowed(x, y, 0.55):
            continue
        if i % 13 == 0:
            add("sapling", prototypes[f"pine_sapling_small_{rng.choice('abc')}"],
                x,y,rng.uniform(.75,1.40), .03)
        else:
            add("fern", prototypes[f"fern_02_{rng.choice('abcd')}"],x,y,rng.uniform(.6,1.3),.015)
    return counts


def _bank_grass(target, seed):
    """Original clustered tapered grass/reeds, not a uniform trimmed lawn."""
    import bpy
    rng = random.Random(seed ^ 0xB67)
    verts, faces, colors = [], [], []
    def blade(x, y, scale, reed=False):
        d = abs(x - river_x(y)) - river_half_width(y)
        if (path_clearance(x,y) < 1.15 or d < 0.14
                or (54 < y < 86 and path_clearance(x,y) < 5.6)):
            return
        z = terrain_height(x, y) - 0.012
        if z < 0.08:
            return
        theta = rng.uniform(0, math.tau)
        length = rng.uniform(0.10, 0.34) * scale * (1.72 if reed else 1)
        lean = rng.uniform(0.045, 0.23) * scale
        width = rng.uniform(0.006, 0.013 if reed else 0.019) * scale
        dx, dy = math.cos(theta), math.sin(theta)
        shade = rng.uniform(0.72, 1.32)
        root = (0.036 * shade, 0.087 * shade, 0.014 * shade)
        tip = (0.13 * shade, 0.30 * shade, 0.051 * shade)
        start = len(verts)
        for t, taper in ((0., 0.72), (0.40, 1.0), (0.74, 0.48)):
            cx, cy = x + dx * lean * t*t, y + dy * lean * t*t
            zz = z + length * (t - 0.18*t*t)
            for sign in (-1, 1):
                verts.append((cx - dy * width * taper * sign, cy + dx * width * taper * sign, zz))
                colors.append(tuple(a + (b - a)*t for a,b in zip(root,tip)) + (1.0,))
        verts.append((x + dx*lean, y + dy*lean, z + length*0.82))
        colors.append(tip + (1.0,))
        faces.extend(((start,start+1,start+3,start+2), (start+2,start+3,start+5,start+4),
                      (start+4,start+5,start+6)))
    for i in range(7400):
        y = rng.uniform(-5, 58)
        side = rng.choice((-1,1))
        d = rng.uniform(0.35, 5.1)
        x = river_x(y) + side*(river_half_width(y) + d)
        if rng.random() < 0.18 + 0.12 * math.sin(x*0.8 + y*0.31):
            continue
        for k in range(rng.randint(3,7)):
            blade(x+rng.uniform(-0.22,0.22),y+rng.uniform(-0.20,0.20),
                  rng.uniform(0.65,1.3), reed=d<0.85)
    for i in range(3600):
        y = rng.uniform(1, 100)
        x = path_x(y) + rng.choice((-1,1))*rng.uniform(1.25,4)
        for k in range(rng.randint(2,5)):
            blade(x+rng.uniform(-.18,.18),y+rng.uniform(-.19,.19),rng.uniform(.68,1.1))
    mat = bpy.data.materials.new("Living riverbank blades with soft transmission")
    mat.use_nodes = True
    n, links = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    attr = n.new("ShaderNodeVertexColor")
    attr.layer_name = "blade_color"
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = .82
    bsdf.inputs["Specular IOR Level"].default_value = .18
    translucence = n.new("ShaderNodeBsdfTranslucent")
    links.new(attr.outputs["Color"], translucence.inputs["Color"])
    blend = n.new("ShaderNodeMixShader")
    blend.inputs[0].default_value = .18
    links.new(bsdf.outputs[0], blend.inputs[1])
    links.new(translucence.outputs[0], blend.inputs[2])
    out = n.new("ShaderNodeOutputMaterial")
    links.new(blend.outputs[0], out.inputs["Surface"])
    obj = _mesh("Lush irregular riverbank grass and reeds", target, verts, faces, mat)
    field = obj.data.color_attributes.new(name="blade_color", type="FLOAT_COLOR", domain="POINT")
    field.data.foreach_set("color", [v for rgba in colors for v in rgba])
    return len(verts)//7


def _rock_formations(prototypes, target, seed):
    """Use real approved scanned moss stones as irregular exposed outcrops."""
    import bpy
    from mathutils import Quaternion, Vector
    rng = random.Random(seed ^ 0xE81)
    counts = {"bank_stone": 0, "cliff_boulder": 0, "portal_boulder": 0, "loose_cave_stone": 0}
    z_axis = Vector((0,0,1))
    def place(kind, x, y, z, scale):
        src = prototypes[f"rock_moss_set_01_rock{rng.randint(1,6):02}"]
        rot = Quaternion(z_axis, rng.uniform(0,math.tau)) @ src.rotation_euler.to_quaternion()
        scales = Vector((src.scale.x*scale, src.scale.y*scale, src.scale.z*scale*rng.uniform(.88,1.24)))
        coords = [rot @ Vector(tuple(v * q for v,q in zip(p, scales))) for p in src.bound_box]
        width = max(abs(p.x) for p in coords)
        # Preserve the unobstructed walking corridor and real fall visibility.
        if path_clearance(x,y) < 1.20 + width:
            return
        if kind == "cliff_boulder" and abs(x-river_x(FALL_Y)) < 3.1 + width:
            return
        if (kind == "portal_boulder" and CAVE_START-0.8 <= y <= CAVE_END+0.8
                and path_clearance(x,y) - width < 6.0):
            # Exterior boulders must not appear detached/intersecting the
            # visible interior cave face.
            return
        obj = bpy.data.objects.new(f"{kind} {counts[kind]:03}", src.data)
        target.objects.link(obj)
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion, obj.scale = rot, scales
        min_z = min(p.z for p in coords)
        if kind in ("bank_stone", "loose_cave_stone"):
            lower = [p for p in coords if p.z < min_z + .20 * (max(v.z for v in coords) - min_z + 1e-4)]
            anchored_z = min(terrain_height(x + p.x, y + p.y) - p.z for p in lower)
            obj.location = (x,y,anchored_z - .07*scale)
        else:
            obj.location = (x,y,z-min_z-0.18*scale)
        counts[kind] += 1
    for i in range(165):
        y = rng.uniform(-4, 54)
        side = rng.choice((-1,1))
        x = river_x(y) + side*(river_half_width(y) + rng.uniform(.22,.95))
        place("bank_stone",x,y,terrain_height(x,y),rng.uniform(.13,.50) if i%7 else rng.uniform(.60,.92))
    center = river_x(FALL_Y)
    for layer in range(3):
        for side in (-1,1):
            for i in range(20 if side < 0 else 10):
                x = center + side*rng.uniform(2.5, 15 if side<0 else 5.7)
                if x > 5.2:
                    continue
                _, y, _ = _cliff_front_point(x, (layer+.28)/3)
                z = max(terrain_height(x, y-.6), (layer*1.66)-0.08)
                place("cliff_boulder",x,y-rng.uniform(.05,.62),z,rng.uniform(.75,1.60))
    for i in range(48):
        y = rng.uniform(53.8, 85.0)
        x = path_x(y) + rng.choice((-1,1))*rng.uniform(4.5,8.0)
        if abs(x-river_x(FALL_Y)) < 2.2:
            continue
        place("portal_boulder",x,y,terrain_height(x,y),rng.uniform(.60,1.60))
    for i in range(110):
        y = rng.uniform(58.1, 83.8)
        x = path_x(y) + rng.choice((-1,1))*rng.uniform(1.22,2.15)
        place("loose_cave_stone",x,y,terrain_height(x,y),rng.uniform(.06,.19))
    return counts


def _layer_stone(material):
    """Irregular sediment fissures and color variation on actual rock geometry."""
    n, links = material.node_tree.nodes, material.node_tree.links
    existing = next(node for node in n if node.type == "BSDF_PRINCIPLED")
    coord = n.new("ShaderNodeTexCoord")
    scale = n.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (1.1, 1.1, 2.6)
    links.new(coord.outputs["Object"], scale.inputs[0])
    cracks = n.new("ShaderNodeTexVoronoi")
    cracks.feature = "DISTANCE_TO_EDGE"
    cracks.inputs["Scale"].default_value = 1.8
    # Domain-warp the cells; natural fissures are broken and irregular,
    # not the uniform tiled pattern from the first still.
    warp = n.new("ShaderNodeTexNoise")
    warp.inputs["Scale"].default_value = 2.8
    warp.inputs["Detail"].default_value = 2.2
    links.new(scale.outputs["Vector"], warp.inputs["Vector"])
    warp_strength = n.new("ShaderNodeVectorMath")
    warp_strength.operation = "SCALE"
    warp_strength.inputs[3].default_value = 0.68
    links.new(warp.outputs["Color"], warp_strength.inputs[0])
    warped = n.new("ShaderNodeVectorMath")
    warped.operation = "ADD"
    links.new(scale.outputs["Vector"], warped.inputs[0])
    links.new(warp_strength.outputs["Vector"], warped.inputs[1])
    links.new(warped.outputs["Vector"], cracks.inputs["Vector"])
    seams = n.new("ShaderNodeValToRGB")
    seams.color_ramp.elements[0].position = 0.008
    seams.color_ramp.elements[0].color = (0.52, 0.47, 0.39, 1)
    seams.color_ramp.elements[1].position = 0.054
    seams.color_ramp.elements[1].color = (0.94, 0.94, 0.91, 1)
    links.new(cracks.outputs["Distance"], seams.inputs[0])
    broad = n.new("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = 0.82
    broad.inputs["Detail"].default_value = 3.4
    links.new(coord.outputs["Object"], broad.inputs["Vector"])
    tone = n.new("ShaderNodeValToRGB")
    tone.color_ramp.elements[0].color = (0.105, 0.112, 0.083, 1)
    tone.color_ramp.elements[1].color = (0.32, 0.275, 0.205, 1)
    tone.color_ramp.elements.new(0.49).color = (0.188, 0.185, 0.145, 1)
    links.new(broad.outputs["Fac"], tone.inputs[0])
    combine = n.new("ShaderNodeMixRGB")
    combine.blend_type = "MULTIPLY"
    combine.inputs[0].default_value = 0.27
    links.new(tone.outputs[0], combine.inputs[1])
    links.new(seams.outputs[0], combine.inputs[2])
    links.new(combine.outputs[0], existing.inputs["Base Color"])
    micro = next(node for node in n if node.type == "BUMP")
    edge = n.new("ShaderNodeBump")
    edge.inputs["Strength"].default_value = 0.12
    edge.inputs["Distance"].default_value = 0.042
    links.new(cracks.outputs["Distance"], edge.inputs["Height"])
    links.new(micro.outputs["Normal"], edge.inputs["Normal"])
    links.new(edge.outputs["Normal"], existing.inputs["Normal"])


def _plunge_mist(target):
    """Small optically thin, soft-edged natural mist where water strikes."""
    import bpy
    mat = bpy.data.materials.new("Subtle non-emissive waterfall spray")
    mat.use_nodes = True
    n, links = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    coord = n.new("ShaderNodeTexCoord")
    distance = n.new("ShaderNodeVectorMath")
    distance.operation = "DISTANCE"
    distance.inputs[1].default_value = (0.5, 0.5, 0.5)
    links.new(coord.outputs["Generated"], distance.inputs[0])
    ramp = n.new("ShaderNodeMapRange")
    ramp.clamp = True
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value = 0.05
    ramp.inputs["From Max"].default_value = 0.50
    ramp.inputs["To Min"].default_value = 0.58
    ramp.inputs["To Max"].default_value = 0.0
    links.new(distance.outputs["Value"], ramp.inputs["Value"])
    fog = n.new("ShaderNodeVolumeScatter")
    fog.inputs["Color"].default_value = (0.90, 0.94, 0.92, 1)
    fog.inputs["Anisotropy"].default_value = 0.27
    links.new(ramp.outputs["Result"], fog.inputs["Density"])
    out = n.new("ShaderNodeOutputMaterial")
    links.new(fog.outputs["Volume"], out.inputs["Volume"])
    for i, (x, y, z, sx, sy, sz) in enumerate(((river_x(FALL_Y), FALL_Y-.35, .43, 2.05, .96, .70),
                                                    (river_x(FALL_Y)+.15, FALL_Y-.75, .37, 1.35,.78,.71))):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=1, location=(x,y,z))
        obj = bpy.context.object
        obj.name = f"Soft plunge mist {i}"
        obj.scale = (sx,sy,sz)
        for own in list(obj.users_collection):
            own.objects.unlink(obj)
        target.objects.link(obj)
        obj.data.materials.append(mat)


def _cave_lights(target):
    import bpy
    # Soft, static fill emulates broad reflected daylight into the passage.
    # It does not follow the camera or pulse; no sudden dark/light adaptation.
    for i, (y, power, size) in enumerate(((59.1, 160.0, 2.1), (66.5, 85.0, 1.9),
                                         (75.8, 100.0, 1.9), (82.0, 165.0, 2.1))):
        light = bpy.data.lights.new(f"Reflected cave daylight {i}", "AREA")
        light.energy, light.size = power, size
        light.color = (0.92, 0.96, 1.0)
        obj = bpy.data.objects.new(light.name, light)
        target.objects.link(obj)
        obj.location = (path_x(y), y, path_floor(y) + 2.35)
        # area local -Z points down by default


def build_scene(root, expected, seed, *, water_color_mode="natural", energy_hue_degrees=DEFAULT_ENERGY_HUE):
    """Build into an empty admitted Blender scene; no renderer or file I/O setup."""
    from nature_scene import collection, environment, load_models
    terrain = collection("River valley and continuous trail")
    water = collection("Reflective, time-evaluated river and waterfall")
    rock = collection("Rock ledge and natural cave passage")
    vegetation = collection("Layered green woodland and mossy understory")
    _terrain(root, expected, terrain)
    water_mat = _material("River green-blue reflective water", (0.055, 0.17, 0.16),
                          0.105, metallic=0.06, transmission=0.10, bump=0.017, water=True)
    fall_mat = _material("Cascade cold water and fine broken surface", (0.62, 0.72, 0.68),
                         0.29, transmission=0.04, bump=0.065, water=True, cascade=True)
    settings = waterfall_color_settings(water_color_mode,energy_hue_degrees)
    _configure_waterfall_color(fall_mat, water_color_mode, energy_hue_degrees)
    foam_mat = _material("Quiet, soft tinted cascade foam", (0.50, 0.63, 0.59), 0.53)
    rock_mat = _material("Weathered layered slate and limestone", (0.21, 0.24, 0.20), 0.82, bump=0.087)
    river = _mesh("Flowing river", water, _river_vertices(0.0), _grid_faces(33, 286), water_mat)
    waterfall = _mesh("Continuous gravity-fed waterfall curtain", water, _fall_vertices(0.0),
                      [tuple(reversed(f)) for f in _grid_faces(33, 47)], fall_mat)
    headwater = _mesh("Headwater feeding the cascade", water, _headwater_vertices(0.0),
                      _grid_faces(33, 41), water_mat)
    foam = _mesh("Sparse foam in waterfall plunge pool", water, _foam_vertices(0.0, seed),
                 [tuple(range(i * 8, i * 8 + 8)) for i in range(FOAM_PATCHES)], foam_mat)
    _layer_stone(rock_mat)
    _cliff(rock, rock_mat)
    _ledge(rock, rock_mat)
    _plunge_mist(water)
    cave = _cave(rock, rock_mat)
    prototypes, inventory, imported_textures = load_models(root, expected)
    counts = _scatter(prototypes, vegetation, seed)
    counts["grass_blades"] = _bank_grass(vegetation, seed)
    counts.update(_rock_formations(prototypes, rock, seed))
    environment(root, expected)
    _cave_lights(rock)
    return {"river": river, "waterfall": waterfall, "headwater": headwater,
            "foam": foam, "cave": cave,
            "water_materials": (water_mat, fall_mat), "seed": seed,
            "water_color_settings": settings,
            "instance_counts": counts, "inventory": inventory,
            "imported_textures": imported_textures}


def _update_mesh(obj, verts):
    if len(verts) != len(obj.data.vertices):
        raise ValueError("Unexpected animated mesh topology change")
    obj.data.vertices.foreach_set("co", [c for xyz in verts for c in xyz])
    obj.data.update()


def apply_frame(state, camera, frame):
    """Apply one compiled source-clock frame, independent of earlier frames."""
    from mathutils import Vector
    p = scenic_pose(frame)
    _update_mesh(state["river"], _river_vertices(p.water_seconds))
    _update_mesh(state["waterfall"], _fall_vertices(p.water_seconds))
    _update_mesh(state["headwater"], _headwater_vertices(p.water_seconds))
    _update_mesh(state["foam"], _foam_vertices(p.water_seconds, state["seed"]))
    for i, mat in enumerate(state["water_materials"]):
        mapping = mat.node_tree.nodes["OCF source clock offset"]
        mapping.inputs["Location"].default_value = (0.0, 0.32 * p.water_seconds,
                                                      -0.64 * p.water_seconds if i else 0.0)
    color = waterfall_color_state(frame,p.water_seconds)
    if ({"mode":color["mode"],"energy_hue_degrees":color["energy_hue_degrees"]} !=
            state["water_color_settings"]):
        raise ValueError("Source frame waterfall color differs from constructed style")
    if color["mode"] == "rainbow":
        state["water_materials"][1].node_tree.nodes["OCF waterfall rainbow phase"].outputs[0].default_value = color["rainbow_phase"]
    camera.location = p.position
    camera.rotation_euler = (Vector(p.target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    return {"position_m": [round(float(v), 7) for v in camera.location],
            "euler_rad": [round(float(v), 7) for v in camera.rotation_euler],
            "eye_height_m": EYE_HEIGHT_M, "lens_mm": camera.data.lens,
            "water_clock_seconds": p.water_seconds, "route_y_m": p.scene_y,
            "waterfall_color": color}
