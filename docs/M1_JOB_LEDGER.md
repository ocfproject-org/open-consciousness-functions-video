# M1 offline CLI and resumable job storage

The M1 preview is a **technical engineering fixture**, not an official OCF
practice or a Focus profile. It uses an original procedural forest/meadow/return
scene, captions (not spoken narration), and a quiet synthetic stereo calibration
signal. No music, voice synthesis, model download, workstation GPU or network
provider is needed. FFmpeg/ffprobe are installed executables, not bundled here.

## First run

Use Python 3.11 or later in an existing environment with PyYAML 6.0.3 and
jsonschema 4.26.0, plus local FFmpeg/ffprobe with H.264 and AAC support. The
observed M1 laptop uses Python 3.12.3 and FFmpeg/ffprobe 6.1.1. No package
installation or upgrade is performed by the CLI. From the repository root, the
source entry point is `python -m ocf_video` with `src` on `PYTHONPATH` (or the
installed `ocf-video` entry point when packaging is independently verified).
For example, in a POSIX shell **using an already prepared environment**:

```sh
export PYTHONPATH=src
python -m ocf_video doctor
python -m ocf_video validate sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml
python -m ocf_video compile sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --output pilot-resolved.json
python -m ocf_video storyboard sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --output pilot-storyboard.html
python -m ocf_video --offline render sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --profile preview --chunk-seconds 5
```

For PowerShell, use `$env:PYTHONPATH = 'src'` instead of `export`. `doctor`
reports actual dependency/tool versions and binary SHA-256 values without
creating job state. Compiler and storyboard output never overwrite existing
files. The standalone HTML storyboard contains only escaped text and CSS; it
has no scripts or network dependencies.

This CLI/SQLite ledger applies to the baseline and optional CPU cinematic
matte, which share the synthetic stereo fixture and FFmpeg acceptance checks.
The separately invoked Blender nature proof uses the same compiled source and
registry time but a different silent output and private frame/checkpoint
contract; do not treat its file fingerprints as CPU ledger task entries.
See [the provider integration guide](M1_PROVIDER_INTEGRATION.md).

The render command prints the durable job identifier on stderr before starting
and outputs a JSON job receipt on stdout. The 180-second/30 FPS pilot has
5,400 frames and 8,640,000 stereo samples **per channel** at 48 kHz. Five-second
chunks contain 150 frames each. Captions use the authored slots; no recorded
narration timing is implied. Actual media QA must pass, including exact video
frame count, H.264/AAC, stereo channels and 431 Hz left/613 Hz right calibration,
presentation sample count, physical AAC padding and independent decoded
spectral/peak/visual measurements. Captions are regenerated deterministically
and compared to their admitted artifact bytes. A generic provider success flag
or a wrong/missing clock/channel receipt cannot admit media.

## Job directory and output files

By default, persistent state is under:

- Linux: `$XDG_STATE_HOME/ocf-video/jobs`, or `~/.local/state/ocf-video/jobs`.
- macOS: `~/Library/Application Support/OCFVideo/state`.
- Windows: `%LOCALAPPDATA%\OCFVideo\state`.

Use `--state-dir PATH` **before** the subcommand to select another durable
location. Do not put a real render in a temporary directory or a source checkout.
`ledger.sqlite3` stores durable task receipts, dependencies, event history,
lease ownership, attempts, and safe failure codes. Artifacts are under
`artifacts/<job-id>/`, where `<job-id>` is the SHA-256 identity of canonical
compiled input, implementation files, exact installed tool fingerprints and
chunk plan. Different inputs or tool revisions create new job directories;
previous successful output is preserved. Each job includes:

| File | Meaning |
| --- | --- |
| `resolved.json` | Canonical resolved compiler output, including absolute timing |
| `storyboard.html` | Offline, escaped text review of scene/caption schedule |
| `captions.srt`, `captions.vtt` | Identical authored caption timing in common formats |
| `chunk-<start>-<end>.mp4` | Independently rendered, half-open frame intervals |
| `stereo-fixture.wav` | Original synthetic stereo QA signal, not listening material |
| `pilot.mp4` | Composed engineering video with synthetic AAC audio |
| `qa.json` | Actual media and caption checks from the provider |
| `manifest.json` | Final ledger receipt with task identities, SHA-256, byte sizes, timing, attempt and event history |

No absolute local source paths, credentials, hostname or raw subprocess stderr
are written to the exported ledger receipt. Author-supplied captions and
compiled input may still be private, so local artifacts are **not** automatically
shared or published. `verify` checks all admitted artifact hashes, exact
manifest content and independently re-verifies the actual WAV and video.

## Resume, inspect, cancel and integrity

Replace `JOB_ID` below with the exact printed 64-hex identifier. Include the
same `--state-dir` argument if you chose a non-default location.

```sh
python -m ocf_video inspect JOB_ID
python -m ocf_video resume JOB_ID
python -m ocf_video verify JOB_ID
python -m ocf_video cancel JOB_ID
python -m ocf_video cache prune JOB_ID --dry-run
```

- One active CPU task is allowed per ledger state root. SQLite transactional
  claims and a periodic heartbeat extend the 45-second lease. The unique
  per-lease partial file is never authoritative on its own.
- Tasks are written and hashed, fsynced, atomically renamed under a valid lease,
  then recorded in SQLite. A crash before transaction commit does not admit a
  leftover file. On restart an expired lease is reclaimed; old tokens cannot
  promote files. The integrity pass only invalidates corrupt/missing artifacts
  and their downstream dependencies, retaining unrelated completed tasks.
- `Ctrl+C` requests cancellation and retains admitted work. A separate `cancel`
  command cooperates at a task boundary (e.g. the current five-second chunk).
  Cancelling does not publish the current in-flight partial or delete prior
  results. Explicit resume clears cancelled tasks; it does not reset permanent
  validation/provider failures or exhausted retries. Fix the source/implementation
  and create a new revision for those failures. A corrected quota can be resumed.
- Only explicitly transient errors (including provider timeouts and selected
  transient I/O errors) retry, at most two retries after the initial attempt.
  Nonzero provider exits record a safe exit code; missing or invalid dependencies
  stop rather than silently substituting media. `inspect` records failure codes
  and events; local console output may include detailed error information.
- `resume` requires the original tool and source fingerprint. If they changed,
  render a new revision rather than mixing incompatible cached chunks.
- `verify` is read-only with respect to admitted artifacts; a tamper fails it.
  `resume` repairs hash-invalid cache artifacts and their dependent outputs.
  If an owned directory or artifact is a symbolic link, admission fails closed.
- Default quotas are 15 GiB per job, 20 GiB across all job artifacts and a 2 GiB
  free disk reserve. Adjust with `--max-job-gib`, `--max-state-gib` and
  `--disk-reserve-gib` before subcommands. The quotas include failed/abandoned
  partial files and prior jobs; no automatic deletion is performed. These are
  pre/post-task checks, not a kernel-enforced disk quota, so providers must still
  stream bounded chunks and report write failures. Dry-run prune lists possible
  partial files only, never removes them and does not claim they are safe to
  delete while a worker could own them.

## Focused test coverage

Run locally with the existing test environment (`pytest==9.1.1` on the observed
M1 machine):

```sh
PYTHONPATH=src python -m pytest -q tests/unit/test_jobs.py tests/unit/test_cli_jobs.py
```

Tests cover the module/CLI entry path, canonical job keys and exact frame ranges,
real abrupt subprocess exit and durable database restart, stale claim rejection,
long-running heartbeat, exclusive workers, cancellation and explicit resume,
retry caps, per-job and aggregate disk quotas, corrupt dependency regeneration,
manifest and caption tampering, strict decoded-media receipt failures, path and
symbolic-link rejection, escaped HTML, no overwrite and no state created for an
invalid authored session. Fake media adapters verify orchestration independently;
these tests alone do **not** prove FFmpeg media quality or physical playback. The
full three-minute run with the actual compiler/renderer is a separate integration
gate. Mobile playback, Blender/Three.js, ComfyUI/model handling, actual narration,
Focus signals, signed distributable packs and production publication are later
milestones, not implemented by this ledger.
