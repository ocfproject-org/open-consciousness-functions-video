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
for run-up, with seeded phases fixed over all frames, ~0.45 m crest-to-trough
around the gentle breaker, and bounded narrow foam masks. This is an analytic
artistic surf model, **not** a validated fluid simulation. Geometry fades the
short waves before the far coarser sea grid; a subtle normal texture gives
texture to the surface. The sky uses Blender's procedural multiple-scattering
sky; sun altitude 8°, azimuth 142° over the water, softened disk/directional
light, no image backdrop. The appearance and optical reflection of the sun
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
5.2.6 LTS accepted 52,324 sand vertices, 36,778 water vertices, 2,955 original
grass blades, three meshes, three materials and one sun. The initial and
reduced water digest matched
`542eae36e9a1d8953479a2411968a350a189c6d4d0bfe10902965427effbe11c`;
the 8.25-second walk state differed and exact seek restored the initial digest.
These tests **do not** establish realistic lighting, color, softness, reflection,
performance, or visual quality in a rendered frame.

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
