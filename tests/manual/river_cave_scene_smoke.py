# SPDX-License-Identifier: Apache-2.0
"""Local Blender geometry admission, no render/GPU/image outputs.

Run via exact approved Blender, --background --factory-startup
--disable-autoexec --threads 2 --python-exit-code 1 --python this.py -- <assets>.
"""
from pathlib import Path
import hashlib
import json
import math
import struct
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "renderers/blender"))
import nature_scene as base
import river_cave_scene as scenic


def digest_mesh(obj):
    h = hashlib.sha256()
    for vertex in obj.data.vertices:
        h.update(struct.pack("<3f", *vertex.co))
    return h.hexdigest()


def frame(scene, distance, ms, reduced=False):
    return {"scene_id": scene, "camera_distance_m": distance,
            "source_time_ms": {"numerator": ms, "denominator": 1},
            "reduced_motion": reduced, "water_color_mode":"rainbow","energy_hue_degrees":195.0}


def main():
    if len(sys.argv[sys.argv.index("--") + 1:]) != 1:
        raise ValueError("Expected only the approved local asset directory")
    assets, manifest, expected = base.validate_assets(Path(sys.argv[sys.argv.index("--") + 1]))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    state = scenic.build_scene(assets, expected, 9821,water_color_mode="rainbow")
    camera_data = bpy.data.cameras.new("Geometry-only admission camera")
    camera_data.lens = 32
    camera = bpy.data.objects.new("Geometry-only admission camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    bpy.context.view_layer.update()
    meshes = ("river", "waterfall", "headwater", "foam", "cave")
    counts = {name: {"vertices": len(state[name].data.vertices),
                     "faces": len(state[name].data.polygons)} for name in meshes}
    assert counts["river"]["vertices"] == 33 * 286
    assert counts["waterfall"]["vertices"] == 33 * 47
    assert counts["cave"]["faces"] > 7000
    assert state["instance_counts"]["fir"] >= 100
    assert state["instance_counts"]["fern"] >= 90
    for img in bpy.data.images:
        if img.source == "FILE":
            assert Path(bpy.path.abspath(img.filepath)).resolve(strict=True) in expected
    a = frame("waterfall", 3.0, 42000)
    b = frame("cave", 9.0, 91000)
    keys = meshes[:4]
    p1 = scenic.apply_frame(state, camera, a)
    h1 = [digest_mesh(state[k]) for k in keys]
    p2 = scenic.apply_frame(state, camera, b)
    h2 = [digest_mesh(state[k]) for k in keys]
    assert p1 != p2 and all(a != b for a, b in zip(h1, h2))
    phase=state["water_materials"][1].node_tree.nodes["OCF waterfall rainbow phase"]
    assert abs(phase.outputs[0].default_value - p2["waterfall_color"]["rainbow_phase"]) < 1e-6
    assert p1 == scenic.apply_frame(state, camera, a)
    assert h1 == [digest_mesh(state[k]) for k in keys]
    r1 = scenic.apply_frame(state, camera, frame("cave", 4, 93000, True))
    hr1 = [digest_mesh(state[k]) for k in keys]
    r2 = scenic.apply_frame(state, camera, frame("cave", 15, 150000, True))
    assert r1 == r2 and hr1 == [digest_mesh(state[k]) for k in keys]
    assert phase.outputs[0].default_value == 0.0
    # Actual shader stops differ by selectable hue, geometry hashes remain
    # invariant to material construction. No mesh edits or GPU dispatch.
    energy_stops=[]
    for hue in (20,210):
        energy=scenic._material("Geometry-only energy material",(.6,.7,.6),.29,bump=.065,
                                water=True,cascade=True)
        scenic._configure_waterfall_color(energy,"energy",hue)
        energy_stops.append([tuple(e.color) for e in
                            next(n for n in energy.node_tree.nodes if n.type=="VALTORGB").color_ramp.elements])
    assert energy_stops[0]!=energy_stops[1]
    assert hr1 == [digest_mesh(state[k]) for k in keys]
    # Ray-check the actual mesh floor and the camera's next 0.8 forward metres,
    # including cave interior, on a bounded sampling grid. No render context.
    graph = bpy.context.evaluated_depsgraph_get()
    floor_deltas, eye_blockers, overhead_blockers = [], [], []
    for scene_id in scenic.SCENE_IDS:
        length = scenic.route_length(scene_id)
        steps=math.ceil(length/.18)
        for i in range(steps+1):
            p = scenic.scenic_pose(frame(scene_id, length * i / steps, 0))
            origin = Vector(p.position)
            hit, location, _, _, obj, _ = scene.ray_cast(graph, origin, Vector((0, 0, -1)), distance=2.1)
            assert hit, ("missing floor", scene_id, p)
            floor_deltas.append(float(origin.z - location.z))
            hit, up, _, _, obj, _ = scene.ray_cast(graph, origin, Vector((0,0,1)),distance=.40)
            if hit:
                overhead_blockers.append((scene_id,round(p.scene_y,3),obj.name))
            next_p = scenic.scenic_pose(frame(scene_id, min(length, length * i / steps + 0.35), 0))
            vector = Vector(next_p.position) - origin
            if vector.length > 0.01:
                hit, loc, _, _, obj, _ = scene.ray_cast(graph, origin, vector.normalized(), distance=vector.length)
                if hit:
                    eye_blockers.append((scene_id, round(p.scene_y, 3), obj.name))
    assert min(floor_deltas) >= 1.48 and max(floor_deltas) <= 1.72, (min(floor_deltas),max(floor_deltas))
    assert not eye_blockers, eye_blockers[:20]
    assert not overhead_blockers,overhead_blockers[:20]
    # This ray is physically behind the actual waterfall surface, not
    # just a numerical comparison of nominal coordinates.
    ys,ds=scenic._ROUTE_TABLES["waterfall"]
    idx=min(range(len(ys)),key=lambda i:abs(ys[i]-57.0))
    behind=scenic.scenic_pose(frame("waterfall",ds[idx],0))
    origin=Vector(behind.position)
    target=Vector((scenic.river_x(scenic.FALL_Y),scenic.FALL_Y-.2,origin.z))
    direction=target-origin
    cut,hit_point,normal,_,hit_object,_=scene.ray_cast(graph,origin,direction.normalized(),distance=direction.length+.8)
    assert cut and hit_object == state["waterfall"],(cut,hit_object.name if cut else "none",tuple(origin),tuple(hit_point))
    behind_proof={"camera_m":list(origin),"hit_wall":hit_object.name,"hit_m":list(hit_point),
                  "distance_m":(hit_point-origin).length,"normal":list(normal)}
    print("OCF_RIVER_CAVE_CONSTRUCTION", json.dumps({
        "asset_manifest_sha256": base.MANIFEST_SHA, "renderer_version": bpy.app.version_string,
        "mesh_counts": counts, "instance_counts": state["instance_counts"],
        "tested_camera_pose": p1, "tested_cave_pose": p2,
        "reduced_motion_pose": r1, "seek_reused_exact_meshes": True,
        "floor_camera_clearance_min_m": min(floor_deltas), "floor_camera_clearance_max_m": max(floor_deltas),
        "sampled_route_positions": len(floor_deltas), "eye_blockers": eye_blockers,
        "overhead_blockers":overhead_blockers,"behind_waterfall_actual_ray":behind_proof,
        "watercolor_shader_modes":["natural","energy","rainbow"],"selected_energy_hue_stops":energy_stops,
        "used_file_textures": sum(img.source == "FILE" for img in bpy.data.images),
        "rendered": False, "audio": False,
    }, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
