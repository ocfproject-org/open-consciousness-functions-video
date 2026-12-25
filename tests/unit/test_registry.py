"""The M1 semantic registry must evaluate independently of playback history."""
from fractions import Fraction
import math
import unittest

from ocf_video.registry import COMPONENTS, RegistryError, evaluate, validate_action, validate_component


class RegistryTests(unittest.TestCase):
    path = {"camera_speed_mps": 0.12, "path_id": "forest-path"}
    meadow = {"motion_scale": 0.8}

    @staticmethod
    def event(event_id="walk", at=1000, duration=10000, action="follow_path"):
        return {"id": event_id, "at_ms": at, "duration_ms": duration,
                "action": action, "parameters": {}}

    def test_registered_components(self):
        self.assertEqual(set(COMPONENTS), {"nature_journey", "environment_rest", "return_grounding"})
        for key, component in COMPONENTS.items():
            self.assertEqual(component.id, key)
            self.assertEqual(component.version, 1)
            self.assertTrue(component.description)

    def test_path_seek_replay_absolute_time_and_half_open_boundary(self):
        events = [self.event()]
        expected = {}
        for t in (0, 999, 1000, 6000, 10999, 11000, 12000, Fraction(33100, 3)):
            expected[t] = evaluate("nature_journey", self.path, events, t, 7)
        for t in reversed(tuple(expected)):
            self.assertEqual(evaluate("nature_journey", self.path, events, t, 7), expected[t])
        self.assertEqual(expected[999]["phase"], "pending")
        self.assertEqual(expected[1000]["phase"], "active")
        self.assertEqual(expected[6000]["progress"], 0.5)
        self.assertAlmostEqual(expected[6000]["camera_distance_m"], 0.6)
        self.assertEqual(expected[11000]["phase"], "settled")
        self.assertAlmostEqual(expected[11000]["camera_distance_m"], 1.2)
        self.assertEqual(expected[12000], expected[11000])
        reduced = evaluate("nature_journey", self.path, events, 6000, 7, reduced_motion=True)
        self.assertEqual(reduced["camera_distance_m"], 0.15)
        self.assertTrue(reduced["reduced_motion"])
        self.assertEqual(reduced["motion_scale"], 0.25)
        self.assertEqual(reduced["fallback"], "original-forest-still")

    def test_multiple_path_actions_do_not_move_through_gaps(self):
        events = [self.event("second", 3000, 2000), self.event("first", 0, 1000)]
        at_end = evaluate("nature_journey", self.path, events, 1000, 7)
        during_gap = evaluate("nature_journey", self.path, events, 2999, 7)
        self.assertEqual(at_end, during_gap)
        self.assertEqual(during_gap["phase"], "settled")
        self.assertAlmostEqual(during_gap["camera_distance_m"], 0.12)
        next_start = evaluate("nature_journey", self.path, events, 3000, 7)
        self.assertEqual(next_start["event_id"], "second")
        self.assertEqual(next_start["progress"], 0)
        end = evaluate("nature_journey", self.path, events, 5000, 7)
        self.assertAlmostEqual(end["camera_distance_m"], 0.36)

    def test_meadow_and_return_motion_and_reduced_state(self):
        events = [self.event(action="settle")]
        before = evaluate("environment_rest", self.meadow, events, 999, 2)
        self.assertEqual(before["motion_scale"], 0)
        start = evaluate("environment_rest", self.meadow, events, 1000, 2)
        mid = evaluate("environment_rest", self.meadow, events, 6000, 2)
        end = evaluate("environment_rest", self.meadow, events, 11000, 2)
        self.assertAlmostEqual(start["motion_scale"], 0.8)
        self.assertAlmostEqual(mid["motion_scale"], 0.5)
        self.assertAlmostEqual(end["motion_scale"], 0.2)
        reduced = evaluate("environment_rest", self.meadow, events, 6000, 2, reduced_motion=True)
        self.assertAlmostEqual(reduced["motion_scale"], 0.125)
        for t in (1000, 6000, 11000):
            self.assertEqual(
                evaluate("return_grounding", {"motion_scale": 0.0}, events, t, 2)["motion_scale"], 0.0
            )
        self.assertAlmostEqual(
            evaluate("return_grounding", self.meadow, events, 6000, 2)["motion_scale"], 0.4
        )
        self.assertEqual(
            evaluate("return_grounding", self.meadow, events, 11000, 2)["motion_scale"], 0.0
        )

    def test_reject_invalid_component_parameters_action_and_overlap(self):
        for component, params in (
            ("unknown", {}),
            ("nature_journey", {}),
            ("nature_journey", {"path_id": "forest-path", "camera_speed_mps": math.nan}),
            ("nature_journey", {"path_id": "forest-path", "camera_speed_mps": False}),
            ("nature_journey", {"path_id": "forest-path", "camera_speed_mps": 0.51}),
            ("nature_journey", {"path_id": "other-path", "camera_speed_mps": 0.1}),
            ("environment_rest", {"motion_scale": -0.01}),
            ("environment_rest", {"motion_scale": math.inf}),
            ("environment_rest", {"motion_scale": 0.1, "extra": 1}),
        ):
            with self.subTest(component=component, params=params):
                with self.assertRaises(RegistryError):
                    validate_component(component, params)
        for component, action, params in (
            ("unknown", "settle", {}), ("nature_journey", "settle", {}),
            ("environment_rest", "settle", {"override": 1}), ("return_grounding", "settle", None),
        ):
            with self.subTest(component=component, action=action):
                with self.assertRaises(RegistryError):
                    validate_action(component, action, params)
        for invalid_t, seed in ((-1, 0), (math.nan, 0), (1, -1), (1, True), (1, 4294967296)):
            with self.assertRaises(RegistryError):
                evaluate("nature_journey", self.path, [self.event()], invalid_t, seed)
        with self.assertRaises(RegistryError):
            evaluate("nature_journey", self.path, [self.event(), self.event("next", 5000)], 6000, 0)
        boundary = Fraction(11000 * 10**18 - 1, 10**18)
        self.assertEqual(
            evaluate("nature_journey", self.path, [self.event()], boundary, 7)["phase"], "active"
        )
        for events in ([{}], [self.event(at=1000.0)], [self.event(), self.event(at=15000)]):
            with self.assertRaises(RegistryError):
                evaluate("nature_journey", self.path, events, 0, 0)


if __name__ == "__main__":
    unittest.main()
