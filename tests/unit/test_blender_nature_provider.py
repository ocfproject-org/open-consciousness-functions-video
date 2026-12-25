"""Pure clock/registry tests for the optional approved Blender composition."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import unittest

from ocf_video.compiler import compile_session
from ocf_video.providers.blender_nature import camera_frames
from ocf_video.providers.nature_motion import plan_clip


ROOT = Path(__file__).resolve().parents[2]


class NatureCameraTests(unittest.TestCase):
    def setUp(self):
        self.compiled = compile_session(
            ROOT / "sessions/forest-meadow-cinematic-preview.yaml",
            ROOT / "sessions/locales/en-US.yaml",
        )

    def test_exact_1080p_source_clock_and_original_pilot_unchanged(self):
        clock = self.compiled["clock"]
        self.assertEqual(clock["frame_count"], 4320)
        self.assertEqual(clock["sample_count"], 8640000)
        self.assertEqual(self.compiled["render"]["width"], 1920)
        self.assertEqual(self.compiled["render"]["height"], 1080)
        original = compile_session(ROOT / "sessions/forest-meadow-pilot.yaml",
                                   ROOT / "sessions/locales/en-US.yaml")
        self.assertEqual((original["render"]["width"], original["render"]["height"]), (640, 360))
        self.assertEqual(original["clock"]["frame_count"], 5400)
        self.assertTrue(original["accessibility"]["reduced_motion"])

    def test_camera_state_uses_exact_component_and_sample_clock(self):
        t = Fraction(1000, 24)
        times = [Fraction(0), t, Fraction(10000), Fraction(44999),
                 Fraction(45000), Fraction(60000), Fraction(150000)]
        frames = camera_frames(self.compiled, times)
        self.assertEqual([frame["source_sample"] for frame in frames],
                         [int(t * 48) for t in times])
        self.assertEqual(frames[1]["source_time_ms"], {"numerator": 125, "denominator": 3})
        self.assertEqual(frames[1]["source_sample"], 2000)
        self.assertAlmostEqual(frames[2]["camera_distance_m"], 2.2)
        self.assertEqual(frames[3]["scene_id"], "forest")
        self.assertEqual(frames[4]["scene_id"], "meadow")
        self.assertEqual(frames[4]["camera_distance_m"], 0.0)
        self.assertGreater(frames[5]["motion_scale"], 0.0)
        self.assertEqual(frames[6]["scene_id"], "return")
        self.assertEqual(frames[6]["motion_scale"], 0.0)
        self.assertEqual(camera_frames(self.compiled, list(reversed(times))), list(reversed(frames)))

    def test_exact_source_proof_and_in_range_crossfade_endpoint(self):
        plan = plan_clip(self.compiled, 41000, 9000)
        self.assertEqual(plan["fps"], 24)
        self.assertEqual(plan["first_source_frame"], 984)
        self.assertEqual(plan["frame_count"], 216)
        self.assertEqual(plan["positions_ms"][0], 41000)
        self.assertEqual(plan["positions_ms"][-1], Fraction(149875, 3))
        self.assertEqual(plan["transition"], {
            "start_ms": 45000, "duration_ms": 3000, "previous_frame": 95,
        })
        states = camera_frames(self.compiled, plan["positions_ms"])
        self.assertEqual(states[95]["scene_id"], "forest")
        self.assertEqual(states[96]["scene_id"], "meadow")
        self.assertEqual(states[96]["source_sample"], 2160000)
        self.assertEqual(plan_clip(self.compiled, 2000, 8000)["transition"], None)
        for start, length in [(0,7000),(0,16000),(45000,9000),(41001,9000),(179000,9000)]:
            with self.subTest(start=start,length=length):
                with self.assertRaises(ValueError):
                    plan_clip(self.compiled,start,length)

    def test_reduced_motion_respects_declared_registry_and_invalid_time(self):
        normal = camera_frames(self.compiled, [Fraction(10000)])[0]
        reduced = deepcopy(self.compiled)
        reduced["accessibility"]["reduced_motion"] = True
        frame = camera_frames(reduced, [Fraction(10000)])[0]
        self.assertAlmostEqual(frame["camera_distance_m"], normal["camera_distance_m"] * .25)
        self.assertTrue(frame["reduced_motion"])
        for t in [Fraction(-1), Fraction(self.compiled["duration_ms"])]:
            with self.assertRaisesRegex(ValueError, "outside"):
                camera_frames(self.compiled, [t])


if __name__ == "__main__":
    unittest.main()
