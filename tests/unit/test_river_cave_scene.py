"""Credential-, Blender- and asset-free arithmetic/geometry tests."""
import importlib.util
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "ocf_river_cave_module", ROOT / "renderers/blender/river_cave_scene.py")
scenic = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = scenic
SPEC.loader.exec_module(scenic)


def frame(scene, distance=0.0, n=0, d=1, reduced=False):
    return {"scene_id": scene, "camera_distance_m": distance,
            "source_time_ms": {"numerator": n, "denominator": d},
            "reduced_motion": reduced}


class ScenicMathTests(unittest.TestCase):
    def test_route_distance_continuity_constant_speed_and_floor(self):
        prev = None
        for scene in scenic.SCENE_IDS:
            start, end = scenic.ROUTE_BOUNDS[scene]
            length = scenic.route_length(scene)
            self.assertGreater(length, end - start - 0.001)
            first = scenic.scenic_pose(frame(scene))
            last = scenic.scenic_pose(frame(scene, length))
            self.assertAlmostEqual(first.scene_y, start)
            self.assertAlmostEqual(last.scene_y, end)
            if prev is not None:
                self.assertEqual(first.position, prev.position)
                self.assertEqual(first.target, prev.target)
            prev = last
            # Meter-scale chords underestimate the actual arc through
            # the gallery bend. Test short, near-frame-scale chords.
            steps = math.ceil(length/0.15)
            for i in range(1,steps+1):
                a = scenic.scenic_pose(frame(scene, length * (i - 1) / steps))
                b = scenic.scenic_pose(frame(scene, length * i / steps))
                self.assertAlmostEqual(math.dist(a.position[:2], b.position[:2]), length / steps, delta=0.003)
                x, y, z = b.position
                self.assertAlmostEqual(z - scenic.terrain_height(x, y), 1.6)
                if y <= scenic.FALL_Y:
                    self.assertGreater(x - scenic.east_bank(y), 1.8)
                self.assertGreater(math.dist(b.position,b.target),0.1)
            self.assertEqual(last, scenic.scenic_pose(frame(scene, length + 100)))

    def test_camera_looks_toward_cascade_without_abrupt_cut_or_pan(self):
        previous = None
        for scene in scenic.SCENE_IDS:
            length = scenic.route_length(scene)
            n = math.ceil(length / 0.10)
            for i in range(n + 1):
                p = scenic.scenic_pose(frame(scene, length * i / n))
                dx, dy, dz = (q - z for q, z in zip(p.target, p.position))
                yaw = math.degrees(math.atan2(dx, dy))
                pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
                if previous is not None:
                    # Genuine look-back around the rear gallery: <=2.45°
                    # per 0.10 m, at .22m/s under 5.4°/s with no wrap.
                    self.assertLess(abs(math.degrees(math.atan2(
                        math.sin(math.radians(yaw-previous[0])),
                        math.cos(math.radians(yaw-previous[0]))))),2.45)
                    self.assertLess(abs(pitch - previous[1]), 0.15)
                previous = yaw, pitch
        fall = scenic.scenic_pose(frame("waterfall", 3.0))
        self.assertLess(fall.target[0], fall.position[0])  # look left toward falls
        self.assertGreater(fall.target[1], 50.0)

    def test_actual_route_passes_behind_curtain_and_enters_portal(self):
        # The path moves around the east edge without stepping into the
        # river, aligns behind the falling curtain at eye-height, and
        # enters the open cave directly behind it.
        self.assertGreater(scenic.path_x(54), scenic.east_bank(54) + 1.8)
        y = 57.0
        x = scenic.path_x(y)
        self.assertLess(abs(x-scenic.river_x(scenic.FALL_Y)),1.5)
        self.assertGreater(y, scenic.FALL_Y+2.0)
        self.assertGreater(scenic.terrain_height(x,y),0.9)
        self.assertTrue(scenic.gallery_opening(scenic.path_x(58.3),58.3,
                                              scenic.path_floor(58.3)+1.6))
        self.assertAlmostEqual(scenic.route_y("waterfall",scenic.route_length("waterfall")),
                               scenic.ROUTE_BOUNDS["cave"][0])
        self.assertGreater(scenic.CAVE_START,scenic.FALL_Y)
        self.assertLess(abs(scenic.path_x(scenic.CAVE_START)-scenic.river_x(scenic.FALL_Y)),1.5)

    def test_selectable_color_and_slow_source_clock_phase(self):
        for hue in (0,45,120,195,285,359.9):
            settings = scenic.waterfall_color_settings("energy",hue)
            self.assertEqual(settings["energy_hue_degrees"],float(hue))
            palette = scenic.energy_palette(hue)
            self.assertEqual(len(palette),3)
            self.assertTrue(all(0 <= c <= 1 for rgb in palette for c in rgb))
        self.assertNotEqual(scenic.energy_palette(20),scenic.energy_palette(210))
        for mode,hue in (("unknown",30),("energy",360),("energy",-1),("energy",float("nan"))):
            with self.assertRaises(ValueError):
                scenic.waterfall_color_settings(mode,hue)
        f = {"water_color_mode":"rainbow","energy_hue_degrees":90}
        self.assertAlmostEqual(scenic.waterfall_color_state(f,6)["rainbow_phase"],.25)
        self.assertAlmostEqual(scenic.waterfall_color_state(f,24)["rainbow_phase"],0.0)
        # Color selection cannot alter the geometric water evaluator.
        vertices = scenic._fall_vertices(6.0)
        for mode in scenic.WATER_COLOR_MODES:
            scenic.waterfall_color_state({"water_color_mode":mode},6)
            self.assertEqual(vertices,scenic._fall_vertices(6.0))

    def test_cave_clearances_and_continuous_curved_shell(self):
        for i in range(51):
            y = scenic.CAVE_START + (scenic.CAVE_END - scenic.CAVE_START) * i / 50
            p = scenic.cave_vertex(y, math.pi / 2)
            self.assertGreater(p[2] - scenic.path_floor(y), 2.65)
            for a in [0, math.pi / 4, math.pi / 2, 3 * math.pi / 4, math.pi]:
                inner = scenic.cave_vertex(y, a)
                outer = scenic.cave_vertex(y, a, outer=True)
                self.assertGreater(math.dist(inner, outer), 1.3)
                self.assertTrue(all(math.isfinite(k) for k in inner + outer))
            self.assertGreater(scenic.cave_radius(y, 0), 2.4)
            self.assertGreater(scenic.cave_radius(y, math.pi), 2.4)
            for dx in (-2.2,-1.6,0,1.6,2.2):
                self.assertLess(abs(scenic.terrain_height(scenic.path_x(y)+dx,y)
                                    -scenic.path_floor(y)),.12)

    def test_river_water_downstream_phase_and_bounds(self):
        for y in [0, 8, 23, 41, 53]:
            x = scenic.river_x(y)
            a = scenic.river_surface_z(x, y, 0)
            # In the river interior, x and y shift in phase but the shallow
            # shore damping cannot alter the downstream travel identity.
            b = scenic.river_surface_z(x, y - scenic.FLOW_SPEED, 1)
            self.assertAlmostEqual(a, b, places=12)
            self.assertLess(abs(a), 0.039)
            self.assertLess(scenic.terrain_height(x,y), a-.20)
            self.assertAlmostEqual(scenic.river_surface_z(
                x + scenic.river_half_width(y) + 0.1, y, 100), 0.0)
            self.assertNotEqual(a, scenic.river_surface_z(x, y, 10))
        self.assertEqual(len(scenic._river_vertices(0)), 33 * 286)

    def test_waterfall_matches_headwater_and_pool_end(self):
        for seconds in (0.0, 1.25, 52.75):
            head = scenic._headwater_vertices(seconds)
            curtain = scenic._fall_vertices(seconds)
            self.assertEqual(head[:33], curtain[:33])
            self.assertEqual(len(curtain), 33 * 47)
            self.assertEqual(len(head), 33 * 41)
            for i in range(33):
                zs = [curtain[j * 33 + i][2] for j in range(47)]
                self.assertTrue(all(a > b for a, b in zip(zs, zs[1:])))
                self.assertAlmostEqual(zs[0], scenic.FALL_HEIGHT + 0.01)
                self.assertAlmostEqual(zs[-1], 0.01)

    def test_source_clock_seek_and_reduced_motion_freeze(self):
        a = frame("waterfall", 3.25, 125, 3)
        b = frame("waterfall", 4.5, 125000, 3)
        pa, pb = scenic.scenic_pose(a), scenic.scenic_pose(b)
        self.assertAlmostEqual(pa.water_seconds, 1 / 24)
        self.assertNotEqual(pa.position, pb.position)
        self.assertNotEqual(scenic._fall_vertices(pa.water_seconds),
                            scenic._fall_vertices(pb.water_seconds))
        self.assertEqual(pa, scenic.scenic_pose(a))  # seeking backwards
        hold1 = scenic.scenic_pose(frame("cave", 1.0, 1000, reduced=True))
        hold2 = scenic.scenic_pose(frame("cave", 17.0, 240000, reduced=True))
        self.assertEqual(hold1, hold2)
        self.assertEqual(hold1.water_seconds, 0.0)

    def test_foam_in_pool_deterministic_small_drift_and_limited_topology(self):
        a = scenic._foam_vertices(0, 123)
        b = scenic._foam_vertices(10, 123)
        self.assertEqual(len(a), scenic.FOAM_PATCHES * 8)
        self.assertEqual(a, scenic._foam_vertices(0, 123))
        self.assertNotEqual(a, scenic._foam_vertices(0, 456))
        self.assertNotEqual(a, b)
        for va, vb in zip(a, b):
            self.assertLess(math.dist(va, vb), 0.53)
            self.assertLessEqual(va[1], scenic.FALL_Y + 0.15)
            self.assertGreater(va[1], scenic.FALL_Y - 4.2)
            self.assertGreater(va[2], -0.04)

    def test_invalid_source_time_distance_and_ids_fail_closed(self):
        for f in (frame("missing"), frame("river", -1), frame("river", math.nan),
                  frame("river", True), frame("river", 0, -1), frame("river", 0, 1, 0),
                  frame("river", 0, scenic.MAX_TIME_MS + 1),
                  {**frame("river"), "reduced_motion": "true"}):
            with self.subTest(f=f):
                with self.assertRaises(ValueError):
                    scenic.scenic_pose(f)


if __name__ == "__main__":
    unittest.main()
