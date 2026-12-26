"""Lease, restart, cache and privacy regression tests for the M1 ledger."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from ocf_video import jobs as jobs_module
from ocf_video.cli import run_job, storyboard_html, verify_job
from ocf_video.jobs import (BusyError, Cancelled, IntegrityError, JobLedger, LeaseLost,
                            LedgerError, QuotaError, TransientTaskError, atomic_write,
                            canonical_bytes, task_plan)


def compiled() -> dict:
    # Deliberately tiny synthetic fixture; real compiler/FFmpeg gate is separate.
    return {"schema_version": 1, "id": "pilot-test", "duration_ms": 1000, "locale": "en-US",
            "render": {"width": 32, "height": 32, "fps": {"numerator": 30, "denominator": 1}, "seed": 1},
            "clock": {"frame_count": 30, "sample_count": 48000, "sample_rate": 48000},
            "scenes": [{"id": "scene", "start_ms": 0, "end_ms": 1000, "start_frame": 0,
                        "end_frame": 30, "layers": [{"component": "nature_journey"}],
                        "events": [{"action": "follow_path"}]}],
            "captions": [{"id": "n1", "text": "<script>alert(1)</script>", "start_ms": 0, "end_ms": 1000}]}


class FakeRenderer:
    def __init__(self):
        self.calls = []

    def write_captions(self, payload, srt, vtt):
        self.calls.append("captions")
        srt.write_bytes(b"SRT\n" + canonical_bytes(payload["captions"]))
        vtt.write_bytes(b"VTT\n" + canonical_bytes(payload["captions"]))

    def render_chunk(self, payload, start, end, path):
        self.calls.append(("chunk", start, end))
        path.write_bytes(f"chunk:{start}:{end}".encode())

    def render_audio(self, payload, path):
        self.calls.append("audio")
        path.write_bytes(b"synthetic stereo")

    def compose(self, payload, chunks, audio, path):
        self.calls.append("compose")
        path.write_bytes(b"".join(p.read_bytes() for p in chunks) + audio.read_bytes())

    def verify(self, payload, audio, video):
        self.calls.append("verify")
        assert audio.read_bytes() == b"synthetic stereo"
        assert video.read_bytes().endswith(audio.read_bytes())
        clock = payload["clock"]
        return {"status": "passed", "fixture": "synthetic stereo-test-tone, not Focus or meditation audio",
                "frequency_hz_by_channel": [431, 613], "frames": clock["frame_count"],
                "fps": payload["render"]["fps"], "source_samples_per_channel": clock["sample_count"],
                "aac_presentation_samples_per_channel": clock["sample_count"], "sample_rate": clock["sample_rate"],
                "channels": 2, "video_codec": "h264", "audio_codec": "aac",
                "source_pcm": {"physical_sample_count_per_channel": clock["sample_count"]},
                "aac_decoded": {"physical_sample_count_per_channel": clock["sample_count"] + 16},
                "aac_trailing_codec_padding_samples_per_channel": 16}


@pytest.fixture
def ledger(tmp_path):
    return JobLedger(tmp_path / "state", min_free_bytes=0)


def create(ledger):
    return ledger.create(compiled(), {"backend": "fake-v1"}, 10)


def admit_one(ledger, job):
    lease = ledger.claim(job)
    lease.partial.write_bytes(b"admitted")
    ledger.complete(lease)
    return lease


def test_plan_exact_half_open_ranges_and_bounded_sizes():
    plan = task_plan(5400, 150)
    chunks = [t for t in plan if t.kind == "chunk"]
    assert len(chunks) == 36
    assert [(t.start_frame, t.end_frame) for t in chunks] == [(i, i + 150) for i in range(0, 5400, 150)]
    assert task_plan(31, 10)[-4].end_frame == 31
    assert plan[-2].deps == (*[t.id for t in chunks], "audio")
    for count, size in [(True, 1), (0, 1), (1, 0), (5001, 1), (1_000_001, 100), (5, 1801)]:
        with pytest.raises(LedgerError):
            task_plan(count, size)


def test_create_idempotent_and_revision_bound(ledger):
    job = create(ledger)
    assert job == create(ledger)
    assert job != ledger.create(compiled(), {"backend": "fake-v2"}, 10)
    assert job != ledger.create(compiled(), {"backend": "fake-v1"}, 15)
    assert ledger.inspect(job)["tasks"][0]["attempts"] == 0
    for bad in ("../escape", "abc", "0" * 64):
        with pytest.raises(LedgerError):
            ledger.inspect(bad)


def test_real_restart_after_abrupt_process_exit(tmp_path):
    root = tmp_path / "state"
    ledger = JobLedger(root, min_free_bytes=0)
    job = create(ledger)
    first = admit_one(ledger, job)
    denied = ledger.claim(job)
    # Release setup lease via explicit failure; next subprocess obtains new token.
    ledger.fail(denied, "transient", retryable=True)
    program = """
from pathlib import Path
import os, sys
from ocf_video.jobs import JobLedger
l=JobLedger(Path(sys.argv[1]), lease_seconds=.2, min_free_bytes=0)
lease=l.claim(sys.argv[2])
lease.partial.write_bytes(b'crash-leftover')
os._exit(0)
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    subprocess.run([sys.executable, "-B", "-c", program, str(root), job], env=env, check=True, timeout=10)
    time.sleep(.25)
    restarted = JobLedger(root, min_free_bytes=0)
    restarted.resume(job)
    next_lease = restarted.claim(job)
    assert next_lease.task.id == denied.task.id
    assert next_lease.token != denied.token
    assert next_lease.attempt == 3
    with pytest.raises(LeaseLost):
        denied.partial.write_bytes(b"stale")
        restarted.complete(denied)
    next_lease.partial.write_bytes(b"recovered")
    restarted.complete(next_lease)
    assert restarted.artifact_path(job, first.task.artifact).read_bytes() == b"admitted"
    assert list(restarted.job_dir(job).glob("*.partial*"))  # orphan kept, not silently deleted


def test_heartbeat_exclusivity_and_expired_token(tmp_path, monkeypatch):
    # Exercise real SQLite transactions against a controlled wall clock, not
    # a subsecond OS scheduling deadline on a loaded CI runner.
    now = [100.]
    monkeypatch.setattr(jobs_module, "time", SimpleNamespace(time=lambda: now[0]))
    ledger = JobLedger(tmp_path / "state", lease_seconds=10, min_free_bytes=0)
    job = create(ledger)
    lease = ledger.claim(job)
    now[0] = 106.
    assert ledger.heartbeat(lease)
    now[0] = 112.
    with pytest.raises(BusyError):
        ledger.claim(job)
    with pytest.raises(BusyError):
        ledger.reconcile(job)
    now[0] = 116.  # Expiration at the renewed deadline is inclusive.
    new = ledger.claim(job)
    assert new.task == lease.task
    assert new.token != lease.token
    with pytest.raises(LeaseLost):
        ledger.heartbeat(lease)


def test_global_one_worker_and_cancel_at_promotion(ledger):
    one = create(ledger)
    two = ledger.create(compiled(), {"backend": "other"}, 10)
    lease = ledger.claim(one)
    with pytest.raises(BusyError):
        ledger.claim(two)
    ledger.cancel(one)
    assert not ledger.heartbeat(lease)
    lease.partial.write_bytes(b"must not be admitted")
    with pytest.raises(Cancelled):
        ledger.complete(lease)
    assert not ledger.artifact_path(one, lease.task.artifact).exists()
    assert ledger.inspect(one)["state"] == "cancelled"
    assert ledger.claim(one) is None
    ledger.resume(one)
    assert ledger.claim(one).task.id == lease.task.id


def test_retry_cap_and_permanent_failure(tmp_path):
    ledger = JobLedger(tmp_path / "state", max_failures=3, min_free_bytes=0)
    job = create(ledger)
    for i, state in enumerate(("queued", "queued", "failed"), start=1):
        lease = ledger.claim(job)
        assert lease.attempt == i
        assert ledger.fail(lease, "timeout", retryable=True) == state
    assert ledger.claim(job) is None
    ledger.resume(job)
    assert ledger.inspect(job)["state"] == "failed"
    assert ledger.claim(job) is None
    other = ledger.create(compiled(), {"backend": "other"}, 10)
    lease = ledger.claim(other)
    assert ledger.fail(lease, "invalid-provider-data") == "failed"
    assert ledger.claim(other) is None


def test_quota_includes_unadmitted_crash_leftovers(tmp_path):
    ledger = JobLedger(tmp_path / "state", quota_bytes=20, min_free_bytes=0)
    job = create(ledger)
    lease = ledger.claim(job)
    lease.partial.write_bytes(b"a" * 21)
    with pytest.raises(QuotaError):
        ledger.complete(lease)
    assert ledger.fail(lease, "disk-quota", blocked=True) == "blocked"
    assert ledger.inspect(job)["state"] == "blocked"
    ledger.resume(job)
    with pytest.raises(QuotaError):
        ledger.check_quota(job)
    lease.partial.unlink()  # exact test-owned artifact, not automatic pruning
    ledger.check_quota(job)


def test_forged_partial_and_symbolic_link_are_rejected(ledger, tmp_path):
    job = create(ledger)
    lease = ledger.claim(job)
    other = ledger.job_dir(job) / "unrelated.json"
    other.write_bytes(b"do not change")
    with pytest.raises(IntegrityError):
        ledger.complete(replace(lease, partial=other))
    assert other.read_bytes() == b"do not change"
    try:
        lease.partial.symlink_to(other)
    except OSError:
        pytest.skip("platform does not allow creating test symlinks")
    with pytest.raises(IntegrityError):
        ledger.complete(lease)
    assert other.read_bytes() == b"do not change"
    for invalid in ("../x", "/foo", "../../", "a..b", "a\\b"):
        with pytest.raises(IntegrityError):
            ledger.artifact_path(job, invalid)


def test_empty_artifact_not_admitted(ledger):
    job = create(ledger)
    lease = ledger.claim(job)
    lease.partial.touch()
    with pytest.raises(IntegrityError, match="empty"):
        ledger.complete(lease)
    assert not ledger.artifact_path(job, lease.task.artifact).exists()


def test_reconcile_targeted_cache_corruption_and_manifest(ledger):
    job = create(ledger)
    renderer = FakeRenderer()
    result = run_job(ledger, job, renderer=renderer)
    assert result["state"] == "succeeded"
    assert verify_job(ledger, job, renderer=renderer)["state"] == "verified"
    initial = {task["id"]: task for task in result["tasks"]}
    chunk = next(t for t in result["tasks"] if t["kind"] == "chunk")
    ledger.artifact_path(job, chunk["artifact"]).write_bytes(b"tampered")
    with pytest.raises(IntegrityError, match="hash mismatch"):
        ledger.verify_manifest(job)
    invalid = ledger.resume(job)
    assert invalid == [chunk["id"], "compose", "qa"]
    assert not any(t["state"] == "running" for t in ledger.inspect(job)["tasks"])
    result2 = run_job(ledger, job, renderer=renderer)
    for task in result2["tasks"]:
        assert task["attempts"] == initial[task["id"]]["attempts"] + (task["id"] in invalid)
    assert ledger.verify_manifest(job)["state"] == "succeeded"
    manifest = ledger.artifact_path(job, "manifest.json")
    assert str(ledger.root).encode() not in manifest.read_bytes()
    manifest.write_bytes(b"{}")
    with pytest.raises(IntegrityError, match="manifest"):
        ledger.verify_manifest(job)
    ledger.write_manifest(job)
    ledger.cancel(job)  # completed work is not changed by cancel
    assert ledger.verify_manifest(job)["state"] == "succeeded"


def test_transient_provider_retry_and_failure_classification(ledger):
    class Once(FakeRenderer):
        count = 0
        def render_audio(self, payload, path):
            self.count += 1
            if self.count == 1:
                raise TransientTaskError("retry me")
            return super().render_audio(payload, path)
    job = create(ledger)
    report = run_job(ledger, job, renderer=Once())
    assert report["state"] == "succeeded"
    assert next(t for t in report["tasks"] if t["id"] == "audio")["attempts"] == 2
    assert any(e["code"] == "provider-transient" for e in report["events"])
    assert not list(ledger.job_dir(job).glob("*.partial*"))


def test_permanent_provider_exit_is_not_retried(ledger):
    class Broken(FakeRenderer):
        def render_chunk(self, payload, start, end, path):
            raise subprocess.CalledProcessError(17, ["ffmpeg", "/private/input"])
    job = create(ledger)
    report = run_job(ledger, job, renderer=Broken())
    assert report["state"] == "failed"
    failed = next(t for t in report["tasks"] if t["state"] == "failed")
    assert failed["attempts"] == 1
    assert failed["error"] == "provider-exit"
    assert report["events"][-1]["exit_code"] == 17
    assert b"/private/input" not in canonical_bytes(report)


def test_atomic_output_refuses_overwrite_and_storyboard_escapes(tmp_path):
    path = tmp_path / "story.html"
    data = storyboard_html(compiled())
    assert b"<script>" not in data
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in data
    assert b"default-src 'none'" in data
    atomic_write(path, data, overwrite=False)
    with pytest.raises(FileExistsError):
        atomic_write(path, b"bad", overwrite=False)
    assert path.read_bytes() == data
    assert not list(tmp_path.glob("*.partial*"))


def test_caption_mismatch_cannot_pass_job_qa(ledger):
    class Nondeterministic(FakeRenderer):
        n = 0
        def write_captions(self, payload, srt, vtt):
            self.n += 1
            srt.write_bytes(f"caption {self.n}".encode())
            vtt.write_bytes(f"caption {self.n}".encode())
    job = create(ledger)
    report = run_job(ledger, job, renderer=Nondeterministic())
    assert report["state"] == "failed"
    assert report["tasks"][-1]["error"] == "integrity-failure"
    assert not ledger.artifact_path(job, "manifest.json").exists()


def test_worker_heartbeat_during_long_task_and_cancellation(tmp_path, monkeypatch):
    # Preserve the actual background thread and real DB heartbeat; control only
    # ledger wall time, and wait for that thread to commit renewal before advancing
    # past the original deadline. No dependence on a 300ms runner scheduling cap.
    now = [100.]
    monkeypatch.setattr(jobs_module, "time", SimpleNamespace(time=lambda: now[0]))
    renewed = threading.Event()
    ledger = JobLedger(tmp_path / "state", lease_seconds=.3, min_free_bytes=0)
    job = create(ledger)
    original_heartbeat = ledger.heartbeat

    def observed_heartbeat(lease):
        during_chunk = lease.task.kind == "chunk" and now[0] == 100.2
        result = original_heartbeat(lease)
        if during_chunk and threading.current_thread().name == "ocf-video-lease":
            renewed.set()
        return result

    monkeypatch.setattr(ledger, "heartbeat", observed_heartbeat)

    class Interrupted(FakeRenderer):
        def render_chunk(self, payload, start, end, path):
            now[0] = 100.2
            assert renewed.wait(10), "background heartbeat did not commit"
            now[0] = 100.4  # Past the original 100.3, before renewed 100.5.
            with pytest.raises(BusyError):
                ledger.claim(job)
            ledger.cancel(job)
            return super().render_chunk(payload, start, end, path)

    report = run_job(ledger, job, renderer=Interrupted())
    assert report["state"] == "cancelled"
    chunk = next(t for t in report["tasks"] if t["kind"] == "chunk")
    assert chunk["state"] == "cancelled"
    assert not ledger.artifact_path(job, chunk["artifact"]).exists()
    assert report["tasks"][0]["state"] == "succeeded"
    ledger.resume(job)
    assert run_job(ledger, job, renderer=FakeRenderer())["state"] == "succeeded"
    assert ledger.inspect(job)["tasks"][0]["attempts"] == 1


def test_global_state_quota_preserves_prior_revision(tmp_path):
    ledger = JobLedger(tmp_path / "state", quota_bytes=100, state_quota_bytes=15, min_free_bytes=0)
    first = create(ledger)
    admit_one(ledger, first)
    second = ledger.create(compiled(), {"backend": "changed"}, 10)
    lease = ledger.claim(second)
    lease.partial.write_bytes(b"123456789")
    with pytest.raises(QuotaError):
        ledger.complete(lease)
    assert ledger.artifact_path(first, "resolved.json").read_bytes() == b"admitted"


@pytest.mark.parametrize(("key", "bad"), [
    ("status", "unknown"), ("status", None), ("frames", 29), ("channels", 1),
    ("frequency_hz_by_channel", [613, 431]), ("source_samples_per_channel", 47999),
    ("aac_presentation_samples_per_channel", 48001), ("source_pcm", {}),
    ("aac_decoded", {"physical_sample_count_per_channel": 48000}),
    ("aac_trailing_codec_padding_samples_per_channel", 1024), ("sample_rate", 44100),
    ("fps", {"numerator": 60, "denominator": 1}), ("video_codec", "other"),
])
def test_wrong_or_incomplete_media_receipt_never_admitted(ledger, key, bad):
    class BadReceipt(FakeRenderer):
        def verify(self, payload, audio, video):
            result = super().verify(payload, audio, video)
            if bad is None:
                result.pop(key)
            else:
                result[key] = bad
            return result
    job = create(ledger)
    report = run_job(ledger, job, renderer=BadReceipt())
    assert report["state"] == "failed"
    assert report["tasks"][-1]["error"] == "integrity-failure"
    assert not ledger.artifact_path(job, "manifest.json").exists()
