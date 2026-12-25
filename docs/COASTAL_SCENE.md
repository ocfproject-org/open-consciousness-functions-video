# Procedural coastal scene (Blender, source-only proof)

An independently authored, quiet sunset walk along a gently curved sandy
coast. The scene contains real 3D terrain, ocean geometry and dune grass. It
uses **no external asset files**, images, models, music, or other audio. All
code and geometry are original project source (Apache-2.0). This is an optional
renderer module, not a new default M1 fixture.

## Scene API

`renderers/blender/coastal_scene.py` is importable in Blender and in ordinary
Python (geometry/clock helpers only). Three functions are the adapter for the
existing optional Blender nature provider:

```python
# In a factory-empty Blender scene; caller verifies the source and job:
coastal = coastal_scene.build(seed)  # integer seed from compiled session
camera = coastal_scene.create_camera()
# For every validated compiled source-clock frame, prior to render:
pose = coastal_scene.update(coastal, camera, frame)
```

The required frame keys match the existing provider's clock: `source_time_ms`
with exact integer `numerator` and positive `denominator`, `camera_distance_m`
(nonnegative finite meters) and `reduced_motion` (boolean). Frame order and
clip-relative position are immaterial: water and camera reconstruct from the
absolute source time every call. Reduced motion **holds both camera and water**
at the starting state. The authored route accepts 0–120 m of walking distance;
longer walks should be intentionally authored, not silently clamped or repeated.
The 1.6 m eye height is measured above the sand, with a level horizon and fixed
seaward gaze along the shoreline. There is no head bob, shake, jump zoom,
strobe, or randomized per-frame decor. Typical walking speed is the existing
0.22 m/s slow-walk component (about 2 m in nine seconds). The module does not
own arbitrary scene IDs, localization, timelines or component registration.

Coordinates: positive Y extends alongshore, negative X is sea. The beach
surface includes a sloping intertidal zone, wet and dry sand materials with
fine procedural grain, small dunes, distant headland relief, and sparse real
mesh grass above the tidal edge. The water is a connected quad mesh with a
fine shore grid, broader distant cells, and a continuous retreating/advancing
waterline. Shoreward long-wave periods are 7.2, 10.4, 14 and 8.8/13.7 seconds
for run-up, with seeded phases fixed over all frames, roughly 0.5 m crest-to-trough
around the gentle breaker, and bounded narrow foam masks. This is an analytic
artistic surf model, **not** a validated fluid simulation. Geometry fades the
short waves before the far coarser sea grid; a subtle normal texture gives
texture to the surface. The sky uses an original procedural directional dusk gradient with a faint
layered high-cloud field, softened disk/directional light, sun altitude 5.5°,
azimuth 130° over the water, no image backdrop. The near shore has 120 original
rounded, sparse stones and dune grass well off the walking route. The appearance and optical reflection of the sun
must be checked in actual rendered frames.

## Integration and exact resume admission

The existing forest/meadow provider scope remains intact. Root can wire the
new scene into the authored registry/compiled session and select it only when
explicitly requested. The caller must hash **all scene implementation files**
that can affect rendered bytes, including this module (not only the existing
`nature_scene.py` entry point), and bind the hashes/scene selection into the
job's restart and receipt equality checks. For a dedicated coastal job, create
this scene only, not the forest assets or an unneeded cache import. Bundle
`counts` into the native scene receipt: zero external assets, real vertex
counts and original grass blades. The module neither invokes FFmpeg nor selects
render devices/output paths. Preserve the existing private output quota, exact
source-clock per-frame checks, restart/atomic write receipts, and 1080p/24 FPS
BT.709 limited H.264 silent compositor. Existing `render_configuration()` has
forest-specific lighting adjustments; do not call those for a coastal scene.
Reuse its generic image/engine settings and apply calm AgX exposure/contrast
tuning explicitly, with no hidden preset or GPU switching. Ensure camera far
clip remains 2400 m; the water reaches at least 1800 m offshore and alongshore.

## Verified construction, not visual acceptance

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p test_coastal_scene.py -v
# Optional local Blender 5.2.6, no render calls/GPU work:
blender --background --factory-startup --disable-autoexec --threads 2 \
  --python-exit-code 1 --python renderers/blender/coastal_smoke.py
```

Pure tests: absolute rational timeline, reverse seeks, full reduced-motion
hold, finite bounded states, dry smooth eye-height route, connected waterline,
ordered offshore mesh, bounded foam/adjacent-frame changes and topology.
Construction check builds actual Blender data, updates actual mesh coordinates
and foam attributes, verifies out-of-order reconstruction via binary digests,
checks reduced-motion pose/water equality, no file-backed images, upward
surface normals, and confirms zero rendered frames. Installed portable Blender
5.2.6 LTS accepted the refined scene: 57,404 sand vertices, 49,984 water vertices,
4,316 original grass blades, 120 stones, four meshes, four materials and one sun.
The initial and reduced water digest matched
`f723d04579519a248ba01a1aa1d214dc70532ac5716a3cf2f394a83d73d2319c`;
the 8.25-second walk state differed and exact seek restored the initial digest.
The construction-only tests **do not** establish realistic lighting, color,
softness, reflection, performance, or visual quality in a rendered frame. See
the separate actual render proof below.

## Standalone bounded actual-render probe

`tools/coastal_probe_runner.py` invokes `renderers/blender/coastal_probe.py` only
on the authorized personal Pop!_OS GPU. It is **not** the compiled session
integration; it generates an exact-clock probe with the same rational frame
fields. Use Python >=3.11, the existing portable Blender 5.2.6, and a fresh local
private output directory:

```sh
python3 tools/coastal_probe_runner.py --blender /path/to/blender \
  --output /private/fresh/stills --engine eevee --samples 24 --still-ms 2000 8250
python3 tools/coastal_probe_runner.py --blender /path/to/blender \
  --output /private/fresh/clip --engine eevee --samples 24 --clip-ms 2000 8000
```

On this machine the driver exposes the explicit Vulkan device `10de/2520/0`,
NVIDIA GeForce RTX 3060 Laptop GPU. The probe selects the installed NVIDIA
Vulkan ICD only, disables fallback, initializes Blender's GPU context, and
asserts backend/renderer before creating the scene. This is intentionally a
personal-machine proof entrypoint, not portable mobile release configuration.
The original unforced EEVEE test produced valid stills but GPU use was not
established; those washed-out diagnostics were rejected, not used for timing.
A second darker diagnostic was also rejected. The refined still pair used the
explicit NVIDIA context at native 1920×1080, 24 EEVEE samples, distinct absolute
source positions 2,000/8,250 ms. Rendered stills were independently inspected:
visible soft sunset, muted blue/peach cloud gradient, actual changing curved
foam front, level horizon, foreground stones and dune plants. It remains a
stylized procedural scene, not photographic imagery. Two actual refined stills
verified in 6.12 s including setup; SHA-256 prefixes `2f978f00` and `0dba2953`.
No audio, external assets or source media were added.

The job JSON binds both script SHA-256 values, runner digest, exact frame clock,
seed, selected GPU/device, ICD digest and render controls. It allows up to 216
frames and 2 GB output, checks disk reserve, writes PNGs and receipt sidecars
atomically, and only reuses a frame with identical admitted job/source/pose and
actual file bytes. Previous partial files are quarantined. Explicit `--resume`
requires identical arguments and job. A watchdog samples GPU telemetry every
three seconds; over 90°C or sustained >=88°C for 15 seconds stops only its owned
process group, verifies cooling below 70°C and resumes the same job (bounded
attempts). Logs and checksummed per-frame state stay in its private output.
Final FFmpeg composition independently verifies actual decoded 1920×1080 frame
count, 24 FPS, exact duration, H.264 BT.709 limited metadata, and no audio stream.

## Bounded real proof plan

1. After integrating exact job/module hashes and session selection, render one
   native 1920×1080 EEVEE still at a declared early source time and one at a second
   phase about 4–8 seconds later, sequentially on the approved personal RTX 3060.
   Compare actual sand/beach profile, real sunset warmth, horizon and foam edge;
   check for dark seams or glare. If desired, compare one bounded 8–16 sample
   Cycles OptiX still, not a long animation. Measure wall time, GPU/temperature,
   and VRAM; record renderer mode honestly. Exposure/sun intensity need a visual
   review before a long render.
2. After the owner has liked the composition, render an 8–10 second contiguous
   exact-clock 1080p24 private proof. Verify soft surf movement (not a panned
   photograph), smooth camera position and waterline, stable horizon, no bright
   flashes, no abrupt motion, naturally moving breakers/foam. Decode a contact
   sheet, inspect adjacent frames for temporal shimmer and brightness spikes,
   independently count frames and verify BT.709 limited metadata, zero audio
   streams, correct duration/hash. Check a reduced-motion frame pair too.
3. Keep proof manifests/outputs private. Use existing checkpoint/resume; stop
   only the owned render on persistent thermal threshold breach and resume
   byte-identically after recovery. Never start a second GPU lane or render the
   full video until measured feasible. App/mobile real-time capability and
   long-form comfort are separate acceptance tasks.

## Actual private 8-second motion proof

On the refined source commit `9746cf9af916a508906a9eaec23898e179335b69`,
192 real frames from the personal RTX 3060 Laptop GPU were rendered using
Blender 5.2.6 LTS, Vulkan (explicit `10de/2520/0`), 24 EEVEE samples, native
1920×1080. Source interval [2,000, 10,000) ms: first source sample 96,000,
last 478,000, each separated by 2,000 stereo-timebase samples; the video is
silent (no audio stream). Camera distance advanced from 0.44 m to about 2.19 m
at the authored slow 0.22 m/s speed. All frame receipts were independently
rehashed by the probe runner. The GPU process finished in 148.099 s; total
including independent FFmpeg composition/metadata verification 154.64 s.
Peak sampled GPU memory 1660 MiB and temperature 82.31°C, no thermal stop.
The current renderer is genuine EEVEE procedural 3D scenery, not a 2D pan,
photographic footage, a simulation validated against real ocean physics, or a
claim of real-time mobile capability.

The independently verified H.264 BT.709 limited 24fps clip has exactly 192
decoded video frames, 8.000 seconds, one video stream/zero audio streams,
2,485,900 bytes and SHA-256
`a575c06b1054b6320927ed8f21f83891107905a4df2ec636460be1dbe568581b`.
The actual proof remains private (do not commit the media). Local-only
`tools/inspect_coastal_motion.py` decodes all frames, verifies the stream
metadata, measures temporal variation, and extracts a six-frame contact sheet:

```sh
python3 tools/inspect_coastal_motion.py /private/completed/clip
```

Actual downsampled 320×180 decoded luma measurements (0–255): first-to-last
surf region MAE 15.1887, shore region 2.787, sky region 0.482, maximum
adjacent whole-frame MAE 0.3780, maximum adjacent mean luma change 0.1194.
The actual contact sheet was inspected: rolling advancing/receding shoreline
foam, changing broad sun reflection, stable horizon, shifting foreground
stones and subtle pastel cloud gradient. This is useful temporal visual
evidence, not a claim of comfort in every user or a fully realistic surf model.
Independent QA JSON SHA-256
`3cf70e899181037c1cfb8eb7cec12fb7434f9841cb521bf32c00f8ae9a390260`;
contact sheet SHA-256
`7f27a727c8b272813eaecd78f6586c472043d68eb685deb5f771bd7e268708b1`.
A separate identical actual still-job `--resume` logged
`OCF_COASTAL_REUSED 0` and `OCF_COASTAL_REUSED 1`; both verified PNG byte hashes
and modification times were unchanged and no extra frame rendered. The
GPU context exited and all proof processes completed. No asset, image, audio,
private path, or rendered clip is included in source.
