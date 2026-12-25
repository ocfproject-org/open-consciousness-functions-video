"""Durable, single-worker task ledger for the CPU-first M1 renderer.

The SQLite database is authoritative for artifact admission. A file left behind
by a crash before its transaction commits is not a successful cached task.
All paths are generated from owned job/task identities, not from author input.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

JOB_ID = re.compile(r"[0-9a-f]{64}\Z")
TASK_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\Z")
ARTIFACT = re.compile(r"[a-z0-9][a-z0-9.-]{0,100}\Z")
GIB = 1024**3
LEDGER_VERSION = 1


class LedgerError(RuntimeError):
    """Safe error suitable for an offline operator."""


class BusyError(LedgerError):
    pass


class LeaseLost(LedgerError):
    pass


class Cancelled(LedgerError):
    pass


class IntegrityError(LedgerError):
    pass


class QuotaError(LedgerError):
    pass


class TransientTaskError(LedgerError):
    """Explicitly retryable provider failure."""


@dataclass(frozen=True)
class TaskSpec:
    id: str
    kind: str
    artifact: str
    deps: tuple[str, ...] = ()
    start_frame: int | None = None
    end_frame: int | None = None


@dataclass(frozen=True)
class Lease:
    job_id: str
    task: TaskSpec
    token: str
    attempt: int
    partial: Path


def canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def default_state_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "OCFVideo" / "state"
    import sys
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "OCFVideo" / "state"
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state")) / "ocf-video" / "jobs"


def _directory(path: Path, *, create: bool = False) -> Path:
    if create:
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink() or not path.is_dir():
        raise IntegrityError("owned directory is missing, invalid or a symbolic link")
    return path


def fingerprint_file(path: Path) -> tuple[str, int]:
    """Hash a regular owned file, never following an artifact symbolic link."""
    if path.is_symlink():
        raise IntegrityError("artifact is a symbolic link")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        raise IntegrityError("artifact is missing or unreadable") from exc
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise IntegrityError("artifact is not an ordinary single-link file")
        digest = hashlib.sha256()
        count = 0
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            count += len(chunk)
        after = os.fstat(stream.fileno())
        if count != info.st_size or after.st_size != info.st_size or after.st_mtime_ns != info.st_mtime_ns:
            raise IntegrityError("artifact changed while being read")
    return digest.hexdigest(), count


def _sync_file(path: Path) -> None:
    # Windows _commit requires a writable descriptor even for an already
    # completed, owned partial. r+b does not truncate or change its bytes.
    with path.open("r+b") as stream:
        os.fsync(stream.fileno())


def _sync_dir(path: Path) -> None:
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path: Path, data: bytes, *, overwrite: bool = True) -> None:
    """Write only to the selected path, never mutate a linked destination."""
    if path.is_symlink():
        raise IntegrityError("refusing a symbolic link destination")
    partial = path.with_name(f".{path.name}.{uuid.uuid4().hex}.partial.{path.suffix.lstrip('.') or 'data'}")
    try:
        with partial.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(partial, path)
        else:
            # Exclusive destination creation; a validated previous output is never
            # truncated by compile/storyboard. The partial is on the same device.
            os.link(partial, path)
            partial.unlink()
        _sync_dir(path.parent)
    finally:
        partial.unlink(missing_ok=True)


def task_plan(frame_count: int, chunk_frames: int) -> tuple[TaskSpec, ...]:
    if type(frame_count) is not int or type(chunk_frames) is not int:
        raise LedgerError("frame counts must be integers")
    if not 1 <= frame_count <= 1_000_000 or not 1 <= chunk_frames <= 1800:
        raise LedgerError("frame count or chunk size exceeds M1 limits")
    if (frame_count + chunk_frames - 1) // chunk_frames > 5000:
        raise LedgerError("task count exceeds M1 limits")
    tasks = [TaskSpec("resolved", "resolved", "resolved.json"),
             TaskSpec("storyboard", "storyboard", "storyboard.html", ("resolved",)),
             TaskSpec("captions-srt", "captions-srt", "captions.srt", ("resolved",)),
             TaskSpec("captions-vtt", "captions-vtt", "captions.vtt", ("resolved",))]
    chunks = []
    for start in range(0, frame_count, chunk_frames):
        end = min(frame_count, start + chunk_frames)
        name = f"chunk-{start:08d}-{end:08d}"
        tasks.append(TaskSpec(name, "chunk", name + ".mp4", ("resolved",), start, end))
        chunks.append(name)
    tasks.append(TaskSpec("audio", "audio", "stereo-fixture.wav", ("resolved",)))
    tasks.append(TaskSpec("compose", "compose", "pilot.mp4", (*chunks, "audio")))
    tasks.append(TaskSpec("qa", "qa", "qa.json", ("compose", "audio", "captions-srt", "captions-vtt")))
    return tuple(tasks)


def _spec(row: sqlite3.Row) -> TaskSpec:
    return TaskSpec(row["task_id"], row["kind"], row["artifact"], tuple(json.loads(row["deps"])),
                    row["start_frame"], row["end_frame"])


class JobLedger:
    """One SQLite state root, one active CPU task across all jobs.

    Wall-clock leases make an abandoned task recoverable after a machine or
    process restart. Every write/promotion checks the lease token transactionally.
    """

    def __init__(self, root: Path, *, lease_seconds: float = 45, max_failures: int = 3,
                 quota_bytes: int = 15 * GIB, state_quota_bytes: int = 20 * GIB, min_free_bytes: int = 2 * GIB):
        if (lease_seconds <= 0 or not 1 <= max_failures <= 3 or quota_bytes <= 0
                or state_quota_bytes <= 0 or min_free_bytes < 0):
            raise LedgerError("invalid lease, retry or disk limits")
        self.root = _directory(Path(root).expanduser().absolute(), create=True)
        self.jobs_dir = _directory(self.root / "artifacts", create=True)
        self.db_path = self.root / "ledger.sqlite3"
        if self.db_path.is_symlink():
            raise IntegrityError("ledger is a symbolic link")
        self.lease_seconds = lease_seconds
        self.max_failures = max_failures
        self.quota_bytes = quota_bytes
        self.state_quota_bytes = state_quota_bytes
        self.min_free_bytes = min_free_bytes
        with self._connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, LEDGER_VERSION):
                raise LedgerError("unsupported job ledger version")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, request BLOB NOT NULL, created REAL NOT NULL,
                    cancel_requested INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS tasks (
                    job_id TEXT NOT NULL REFERENCES jobs(id), task_id TEXT NOT NULL,
                    ordinal INTEGER NOT NULL, kind TEXT NOT NULL, artifact TEXT NOT NULL,
                    deps TEXT NOT NULL, start_frame INTEGER, end_frame INTEGER,
                    state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                    failures INTEGER NOT NULL DEFAULT 0, token TEXT, lease_until REAL,
                    sha256 TEXT, bytes INTEGER, error TEXT, updated REAL NOT NULL,
                    PRIMARY KEY(job_id,task_id), UNIQUE(job_id,artifact)
                );
                CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL,
                    task_id TEXT NOT NULL, state TEXT NOT NULL, at REAL NOT NULL,
                    code TEXT, exit_code INTEGER
                );
                PRAGMA user_version=1;
            """)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA synchronous=FULL")
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                yield conn
            except BaseException:
                conn.rollback()
                raise
            else:
                conn.commit()

    @staticmethod
    def _event(conn: sqlite3.Connection, job_id: str, task_id: str, state: str,
               code: str | None = None, exit_code: int | None = None) -> None:
        conn.execute("INSERT INTO events(job_id,task_id,state,at,code,exit_code) VALUES (?,?,?,?,?,?)",
                     (job_id, task_id, state, time.time(), code, exit_code))

    @staticmethod
    def _job(conn: sqlite3.Connection, job_id: str) -> sqlite3.Row:
        if not JOB_ID.fullmatch(job_id):
            raise LedgerError("invalid job identifier")
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise LedgerError("unknown job identifier")
        if sha256(row["request"]) != job_id:
            raise IntegrityError("stored job request hash mismatch")
        return row

    @staticmethod
    def _rows(conn: sqlite3.Connection, job_id: str) -> list[sqlite3.Row]:
        return conn.execute("SELECT * FROM tasks WHERE job_id=? ORDER BY ordinal", (job_id,)).fetchall()

    def _checked_rows(self, conn: sqlite3.Connection, job: sqlite3.Row) -> list[sqlite3.Row]:
        request = json.loads(job["request"])
        expected = task_plan(request["compiled"]["clock"]["frame_count"], request["chunk_frames"])
        rows = self._rows(conn, job["id"])
        if tuple(_spec(row) for row in rows) != expected:
            raise IntegrityError("stored task plan differs from verified job request")
        return rows

    def job_dir(self, job_id: str, *, create: bool = False) -> Path:
        if not JOB_ID.fullmatch(job_id):
            raise LedgerError("invalid job identifier")
        _directory(self.jobs_dir)
        return _directory(self.jobs_dir / job_id, create=create)

    def artifact_path(self, job_id: str, artifact: str) -> Path:
        if not ARTIFACT.fullmatch(artifact) or ".." in artifact:
            raise IntegrityError("invalid artifact name")
        path = self.job_dir(job_id) / artifact
        if path.is_symlink():
            raise IntegrityError("artifact is a symbolic link")
        return path

    def create(self, compiled: dict[str, Any], backend: dict[str, Any], chunk_frames: int) -> str:
        tasks = task_plan(compiled["clock"]["frame_count"], chunk_frames)
        request = canonical_bytes({"schema_version": LEDGER_VERSION, "compiled": compiled,
                                   "backend": backend, "chunk_frames": chunk_frames})
        job_id = sha256(request)
        self.job_dir(job_id, create=True)
        now = time.time()
        with self._write() as conn:
            if conn.execute("SELECT 1 FROM jobs WHERE id=?", (job_id,)).fetchone():
                job = self._job(conn, job_id)
                if job["request"] != request:
                    raise IntegrityError("job request collision")
                self._checked_rows(conn, job)
                return job_id
            conn.execute("INSERT INTO jobs(id,request,created) VALUES(?,?,?)", (job_id, request, now))
            conn.executemany("""INSERT INTO tasks(job_id,task_id,ordinal,kind,artifact,deps,start_frame,end_frame,updated)
                               VALUES(?,?,?,?,?,?,?,?,?)""",
                             [(job_id, t.id, i, t.kind, t.artifact, json.dumps(t.deps), t.start_frame,
                               t.end_frame, now) for i, t in enumerate(tasks)])
        return job_id

    def request(self, job_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            return json.loads(self._job(conn, job_id)["request"])

    def _expire(self, conn: sqlite3.Connection) -> int:
        now = time.time()
        rows = conn.execute("SELECT * FROM tasks WHERE state='running' AND lease_until<=?", (now,)).fetchall()
        for row in rows:
            cancelled = self._job(conn, row["job_id"])["cancel_requested"]
            failures = row["failures"] + 1
            state = "cancelled" if cancelled else "queued" if failures < self.max_failures else "failed"
            conn.execute("""UPDATE tasks SET state=?,failures=?,token=NULL,lease_until=NULL,
                           error='expired-lease',updated=? WHERE job_id=? AND task_id=?""",
                         (state, failures, now, row["job_id"], row["task_id"]))
            self._event(conn, row["job_id"], row["task_id"], state, "expired-lease")
        return len(rows)

    def _active(self, conn: sqlite3.Connection) -> bool:
        return conn.execute("SELECT 1 FROM tasks WHERE state='running' LIMIT 1").fetchone() is not None

    def reconcile(self, job_id: str) -> list[str]:
        """Requeue corrupt completed tasks and only their dependent tasks.

        Refuse while any live worker owns a lease, so no task can be invalidated
        underneath a running subprocess. Existing successful unrelated work stays.
        """
        invalid: list[str] = []
        with self._write() as conn:
            self._expire(conn)
            job = self._job(conn, job_id)
            if self._active(conn):
                raise BusyError("an active render worker owns a task; retry after its lease ends")
            rows = self._checked_rows(conn, job)
            dirty: set[str] = set()
            for row in rows:
                spec = _spec(row)
                affected = bool(dirty.intersection(spec.deps))
                if row["state"] == "succeeded" and not affected:
                    try:
                        actual = fingerprint_file(self.artifact_path(job_id, spec.artifact))
                        affected = actual != (row["sha256"], row["bytes"])
                    except IntegrityError:
                        affected = True
                if affected:
                    dirty.add(spec.id)
                    invalid.append(spec.id)
                    state = "cancelled" if job["cancel_requested"] else "queued"
                    conn.execute("""UPDATE tasks SET state=?,failures=0,token=NULL,lease_until=NULL,
                                   sha256=NULL,bytes=NULL,error='cache-invalid',updated=?
                                   WHERE job_id=? AND task_id=?""", (state, time.time(), job_id, spec.id))
                    self._event(conn, job_id, spec.id, state, "cache-invalid")
        return invalid

    def claim(self, job_id: str) -> Lease | None:
        with self._write() as conn:
            self._expire(conn)
            job = self._job(conn, job_id)
            if job["cancel_requested"]:
                return None
            if self._active(conn):
                raise BusyError("one CPU task is already active in this ledger")
            rows = self._checked_rows(conn, job)
            succeeded = {r["task_id"] for r in rows if r["state"] == "succeeded"}
            for row in rows:
                spec = _spec(row)
                if row["state"] != "queued" or not set(spec.deps) <= succeeded:
                    continue
                if not TASK_ID.fullmatch(spec.id):
                    raise IntegrityError("invalid task identifier")
                token = uuid.uuid4().hex
                final = self.artifact_path(job_id, spec.artifact)
                partial = final.with_name(f".{final.stem}.{token}.partial{final.suffix}")
                now = time.time()
                conn.execute("""UPDATE tasks SET state='running',attempts=attempts+1,token=?,
                               lease_until=?,updated=?,error=NULL WHERE job_id=? AND task_id=?""",
                             (token, now + self.lease_seconds, now, job_id, spec.id))
                self._event(conn, job_id, spec.id, "running")
                return Lease(job_id, spec, token, row["attempts"] + 1, partial)
        return None

    def _owned(self, conn: sqlite3.Connection, lease: Lease) -> tuple[sqlite3.Row, sqlite3.Row]:
        job = self._job(conn, lease.job_id)
        row = conn.execute("SELECT * FROM tasks WHERE job_id=? AND task_id=?", (lease.job_id, lease.task.id)).fetchone()
        if (row is None or row["state"] != "running" or row["token"] != lease.token
                or row["lease_until"] <= time.time() or _spec(row) != lease.task):
            raise LeaseLost("task lease expired or belongs to another worker")
        return job, row

    def heartbeat(self, lease: Lease) -> bool:
        with self._write() as conn:
            job, _ = self._owned(conn, lease)
            now = time.time()
            conn.execute("UPDATE tasks SET lease_until=? WHERE job_id=? AND task_id=?",
                         (now + self.lease_seconds, lease.job_id, lease.task.id))
            return not bool(job["cancel_requested"])

    @staticmethod
    def _check_storage(root: Path, limit: int, *, max_files: int, reject_links: bool) -> None:
        total = 0
        count = 0
        for directory, subdirs, files in os.walk(root, followlinks=False):
            for name in (*subdirs, *files):
                info = (Path(directory) / name).lstat()
                count += 1
                if count > max_files:
                    raise QuotaError("job storage file-count quota exceeded")
                if stat.S_ISLNK(info.st_mode) or (not stat.S_ISDIR(info.st_mode) and not stat.S_ISREG(info.st_mode)):
                    if reject_links:
                        raise IntegrityError("unexpected linked or special file in job storage")
                    continue  # Unrelated job's link is never followed or counted.
                if stat.S_ISREG(info.st_mode):
                    total += info.st_size
                    if total > limit:
                        raise QuotaError("job storage artifact quota exceeded")

    def check_quota(self, job_id: str) -> None:
        if shutil.disk_usage(self.root).free < self.min_free_bytes:
            raise QuotaError("free disk space is below the configured reserve")
        with self._connect() as conn:
            self._job(conn, job_id)
        # Include unadmitted leftovers from crashes as well as admitted files,
        # including the current partial. Never automatically delete prior jobs.
        self._check_storage(self.job_dir(job_id), self.quota_bytes, max_files=20_000, reject_links=True)
        self._check_storage(self.jobs_dir, self.state_quota_bytes, max_files=50_000, reject_links=False)

    def dependency(self, lease: Lease, task_id: str) -> Path:
        if task_id not in lease.task.deps:
            raise IntegrityError("undeclared task dependency")
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE job_id=? AND task_id=?", (lease.job_id, task_id)).fetchone()
        if row is None or row["state"] != "succeeded":
            raise IntegrityError("dependency was not admitted")
        path = self.artifact_path(lease.job_id, row["artifact"])
        if fingerprint_file(path) != (row["sha256"], row["bytes"]):
            raise IntegrityError("dependency hash mismatch")
        return path

    def complete(self, lease: Lease) -> tuple[str, int]:
        """Fsync, verify, then atomically promote iff lease remains current."""
        expected = self.artifact_path(lease.job_id, lease.task.artifact)
        expected_partial = expected.with_name(f".{expected.stem}.{lease.token}.partial{expected.suffix}")
        if lease.partial != expected_partial or not re.fullmatch(r"[0-9a-f]{32}", lease.token):
            raise IntegrityError("partial path does not belong to the task lease")
        digest, size = fingerprint_file(lease.partial)
        if size <= 0:
            raise IntegrityError("empty task artifact")
        self.check_quota(lease.job_id)
        _sync_file(lease.partial)
        cancelled = False
        with self._write() as conn:
            job, _ = self._owned(conn, lease)
            now = time.time()
            if job["cancel_requested"]:
                conn.execute("""UPDATE tasks SET state='cancelled',token=NULL,lease_until=NULL,
                               error='cancelled',updated=? WHERE job_id=? AND task_id=?""",
                             (now, lease.job_id, lease.task.id))
                self._event(conn, lease.job_id, lease.task.id, "cancelled", "cancelled")
                cancelled = True
            else:
                final = self.artifact_path(lease.job_id, lease.task.artifact)
                # No caller-supplied destination, and no symlink to a non-owned file.
                if lease.partial.parent != final.parent or lease.partial.is_symlink():
                    raise IntegrityError("invalid partial artifact path")
                os.replace(lease.partial, final)
                _sync_dir(final.parent)
                if fingerprint_file(final) != (digest, size):
                    raise IntegrityError("promoted artifact changed during atomic admission")
                conn.execute("""UPDATE tasks SET state='succeeded',failures=0,token=NULL,lease_until=NULL,
                               sha256=?,bytes=?,error=NULL,updated=? WHERE job_id=? AND task_id=?""",
                             (digest, size, now, lease.job_id, lease.task.id))
                self._event(conn, lease.job_id, lease.task.id, "succeeded")
        if cancelled:
            raise Cancelled("job cancelled; current artifact was not admitted")
        return digest, size

    def fail(self, lease: Lease, code: str, *, retryable: bool = False,
             blocked: bool = False, exit_code: int | None = None) -> str:
        if not re.fullmatch(r"[a-z0-9-]{1,64}", code):
            raise LedgerError("invalid failure code")
        with self._write() as conn:
            job, row = self._owned(conn, lease)
            failures = row["failures"] + 1
            if job["cancel_requested"]:
                state = "cancelled"
            elif retryable and failures < self.max_failures:
                state = "queued"
            else:
                state = "blocked" if blocked else "failed"
            conn.execute("""UPDATE tasks SET state=?,failures=?,token=NULL,lease_until=NULL,error=?,updated=?
                           WHERE job_id=? AND task_id=?""", (state, failures, code, time.time(), lease.job_id, lease.task.id))
            self._event(conn, lease.job_id, lease.task.id, state, code, exit_code)
        return state

    def cancel(self, job_id: str) -> None:
        with self._write() as conn:
            job = self._job(conn, job_id)
            if all(row["state"] == "succeeded" for row in self._checked_rows(conn, job)):
                return
            conn.execute("UPDATE jobs SET cancel_requested=1 WHERE id=?", (job_id,))
            for row in self._rows(conn, job_id):
                if row["state"] == "queued":
                    conn.execute("UPDATE tasks SET state='cancelled',error='cancelled',updated=? WHERE job_id=? AND task_id=?",
                                 (time.time(), job_id, row["task_id"]))
                    self._event(conn, job_id, row["task_id"], "cancelled", "cancelled")

    def resume(self, job_id: str) -> list[str]:
        invalid = self.reconcile(job_id)
        with self._write() as conn:
            self._job(conn, job_id)
            if self._active(conn):
                raise BusyError("an active task holds the ledger")
            conn.execute("UPDATE jobs SET cancel_requested=0 WHERE id=?", (job_id,))
            for row in self._rows(conn, job_id):
                # Explicit resume permits cancellation or a corrected disk quota,
                # but not permanent validation/provider failures or exhausted retries.
                if row["state"] == "cancelled" or (row["state"] == "blocked" and row["error"] == "disk-quota"):
                    conn.execute("""UPDATE tasks SET state='queued',error=NULL,failures=0,updated=?
                                   WHERE job_id=? AND task_id=?""", (time.time(), job_id, row["task_id"]))
                    self._event(conn, job_id, row["task_id"], "queued", "explicit-resume")
        return invalid

    def inspect(self, job_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            job = self._job(conn, job_id)
            rows = self._checked_rows(conn, job)
            events = conn.execute("""SELECT task_id,state,at,code,exit_code FROM events
                                      WHERE job_id=? ORDER BY seq""", (job_id,)).fetchall()
        states = {r["state"] for r in rows}
        state = ("succeeded" if states == {"succeeded"} else "running" if "running" in states else
                 "cancelled" if job["cancel_requested"] or "cancelled" in states else
                 "failed" if "failed" in states else "blocked" if "blocked" in states else
                 "needs_review" if "needs_review" in states else "queued")
        request = json.loads(job["request"])
        return {"schema_version": LEDGER_VERSION, "job_id": job_id, "state": state,
                "created_unix": job["created"], "cancel_requested": bool(job["cancel_requested"]),
                "session_id": request["compiled"]["id"], "compiled_sha256": sha256(canonical_bytes(request["compiled"])),
                "backend": request["backend"], "chunk_frames": request["chunk_frames"],
                "fixture": "Synthetic stereo test signal; not a Focus profile or narration.",
                "tasks": [{"id": r["task_id"], "kind": r["kind"], "artifact": r["artifact"],
                           "dependencies": json.loads(r["deps"]), "state": r["state"], "attempts": r["attempts"],
                           "failures": r["failures"], "start_frame": r["start_frame"], "end_frame": r["end_frame"],
                           "sha256": r["sha256"], "bytes": r["bytes"], "error": r["error"],
                           "updated_unix": r["updated"], "lease_until_unix": r["lease_until"]} for r in rows],
                "events": [dict(event) for event in events]}

    def verify_artifacts(self, job_id: str) -> dict[str, Any]:
        manifest = self.inspect(job_id)
        if manifest["state"] != "succeeded":
            raise IntegrityError("job has not completed successfully")
        for task in manifest["tasks"]:
            actual = fingerprint_file(self.artifact_path(job_id, task["artifact"]))
            if actual != (task["sha256"], task["bytes"]):
                raise IntegrityError(f"artifact hash mismatch: {task['artifact']}")
        return manifest

    def write_manifest(self, job_id: str) -> Path:
        manifest = self.verify_artifacts(job_id)
        path = self.artifact_path(job_id, "manifest.json")
        atomic_write(path, canonical_bytes(manifest))
        return path

    def verify_manifest(self, job_id: str) -> dict[str, Any]:
        expected = self.verify_artifacts(job_id)
        path = self.artifact_path(job_id, "manifest.json")
        fingerprint_file(path)
        if path.read_bytes() != canonical_bytes(expected):
            raise IntegrityError("manifest does not match admitted job ledger")
        return expected
