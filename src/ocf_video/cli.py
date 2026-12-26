"""Local-only command line orchestrator. M1 never starts a network worker."""
from __future__ import annotations

import argparse
import errno
import hashlib
import html
import importlib
import importlib.metadata
import platform
import shutil
import subprocess
import sys
import threading
from fractions import Fraction
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .jobs import (GIB, Cancelled, IntegrityError, JobLedger, LedgerError,
                   Lease, LeaseLost, QuotaError, TransientTaskError, atomic_write,
                   canonical_bytes, default_state_dir, fingerprint_file)


def _compiler():
    return importlib.import_module("ocf_video.compiler")


def _renderer():
    return importlib.import_module("ocf_video.render")


def _tool_version(name: str) -> dict[str, Any] | None:
    executable = shutil.which(name)
    if executable is None:
        return None
    result = subprocess.run([executable, "-version"], capture_output=True, text=True,
                            timeout=10, check=True, shell=False)
    with Path(executable).resolve().open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"version": result.stdout.splitlines()[0], "sha256": digest}


def _package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def doctor() -> dict[str, Any]:
    tools = {name: _tool_version(name) for name in ("ffmpeg", "ffprobe")}
    packages = {name: _package_version(name) for name in ("PyYAML", "jsonschema")}
    return {"ocf_video": __version__, "python": platform.python_version(),
            "system": platform.system(), "machine": platform.machine(),
            "tools": tools, "packages": packages,
            "ready": all(tools.values()) and all(packages.values()) and sys.version_info >= (3, 11),
            "optional_cinematic": _renderer().cinematic_support(),
            "offline": True, "gpu_required": False, "ai_models_required": False}


def backend_fingerprint() -> dict[str, Any]:
    """Tie a job to exact local implementation/tool bytes without host paths."""
    report = doctor()
    if not report["ready"]:
        raise LedgerError("required offline tools unavailable; run doctor")
    package = Path(__file__).resolve().parent
    source = {}
    for file in sorted(package.rglob("*")):
        if file.is_file() and (file.suffix == ".py" or file.parent.name == "schemas" and file.suffix == ".json"):
            source[file.relative_to(package).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return {**report, "source_sha256": source, "fixture": "synthetic-stereo-v1"}


def _compiled(session: Path, locale: Path) -> dict[str, Any]:
    result = _compiler().compile_session(session, locale)
    # Enforce canonical serializability even with an alternative M1 adapter.
    canonical_bytes(result)
    return result


def _chunk_frames(compiled: dict[str, Any], seconds: int) -> int:
    fps = compiled["render"]["fps"]
    rate = Fraction(fps["numerator"], fps["denominator"])
    exact = rate * seconds
    return (exact.numerator + exact.denominator - 1) // exact.denominator


def storyboard_html(compiled: dict[str, Any]) -> bytes:
    """Self-contained, escaped, no-executable-content textual storyboard."""
    def esc(value: Any) -> str:
        return html.escape(str(value), quote=True)

    scene_rows = []
    for scene in compiled["scenes"]:
        components = ", ".join(str(layer["component"]) for layer in scene["layers"])
        actions = ", ".join(str(event["action"]) for event in scene["events"])
        scene_rows.append(f"<tr><td>{esc(scene['id'])}</td><td>{esc(scene['start_ms'])}–{esc(scene['end_ms'])}</td>"
                          f"<td>{esc(scene['start_frame'])}–{esc(scene['end_frame'])}</td>"
                          f"<td>{esc(components)}</td><td>{esc(actions)}</td></tr>")
    caption_rows = [f"<li><time>{esc(c['start_ms'])}–{esc(c['end_ms'])} ms</time>: {esc(c['text'])}</li>"
                    for c in compiled["captions"]]
    return ("<!doctype html><html lang=\"" + esc(compiled["locale"]) + "\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">"
            "<title>OCF Video storyboard</title><style>body{font:1rem system-ui,sans-serif;margin:2rem;line-height:1.5;"
            "background:#f6f8f9;color:#142b30}table{border-collapse:collapse;width:100%}td,th{padding:.6rem;border:1px solid #9facad;"
            "text-align:left}th{background:#d6e6e3}time{font-variant-numeric:tabular-nums}li{margin:.7rem 0}</style></head><body>"
            f"<h1>{esc(compiled['id'])}</h1><p>{esc(compiled['duration_ms'])} ms; "
            f"{esc(compiled['clock']['frame_count'])} frames; {esc(compiled['clock']['sample_count'])} samples per channel.</p>"
            "<p><strong>Technical preview:</strong> synthetic stereo test signal, not a Focus profile. "
            "Captions only; no narrated audio or music. Visuals are original symbolic scenery.</p>"
            "<h2>Scene schedule (half-open ranges)</h2><table><thead><tr><th>Scene</th><th>Milliseconds</th><th>Frames</th>"
            "<th>Components</th><th>Actions</th></tr></thead><tbody>" + "".join(scene_rows) +
            "</tbody></table><h2>Caption schedule</h2><ol>" + "".join(caption_rows) + "</ol></body></html>\n").encode("utf-8")


class _Heartbeat:
    """Extend leases during synchronous FFmpeg calls using a separate connection."""

    def __init__(self, ledger: JobLedger, lease: Lease):
        self.ledger, self.lease = ledger, lease
        self.stop = threading.Event()
        self.error: Exception | None = None
        self.thread = threading.Thread(target=self._run, name="ocf-video-lease", daemon=True)

    def _run(self) -> None:
        interval = min(5., self.ledger.lease_seconds / 3)
        while not self.stop.wait(interval):
            try:
                # Continue heartbeat until the cooperative boundary. complete()
                # checks cancellation under the promotion transaction.
                self.ledger.heartbeat(self.lease)
            except Exception as exc:
                self.error = exc
                return

    def __enter__(self) -> _Heartbeat:
        self.thread.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self.stop.set()
        self.thread.join()
        if args[0] is None and self.error is not None:
            raise LeaseLost("worker lost its heartbeat") from self.error


def _caption_paths(partial: Path) -> tuple[Path, Path]:
    # Both adapters receive unique names within the lease-owned job directory.
    return partial.with_suffix(".srt"), partial.with_suffix(".vtt")


def _caption_task(renderer: Any, compiled: dict[str, Any], lease: Lease) -> None:
    srt, vtt = _caption_paths(lease.partial)
    partner = vtt if lease.partial.suffix == ".srt" else srt
    try:
        renderer.write_captions(compiled, srt, vtt)
    finally:
        partner.unlink(missing_ok=True)


def _validate_captions(renderer: Any, compiled: dict[str, Any], srt: Path, vtt: Path,
                       scratch: Path) -> dict[str, Any]:
    expected_srt = scratch.with_suffix(".srt")
    expected_vtt = scratch.with_suffix(".vtt")
    try:
        renderer.write_captions(compiled, expected_srt, expected_vtt)
        srt_hash, srt_bytes = fingerprint_file(srt)
        vtt_hash, vtt_bytes = fingerprint_file(vtt)
        if ((srt_hash, srt_bytes) != fingerprint_file(expected_srt) or
                (vtt_hash, vtt_bytes) != fingerprint_file(expected_vtt)):
            raise IntegrityError("caption output differs from the compiled schedule")
        return {"count": len(compiled["captions"]), "srt_sha256": srt_hash, "vtt_sha256": vtt_hash}
    finally:
        expected_srt.unlink(missing_ok=True)
        expected_vtt.unlink(missing_ok=True)


def _validate_media_receipt(compiled: dict[str, Any], media: Any) -> dict[str, Any]:
    """Reject an incomplete, stale or unexpected verification receipt.

    This admission check complements the renderer's actual decoded-media QA;
    the fixture identity and clocks must be explicit, never inferred from a
    truthy/empty result or a provider's generic success flag.
    """
    clock = compiled["clock"]
    samples = clock["sample_count"]
    expected = {"status": "passed", "fixture": "synthetic stereo-test-tone, not Focus or meditation audio",
                "frequency_hz_by_channel": [431, 613], "frames": clock["frame_count"],
                "fps": compiled["render"]["fps"], "source_samples_per_channel": samples,
                "aac_presentation_samples_per_channel": samples, "sample_rate": clock["sample_rate"],
                "channels": 2, "video_codec": "h264", "audio_codec": "aac"}
    if not isinstance(media, dict) or any(type(media.get(key)) is not type(value) or media.get(key) != value
                                          for key, value in expected.items()):
        raise IntegrityError("media receipt lacks exact passed fixture, channel or clock identity")
    source, decoded = media.get("source_pcm"), media.get("aac_decoded")
    padding = media.get("aac_trailing_codec_padding_samples_per_channel")
    if (not isinstance(source, dict) or not isinstance(decoded, dict) or type(padding) is not int
            or not 0 <= padding < 1024 or type(source.get("physical_sample_count_per_channel")) is not int
            or source["physical_sample_count_per_channel"] != samples
            or type(decoded.get("physical_sample_count_per_channel")) is not int
            or decoded["physical_sample_count_per_channel"] != samples + padding):
        raise IntegrityError("media receipt lacks matching decoded physical source/AAC sample counts")
    canonical_bytes(media)
    return media


def execute_task(ledger: JobLedger, lease: Lease, compiled: dict[str, Any], renderer: Any = None) -> None:
    """Execute one admitted task into its unique partial, never its final name."""
    kind = lease.task.kind
    out = lease.partial
    if kind == "resolved":
        atomic_write(out, canonical_bytes(compiled))
        return
    if kind == "storyboard":
        ledger.dependency(lease, "resolved")
        atomic_write(out, storyboard_html(compiled))
        return
    renderer = renderer if renderer is not None else _renderer()
    if kind.startswith("captions-"):
        ledger.dependency(lease, "resolved")
        _caption_task(renderer, compiled, lease)
    elif kind == "chunk":
        ledger.dependency(lease, "resolved")
        renderer.render_chunk(compiled, lease.task.start_frame, lease.task.end_frame, out)
    elif kind == "audio":
        ledger.dependency(lease, "resolved")
        renderer.render_audio(compiled, out)
    elif kind == "compose":
        chunks = [ledger.dependency(lease, dep) for dep in lease.task.deps if dep.startswith("chunk-")]
        renderer.compose(compiled, chunks, ledger.dependency(lease, "audio"), out)
    elif kind == "qa":
        media = _validate_media_receipt(compiled, renderer.verify(
            compiled, ledger.dependency(lease, "audio"), ledger.dependency(lease, "compose")))
        captions = _validate_captions(renderer, compiled, ledger.dependency(lease, "captions-srt"),
                                      ledger.dependency(lease, "captions-vtt"), out.with_name(out.name + ".caption-check"))
        atomic_write(out, canonical_bytes({"media": media, "captions": captions, "passed": True}))
    else:
        raise IntegrityError("unrecognized task kind")


def _failure(exc: Exception) -> tuple[str, bool, bool, int | None]:
    if isinstance(exc, QuotaError) or isinstance(exc, OSError) and exc.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", -1)):
        return "disk-quota", False, True, None
    if isinstance(exc, subprocess.TimeoutExpired):
        return "provider-timeout", True, False, None
    if isinstance(exc, TransientTaskError):
        return "provider-transient", True, False, None
    if isinstance(exc, OSError) and exc.errno in (errno.EINTR, errno.EAGAIN, errno.ETIMEDOUT, getattr(errno, "ESTALE", -1)):
        return "transient-io", True, False, None
    if isinstance(exc, subprocess.CalledProcessError):
        return "provider-exit", False, False, exc.returncode
    if isinstance(exc, (FileNotFoundError, ModuleNotFoundError, ImportError)):
        return "provider-missing", False, True, None
    if isinstance(exc, IntegrityError):
        return "integrity-failure", False, False, None
    if isinstance(exc, (ValueError, TypeError)):
        return "invalid-provider-data", False, False, None
    return "provider-failure", False, False, None


def run_job(ledger: JobLedger, job_id: str, *, renderer: Any = None,
            progress: Callable[[str], None] | None = None) -> dict[str, Any]:
    compiled = ledger.request(job_id)["compiled"]
    while (lease := ledger.claim(job_id)) is not None:
        if progress is not None:
            progress(f"{lease.task.id}: attempt {lease.attempt}")
        try:
            ledger.check_quota(job_id)
            with _Heartbeat(ledger, lease):
                execute_task(ledger, lease, compiled, renderer)
            ledger.heartbeat(lease)
            ledger.complete(lease)
        except Cancelled:
            break
        except KeyboardInterrupt:
            ledger.cancel(job_id)
            try:
                ledger.fail(lease, "cancelled")
            except LeaseLost:
                pass
            raise
        except LeaseLost:
            raise
        except Exception as exc:
            code, retry, blocked, exit_code = _failure(exc)
            state = ledger.fail(lease, code, retryable=retry, blocked=blocked, exit_code=exit_code)
            if progress is not None:
                progress(f"{lease.task.id}: {state} ({code})")
            if state != "queued":
                break
        finally:
            # Only this specific lease's own unadmitted artifact, not another
            # worker's partial or an already admitted file, can be removed.
            lease.partial.unlink(missing_ok=True)
    report = ledger.inspect(job_id)
    if report["state"] == "succeeded":
        ledger.write_manifest(job_id)
    return report


def verify_job(ledger: JobLedger, job_id: str, *, renderer: Any = None) -> dict[str, Any]:
    receipt = ledger.verify_manifest(job_id)
    renderer = renderer if renderer is not None else _renderer()
    compiled = ledger.request(job_id)["compiled"]
    result = _validate_media_receipt(compiled, renderer.verify(
        compiled, ledger.artifact_path(job_id, "stereo-fixture.wav"), ledger.artifact_path(job_id, "pilot.mp4")))
    # Artifact and manifest hashes check the exact caption bytes admitted by QA.
    return {"job_id": job_id, "state": "verified", "artifact_count": len(receipt["tasks"]), "media": result}


def _emit(value: Any) -> None:
    sys.stdout.buffer.write(canonical_bytes(value))


def _range_int(minimum: int, maximum: int):
    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError("expected an integer") from None
        if not minimum <= number <= maximum:
            raise argparse.ArgumentTypeError(f"expected {minimum}–{maximum}")
        return number
    return parse


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ocf-video", description="Offline CPU-first visual engineering preview")
    parser.add_argument("--state-dir", type=Path, default=default_state_dir(), help="durable local job state")
    parser.add_argument("--offline", action="store_true", default=True, help="M1 is offline-only (default)")
    parser.add_argument("--max-job-gib", type=_range_int(1, 20), default=15)
    parser.add_argument("--max-state-gib", type=_range_int(1, 25), default=20)
    parser.add_argument("--disk-reserve-gib", type=_range_int(1, 20), default=2)
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor", help="inspect installed CPU dependencies without installing anything")
    for name in ("validate", "compile", "storyboard", "render"):
        cmd = sub.add_parser(name)
        cmd.add_argument("session", type=Path)
        cmd.add_argument("--locale", type=Path, required=True, help="locale YAML/JSON file")
        if name in ("compile", "storyboard"):
            cmd.add_argument("--output", type=Path, help="new output file (never overwrite)")
        if name == "render":
            cmd.add_argument("--profile", choices=("preview",), default="preview")
            cmd.add_argument("--chunk-seconds", type=_range_int(1, 15), default=5)
    for name in ("resume", "inspect", "verify", "cancel"):
        cmd = sub.add_parser(name)
        cmd.add_argument("job_id")
    cache = sub.add_parser("cache", help="inspect potential leftovers; never delete in M1")
    cache_sub = cache.add_subparsers(dest="cache_command", required=True)
    prune = cache_sub.add_parser("prune")
    prune.add_argument("job_id")
    prune.add_argument("--dry-run", action="store_true", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "doctor":
            result = doctor()
            _emit(result)
            return 0 if result["ready"] else 2
        if args.command in {"validate", "compile", "storyboard", "render"}:
            compiled = _compiled(args.session, args.locale)
            if args.command == "validate":
                _emit({"valid": True, "id": compiled["id"], "clock": compiled["clock"]})
                return 0
            if args.command in {"compile", "storyboard"}:
                data = canonical_bytes(compiled) if args.command == "compile" else storyboard_html(compiled)
                if args.output is not None:
                    atomic_write(args.output, data, overwrite=False)
                else:
                    sys.stdout.buffer.write(data)
                return 0
        ledger = JobLedger(args.state_dir, quota_bytes=args.max_job_gib * GIB,
                           state_quota_bytes=args.max_state_gib * GIB, min_free_bytes=args.disk_reserve_gib * GIB)
        if args.command == "render":
            _renderer().validate_render_style(compiled)
            backend = backend_fingerprint()
            job_id = ledger.create(compiled, backend, _chunk_frames(compiled, args.chunk_seconds))
            print(f"Job {job_id}", file=sys.stderr, flush=True)
            ledger.reconcile(job_id)
            report = run_job(ledger, job_id, progress=lambda line: print(line, file=sys.stderr, flush=True))
            _emit(report)
            return 0 if report["state"] == "succeeded" else 2
        if args.command == "resume":
            if ledger.request(args.job_id)["backend"] != backend_fingerprint():
                raise IntegrityError("renderer/tool fingerprint changed; create a new render revision")
            invalid = ledger.resume(args.job_id)
            if invalid:
                print(f"Requeued invalid cache tasks: {', '.join(invalid)}", file=sys.stderr)
            report = run_job(ledger, args.job_id, progress=lambda line: print(line, file=sys.stderr, flush=True))
            _emit(report)
            return 0 if report["state"] == "succeeded" else 2
        if args.command == "inspect":
            _emit(ledger.inspect(args.job_id))
            return 0
        if args.command == "verify":
            _emit(verify_job(ledger, args.job_id))
            return 0
        if args.command == "cancel":
            ledger.cancel(args.job_id)
            _emit(ledger.inspect(args.job_id))
            return 0
        if args.command == "cache":
            report = ledger.inspect(args.job_id)
            files = []
            for path in sorted(ledger.job_dir(args.job_id).iterdir()):
                if path.name.startswith(".") and ".partial" in path.name and path.is_file() and not path.is_symlink():
                    files.append({"name": path.name, "bytes": path.stat().st_size})
            _emit({"job_id": args.job_id, "dry_run": True, "state": report["state"],
                   "possible_partials": files, "deleted": 0})
            return 0
    except KeyboardInterrupt:
        print("Interrupted; admitted tasks are retained. Resume the printed job ID.", file=sys.stderr)
        return 130
    except Exception as exc:
        # Local console only, not an exported receipt or remote log.
        print(f"ocf-video: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    raise AssertionError("unhandled CLI command")
