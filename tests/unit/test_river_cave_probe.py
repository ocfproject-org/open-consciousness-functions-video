"""Bounded source-clock and provenance tests; never launch Blender or FFmpeg."""
from copy import deepcopy
from fractions import Fraction
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "renderers/blender"))
import river_cave_plan as plan
import river_cave_probe as runner
import river_cave_scene as scenic


class ProofPlanTests(unittest.TestCase):
    def test_native_still_selection_and_full_journey_clock(self):
        stills = plan.make_plan("stills", ["river", "waterfall", "cave-entry", "cave-interior"])
        self.assertEqual(stills["dimensions"], [1920, 1080])
        self.assertEqual(stills["clock"], {"fps": 24, "sample_rate": 48000,
                                          "total_source_frames": 10032,
                                          "total_source_samples": 20064000})
        self.assertEqual([f["source_frame"] for f in stills["frames"]], [864, 4776, 6864, 7704])
        self.assertEqual([f["source_sample"] for f in stills["frames"]],
                         [1728000, 9552000, 13728000, 15408000])
        self.assertEqual([f["scene_id"] for f in stills["frames"]],
                         ["river", "waterfall", "cave", "cave"])
        self.assertFalse(stills["audio"])
        self.assertEqual(stills["encoded_color"], "BT.709 limited")

    def test_each_motion_proof_is_exact_eight_second_scene_clock(self):
        for key in plan.CLIPS:
            clip = plan.make_plan("clip", [key])
            frames = clip["frames"]
            if key == "gallery-to-cave":
                self.assertEqual(len(frames),288)
                self.assertEqual(set(f["scene_id"] for f in frames),{"waterfall","cave"})
            else:
                self.assertEqual(len(frames), 192)
                self.assertEqual(len(set(f["scene_id"] for f in frames)), 1)
            self.assertEqual(clip["clock"]["fps"], 24)
            for a, b in zip(frames, frames[1:]):
                self.assertEqual(b["source_frame"] - a["source_frame"], 1)
                self.assertEqual(b["source_sample"] - a["source_sample"], 2000)
                ta, tb = [Fraction(x["source_time_ms"]["numerator"],
                                   x["source_time_ms"]["denominator"]) for x in (a, b)]
                self.assertEqual(tb - ta, Fraction(1000, 24))
                if a["scene_id"] == b["scene_id"]:
                    self.assertLess(b["camera_distance_m"] - a["camera_distance_m"], 0.010)
                pa,pb=scenic.scenic_pose(a),scenic.scenic_pose(b)
                self.assertLess(math.dist(pa.position,pb.position),0.012)
            self.assertEqual(clip, plan.validate_plan(clip))

    def test_boundary_source_samples_and_reduced_motion(self):
        for scene, i in plan.START_FRAME.items():
            frame = plan.frame_at(i)
            self.assertEqual(frame["scene_id"], scene)
            self.assertEqual(frame["camera_distance_m"], 0.0)
            self.assertEqual(frame["source_sample"], i * 2000)
        reduced = plan.make_plan("clip", ["cave"], reduced_motion=True)
        self.assertEqual(scenic.scenic_pose(reduced["frames"][0]),
                         scenic.scenic_pose(reduced["frames"][-1]))
        for invalid in (-1, plan.TOTAL_FRAMES, True):
            with self.assertRaises(ValueError):
                plan.frame_at(invalid)
        for kind, selections in (("clip", ["river", "cave"]), ("stills", ["river", "river"]),
                                 ("stills", ["unknown"]), ("stills", [{}]), ("no", ["river"])):
            with self.assertRaises(ValueError):
                plan.make_plan(kind, selections)

    def test_color_binds_plan_and_deterministic_reduced_hold(self):
        a=plan.make_plan("clip",["gallery-to-cave"],water_color_mode="energy",energy_hue_degrees=80)
        b=plan.make_plan("clip",["gallery-to-cave"],water_color_mode="rainbow",energy_hue_degrees=80)
        self.assertNotEqual(plan.json_digest(a),plan.json_digest(b))
        self.assertEqual([f["source_frame"] for f in a["frames"]],[f["source_frame"] for f in b["frames"]])
        self.assertEqual([scenic.scenic_pose(f) for f in a["frames"]],[scenic.scenic_pose(f) for f in b["frames"]])
        tampered=deepcopy(a);tampered["frames"][5]["energy_hue_degrees"]=90.0
        with self.assertRaises(ValueError):
            plan.validate_plan(tampered)
        reduced=plan.make_plan("clip",["behind-waterfall"],water_color_mode="rainbow",reduced_motion=True)
        for frame in (reduced["frames"][0],reduced["frames"][-1]):
            self.assertEqual(scenic.waterfall_color_state(frame,scenic.scenic_pose(frame).water_seconds)["rainbow_phase"],0)

    def test_clock_tampering_rejected(self):
        original = plan.make_plan("clip", ["waterfall"])
        for key, value in (("source_sample", 0), ("source_frame", 10), ("camera_distance_m", 0.1)):
            invalid = deepcopy(original)
            invalid["frames"][1][key] = value
            with self.assertRaises(ValueError):
                plan.validate_plan(invalid)


class ProofBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        for src in plan.SOURCES:
            # Small, synthetic source identities only; do not run them.
            path = self.root / src
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(src)
        self.assets = self.root / "assets"
        self.assets.mkdir()
        manifest = self.assets / "ASSET_MANIFEST.json"
        manifest.write_text(json.dumps({"test": True}))
        self.blender = self.root / "never-execute"
        self.blender.write_text("synthetic identity, never executable")
        self.out = self.root / "proof"
        self.controls = dict(blender=self.blender, assets=self.assets, output=self.out,
                             engine="eevee", samples=16)
        icd = self.root / "mock-icd"
        icd.write_text("synthetic GPU identity, no GPU")
        for key, value in (("MANIFEST", plan.digest(manifest)),
                           ("BLENDER_SHA", plan.digest(self.blender)),
                           ("VULKAN_ICD", icd), ("VULKAN_ICD_SHA", plan.digest(icd))):
            p = patch.object(plan, key, value)
            p.start()
            self.addCleanup(p.stop)
        self.proof = plan.make_plan("stills", ["river"])
        self.job = plan.make_job(self.root, self.proof, **self.controls)

    def test_every_auxiliary_source_and_binary_hash_bound(self):
        self.assertEqual(plan.validate_job(self.root, self.job), self.job)
        self.assertEqual(set(self.job["source_manifest"]), set(plan.SOURCES))
        for src in plan.SOURCES:
            path = self.root / src
            original = path.read_bytes()
            path.write_bytes(original + b"\nchanged")
            with self.subTest(src=src), self.assertRaises(ValueError):
                plan.validate_job(self.root, self.job)
            path.write_bytes(original)
        self.blender.write_text("different file")
        with self.assertRaisesRegex(ValueError, "admitted"):
            plan.validate_job(self.root, self.job)

    def test_vulkan_command_and_no_fallback_are_bound(self):
        self.assertEqual(self.job["gpu_device"], "10de/2520/0")
        self.assertEqual(self.job["gpu_backend"], "VULKAN")
        command = runner.gpu_command(self.job, self.out)
        self.assertEqual(command[command.index("--gpu-backend")+1], "vulkan")
        self.assertEqual(command[command.index("--gpu-device")+1], "10de/2520/0")
        self.assertIn("--gpu-device-no-fallback", command)
        changed = deepcopy(self.job)
        changed["gpu_device"] = "other"
        with self.assertRaises(ValueError):
            plan.validate_job(self.root, changed)

    def test_job_tamper_samples_and_unsafe_resume_fail(self):
        modified = deepcopy(self.job)
        modified["samples"] = 32
        with self.assertRaises(ValueError):
            plan.validate_job(self.root, modified)
        runner.prepare_output(self.job, False)
        self.assertEqual(runner.prepare_output(self.job, True), self.out)
        with self.assertRaises(FileExistsError):
            runner.prepare_output(self.job, False)
        with self.assertRaisesRegex(ValueError, "Resume job"):
            runner.prepare_output(modified, True)

    def test_bound_actual_pose_and_frame_hash(self):
        self.out.mkdir()
        f = self.job["frames"][0]
        expected = scenic.scenic_pose(f)
        dx, dy, dz = (b - a for a, b in zip(expected.position, expected.target))
        pitch = math.acos(-dz / math.sqrt(dx*dx + dy*dy + dz*dz))
        yaw = -math.atan2(dx, dy)
        pose = {"position_m": list(expected.position), "euler_rad": [pitch, 0.0, yaw],
                "eye_height_m": 1.6, "lens_mm": 32.0,
                "water_clock_seconds": expected.water_seconds, "route_y_m": expected.scene_y,
                "waterfall_color":scenic.waterfall_color_state(f,expected.water_seconds)}
        path = self.out / "frame-000000.png"
        # Minimal signature/dimension test fixture, never feed fake PNG to any decoder.
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" +
                         struct.pack(">II", 1920, 1080))
        record = plan.png_record(path)
        receipt = plan.frame_receipt(self.job, 0, pose, record)
        self.assertEqual(receipt["job_sha256"], self.job["job_sha256"])
        self.assertEqual(receipt["source_manifest_sha256"], self.job["source_manifest_sha256"])
        self.assertEqual(receipt["source"], f)
        corrupt = deepcopy(pose)
        corrupt["euler_rad"][2] += 0.4
        with self.assertRaisesRegex(ValueError, "orientation"):
            plan.frame_receipt(self.job, 0, corrupt, record)
        corrupt = deepcopy(pose)
        corrupt["water_clock_seconds"] += 0.1
        with self.assertRaisesRegex(ValueError, "pose"):
            plan.frame_receipt(self.job, 0, corrupt, record)
        path.write_bytes(path.read_bytes() + b"changed")
        self.assertNotEqual(plan.png_record(path), record)

    def test_cli_defaults_to_no_render(self):
        with patch.object(sys, "argv", ["river_cave_probe.py", "--clip", "river"]), \
                patch.object(runner, "run") as dispatch, \
                patch("builtins.print") as printed:
            runner.main()
        dispatch.assert_not_called()
        self.assertFalse(json.loads(printed.call_args.args[0])["rendered"])

    def test_movie_metadata_rejects_wrong_color_or_audio_without_dispatch(self):
        movie = self.root / "synthetic.mp4"
        movie.write_bytes(b"fixture, not an actual movie")
        stream = {"codec_type": "video", "width": 1920, "height": 1080,
                  "codec_name": "h264", "nb_read_frames": "192", "avg_frame_rate": "24/1",
                  "duration": "8.000", "pix_fmt": "yuv420p", "color_space": "bt709",
                  "color_primaries": "bt709", "color_transfer": "bt709", "color_range": "tv"}
        with patch.object(runner, "probe", return_value={"streams": [stream]}):
            self.assertEqual(runner.verify_movie(movie, 192)["audio_streams"], 0)
        for incorrect in ([{**stream, "color_space": "unknown"}], [stream, {"codec_type": "audio"}],
                          [{**stream, "nb_read_frames": "191"}]):
            with patch.object(runner, "probe", return_value={"streams": incorrect}):
                with self.assertRaises(ValueError):
                    runner.verify_movie(movie, 192)


if __name__ == "__main__":
    unittest.main()
