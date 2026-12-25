# M1 CPU-safe procedural media backend

## What this implements

The M1 renderer produces the **caption-only engineering pilot**, with original
seeded low-poly/vector scenery: a quiet forest path, open meadow, and still
return. It is not a production OCF practice, an actual Focus profile, a
narrated session, or an AI-generated nature journey. No music, external image,
voice, or recording is included. The geometric shapes, rasterizer, and scenery
in `src/ocf_video/render.py` are original Apache-2.0 source; generated frames
contain no third-party source assets. The test audio is a deliberately quiet
synthetic calibration vector: 431 Hz left and 613 Hz right at 48 kHz stereo,
peak amplitude 0.025 (about −32 dBFS), with smooth 100 ms endpoint ramps. It is
**not** a binaural/Focus signal or meditation audio; the MP4 metadata labels it
accordingly. Captions use authored locale slots, not measured narration timings.

The renderer evaluates absolute frame positions with the compiler's rational
FPS and the shared registry's scene-relative semantic state. Camera movement
uses small integer-pixel pans over a generated backdrop (not a 3D walk), with
reduced motion respected by the registry; the meadow/return motion is gently
bounded. A scene's fade overlaps *within its authored range* from the preceding
scene's last frame, never shortening the session. The first scene fades in from
a muted, nonblack slate color. The return shares meadow geometry, intentionally
settling toward a still state. Repeated seeks or chunk render order do not
accumulate clock drift. No dependency on wall-clock time, GPU, external assets,
or arbitrary imported scripts. The state evaluator, graphics, and later
renderer-specific implementations are deliberately separate.

## Backend interface

The compiler validates the authoring source and produces canonical JSON;
`render.py` accepts only that resolved object, never interprets authoring YAML
or external asset paths itself. Current scenery is limited to exactly one
registered M1 scenery layer per scene (`nature_journey`, `environment_rest`,
`return_grounding`). Multi-layer/3D/AI/anatomical/preparation rendering remains
out of scope for M1. H.264 dimensions must be even, 64×64 through 1920×1080,
positive FPS up to 60, maximum 30-minute explicit local preview. The compiler
clock must match `ceil(duration_ms * fps / 1000)` and `duration_ms * 48`
samples/channel. Required compiler registry state is evaluated at the exact
scene-relative sample-independent frame position.

* `SceneRenderer(compiled).frame(index)` returns deterministic packed RGB24.
* `render_chunk(compiled, start_frame, end_frame, path)` streams a half-open
  frame range to installed FFmpeg as a single H.264 video-only MP4, `yuv420p`,
  BT.709 limited-range, SAR 1:1, no B frames, CRF 19, 2 encoding threads.
  Raw RGB is explicitly full-range; the scale conversion sets limited-range
  BT.709, a post-scale `setparams` filter stamps all four color properties,
  and libx264 receives matching VUI parameters. This avoids a demonstrated
  FFmpeg 8.0.1 Linux difference where output-level flags alone left
  `color_primaries` and `color_transfer` absent. Missing or incorrect color
  metadata is still rejected; no assumption from resolution or codec.
  Each chunk records the canonical compiled JSON hash and its start/end
  frame numbers in a metadata receipt; composition rejects reordered, stale,
  missing, duplicated, or foreign chunks. The ledger separately checks each
  artifact's cryptographic digest; the metadata itself is not a signature.
* `render_audio(compiled, path)` writes exact PCM stereo16 WAV only for
  `provider: fixture`, `preset_ref: stereo-test-tone`; all other providers
  fail closed. It streams bounded one-second arrays, preserving phase across
  blocks. No AGC, resampling, widening, channel normalization, or audio taken
  from video providers.
* `compose(compiled, chunks, audio, output)` concatenates the source-bound
  ordered video chunks without re-encoding them, maps only that video plus the
  explicit fixture WAV, encodes AAC stereo at 192 kbps, and writes an MP4 with
  faststart. It validates all chunk ranges, exact frame count and audio sample
  duration before promoting the output. No `-shortest` to hide mismatch.
* `write_captions(compiled, srt_path, vtt_path)` produces deterministic UTF-8
  sidecars, exact integer-ms timestamps, encoded markup as literal text, VTT
  stable IDs, and rejects overlapping/invalid intervals or unsafe blank/control
  lines. No narration is synthesized. The outputs must be distinct paths.
* `verify(compiled, audio_path, video_path)` performs actual decoded QA and
  returns a JSON-safe receipt or raises. It does not claim listening/medical
  approval, physical device or renderer parity, or subjective efficacy.

FFmpeg and ffprobe are **external installed binaries**, invoked through
argument lists, with process watchdog timeout, no `shell=True`, streams mapped
explicitly, and no network URLs. Chunk generation streams RGB directly; do
not cache raw frames. Temporary media is created adjacent to owned job output,
fsynced and atomically renamed. The ledger then independently hashes/promotes
its task artifacts. A locally generated concat manifest quotes filenames with
FFmpeg's syntax and is removed after use. Composition rejects overlapping
input/output files and input symlinks. `TimeoutExpired` and `CalledProcessError`
carry only sanitized tool labels and exit codes for ledger classification;
semantic errors are `MediaError`. Raw subprocess stderr must remain local.

## Acceptance measurements and limitations

For the 180 s pilot at 30 FPS: 5,400 exact decoded H.264 frames, 8,640,000
exact 48 kHz source PCM samples/channel, and exact AAC *presentation* duration
via MP4 stream timebase. AAC lossy encoding can decode a physical final padded
frame: 0–1,023 extra samples/channel are permitted/reported, not silently
claimed bit-identical; a short decode or wrong presentation duration fails.
For fractional FPS the final video frame may extend by less than one authored
frame interval, as documented by the compiler clock. No audio cut is used.

QA measures complete PCM peaks and actual FFmpeg ebur128 true peaks (≤ −1 dBTP),
three Hann-window spectra (up to 1 second each), expected 431/613 Hz per channel,
wrong-channel amplitude ≤0.0015 and ≤6% of intended amplitude, expected
amplitude 0.012–0.035, source phase error ≤0.02 rad and AAC phase error ≤0.15
rad at absolute sample positions, and encoded/sample amplitude ratio 0.90–1.10.
These tolerances are for this exact quiet calibration fixture only, not for
future OCF/Farfield source recordings. Physical decoded sample count and stereo
identity are checked; AAC is never called PCM-bit-identical. No unsupported
provider or music is synthesized as a substitute.

Actual decoded video metadata and complete frame count are checked, and RGB
samples at first/last/middle and both sides of each scene boundary are measured.
The criterion rejects essentially black/white sampled frames (mean channel
value outside 15–245) and a fade boundary mean RGB component change above 12.
These are conservative fixture checks, not full optical flow/flicker tests or
medical claims. Manual scene review and full M1 CLI/ledger restart integration
remain separate. Tests include actual mixed chunk lengths at 30000/1001 FPS,
valid output paths containing spaces/apostrophes, wrong stereo routing,
reordered/stale/duplicate/missing chunks, deterministic absolute seeks and exact
caption output. Unit tests inject an explicitly synthetic registry-state stub;
the actual compiler/registry and full pilot must separately pass end-to-end.

## Reproduce the focused tests

From a checkout containing this backend and the existing Python environment:

```sh
PYTHONPATH=src python -m unittest discover -s tests -p 'test_renderer.py' -v
```

The unit suite is Python standard library only. The two local media integration
tests explicitly skip if FFmpeg or ffprobe is absent; they must pass on the
actual pilot machine. FFmpeg must have `libx264`, AAC, PCM, color conversion,
concat, and ebur128 filters/codecs. No install/update is performed by the
renderer. The developer test machine has FFmpeg 6.1.1; we do not redistribute
its binary. FFmpeg is LGPL/GPL depending on compiled features (see
<https://ffmpeg.org/legal.html>); the observed local binary is GPL-enabled.

Authoring and CLI integration use the separate compiler and job ledger.
Generated MP4, WAV, chunks, and screenshots are local owned artifacts and do
not belong in Git. No model downloads, work GPUs, voice or copyrighted source
assets are required. Any distribution of produced media needs separate approval.
