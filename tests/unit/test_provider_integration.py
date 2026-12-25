"""Cross-provider source identity and fail-closed integration regressions."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from ocf_video.compiler import canonical_json, compile_session
from ocf_video.jobs import canonical_bytes
from ocf_video.registry import COMPONENTS
from ocf_video import render
from ocf_video.providers.blender_nature import (
    ASSET_MANIFEST_SHA256, OUTPUT_QUOTA_BYTES, auxiliary_source_identity, camera_frames, run,
)
from ocf_video.providers.ffmpeg import MediaError
from ocf_video.providers.nature_motion import plan_clip


ROOT = Path(__file__).resolve().parents[2]
LOCALE = ROOT / "sessions" / "locales" / "en-US.yaml"
PILOT = ROOT / "sessions" / "forest-meadow-pilot.yaml"
MATTE = ROOT / "sessions" / "cinematic-scenery-proof.yaml"
MATTE_LOCALE = ROOT / "sessions" / "locales" / "cinematic-proof-en-US.yaml"
BLENDER = ROOT / "sessions" / "forest-meadow-cinematic-preview.yaml"


class ProviderIntegrationTests(unittest.TestCase):
    def test_all_admitted_source_receipt_fingerprints_preserved(self):
        # The three independently accepted engineering receipts use the
        # existing serialization contracts. Adding a provider cannot silently
        # change declared clock, source meaning or exact compiled job input.
        baseline = compile_session(PILOT, LOCALE)
        matte = compile_session(MATTE, MATTE_LOCALE)
        blender = compile_session(BLENDER, LOCALE)
        self.assertEqual(hashlib.sha256(canonical_bytes(baseline)).hexdigest(),
                         "e84d082928bd9f7d0e7438e33bfb9efb65501e203dab0625e7a59fc998a74ca9")
        self.assertEqual(hashlib.sha256(canonical_bytes(matte)).hexdigest(),
                         "9835bf7f8d4947be4fd39e7e677b1ba3f85c3ae8a7d21f68179701ed1e2c64f2")
        self.assertEqual(hashlib.sha256(canonical_json(blender).encode("utf-8")).hexdigest(),
                         "52e955c8f9dbbfa90300c3c14ddf1fca314c7165d4387106191be0e2736708c2")
        self.assertNotIn("style", baseline["render"])
        self.assertEqual(baseline["clock"]["frame_count"], 5400)
        self.assertEqual(matte["render"]["style"], "cinematic-matte-v1")
        self.assertEqual(matte["clock"]["frame_count"], 288)
        self.assertEqual(blender["clock"]["frame_count"], 4320)
        self.assertEqual(set(COMPONENTS), {"nature_journey", "environment_rest", "return_grounding"})

    def test_optional_cpu_dependencies_do_not_dispatch_blender_or_change_default(self):
        baseline = compile_session(PILOT, LOCALE)
        matte = compile_session(MATTE, MATTE_LOCALE)
        blender = compile_session(BLENDER, LOCALE)
        with patch.object(render, "cinematic_support", return_value={"ready": False}):
            self.assertEqual(render.validate_render_style(baseline), "m1-simple-v1")
            with self.assertRaisesRegex(MediaError, "no automatic install or downgrade"):
                render.validate_render_style(matte)
            # The original default still renders in memory without ever
            # needing optional cinematic packages or a Blender process.
            ordinary = render.SceneRenderer(baseline)
            expected = hashlib.sha256(ordinary.frame(1350)).digest()
            self.assertEqual(expected, hashlib.sha256(ordinary.frame(1349)).digest())
            self.assertEqual(len(ordinary.frame(1350)), 640 * 360 * 3)
            # The explicitly invoked Blender nature entry consumes compiler
            # and registry state, not the optional CPU scenery renderer.
            with patch.object(render, "SceneRenderer", side_effect=AssertionError("unexpected CPU renderer")):
                plan = plan_clip(blender, 41000, 9000)
                states = camera_frames(blender, plan["positions_ms"])
                self.assertEqual(len(states), 216)
                self.assertEqual(states[95]["scene_id"], "forest")
                self.assertEqual(states[96]["scene_id"], "meadow")
                self.assertEqual(states[96]["source_sample"], 2160000)
                self.assertEqual(plan["transition"]["previous_frame"], 95)

    def test_blender_resume_rejects_same_path_changed_executable(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            manifest = assets / "ASSET_MANIFEST.json"
            manifest.write_bytes(
                (ROOT / "assets/credits/poly-haven-nature-v1.json").read_text(encoding="utf-8").encode("utf-8")
            )
            blender = root / "placeholder-blender"
            script = root / "placeholder-scene.py"
            blender.write_bytes(b"placeholder tool v1")
            script.write_text("# not executed", encoding="utf-8")
            output = root / "output"
            options = dict(times_ms=[Fraction(42000)], samples=16,
                           engine="eevee", script=script)
            # Stop before any external process; the real host job identity
            # must already have been serialized to its private state dir.
            revision = {"version": "5.2.6 LTS", "build_hash": "7ff2de0bb2c1"}
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature._blender_revision", return_value=revision), \
                    patch("ocf_video.providers.blender_nature.subprocess.run",
                          side_effect=RuntimeError("test stops at external process")) as execute:
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(RuntimeError, "test stops"):
                    run(blender, assets, BLENDER, LOCALE, output, **options)
                execute.assert_called_once()
            identity = output / "job.json"
            before = identity.read_bytes()
            stored = json.loads(before)
            self.assertEqual(stored["blender_executable_sha256"],
                             hashlib.sha256(b"placeholder tool v1").hexdigest())
            self.assertEqual(stored["blender_revision"], revision)
            self.assertEqual(stored["auxiliary_source_sha256"], {})
            self.assertIn("compiler.py", stored["provider_identity"]["source_sha256"])
            # A different executable at the *same* path is not an admitted
            # resume. Never dispatch it or mutate the original job receipt.
            blender.write_bytes(b"placeholder tool v2")
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature.subprocess.run") as execute:
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(ValueError, "Resume requires identical"):
                    run(blender, assets, BLENDER, LOCALE, output, resume=True, **options)
                execute.assert_not_called()
            self.assertEqual(identity.read_bytes(), before)

    def test_blender_resume_binds_auxiliary_code_and_actual_build_revision(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            (assets / "ASSET_MANIFEST.json").write_bytes(
                (ROOT / "assets/credits/poly-haven-nature-v1.json").read_text(encoding="utf-8").encode("utf-8")
            )
            blender = root / "placeholder-blender"
            blender.write_bytes(b"same executable")
            renderer = root / "renderer"
            renderer.mkdir()
            script = renderer / "scene.py"
            script.write_text("# scene, never executed", encoding="utf-8")
            helper = renderer / "motion_helper.py"
            helper.write_bytes(b"# helper v1")
            output = root / "output"
            revision = {"version": "5.2.6 LTS", "build_hash": "7ff2de0bb2c1"}
            options = dict(times_ms=[Fraction(42000)], samples=16,
                           engine="eevee", script=script, auxiliary_sources=(helper,))
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature._blender_revision", return_value=revision), \
                    patch("ocf_video.providers.blender_nature.subprocess.run",
                          side_effect=RuntimeError("test stops at external process")):
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(RuntimeError, "test stops"):
                    run(blender, assets, BLENDER, LOCALE, output, **options)
            job_path = output / "job.json"
            original = job_path.read_bytes()
            self.assertEqual(json.loads(original)["auxiliary_source_sha256"],
                             {"motion_helper.py": hashlib.sha256(b"# helper v1").hexdigest()})
            helper.write_bytes(b"# helper v2")
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature._blender_revision") as probe, \
                    patch("ocf_video.providers.blender_nature.subprocess.run") as execute:
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(ValueError, "Resume requires identical"):
                    run(blender, assets, BLENDER, LOCALE, output, resume=True, **options)
                probe.assert_not_called()
                execute.assert_not_called()
            # Same file/source digests but a different reported build is also
            # a hard refusal before starting the external renderer.
            helper.write_bytes(b"# helper v1")
            other = {"version": "5.2.6 LTS", "build_hash": "abcdef012345"}
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature._blender_revision", return_value=other), \
                    patch("ocf_video.providers.blender_nature.subprocess.run") as execute:
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(ValueError, "Resume requires identical"):
                    run(blender, assets, BLENDER, LOCALE, output, resume=True, **options)
                execute.assert_not_called()
            self.assertEqual(job_path.read_bytes(), original)
            outside = root / "outside.py"
            outside.write_bytes(b"# outside")
            for files in ((outside,), (helper, helper), (script,), (blender,)):
                with self.subTest(files=files):
                    with self.assertRaises(ValueError):
                        auxiliary_source_identity(script, files)
            # POSIX directory aliases above the canonical scene root are
            # normal on macOS; internal symlinked source must still fail.
            if os.name != "nt":
                ancestor_alias = root / "ancestor-alias"
                ancestor_alias.symlink_to(root, target_is_directory=True)
                self.assertEqual(
                    auxiliary_source_identity(script, (ancestor_alias / "renderer" / helper.name,)),
                    auxiliary_source_identity(script, (helper,)),
                )
                direct_link = renderer / "linked-helper.py"
                direct_link.symlink_to(helper)
                nested = renderer / "nested"
                nested.mkdir()
                nested_file = nested / "module.py"
                nested_file.write_bytes(b"# nested")
                internal_link = renderer / "alias"
                internal_link.symlink_to(nested, target_is_directory=True)
                for linked in (direct_link, internal_link / "module.py"):
                    with self.subTest(linked=linked):
                        with self.assertRaisesRegex(ValueError, "symbolic link"):
                            auxiliary_source_identity(script, (linked,))

    def test_blender_resume_mismatch_refused_before_external_process(self):
        # Fixture contains only the tracked manifest metadata and placeholder
        # files, never a Blender binary, texture, model, rendered image or audio.
        with TemporaryDirectory() as directory:
            root = Path(directory)
            assets = root / "assets"
            assets.mkdir()
            credits = (ROOT / "assets/credits/poly-haven-nature-v1.json").read_text(encoding="utf-8")
            manifest = assets / "ASSET_MANIFEST.json"
            manifest.write_bytes(credits.encode("utf-8"))
            self.assertEqual(hashlib.sha256(manifest.read_bytes()).hexdigest(), ASSET_MANIFEST_SHA256)
            blender = root / "placeholder-blender"
            script = root / "placeholder-scene.py"
            blender.write_text("not executable in this test", encoding="utf-8")
            script.write_text("# not executed", encoding="utf-8")
            output = root / "output"
            output.mkdir()
            job = output / "job.json"
            original = b'{"unrelated_job":true}\n'
            job.write_bytes(original)
            with patch("ocf_video.providers.blender_nature.shutil.disk_usage") as disk, \
                    patch("ocf_video.providers.blender_nature.subprocess.run") as execute:
                disk.return_value.free = OUTPUT_QUOTA_BYTES * 3
                with self.assertRaisesRegex(ValueError, "Resume requires identical"):
                    run(blender, assets, BLENDER, LOCALE, output,
                        times_ms=[Fraction(42000)], samples=16, engine="eevee",
                        script=script, resume=True)
                execute.assert_not_called()
            self.assertEqual(job.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
