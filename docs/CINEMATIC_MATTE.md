# Optional cinematic matte CPU scenery profile (draft)

The standard M1 640×360 teaching/engineering fixture is unchanged. This separate
opt-in profile responds to feedback that its low-poly visual quality was too
simple. It creates **original painterly, textured native-resolution 2.5D scenes**
without fetching any reference imagery, models or media. It is not photorealistic
3D, a real-world walk, an AI-generated scene, or a replacement for the later
Blender/Three.js and actual mobile milestones. The test media includes synthetic
stereo calibration tones only; it is not a narrated practice or Focus audio.

## Explicit capability and compatibility

In authoring YAML, choose the optional `render.style: cinematic-matte-v1` and
one of the supported **native** dimensions: 1280×720 or 1920×1080. The old
`m1-simple-v1` profile remains the default when `style` is omitted. Its original
pilot source is not altered. Unrecognized styles, invalid cinematic resolution,
and missing optional dependencies fail closed; there is no silent use of
low-poly scenery. The original M1 schema rejected unknown `render` keys, so
older readers cannot mistake this new capability for their default profile.

The optional profile is tested using personal Pop!_OS, Python 3.12.3,
NumPy **2.5.4**, Pillow **13.0.0**, and the locally installed FFmpeg 6.1.1.
The package declares the optional `cinematic` extra for Python 3.12+; no
install/download is triggered by rendering. `ocf-video doctor` reports
`optional_cinematic.ready`, dependency versions, and baseline readiness
separately. The existing stdlib/FFmpeg baseline remains available on Python 3.11
without NumPy or Pillow. Exact optional dependency versions, source hashes,
FFmpeg version and binary hash join the job's backend fingerprint so a resume
cannot silently mix different implementations. No claim of cross-platform
bit identity between dependency builds or hardware is made. Observed installed
package metadata lists NumPy `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`
and Pillow `MIT-CMU`; optional binaries are not redistributed by this project.
Review exact dependency notices before any future bundled distribution.

## What is actually generated

`src/ocf_video/cinematic.py` procedurally paints the entire scene at native
resolution plus bounded overscan. It uses:

- a softly graduated and layered, irregular procedural sky, warm diffuse sun,
  atmospheric mountain ridges and distant mist;
- perspective-projected, seeded world-space ground noise, coherent trail
  footprint, irregular dirt/moss/grass/pebble detail and tree shadows;
- unique tapered branching trees, directional bark shading, jagged crown
  silhouettes and thousands of individual micro-leaf strokes;
- depth-sorted tree/leaf planes, distinctive path framing and an open meadow
  with native flower/fern/grass detail; distant tree bases occluded by terrain;
- independent visible subpixel depth-plane zoom/pan driven by the registry's
  **absolute** camera distance, and small foliage/grass movement driven by
  motion scale. The near planes move more than distant sky/ridges. An eased
  bounded travel mapping avoids exhausting the overscan area during long holds;
  return grounding settles to stillness. Reduced motion is computed in the
  existing registry and respected by the renderer. No accumulated animation
  time, ad-hoc per-frame RNG, strobing, sudden camera motion or external code.

This is a deliberately restrained scenic matte, rather than physically correct
3D geometry, ray tracing, simulated wind or unrestricted exploration. Trees,
fern fronds, lighting and ground detail are approximations. The forest/meadow
use the same seeded landscape and landmarks; the separate scene viewpoints are
connected using the existing in-range fade, not a geometrically continuous 3D
trail. A full 3D pipeline remains a later/parallel milestone. Native imagery is
painted directly at target size; subpixel resampling is used only to move the
overscan layers, never to enlarge the 640×360 baseline artwork.

The process caches at most two immutable scenic mattes (forest and meadow for
a single profile/seed). It streams RGB frames to the existing two-thread H.264
encoder and limits filter threads to two. No raw-frame sequence or model cache.
A restart regenerates the same source state; job-owned encoded chunks, hashes,
exact frame/audio clocks, and independent QA are otherwise unchanged. Different
render backends/revisions must use distinct job IDs. No external sounds or
music, photos, texture libraries, models, or third-party artwork are used.

## Reproduce the original short quality proof

The authored proof is `sessions/cinematic-scenery-proof.yaml` and original
caption keys in `sessions/locales/cinematic-proof-en-US.yaml`, with intentional
visible gentle motion (the separate standard pilot retains reduced motion).
It uses 12 seconds at native 1920×1080/24 FPS: 288 exact video frames, 576,000
source PCM samples/channel. The 6-second forest, 4-second meadow and 2-second
still return use bounded in-range transitions. This is a quality sample for
review, not the complete 180-second M1 milestone or a release.

Once the optional **local** environment is prepared and `doctor` confirms its
readiness, use the existing entry point (customize state location as needed):

```sh
ocf-video doctor
ocf-video validate sessions/cinematic-scenery-proof.yaml \
  --locale sessions/locales/cinematic-proof-en-US.yaml
ocf-video --state-dir "$HOME/.local/state/ocf-video/cinematic-proof" \
  render sessions/cinematic-scenery-proof.yaml \
  --locale sessions/locales/cinematic-proof-en-US.yaml --chunk-seconds 6
```

The existing `verify JOB_ID`, `resume JOB_ID`, `inspect JOB_ID` commands retain
their checks. For practical offline performance set numerical worker caps such
as `OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1` in the invoking shell. The
optional 1080p CPU matte is substantially heavier than baseline; do not assume
real-time playback performance or mobile suitability. No GPU is required.
Generated artifacts live in the owned local job directory, outside Git.

Test source compatibility and actual optional deterministic frame evaluation:

```sh
python -m pytest -q tests/test_cinematic_scenery.py
```

The optional rendering tests skip explicitly when pinned packages are absent
in the standard six-job source matrix. The separate Ubuntu Python 3.12
`cinematic-quality` hosted CPU job installs exactly the two pinned binary wheels
into its disposable test environment, requires the actual optional capability,
and requires all three focused tests to execute (zero skips), including a
native 1080p meadow frame. No local installation, default dependency, GPU,
model, or full-length media render is introduced. The local quality proof
must still be rendered and verified with the optional packages present.
No production release or asset publication follows this draft automatically.

## Local engineering proof receipt

On the personal i7-11800H Pop!_OS laptop, the actual source-driven full-HD
12-second job ran through all nine CLI/ledger tasks and independent `verify`:
288 decoded frames at 24 FPS, 576,000 audio presentation samples/channel, AAC
physical padding 512 samples/channel, source −32.0 and AAC −31.2 dBTP. Actual
forest→meadow and meadow→return decoded boundary mean RGB changes were 2.4881
and 0.8472. All real artifacts were local, 15,278,886-byte delivery MP4; measured
wall clock 94.70 s and max RSS 1,091,924 KiB. This demonstrates offline rendering,
not real-time performance. Two native decoded stills and the timestamped contact
sheet were visually reviewed locally. A normalized-correlation landmark check
from actual 1s to 5s decoded frames found a near canopy shift −45px/−9px (0.915
correlation) versus a distant ridge −5px/0px (0.956), demonstrating depth
parallax rather than a static enlargement. Full local suite: 68 tests and 86
subtests passed, with optional profile deterministic absolute seek, unchanged
baseline source clock, transition boundaries, still return, and native texture
checks. These results do not imply photorealism, medical safety, full optical
flow, actual phone performance or user approval of artistic quality.
