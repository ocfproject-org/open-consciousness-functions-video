# SPDX-License-Identifier: Apache-2.0
"""Original forest-edge/meadow composition, rendered by a local Blender process.

The only external inputs are exact, locally supplied Poly Haven CC0 assets.
Blender is started in factory background mode with autoexecution disabled.
Scene geometry, camera route and arrangement are independently authored here.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import struct
from pathlib import Path, PurePosixPath
import random
import sys

import bpy
from mathutils import Vector, Quaternion, Euler


MANIFEST_SHA = "846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c"
MODELS = {
    "fir_tree_01": [f"fir_tree_01_{variant}_LOD{lod}" for lod in (1, 2) for variant in "abc"],
    "pine_sapling_small": [f"pine_sapling_small_{variant}" for variant in "abc"],
    "fern_02": [f"fern_02_{variant}" for variant in "abcd"],
    "grass_bermuda_01": [f"grass_bermuda_01_medium_{variant}" for variant in "abcdef"],
    "rock_moss_set_01": [f"rock_moss_set_01_rock{i:02}" for i in range(1, 7)],
    "flower_gazania": [f"flower_gazania_{variant}_LOD1" for variant in "abc"],
    "dead_tree_trunk": ["dead_tree_trunk"],
}
USED_ASSETS = sorted([
    *MODELS, "forest_ground_05", "stony_dirt_path", "leafy_grass", "alps_field",
])
MAX_BYTES = 1_000_000_000
Z_AXIS = Vector((0, 0, 1))


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def validate_assets(root: Path):
    """Fail closed on any path escape, binary mismatch, or alternate manifest."""
    root = root.resolve(strict=True)
    manifest_file = root / "ASSET_MANIFEST.json"
    if manifest_file.is_symlink() or digest(manifest_file) != MANIFEST_SHA:
        raise ValueError("Unapproved nature asset manifest")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    expected = {}
    total = 0
    for entry in manifest["files"]:
        rel = PurePosixPath(entry["relative_path"])
        if rel.is_absolute() or ".." in rel.parts or "\\" in str(rel):
            raise ValueError("Unsafe asset path")
        path = root.joinpath(*rel.parts)
        if path.resolve(strict=True) != path or path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected asset link or path")
        if path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]:
            raise ValueError(f"Unverified asset: {rel}")
        if path in expected:
            raise ValueError("Duplicate asset path")
        expected[path] = entry
        total += entry["bytes"]
    if total != manifest["total_bytes"] or total > MAX_BYTES:
        raise ValueError("Incorrect asset quota")
    for asset in USED_ASSETS:
        if manifest["assets"][asset]["license"] != "CC0-1.0":
            raise ValueError("Unapproved asset license")
    return root, manifest, expected


def smooth(a, b, value):
    t = min(1.0, max(0.0, (value - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def path_x(y):
    # Gradual, asymmetric path bends; never an orthogonal corridor or camera rail.
    return 1.8 * math.sin((y + 3.0) / 12.0) + 0.32 * math.sin(y / 4.8)


def path_half_width(y):
    return 0.91 + 0.12 * math.sin(y * 0.13) + 0.10 * math.sin(y * 0.67)


def height(x, y):
    # Low-frequency rolling land, finer forest-floor undulations and a distant
    # ridge; damp the micro relief in the worn walking path.
    d = abs(x - path_x(y))
    near = smooth(0.5, 2.5, d)
    hills = (
        0.32 * math.sin(y * 0.115 + 0.3)
        + 0.20 * math.sin(x * 0.12 + y * 0.055)
        + near * (0.24 * math.sin(x * 0.29 - y * 0.13)
                  + 0.14 * math.sin(x * 0.53 + y * 0.37))
        + near * 0.05 * math.sin(x * 1.4 + y * 1.1)
    )
    meadow = smooth(13.0, 32.0, y)
    hills += meadow * (
        0.42 * math.sin(x * 0.09 + y * 0.08) + 0.25 * math.cos(y * 0.16)
    )
    hills += smooth(53.0, 105.0, y) * (
        2.5 + 1.9 * math.sin(x * 0.065 + 0.5) + 0.7 * math.cos(x * 0.21)
    )
    # A receding wooded ridge prevents an empty near horizon.
    hills += smooth(78.0, 158.0, y) * (
        7.5 + 4.7 * math.sin(x * 0.036 + 0.9) + 2.6 * math.cos(y * 0.086 + x * 0.043)
    )
    return hills


def ground_weights(x, y):
    d = abs(x - path_x(y))
    ragged = 0.13 * math.sin(y * 2.5 + x * 1.3) + 0.065 * math.sin(y * 5.2)
    path = (1.0 - smooth(path_half_width(y) - 0.28, path_half_width(y) + 0.43, d + ragged)) * (1.0 - smooth(61.0, 81.0, y))
    meadow = smooth(7.0, 16.0, y + 1.7 * math.sin(x * 0.2))
    # Moss and green ground cover occur in distinct forest patches, then
    # transition naturally into the grassy clearing.
    moss_patch = 0.22 + 0.16 * math.sin(x * 0.27 + y * 0.43) * math.cos(y * 0.39)
    meadow = moss_patch + (1.0 - moss_patch) * meadow
    meadow *= 1.0 - 0.55 * smooth(18.0, 32.0, abs(x - path_x(y)))
    return path, meadow


def collection(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


def image(root, relative, expected, *, color_space):
    path = root / relative
    if path not in expected:
        raise ValueError(f"Texture not admitted: {relative}")
    result = bpy.data.images.load(str(path), check_existing=True)
    result.colorspace_settings.name = color_space
    return result


def mix(nodes, links, factor, a, b, mode="MIX"):
    n = nodes.new("ShaderNodeMixRGB")
    n.blend_type = mode
    if hasattr(factor, "node"):
        links.new(factor, n.inputs[0])
    else:
        n.inputs[0].default_value = factor
    links.new(a, n.inputs[1])
    links.new(b, n.inputs[2])
    return n.outputs[0]


def textured_ground(root, expected):
    mat = bpy.data.materials.new("Original path and living forest floor")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    uv_node = nodes.new("ShaderNodeTexCoord")
    weight = nodes.new("ShaderNodeVertexColor")
    weight.layer_name = "ocf_cover"
    sep = nodes.new("ShaderNodeSeparateColor")
    links.new(weight.outputs["Color"], sep.inputs["Color"])

    def tex(asset, kind, srgb, scale):
        n = nodes.new("ShaderNodeTexImage")
        n.label = f"{asset}: {kind}"
        n.image = image(root, f"{asset}/{asset}_{kind}_2k.jpg", expected,
                        color_space="sRGB" if srgb else "Non-Color")
        n.extension = "REPEAT"
        mapping = nodes.new("ShaderNodeVectorMath")
        mapping.operation = "SCALE"
        mapping.inputs[3].default_value = scale
        links.new(uv_node.outputs["UV"], mapping.inputs[0])
        links.new(mapping.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Color"]

    def maps(asset, scale):
        base = tex(asset, "diff", True, scale)
        ao = tex(asset, "ao", False, scale)
        base = mix(nodes, links, 0.42, base, ao, "MULTIPLY")
        return base, tex(asset, "rough", False, scale), tex(asset, "nor_gl", False, scale)

    forest = maps("forest_ground_05", 1.0)
    meadow = maps("leafy_grass", 0.82)
    # The leaf-litter scan retains its genuine detail and normal texture, but
    # its dry autumn base is blended with independently authored summer-green
    # grass color. This is a documented color adaptation, not a new asset.
    verdure = nodes.new("ShaderNodeRGB")
    verdure.outputs[0].default_value = (0.36, 1.0, 0.29, 1.0)
    meadow = (mix(nodes, links, 0.77, meadow[0], verdure.outputs[0], "MULTIPLY"),
              meadow[1], meadow[2])
    path = maps("stony_dirt_path", 1.18)
    combined = [
        mix(nodes, links, sep.outputs["Red"],
            mix(nodes, links, sep.outputs["Green"], f, m), p)
        for f, m, p in zip(forest, meadow, path)
    ]
    # Subtle nonperiodic patch mottling, not a flat repeated mat.
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 0.52
    noise.inputs["Detail"].default_value = 2.2
    geo = nodes.new("ShaderNodeNewGeometry")
    links.new(geo.outputs["Position"], noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.72, 0.81, 0.67, 1)
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 0.98, 1)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    base = mix(nodes, links, 0.40, combined[0], ramp.outputs["Color"], "MULTIPLY")
    links.new(base, shader.inputs["Base Color"])
    links.new(combined[1], shader.inputs["Roughness"])
    normal = nodes.new("ShaderNodeNormalMap")
    normal.inputs["Strength"].default_value = 0.82
    links.new(combined[2], normal.inputs["Color"])
    links.new(normal.outputs["Normal"], shader.inputs["Normal"])
    shader.inputs["Specular IOR Level"].default_value = 0.26
    return mat


def terrain(root, expected, target):
    # Real metric surface; enough fine detail for foreground even at eye height.
    step, nx, ny = 0.65, 316, 340
    verts, faces, covers = [], [], []
    for j in range(ny):
        y = -15.0 + j * step
        for i in range(nx):
            x = -102.0 + i * step
            verts.append((x, y, height(x, y)))
            weights = ground_weights(x, y)
            covers.append((weights[0], weights[1], 0.0, 1.0))
            if i and j:
                a = j * nx + i
                faces.append((a - nx - 1, a - nx, a, a - 1))
    mesh = bpy.data.meshes.new("Rolling terrain metric mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    colors = mesh.color_attributes.new(name="ocf_cover", type="FLOAT_COLOR", domain="POINT")
    colors.data.foreach_set("color", [channel for row in covers for channel in row])
    uv = mesh.uv_layers.new(name="UVMap")
    coords = []
    for loop in mesh.loops:
        x, y, _ = verts[loop.vertex_index]
        coords.extend((x / 2.5, y / 2.5))
    uv.data.foreach_set("uv", coords)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    obj = bpy.data.objects.new("S-curved path through terrain", mesh)
    target.objects.link(obj)
    obj.data.materials.append(textured_ground(root, expected))
    return obj


def load_models(root, expected):
    prototypes = {}
    inventory = []
    for asset, names in MODELS.items():
        library = root / asset / f"{asset}_1k.blend"
        if library not in expected:
            raise ValueError(f"Model is not admitted: {asset}")
        with bpy.data.libraries.load(str(library), link=False) as (source, target):
            if not set(names) <= set(source.objects):
                raise ValueError(f"Required LOD missing for {asset}")
            target.objects = names
        for obj in target.objects:
            if obj is None or obj.type != "MESH" or obj.modifiers or obj.animation_data:
                raise ValueError(f"Unexpected model geometry or executable reference: {asset}")
            if len(obj.data.polygons) > 150_000:
                raise ValueError("Unbounded asset detail")
            prototypes[obj.name] = obj
            inventory.append({
                "asset": asset, "object": obj.name,
                "vertices": len(obj.data.vertices), "polygons": len(obj.data.polygons),
            })
    # This is a mesh/material append, not opening any supplied scene or world.
    # Verify all actual image paths are exact local cache files.
    texture_paths = set()
    for img in bpy.data.images:
        if img.source == "VIEWER":
            continue
        if img.source != "FILE" or img.packed_file:
            raise ValueError("Unexpected imported image source")
        path = Path(bpy.path.abspath(img.filepath, library=img.library)).resolve(strict=True)
        if path not in expected:
            raise ValueError("Imported texture escaped the approved manifest")
        img.filepath = str(path)
        texture_paths.add(path.relative_to(root).as_posix())
        if img.size[0] <= 0 or img.size[1] <= 0:
            raise ValueError("Missing actual texture pixels")
    for mat in bpy.data.materials:
        if mat.node_tree:
            if any(n.type == "SCRIPT" for n in mat.node_tree.nodes):
                raise ValueError("Model scripting is not allowed")
    for tree in bpy.data.node_groups:
        if any(n.type == "SCRIPT" for n in tree.nodes):
            raise ValueError("Model node scripting is not allowed")
    return prototypes, inventory, texture_paths


def placement(src, x, y, scale, rotation, embed=0):
    basis = Quaternion(Z_AXIS, rotation) @ src.rotation_euler.to_quaternion()
    scales = Vector((src.scale.x * scale, src.scale.y * scale, src.scale.z * scale))
    min_z = min((basis @ Vector((co[0] * scales.x, co[1] * scales.y, co[2] * scales.z))).z
                for co in src.bound_box)
    return basis, scales, Vector((x, y, height(x, y) - min_z - embed))


def instance(src, target, name, x, y, scale, rotation, embed=0):
    obj = bpy.data.objects.new(name, src.data)
    target.objects.link(obj)
    rot, scales, origin = placement(src, x, y, scale, rotation, embed)
    obj.location, obj.scale = origin, scales
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = rot
    return obj


def batch_cards(placements, target, name):
    """Merge lightweight UV-mapped grass/flower cards by material, preserving UVs.

    Tree/fern/rock scans remain linked mesh instances. Cards avoid thousands
    of individual object draw submissions and retain their scanned silhouettes.
    """
    verts, faces, coords, mat_ids, materials = [], [], [], [], []
    for src, x, y, scale, rotation in placements:
        rot, scales, origin = placement(src, x, y, scale, rotation)
        data = src.data
        offset = len(verts)
        verts.extend(tuple(origin + rot @ Vector((v.co.x * scales.x,
                                                  v.co.y * scales.y,
                                                  v.co.z * scales.z))) for v in data.vertices)
        uv = data.uv_layers.active.data
        for face in data.polygons:
            faces.append(tuple(offset + v for v in face.vertices))
            coords.extend(tuple(uv[index].uv) for index in face.loop_indices)
            material = data.materials[face.material_index]
            if material not in materials:
                materials.append(material)
            mat_ids.append(materials.index(material))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", [channel for point in coords for channel in point])
    for material in materials:
        mesh.materials.append(material)
    for face, mat_id in zip(mesh.polygons, mat_ids):
        face.material_index = mat_id
        face.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    target.objects.link(obj)
    return len(faces)


def lush_grass(seed, target):
    """Original broad tapered blades augment the thin scanned Bermuda cards."""
    rng = random.Random(seed ^ 0xA6C32)
    verts, faces, colors = [], [], []
    count = 0

    def blade(x, y, scale):
        nonlocal count
        if abs(x - path_x(y)) < path_half_width(y) + 0.12:
            return
        angle = rng.uniform(0, math.tau)
        direction = Vector((math.cos(angle), math.sin(angle), 0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        length = rng.uniform(0.12, 0.40) * scale
        lean = rng.uniform(0.035, 0.25) * scale
        width = rng.uniform(0.0035, 0.0095) * scale
        origin = Vector((x, y, height(x, y) - 0.009))
        brightness = rng.uniform(0.70, 1.34)
        tint = rng.uniform(0.0, 1.0)
        root_color = (0.022 * brightness, 0.060 * brightness, 0.008 * brightness)
        tip_color = ((0.09 + 0.045 * tint) * brightness,
                     (0.27 + 0.05 * tint) * brightness,
                     (0.027 + 0.016 * tint) * brightness)
        start = len(verts)
        for t, taper in ((0.0, 0.70), (0.40, 1.0), (0.75, 0.46)):
            center = origin + direction * (lean * t * t) + Z_AXIS * (length * (t - 0.24*t*t))
            # A slight middle crease on this strip; tapered edges avoid cards.
            for sign in (-1, 1):
                verts.append(tuple(center + tangent * sign * width * taper))
                colors.append(tuple(a + (b-a)*t for a,b in zip(root_color, tip_color)) + (1.0,))
        verts.append(tuple(origin + direction * lean + Z_AXIS * (length * 0.76)))
        colors.append(tip_color + (1.0,))
        faces.extend(((start, start+1, start+3, start+2),
                      (start+2, start+3, start+5, start+4),
                      (start+4, start+5, start+6)))
        count += 1

    # Dense lush foreground around the photographic meadow camera, thinning
    # toward the distant slopes and into forest-floor leaf litter.
    for i in range(16500):
        y = rng.uniform(9.5, 45.0)
        x = rng.uniform(-17.0, 17.0)
        if rng.random() < 0.08:
            continue
        clump = rng.uniform(0.72, 1.3)
        for k in range(rng.randint(5, 10)):
            blade(x+rng.uniform(-0.24,0.24), y+rng.uniform(-0.24,0.24), clump)
    for i in range(2650):
        y = rng.uniform(-3.5, 12.0)
        x = path_x(y) + rng.choice((-1,1))*(path_half_width(y)+rng.uniform(0.18,4.5))
        if rng.random() < 0.28:
            continue
        for k in range(rng.randint(3,6)):
            blade(x+rng.uniform(-0.15,0.15),y+rng.uniform(-0.15,0.15),0.72)
    # Thin taller, scattered blades across the distant meadow, avoiding a
    # hard band where close-detail vegetation abruptly stops.
    for i in range(6500):
        x,y = rng.uniform(-22,22),rng.uniform(40,68)
        for k in range(rng.randint(2,4)):
            blade(x+rng.uniform(-0.35,.35),y+rng.uniform(-.35,.35),1.18)
    mesh = bpy.data.meshes.new("Original curved meadow grass")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    attr = mesh.color_attributes.new(name="ocf_blade_green", type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", [channel for row in colors for channel in row])
    mat = bpy.data.materials.new("Varied living grass blades")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    vertex = nodes.new("ShaderNodeVertexColor")
    vertex.layer_name = "ocf_blade_green"
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(vertex.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Specular IOR Level"].default_value = 0.18
    translucent = nodes.new("ShaderNodeBsdfTranslucent")
    links.new(vertex.outputs["Color"], translucent.inputs["Color"])
    blend = nodes.new("ShaderNodeMixShader")
    blend.inputs[0].default_value = 0.22
    links.new(bsdf.outputs[0],blend.inputs[1])
    links.new(translucent.outputs[0],blend.inputs[2])
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(blend.outputs[0],out.inputs["Surface"])
    mesh.materials.append(mat)
    for face in mesh.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new("Lush original summer meadow and mossy verge", mesh)
    target.objects.link(obj)
    return count


def scatter(prototypes, seed):
    rng = random.Random(seed)
    trees = collection("Fir woodland, opening and distant edge")
    ground = collection("Forest understory, moss rocks and log")
    meadow = collection("Meadow blades and scattered flowers")
    positions = []
    counts = {"fir_lod1": 0, "fir_lod2": 0, "saplings": 0, "ferns": 0, "rocks": 0,
              "dead_log": 0, "grass_cards": 0, "flowers": 0}

    def tree(x, y, scale, variant=None, near=False, rot=None):
        lod = 1 if near else 2
        variant = variant or rng.choice("abc")
        src = prototypes[f"fir_tree_01_{variant}_LOD{lod}"]
        instance(src, trees, f"Fir LOD{lod} {len(positions):03d}", x, y, scale,
                 rng.uniform(0, math.tau) if rot is None else rot, embed=0.09)
        positions.append((x, y))
        counts[f"fir_lod{lod}"] += 1

    # Hand-placed asymmetry frames the trail without identical rows.
    for x, y, scale, variant in [
        (-3.6, -0.4, 0.92, "a"), (3.6, 2.2, 0.84, "b"),
        (-4.4, 5.3, 0.91, "b"), (5.2, 7.2, 0.98, "c"),
        (-6.4, 8.4, 1.06, "a"), (7.1, 12.9, 0.93, "b"),
        (-5.0, -6.0, 1.08, "c"), (6.4, -3.4, 1.03, "a"),
        (-2.7, 13.0, 0.80, "c"), (9.8, 17.0, 1.06, "a"),
    ]:
        tree(x, y, scale, variant, True)
    # Forest body, staggered, with a lighter opening toward y=15.
    for _ in range(1200):
        if len(positions) >= 67:
            break
        x, y = rng.uniform(-26, 26), rng.uniform(-10, 21)
        if abs(x - path_x(y)) < (2.35 + smooth(7, 20, y) * 8.0):
            continue
        if any((x - px)**2 + (y - py)**2 < 3.5**2 for px, py in positions):
            continue
        if rng.random() < smooth(8, 20, y) * 0.35:
            continue
        tree(x, y, rng.uniform(0.68, 1.15), near=abs(x) < 12 and y < 8)
    # A natural surrounding treeline bounds the open meadow, not a hard wall.
    for side in (-1, 1):
        for i in range(20):
            y = 18.0 + i * 3.1 + rng.uniform(-1.0, 1.0)
            x = side * (20.0 + 4.8 * math.sin(i * 0.45) + rng.uniform(-2.4, 5.0))
            if all((x - px)**2 + (y - py)**2 > 3.2**2 for px, py in positions):
                tree(x, y, rng.uniform(0.72, 1.22))
    # Irregular distant grove clusters, not a single ruler-straight row.
    for i in range(46):
        x = rng.uniform(-49, 49)
        y = rng.uniform(67, 92) + 3.0 * math.sin(x * 0.12)
        if abs(x-path_x(y)) > 3 and all((x-px)**2+(y-py)**2 > 2.7**2 for px,py in positions):
            tree(x,y,rng.uniform(0.62,1.16))
    # Dense receding grove on actual rolling ground; shared scan meshes.
    for i in range(150):
        x = rng.uniform(-76,76)
        y = rng.uniform(90,167)
        if abs(x-path_x(y)) < 3 or not all((x-px)**2+(y-py)**2 > 2.1**2 for px,py in positions):
            continue
        tree(x,y,rng.uniform(0.65,1.2),variant=rng.choice("abcc"),near=False)
    # Evergreen midstory: naturally grouped smaller firs frame the camera
    # and opening with low branches, instead of uniform bare poles.
    for side in (-1,1):
        for i in range(15):
            y = rng.uniform(-1,19)
            x = path_x(y) + side*rng.uniform(2.9,10.2)
            if all((x-px)**2+(y-py)**2 > 1.8**2 for px,py in positions):
                tree(x,y,rng.uniform(0.30,0.54),variant=rng.choice("ab"),near=False)
    for side,y,offset,scale,variant in [
        (-1,2.5,2.25,0.46,"a"),(1,4.2,2.20,0.50,"b"),
        (-1,7.3,2.35,0.42,"b"),(1,9.2,2.45,0.47,"a"),
    ]:
        x = path_x(y)+side*offset
        if all((x-px)**2+(y-py)**2 > 1.25**2 for px,py in positions):
            tree(x,y,scale,variant,True)
    # A few juvenile trees only, because the source saplings are dense meshes.
    for i, (side, y) in enumerate([
        (-1, 2.3), (1, 3.7), (-1, 8.8), (1, 11.0), (-1, 15.0), (1, -0.7),
        (-1,4.1),(1,7.2),(-1,11.3),(1,13.2),(-1,17.0),(1,18.1),
    ]):
        x = path_x(y) + side * rng.uniform(2.0, 3.0)
        instance(prototypes[f"pine_sapling_small_{rng.choice('abc')}"], ground, f"Sapling {i}",
                 x, y, rng.uniform(0.85, 1.85), rng.uniform(0, math.tau), embed=0.025)
        counts["saplings"] += 1
    # Near-path ferns in organically varied colonies, with a quiet edge.
    for i in range(405):
        y = rng.uniform(-3, 21)
        side = rng.choice((-1, 1))
        x = path_x(y) + side * (path_half_width(y) + rng.uniform(0.42, 6.2))
        if any((x - px)**2 + (y - py)**2 < 0.55**2 for px, py in positions):
            continue
        if y > 14 and rng.random() < 0.60:
            continue
        instance(prototypes[f"fern_02_{rng.choice('abcd')}"], ground, f"Fern {i:03d}",
                 x, y, rng.uniform(0.90, 1.78), rng.uniform(0, math.tau), embed=0.024)
        counts["ferns"] += 1

    # Mossy landmark rocks and a partly buried weathered log.
    for i, (side, y, distance, scale, variant) in enumerate([
        (-1, 1.0, 2.12, 0.53, 1), (1, 3.4, 2.50, 0.43, 5),
        (-1, 6.5, 2.6, 0.40, 4), (1, 10.0, 4.1, 0.74, 2),
        (-1, 13.0, 3.75, 0.65, 3), (1, 17.5, 2.8, 0.38, 6),
        (-1, 21.0, 5.2, 0.60, 5), (1, 29.0, 4.7, 0.55, 4),
    ]):
        x = path_x(y) + side * distance
        instance(prototypes[f"rock_moss_set_01_rock{variant:02}"], ground, f"Moss landmark {i}",
                 x, y, scale, rng.uniform(0, math.tau), embed=0.36 * scale)
        counts["rocks"] += 1
    for i in range(26):
        y = rng.uniform(-3.0, 38.0)
        x = path_x(y) + rng.choice((-1, 1)) * rng.uniform(1.55, 11.0)
        scale = rng.uniform(0.10, 0.32)
        instance(prototypes[f"rock_moss_set_01_rock{rng.randint(1,6):02}"], ground,
                 f"Small moss stone {i}", x, y, scale, rng.uniform(0, math.tau),
                 embed=scale * 0.30)
        counts["rocks"] += 1
    instance(prototypes["dead_tree_trunk"], ground, "Weathered fallen trunk",
             -3.4, 9.8, 1.02, 0.29, embed=0.045)
    counts["dead_log"] = 1

    blades = []
    flowers = []
    # The forest path is not a mowed grass lane: patchy grass around its
    # dappled margins, sparse beneath trees, dense in the sunny meadow.
    for i in range(2950):
        y = rng.uniform(-4, 17)
        side = rng.choice((-1, 1))
        x = path_x(y) + side * (path_half_width(y) + rng.uniform(0.12, 4.8))
        if rng.random() < 0.18 + 0.12 * math.sin(y * 0.7 + x):
            continue
        for _ in range(rng.randint(1, 4)):
            blade = prototypes[f"grass_bermuda_01_medium_{rng.choice('abcdef')}"]
            blades.append((blade, x + rng.uniform(-0.17, 0.17), y + rng.uniform(-0.17, 0.17),
                           rng.uniform(1.35, 2.7), rng.uniform(0, math.tau)))
    # Dense, naturally clumped meadow near the second camera, using exact
    # scanned grass silhouettes and a lighter distribution in distant ground.
    for i in range(7800):
        y = rng.uniform(11.0, 48.0)
        x = rng.uniform(-17.0, 17.0)
        if abs(x - path_x(y)) < path_half_width(y) + 0.18:
            continue
        if rng.random() < 0.12:
            continue
        for _ in range(rng.randint(2, 5)):
            blade = prototypes[f"grass_bermuda_01_medium_{rng.choice('abcdef')}"]
            blades.append((blade, x + rng.uniform(-0.36, 0.36), y + rng.uniform(-0.36, 0.36),
                           rng.uniform(1.75, 3.4), rng.uniform(0, math.tau)))
    # Flowers appear in subtle clusters along the clearing edge and foreground.
    for j, (cx, cy) in enumerate(
        [(path_x(14.9)-1.65,14.9),(path_x(16.1)+1.8,16.1),
         (path_x(18.9)-2.5,18.9),(path_x(21.2)+4.3,21.2),
         (-8.1, 28.2), (9.7, 34.0)]
    ):
        for i in range(12 if j < 3 else 8):
            x, y = cx + rng.uniform(-1.0, 1.0), cy + rng.uniform(-1.1, 1.1)
            if abs(x - path_x(y)) < path_half_width(y) + 0.22:
                continue
            flowers.append((prototypes[f"flower_gazania_{rng.choice('abc')}_LOD1"], x, y,
                            rng.uniform(0.65, 1.25), rng.uniform(0, math.tau)))
    for i,(side,y) in enumerate([(-1,17.0),(-1,17.4),(-1,17.9),(1,18.3),(1,18.7),(1,19.3)]):
        x = path_x(y)+side*(path_half_width(y)+0.42+i%3*0.16)
        flowers.append((prototypes["flower_gazania_c_LOD1"],x,y,1.15,rng.uniform(0,math.tau)))
    counts["grass_cards"], counts["flowers"] = len(blades), len(flowers)
    counts["grass_polygons"] = batch_cards(blades, meadow, "Scanned meadow and verge grass cards")
    counts["flower_polygons"] = batch_cards(flowers, meadow, "Scattered wildflower scan cards")
    counts["original_lush_blades"] = lush_grass(seed, meadow)
    return counts


def environment(root, expected):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Open field daylight environment")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    nodes.clear()
    hdri = nodes.new("ShaderNodeTexEnvironment")
    hdri.image = image(root, "alps_field/alps_field_4k.exr", expected, color_space="Linear Rec.709")
    coords = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(112)
    links.new(coords.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], hdri.inputs["Vector"])
    ambient = nodes.new("ShaderNodeBackground")
    ambient.name = "OCF HDRI ambient"
    ambient.inputs["Strength"].default_value = 0.85
    links.new(hdri.outputs["Color"], ambient.inputs["Color"])
    # Original calm blue sky, not a low-resolution photographic mountain
    # backdrop. The approved HDRI remains the indirect-light source.
    sky = nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(33.0)
    sky.sun_rotation = math.radians(68.0)
    sky.altitude = 180.0
    sky.air_density = 1.0
    sky.ozone_density = 1.55
    camera_sky = nodes.new("ShaderNodeBackground")
    camera_sky.name = "OCF visible sky"
    camera_sky.inputs["Strength"].default_value = 0.27
    links.new(sky.outputs["Color"], camera_sky.inputs["Color"])
    rays = nodes.new("ShaderNodeLightPath")
    sky_mix = nodes.new("ShaderNodeMixShader")
    links.new(rays.outputs["Is Camera Ray"], sky_mix.inputs[0])
    links.new(ambient.outputs["Background"], sky_mix.inputs[1])
    links.new(camera_sky.outputs["Background"], sky_mix.inputs[2])
    output = nodes.new("ShaderNodeOutputWorld")
    links.new(sky_mix.outputs[0], output.inputs["Surface"])
    world.sun_threshold = 0.0

    sun = bpy.data.lights.new("Warm oblique morning sunlight", "SUN")
    sun.energy = 3.2
    sun.color = (1.0, 0.91, 0.77)
    sun.angle = math.radians(2.0)
    light = bpy.data.objects.new("Warm dappled canopy key", sun)
    scene.collection.objects.link(light)
    sunlight_direction = Vector((0.84, 0.28, 0.62)).normalized()
    light.rotation_euler = (-sunlight_direction).to_track_quat("-Z", "Y").to_euler()

    # A restrained real volume for depth between canopy and distant ridge,
    # not a high-opacity artificial fog or flashing post-effect.
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 37, 8))
    fog = bpy.context.object
    fog.name = "Light natural atmospheric depth"
    fog.scale = (110, 108, 18)
    mat = bpy.data.materials.new("Subtle sunlit haze")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    volume = nodes.new("ShaderNodeVolumeScatter")
    volume.inputs["Color"].default_value = (0.90, 0.94, 1.0, 1)
    volume.inputs["Density"].default_value = 0.00110
    volume.inputs["Anisotropy"].default_value = 0.28
    links.new(volume.outputs["Volume"], out.inputs["Volume"])
    fog.data.materials.append(mat)


def pose(camera, frame):
    scene_id = frame["scene_id"]
    dist = frame["camera_distance_m"]
    if scene_id == "forest":
        y = -1.2 + dist
        x = path_x(y)
        target_y = y + 10.5
        target_x = path_x(target_y) * 0.85 + x * 0.15
        sight_height = 1.50
    else:
        # Same authored terrain, a nearby anchor beyond the forest edge.
        # The environment_rest/return component has no path traversal.
        y = 13.0
        x = path_x(y)
        target_y = 35.5
        target_x = path_x(target_y) * 0.55 + x * 0.45 - 3.2
        sight_height = 1.56
        # Tiny calm direction variation only when explicitly requested.
        if scene_id == "meadow":
            target_x += 0.22 * frame["motion_scale"] * math.sin(frame["source_ms"] * 0.00020)
    camera.location = (x, y, height(x, y) + 1.60)
    camera.rotation_euler = (
        Vector((target_x, target_y, height(target_x, target_y) + sight_height))
        - camera.location
    ).to_track_quat("-Z", "Y").to_euler()
    return {
        "position_m": [round(float(v), 7) for v in camera.location],
        "euler_rad": [round(float(v), 7) for v in camera.rotation_euler],
        "eye_height_m": 1.60,
        "lens_mm": camera.data.lens,
    }


def render_configuration(job):
    scene = bpy.context.scene
    scene.render.resolution_x = job["width"]
    scene.render.resolution_y = job["height"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.fps = job["fps"]
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.40
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    if job["engine"] == "eevee":
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = job["samples"]
        scene.eevee.shadow_pool_size = "512"
        scene.eevee.shadow_ray_count = 3
        scene.eevee.shadow_step_count = 8
        scene.eevee.use_shadows = True
        scene.eevee.use_raytracing = True
        scene.eevee.ray_tracing_method = "SCREEN"
        scene.eevee.use_fast_gi = True
        scene.eevee.fast_gi_quality = 0.50
        scene.eevee.fast_gi_distance = 6.0
        scene.eevee.fast_gi_step_count = 12
        scene.eevee.fast_gi_ray_count = 3
        # EEVEE's world illumination is less occluded than path tracing.
        # A lower fill and warmer key preserve the hero's dappled contrast
        # without flattening the shadows or making the foreground black.
        scene.world.node_tree.nodes["OCF HDRI ambient"].inputs["Strength"].default_value = 0.38
        scene.world.node_tree.nodes["OCF visible sky"].inputs["Strength"].default_value = 0.20
        bpy.data.lights["Warm oblique morning sunlight"].energy = 4.1
        scene.eevee.volumetric_samples = 48
        scene.eevee.volumetric_tile_size = "8"
    elif job["engine"] == "cycles-optix":
        scene.render.engine = "CYCLES"
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.refresh_devices()
        gpu = [device for device in prefs.devices if device.type == "OPTIX" and "RTX 3060" in device.name]
        if len(gpu) != 1:
            raise ValueError("Exact authorized personal RTX 3060 OptiX device unavailable")
        for device in prefs.devices:
            device.use = device == gpu[0]
        scene.cycles.device = "GPU"
        scene.cycles.samples = job["samples"]
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPTIX"
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 2
        scene.cycles.volume_bounces = 1
        scene.cycles.transparent_max_bounces = 8
        scene.render.use_persistent_data = False
    else:
        raise ValueError("Unsupported rendering engine")
    camera_data = bpy.data.cameras.new("35 mm eye-level nature view")
    camera_data.lens = 32.0
    camera_data.sensor_width = 36.0
    camera_data.clip_end = 270.0
    camera_data.dof.use_dof = False  # Calm deep-focus nature composition.
    camera = bpy.data.objects.new("Authored camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def png_record(path, width, height):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing/unsafe local frame")
    with path.open("rb") as stream:
        header = stream.read(24)
    if (len(header) != 24 or header[:8] != b"\x89PNG\r\n\x1a\n"
            or header[12:16] != b"IHDR" or struct.unpack(">II",header[16:24]) != (width,height)):
        raise ValueError("Bad PNG frame dimensions or signature")
    return {"name":path.name,"bytes":path.stat().st_size,"sha256":digest(path)}


def atomic_json(path, value):
    partial = path.with_name(path.name + ".partial")
    if partial.is_symlink() or path.is_symlink():
        raise ValueError("Unsafe local receipt path")
    with partial.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, indent=2, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(partial, path)


def quarantine(path):
    if path.is_symlink():
        raise ValueError("Unsafe local checkpoint file")
    if not path.exists():
        return
    for index in range(1000):
        dest = path.with_name(f"{path.name}.orphan-{index}")
        if not dest.exists() and not dest.is_symlink():
            os.rename(path,dest)
            return
    raise ValueError("Too many checkpoint recovery files")


def main():
    if "--" not in sys.argv:
        raise ValueError("Expected local render job")
    job_path = Path(sys.argv[sys.argv.index("--") + 1]).resolve(strict=True)
    job = json.loads(job_path.read_text(encoding="utf-8"))
    if job.get("scene_script_sha256") != digest(Path(__file__)):
        raise ValueError("Exact local Blender source script differs from job")
    root, manifest, expected = validate_assets(Path(job["asset_root"]))
    out = Path(job["output_root"]).resolve(strict=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    target = collection("Original landscape surface")
    terrain(root, expected, target)
    prototypes, inventory, imported_textures = load_models(root, expected)
    counts = scatter(prototypes, job["seed"])
    environment(root, expected)
    camera = render_configuration(job)
    # Check every file-backed texture actually used by this scene after all
    # terrain/lighting/model setup, never a hidden nonlocal image.
    textures = set(imported_textures)
    for img in bpy.data.images:
        if img.source == "FILE":
            path = Path(bpy.path.abspath(img.filepath)).resolve(strict=True)
            if path not in expected:
                raise ValueError("Unadmitted image after scene construction")
            textures.add(path.relative_to(root).as_posix())
    print("OCF_SCENE_READY", json.dumps(counts), flush=True)
    poses = []
    bytes_written = sum(path.stat().st_size for path in out.iterdir()
                        if path.is_file() and not path.is_symlink() and ".png" in path.name)
    for index, frame in enumerate(job["frames"]):
        output = out / f"frame-{index:06d}.png"
        partial = out / f"frame-{index:06d}.partial.png"
        checkpoint = out / f"frame-{index:06d}.receipt.json"
        poses.append({**frame, **pose(camera, frame)})
        if checkpoint.is_file() and not checkpoint.is_symlink() and output.is_file() and not output.is_symlink():
            try:
                actual = png_record(output, job["width"], job["height"])
                previous = json.loads(checkpoint.read_text(encoding="utf-8"))
                if previous == {"frame":index,"source":frame,"file":actual}:
                    print("OCF_FRAME_REUSED", index, output.name, flush=True)
                    continue
            except (ValueError, OSError, json.JSONDecodeError):
                pass
        # A killed process can leave its own partial/orphan output. Preserve
        # it without assigning an unverified digest or overwriting real work.
        for path in (output, partial, checkpoint):
            quarantine(path)
        if bytes_written >= job["max_output_bytes"]:
            raise ValueError("Private motion proof exceeded disk quota")
        bpy.context.scene.render.filepath = str(partial)
        bpy.ops.render.render(write_still=True)
        result = png_record(partial, job["width"], job["height"])
        if bytes_written + result["bytes"] > job["max_output_bytes"]:
            raise ValueError("Private motion proof exceeded disk quota")
        os.replace(partial, output)
        result["name"] = output.name
        atomic_json(checkpoint, {"frame":index,"source":frame,"file":result})
        bytes_written += result["bytes"]
        print("OCF_FRAME", index, output.name, flush=True)
    receipt = {
        "schema_version": 1,
        "asset_manifest_sha256": MANIFEST_SHA,
        "scene_script_sha256": job["scene_script_sha256"],
        "credits": {name: manifest["assets"][name] for name in USED_ASSETS},
        "used_texture_paths": sorted(textures),
        "imported_mesh_inventory": inventory,
        "instance_counts": counts,
        "render_engine": job["engine"],
        "samples": job["samples"],
        "dimensions": [job["width"], job["height"]],
        "fps": job["fps"],
        "seed": job["seed"],
        "compiled_timeline_sha256": job["timeline_sha256"],
        "frames": poses,
        "renderer_version": bpy.app.version_string,
        "renderer_build": bpy.app.build_hash.decode("ascii"),
        "audio": "none; silent visual composition proof",
        "output": "original procedural scene with verified CC0 model and texture inputs",
    }
    atomic_json(out / "scene-receipt.json", receipt)


if __name__ == "__main__":
    main()
