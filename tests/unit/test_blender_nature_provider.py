"""Pure clock/registry tests for the optional approved Blender composition."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path
import unittest

from ocf_video.compiler import compile_session
from ocf_video.providers.blender_nature import camera_frames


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
