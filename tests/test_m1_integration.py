"""Cross-lane acceptance through the actual installed CLI, not mocked providers."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "sessions" / "forest-meadow-pilot.yaml"
LOCALE = ROOT / "sessions" / "locales" / "en-US.yaml"


class IntegratedM1Tests(unittest.TestCase):
    def run_cli(self, *args, expect=0):
        result = subprocess.run(
            [sys.executable, "-m", "ocf_video", *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        self.assertEqual(result.returncode, expect, result.stderr[-4000:])
        return json.loads(result.stdout) if expect == 0 else result

    def test_owned_partial_flush_has_writable_descriptor_without_truncation(self):
        from ocf_video.jobs import _sync_file
        from ocf_video.providers.ffmpeg import atomic_output

        actual_fsync = os.fsync
        flushed = []

        def check_writable(fd):
            # Zero-byte write tests access without modifying the admitted data.
            # Windows _commit rejects read-only descriptors; protect the same
            # rule on POSIX where fsync itself accepts them.
            self.assertEqual(os.write(fd, b""), 0)
            flushed.append(fd)
            actual_fsync(fd)

        with tempfile.TemporaryDirectory(prefix="ocf-m1-flush-") as temporary:
            root = Path(temporary)
            ledger_partial = root / "ledger.partial"
            ledger_partial.write_bytes(b"owned ledger bytes")
            final = root / "media.txt"
            with patch("os.fsync", side_effect=check_writable):
                _sync_file(ledger_partial)
                with atomic_output(final) as partial:
                    partial.write_bytes(b"owned media bytes")
            self.assertEqual(len(flushed), 2)
            self.assertEqual(ledger_partial.read_bytes(), b"owned ledger bytes")
            self.assertEqual(final.read_bytes(), b"owned media bytes")

    def test_full_pilot_validation_and_clock(self):
        result = self.run_cli("validate", PILOT, "--locale", LOCALE)
        self.assertTrue(result["valid"])
        self.assertEqual(result["clock"], {
            "frame_count": 5400, "sample_count": 8640000, "sample_rate": 48000
        })
        resolved = self.run_cli("compile", PILOT, "--locale", LOCALE)
        self.assertEqual(
            [(scene["start_frame"], scene["end_frame"]) for scene in resolved["scenes"]],
            [(0, 1350), (1350, 4500), (4500, 5400)],
        )
        self.assertEqual(
            [(c["start_ms"], c["end_ms"]) for c in resolved["captions"]],
            [(2000, 20000), (48000, 66000), (95000, 113000), (153000, 173000)],
        )
        self.assertEqual(resolved["narration_timing"], "authored-caption-slots-only")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "real FFmpeg and ffprobe pair unavailable")
    def test_actual_compiler_renderer_ledger_restart_and_tamper(self):
        # A tiny original, valid six-second source exercises the same three
        # components and boundaries as the full pilot without overloading CI.
        source = yaml.safe_load(PILOT.read_text(encoding="utf-8"))
        locale = yaml.safe_load(LOCALE.read_text(encoding="utf-8"))
        source["id"] = "forest-meadow-contract-test"
        source["duration_ms"] = 6000
        source["render"].update(width=160, height=90)
        for index, scene in enumerate(source["scenes"]):
            scene["start_ms"] = 2000 * index
            scene["duration_ms"] = 2000
            scene["transition"]["duration_ms"] = 300
            for event in scene["events"]:
                event["duration_ms"] = 2000
            for ordinal, narration in enumerate(scene["narration"]):
                narration["at_ms"] = 100 + 900 * ordinal
                narration["slot_ms"] = 700
                locale["translations"][narration["text_key"]] = (
                    f"Original cue {index + 1}.{ordinal + 1}."
                )
        with tempfile.TemporaryDirectory(prefix="ocf-m1-contract-") as temporary:
            root = Path(temporary)
            session_path, locale_path = root / "session.yaml", root / "locale.yaml"
            session_path.write_text(yaml.safe_dump(source, sort_keys=False), encoding="utf-8")
            locale_path.write_text(yaml.safe_dump(locale, sort_keys=False), encoding="utf-8")
            state = root / "job-data"
            prefix = ["--state-dir", state, "--max-job-gib", "1", "--disk-reserve-gib", "1"]
            before = self.run_cli(*prefix, "render", session_path, "--locale",
                                  locale_path, "--chunk-seconds", "2")
            self.assertEqual(before["state"], "succeeded")
            job = before["job_id"]
            media = self.run_cli(*prefix, "verify", job)["media"]
            self.assertEqual(media["status"], "passed")
            self.assertEqual(media["frames"], 180)
            self.assertEqual(media["source_samples_per_channel"], 288000)
            self.assertEqual(media["aac_presentation_samples_per_channel"], 288000)
            self.assertEqual(media["frequency_hz_by_channel"], [431, 613])
            original = {t["id"]: t for t in before["tasks"]}
            chunks = [t for t in before["tasks"] if t["kind"] == "chunk"]
            self.assertEqual(len(chunks), 3)
            damaged = chunks[1]
            # Corruption in our temporary synthetic output only; test verifies
            # real admission, failure, targeted requeue and unaffected cache reuse.
            artifact = state / "artifacts" / job / damaged["artifact"]
            artifact.write_bytes(b"intentionally corrupted synthetic test chunk")
            self.run_cli(*prefix, "verify", job, expect=2)
            after = self.run_cli(*prefix, "resume", job)
            self.assertEqual(after["state"], "succeeded")
            for task in after["tasks"]:
                prior = original[task["id"]]
                if task["id"] == damaged["id"] or task["kind"] in ("compose", "qa"):
                    self.assertEqual(task["attempts"], prior["attempts"] + 1, task["id"])
                else:
                    self.assertEqual(task["attempts"], prior["attempts"], task["id"])
                    self.assertEqual(task["sha256"], prior["sha256"], task["id"])
            second = self.run_cli(*prefix, "verify", job)["media"]
            self.assertEqual(second["frames"], media["frames"])
            self.assertEqual(second["source_samples_per_channel"], media["source_samples_per_channel"])


if __name__ == "__main__":
    unittest.main()
