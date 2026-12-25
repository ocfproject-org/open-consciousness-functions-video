"""M1 compiler fixtures: exact clocks, strict input and semantic rejection."""
from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import yaml

from ocf_video.compiler import (
    MAX_SOURCE_BYTES, ValidationError, canonical_json, compile_session,
    frame_boundary, frame_time_ms, load_source,
)


ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "sessions" / "forest-meadow-pilot.yaml"
EN = ROOT / "sessions" / "locales" / "en-US.yaml"


class CompilerTests(unittest.TestCase):
    def setUp(self):
        self.source = load_source(PILOT)
        self.locale = load_source(EN)
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def write(self, name, data):
        path = self.root / name
        path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
        return path

    def compile(self, source=None, locale=None):
        return compile_session(
            self.write("session.yaml", self.source if source is None else source),
            self.write("en-US.yaml", self.locale if locale is None else locale),
        )

    def reject(self, source=None, locale=None, contains=None):
        with self.assertRaises(ValidationError) as caught:
            self.compile(source, locale)
        if contains:
            self.assertIn(contains, str(caught.exception))

    def test_pilot_clock_and_source_values(self):
        resolved = compile_session(PILOT, EN)
        self.assertEqual(resolved["clock"], {
            "frame_count": 5400, "sample_count": 8640000, "sample_rate": 48000,
        })
        self.assertEqual(resolved["render"], {
            "width": 640, "height": 360, "fps": {"numerator": 30, "denominator": 1}, "seed": 90210,
        })
        self.assertEqual([
            (s["id"], s["start_frame"], s["end_frame"], s["start_sample"], s["end_sample"])
            for s in resolved["scenes"]
        ], [
            ("forest", 0, 1350, 0, 2160000),
            ("meadow", 1350, 4500, 2160000, 7200000),
            ("return", 4500, 5400, 7200000, 8640000),
        ])
        self.assertEqual([s["transition"] for s in resolved["scenes"]], [
            {"type": "fade", "duration_ms": 1000},
            {"type": "crossfade", "duration_ms": 3000},
            {"type": "crossfade", "duration_ms": 3000},
        ])
        self.assertEqual(resolved["scenes"][0]["layers"][0]["parameters"],
                         {"camera_speed_mps": 0.12, "path_id": "forest-path"})
        self.assertEqual(resolved["scenes"][1]["events"][0]["absolute_start_ms"], 45000)
        self.assertEqual(resolved["scenes"][1]["events"][0]["absolute_end_ms"], 150000)
        self.assertEqual(resolved["narration_timing"], "authored-caption-slots-only")
        self.assertEqual(resolved["audio"]["narration_voice"], "none")
        self.assertEqual([
            (c["id"], c["start_ms"], c["end_ms"]) for c in resolved["captions"]
        ], [("n1", 2000, 20000), ("n2", 48000, 66000), ("n3", 95000, 113000), ("n4", 153000, 173000)])
        for caption in resolved["captions"]:
            self.assertEqual(caption["text"], self.locale["translations"][caption["text_key"]])
            self.assertEqual(caption["start_sample"], caption["start_ms"] * 48)
            self.assertEqual(caption["end_sample"], caption["end_ms"] * 48)
        self.assertEqual(frame_time_ms(5399, Fraction(30)), Fraction(539900, 3))
        self.assertLess(frame_time_ms(5399, Fraction(30)), 180000)
        self.assertEqual(frame_time_ms(5400, Fraction(30)), 180000)

    def test_fractional_fps_and_half_open_boundaries(self):
        self.source["render"]["fps"] = {"numerator": 30000, "denominator": 1001}
        resolved = self.compile()
        fps = Fraction(30000, 1001)
        self.assertEqual(resolved["clock"]["frame_count"], 5395)
        previous = 0
        for scene in resolved["scenes"]:
            first, last = scene["start_frame"], scene["end_frame"]
            self.assertEqual(first, previous)
            self.assertGreaterEqual(frame_time_ms(first, fps), scene["start_ms"])
            self.assertLess(frame_time_ms(last - 1, fps), scene["end_ms"])
            self.assertGreaterEqual(frame_time_ms(last, fps), scene["end_ms"])
            self.assertLess(frame_time_ms(last, fps) - scene["end_ms"], Fraction(1000, 1) / fps)
            previous = last
        self.assertEqual(previous, resolved["clock"]["frame_count"])
        self.assertEqual(resolved["clock"]["sample_count"], 8640000)

    def test_uneven_boundaries_do_not_accumulate_frame_rounding(self):
        # Four 101ms scenes at 30 FPS have 13 frames total, not 4 * ceil(3.03).
        scene = deepcopy(self.source["scenes"][0])
        scene.update(duration_ms=101, narration=[], transition={"type": "none", "duration_ms": 0})
        scene["events"][0].update(duration_ms=101)
        self.source.update(duration_ms=404, scenes=[])
        self.locale["translations"] = {"title": self.locale["translations"]["title"]}
        for index in range(4):
            item = deepcopy(scene)
            item.update(id=f"s{index}", start_ms=index * 101)
            item["events"][0]["id"] = f"e{index}"
            self.source["scenes"].append(item)
        result = self.compile()
        self.assertEqual(result["clock"]["frame_count"], 13)
        self.assertEqual(result["clock"]["sample_count"], 19392)
        self.assertEqual([(s["start_frame"], s["end_frame"]) for s in result["scenes"]],
                         [(0, 4), (4, 7), (7, 10), (10, 13)])

    def test_rational_fps_canonical_reduction(self):
        self.source["render"]["fps"] = {"numerator": 60000, "denominator": 2000}
        self.reject(contains="schema constraint")
        self.source["render"]["fps"] = {"numerator": 60, "denominator": 2}
        self.assertEqual(self.compile()["render"]["fps"], {"numerator": 30, "denominator": 1})

    def test_explicit_stable_event_and_layer_order(self):
        scene = self.source["scenes"][0]
        alternate = deepcopy(scene["layers"][0])
        alternate["id"] = "alternate"
        scene["layers"].append(alternate)
        simultaneous = deepcopy(scene["events"][0])
        simultaneous.update(id="alternate-action", layer="alternate", priority=-1)
        scene["events"].append(simultaneous)
        first = self.compile()
        scene["layers"].reverse()
        scene["events"].reverse()
        second = self.compile()
        self.assertEqual(canonical_json(first), canonical_json(second))
        self.assertEqual(first["scenes"][0]["events"][0]["id"], "alternate-action")
        self.assertEqual(first["scenes"][0]["layers"][0]["id"], "alternate")
        self.assertEqual(json.loads(canonical_json(first)), first)

    def test_unknown_fields_versions_and_types(self):
        variants = [
            ("schema_version", 2), ("schema_version", True), ("schema_version", 1.0),
            ("duration_ms", True), ("duration_ms", 180000.0), ("id", "bad\n"),
            ("duration_ms", 0), ("duration_ms", 9999999), ("default_locale", "fr"),
            ("unknown", "value"),
        ]
        for key, value in variants:
            with self.subTest(key=key, value=value):
                mutant = deepcopy(self.source)
                mutant[key] = value
                self.reject(mutant, contains="schema constraint")
        for fps in (0, 61, 30.0, {"numerator": 60000, "denominator": 1},
                    {"numerator": 30, "denominator": 0}, {"numerator": 1, "denominator": 2}):
            with self.subTest(fps=fps):
                mutant = deepcopy(self.source)
                mutant["render"]["fps"] = fps
                self.reject(mutant)

    def test_scene_gap_overlap_end_and_duplicate(self):
        for mode in ("gap", "overlap", "end", "duplicate"):
            with self.subTest(mode=mode):
                source = deepcopy(self.source)
                if mode == "gap":
                    source["scenes"][1]["start_ms"] += 1
                elif mode == "overlap":
                    source["scenes"][1]["start_ms"] -= 1
                elif mode == "end":
                    source["duration_ms"] += 1
                else:
                    source["scenes"][1]["id"] = source["scenes"][0]["id"]
                self.reject(source)

    def test_transition_rejects_unbounded_and_unknown(self):
        for scene, kind, length in ((0, "crossfade", 1000), (0, "fade", 45001),
                                    (0, "fade", 0), (0, "none", 100),
                                    (1, "crossfade", 45001), (2, "cut", 12)):
            with self.subTest(scene=scene, kind=kind, length=length):
                source = deepcopy(self.source)
                source["scenes"][scene]["transition"] = {"type": kind, "duration_ms": length}
                self.reject(source)

    def test_reject_unknown_layer_actions_asset_paths_and_executable_content(self):
        edits = (
            ("background", "../forest.png"),
            ("background", "https://example.invalid/forest"),
        )
        for key, value in edits:
            source = deepcopy(self.source)
            source["scenes"][0][key] = value
            self.reject(source)
        for key, value in (("component", "external_script"), ("fallback", "/etc/passwd"),
                           ("fallback", "original-meadow-still"), ("parameters", {"path_id": "../bad"}),
                           ("parameters", {"path_id": "forest-path", "camera_speed_mps": 999}),
                           ("parameters", {"path_id": "forest-path", "camera_speed_mps": True}),
                           ("parameters", {"path_id": "forest-path", "camera_speed_mps": float("inf")})):
            with self.subTest(key=key, value=value):
                source = deepcopy(self.source)
                source["scenes"][0]["layers"][0][key] = value
                self.reject(source)
        for key, value in (("action", "run_shell"), ("action", "settle"),
                           ("layer", "not-found"), ("parameters", {"command": "x"})):
            with self.subTest(key=key, value=value):
                source = deepcopy(self.source)
                source["scenes"][0]["events"][0][key] = value
                self.reject(source)
        source = deepcopy(self.source)
        source["scenes"][0]["background"] = "original-meadow"
        self.reject(source, contains="background/fallback mismatch")
        source = deepcopy(self.source)
        source["audio"]["provider"] = "farfield"
        self.reject(source)
        source = deepcopy(self.source)
        source["audio"]["local_asset"] = "/private/voice.wav"
        self.reject(source)

    def test_events_in_bounds_and_conflict(self):
        for mode in ("overlap", "overflow", "duplicate", "missing-anchor", "layer-duplicate"):
            with self.subTest(mode=mode):
                source = deepcopy(self.source)
                scene = source["scenes"][0]
                if mode == "overlap":
                    new = deepcopy(scene["events"][0])
                    new.update(id="next")
                    scene["events"].append(new)
                elif mode == "overflow":
                    scene["events"][0]["duration_ms"] += 1
                elif mode == "duplicate":
                    source["scenes"][1]["events"][0]["id"] = scene["events"][0]["id"]
                elif mode == "missing-anchor":
                    scene["events"][0]["narration_anchor"] = "not-measured"
                else:
                    scene["layers"].append(deepcopy(scene["layers"][0]))
                self.reject(source)
        short = deepcopy(self.source)
        short["scenes"][0]["events"][0].update(at_ms=1, duration_ms=1)
        self.reject(short, contains="no frame")
        self.source["scenes"][0]["events"][0]["duration_ms"] = 1000
        next_event = deepcopy(self.source["scenes"][0]["events"][0])
        next_event.update(id="next", at_ms=1000)
        self.source["scenes"][0]["events"].append(next_event)
        self.assertEqual(len(self.compile()["scenes"][0]["events"]), 2)

    def test_narration_rejects_overlap_out_of_bounds_duplicate_and_unmeasured(self):
        for mode in ("overlap", "overflow", "duplicate", "anchor"):
            with self.subTest(mode=mode):
                source = deepcopy(self.source)
                if mode == "overlap":
                    source["scenes"][1]["narration"][1]["at_ms"] = 4000
                elif mode == "overflow":
                    source["scenes"][0]["narration"][0]["slot_ms"] = 45000
                elif mode == "duplicate":
                    source["scenes"][1]["narration"][0]["id"] = "n1"
                else:
                    source["scenes"][0]["narration"][0]["anchors"] = ["begin"]
                self.reject(source)
        short = deepcopy(self.source)
        short["scenes"][0]["narration"][0].update(at_ms=1, slot_ms=1)
        self.reject(short, contains="no frame")

    def test_locale_exact_parity_no_fallback(self):
        for mode in ("missing", "extra", "blank", "control", "version", "pronunciation"):
            with self.subTest(mode=mode):
                locale = deepcopy(self.locale)
                if mode == "missing":
                    del locale["translations"]["title"]
                elif mode == "extra":
                    locale["translations"]["extra"] = "Extra"
                elif mode == "blank":
                    locale["translations"]["title"] = "  "
                elif mode == "control":
                    locale["translations"]["title"] = "A\x00b"
                elif mode == "version":
                    locale["schema_version"] = 2
                else:
                    locale["pronunciation_notes"] = {"not-used": "x"}
                self.reject(locale=locale)

    def test_alternate_locale_requires_exact_canonical_revision_and_keys(self):
        session = self.write("session.yaml", self.source)
        french_fixture = deepcopy(self.locale)
        french_fixture["locale"] = "fr"
        french_fixture["translations"] = {key: f"Texte synthétique {key}" for key in self.locale["translations"]}
        translated = self.write("fr.yaml", french_fixture)
        with self.assertRaises(ValidationError):
            compile_session(session, translated)
        canonical = self.write("en-US.yaml", self.locale)
        result = compile_session(session, translated)
        self.assertEqual(result["locale"], "fr")
        self.assertEqual(result["translations"], french_fixture["translations"])
        self.assertNotIn(self.locale["translations"]["forest_intro"], canonical_json(result))
        canonical_text = canonical.read_bytes()
        self.assertEqual(load_source(canonical), self.locale)
        french_fixture["canonical_revision"] = 2
        self.write("fr.yaml", french_fixture)
        with self.assertRaisesRegex(ValidationError, "revision"):
            compile_session(session, translated)
        self.assertEqual(canonical.read_bytes(), canonical_text)

    def test_schema_and_registry_reject_subframe_scene(self):
        source = deepcopy(self.source)
        scene = deepcopy(source["scenes"][0])
        scene.update(duration_ms=1, narration=[], transition={"type": "none", "duration_ms": 0})
        scene["events"][0]["duration_ms"] = 1
        source.update(duration_ms=2, scenes=[scene, deepcopy(scene)])
        source["scenes"][1].update(id="later", start_ms=1)
        source["scenes"][1]["events"][0]["id"] = "later-event"
        self.reject(source, contains="no frame")

    def test_clock_helpers_use_absolute_exact_rationals(self):
        fps = Fraction(24000, 1001)
        for ms in (0, 1, 41, 42, 1001, 2501, 3600001):
            i = frame_boundary(ms, fps)
            self.assertGreaterEqual(frame_time_ms(i, fps), ms)
            if i:
                self.assertLess(frame_time_ms(i - 1, fps), ms)


class StrictLoaderTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "file.yaml"

    def test_strict_yaml_valid_json_style_scalars(self):
        self.path.write_text("on: off\nflag: false\ncount: 2\nfraction: 1e-2\nword: 2026-12-25\n")
        self.assertEqual(load_source(self.path), {
            "on": "off", "flag": False, "count": 2, "fraction": 0.01, "word": "2026-12-25",
        })
        self.path.write_text('{"a": 1, "b": [true, null, "2"]}')
        self.assertEqual(load_source(self.path), {"a": 1, "b": [True, None, "2"]})

    def test_reject_unsafe_duplicate_deep_non_json_and_multiple_yaml(self):
        variants = (
            "a: 1\na: 2\n",
            "a: &amp [true]\nb: *amp\n",
            "a: &unused 2\n",
            "a: !!str 1\n",
            "a: !evil:b 1\n",
            "a: !!python/object/apply:os.system ['echo forbidden']\n",
            "a: 1\n---\na: 2\n",
            "1: value\n",
            "a: 1e999\n",
            "a: " + "[" * 33 + "1" + "]" * 33,
            "[]", "a: [",
        )
        for data in variants:
            with self.subTest(data=data[:50]):
                self.path.write_text(data)
                with self.assertRaises(ValidationError):
                    load_source(self.path)

    def test_reject_directory_as_source(self):
        with self.assertRaisesRegex(ValidationError, "regular file"):
            load_source(self.path.parent)

    def test_reject_oversized_and_non_utf8(self):
        self.path.write_bytes(b"x" * (MAX_SOURCE_BYTES + 1))
        with self.assertRaisesRegex(ValidationError, "1 MiB"):
            load_source(self.path)
        self.path.write_bytes(b"x: \xff")
        with self.assertRaisesRegex(ValidationError, "UTF-8"):
            load_source(self.path)


if __name__ == "__main__":
    unittest.main()
