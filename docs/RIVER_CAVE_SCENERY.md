# Scenic river, cascade and cave provider module

This source-only extension defines one original metric landscape using the existing
approved Poly Haven CC0 cache and original procedural geometry. It implements a
wooded riverside trail, a real waterfall fed by headwater on a rock shelf, and a
natural, open-ended stone cave to the right of the cascade. All three camera
routes run along the same ground surface. No external files are needed beyond the
asset cache already admitted by the Blender nature provider.

## Scope and interface

The module `renderers/blender/river_cave_scene.py` is additive. It does **not**
change the compiler, shared component registry, existing forest/meadow source,
render orchestration, or encoding settings.

- `SCENE_IDS`: `river`, `waterfall`, `cave`.
- `build_scene(root, expected, seed)`: construct geometry into an already reset
  Blender scene, with `root` and `expected` returned from the existing
  `nature_scene.validate_assets`. It reuses the existing verified model loader,
  terrain texture mixer, daylight world and named light configuration. It does
  not render, alter the renderer configuration, write files, or fetch assets.
- `apply_frame(state, camera, frame)`: update the river, waterfall, connected
  headwater, foam and material phase from the exact source timestamp, then
  set the camera location/orientation. Returns the same camera receipt fields
  as the existing provider plus `water_clock_seconds` and `route_y_m`.
- `frame` uses the existing `scene_id`, `camera_distance_m`,
  `source_time_ms` (integer numerator, positive integer denominator),
  and explicit boolean `reduced_motion` keys. The camera distance is actual
  horizontal arc distance mapped onto a gently curving path. No incremental
  simulation, wall-clock or random per-frame effects; out-of-order seeks
  reproduce identical mesh coordinates and camera pose.
- `route_length(scene_id)`: 40.633 m river, 16.679 m waterfall,
  and 29.046 m cave. Adjacent endpoints and look direction are identical.
  Distances outside the upper route bound hold at the endpoint.
- Reduced motion fixes the camera at each scene's entry anchor **and** the
  animated water phase at zero. It has no pan, ripple animation or foam motion.

The normal view is an eye-height 1.6 m, calm deep-focus route with the existing
32 mm lens. The forest river stays on the camera's left; the camera gently
glances toward the falls before facing toward the cave mouth. At a walking
speed of 0.22 m/s, full routes need roughly 185, 76, and 133 seconds,
respectively. A short proof is necessarily a selected segment, not the complete
journey. To avoid a duplicated scene endpoint, use absolute compiled frame
grid and explicitly choose transitions/cuts at the timeline level.

### Geometry and lighting

The river is a 9,438-vertex moving surface covering actual banks, with
low-amplitude (< 0.04 m) deterministic downstream waves, a reflective Principled
water material and gentle bump animation. The waterfall is a connected
gravity-fed 1,551-vertex curtain, an upstream headwater surface matching each
crest vertex exactly, and sparse subdued pool foam (90 patches). The foam drift
is bounded; there are no abrupt particle births, bright emission or flicker.
The actual stone ledge supports the headwater. Trees, ferns, saplings and moss
stones are linked from the exact approved asset manifest. Spacing is seeded and
irregular; low ground scans are excluded from the walking corridor using their
transformed horizontal bounds. The cave is a thick, irregular arched inner and
outer shell with open entrance and exit. Small, static broad area lights emulate
soft reflected daylight and are not camera-following or strobing lights.

The cave's actual appearance, water translucency/foam contrast, shadows,
background horizon, and visual comfort **require rendered-frame review**.
Geometry smoke tests are not evidence of photoreal quality or correct
screen-space ray tracing. EEVEE and Cycles can produce different material
appearance. Keep high-quality still proofs separate from faster motion tests.

## Integration requirements for the parent provider

1. Add the three explicit scene IDs to the allowlisted cinematic provider
   and define the authored session/clock using the existing component registry.
   Make scene construction dispatch explicit: river-valley scenes share
   one landscape, whereas forest/meadow and coastal scenery are separate.
   Reject incompatible/mixed providers unless an explicit render/composite
   plan supports them. No silent fixture substitution.
2. Add the Blender script directory to the known local import path; import
   `river_cave_scene` and call the above functions for this scene family.
   Extend job/source integrity to include the renderer script **and all imported
   scene-module source hashes**, so resume rejects a module change. Existing
   frame checkpoints store the source state and validated PNG hash; retain
   that behavior and exact source clock.
3. Retain independent exact asset admission and post-construction validation
   of every file-backed texture; credit the actual approved CC0 inputs.
   M1's silent video composition continues to own the exact 1080p24/30
   frame count and BT.709 metadata verification. Do not add audio.
4. Keep one GPU process on Michael's personal RTX 3060, with existing output
   quota, resumable checkpoints, thermal monitoring and bounded proofs only.
   Render and review three genuine 1920×1080 stills initially (river about
   6–10 m, waterfall 3–7 m, cave 2–5 m and later interior), then one 8–12
   second native 24 FPS motion segment per scene family. Inspect actual center
   and boundary frames, color metadata, motion smoothness, water geometry,
   foam flicker, cave entrance visibility and temperature/seconds per frame.
   Do not launch a multi-minute high-quality batch until the user receives
   successful quality proof and its measured resource/time estimate is known.

## Verification (no render or output media)

Pure arithmetic tests:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest discover -s tests/unit -p test_river_cave_scene.py -v
```

Manual real Blender scene-construction test (locally admitted executable and
asset directory; no GPU render dispatch):

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 \
  "$BLENDER" --background --factory-startup --disable-autoexec --threads 2 \
  --python-exit-code 1 --python tests/manual/river_cave_scene_smoke.py -- "$ASSETS"
```

The actual Blender 5.2.6 construction at seed 9821 finished in 3.52 s at
1,437,904 KiB peak RSS. All 59 actual file-backed textures were admitted by
the existing manifest, 190 firs/181 ferns/40 moss rocks/16 saplings constructed.
All 39 sampled actual camera-floor rays measured between 1.59953 and 1.60047 m;
no eye-height obstacle on the sampled 0.8 m forward rays. Source-clock seek
reproduced the exact prior mesh hashes and camera pose and reduced motion
froze both. This is genuine scene-construction evidence, **not** full clearance
over every route point or a rendered-video acceptance claim. No scene/media
binaries, external assets, private paths or credentials are published.

## Isolated bounded local proof entrypoint

The additive `river_cave_probe.py` entrypoint defaults to **plan-only** mode.
It prints the exact source frame/sample clock and complete auxiliary source
manifest without creating an output path or starting Blender or FFmpeg.
This is an isolated acceptance harness, not a replacement for the production
compiler or generic M1 registry.

```sh
# Plan all four native stills without rendering:
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --stills river waterfall cave-entry cave-interior
# Plan one eight-second motion proof without rendering:
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py --clip cave
```

The full source journey is 394 seconds at exact 24 FPS, with region boundaries
at seconds 185 and 261. Position follows the measured metric arc for each
region (~0.22 m/s) with no endpoint jump. The 48 kHz source-sample index
is an exact synchronization reference only. There is no audio output.

| Selected proof | Source time | Source frame | Source sample |
| --- | ---: | ---: | ---: |
| River still | 36 s | 864 | 1,728,000 |
| Waterfall still | 199 s | 4,776 | 9,552,000 |
| Cave entry still | 264 s | 6,336 | 12,672,000 |
| Cave interior still | 301 s | 7,224 | 14,448,000 |
| River clip | 36–44 s | 864–1055 | 1,728,000–2,110,000 |
| Waterfall clip | 199–207 s | 4776–4967 | 9,552,000–9,934,000 |
| Cave entrance clip | 261–269 s | 6264–6455 | 12,528,000–12,910,000 |
| Cave interior clip | 301–309 s | 7224–7415 | 14,448,000–14,830,000 |

Each clip contains exactly 192 decoded frames; the ending time is exclusive.
The cave entry still is just before the portal; the entrance clip advances
through the actual mouth. Use the separate interior still to judge comfort,
lighting, visible stone and exit depth, rather than representing this short
entry clip as the full walk through the cave.

**Only after the authorized personal GPU lane is available**, the same entrypoint
can execute explicit local proofs. Set `BLENDER`, `ASSETS`, and a new private
`OUT` to the verified local executable, admitted cache, and destination.
There is no implicit install/download or automatic switch to another GPU.
The runner checks the exact previously verified Blender 5.2.6 executable SHA-256
and build, and the admitted 67-file cache manifest. It uses existing
EEVEE/Cycles OptiX configuration, bounded 1–64 samples and a 2 GB image quota.

```sh
# Four native 1080p stills (one scene construction; no encoder):
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --stills river waterfall cave-entry cave-interior --render \
  --blender "$BLENDER" --assets "$ASSETS" --output "$OUT" \
  --engine eevee --samples 16
# Later, one independently reviewed eight-second motion proof (new OUT):
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --clip cave --render --blender "$BLENDER" --assets "$ASSETS" \
  --output "$OUT" --engine eevee --samples 16
```

For a reduced-motion still or clip add `--reduced-motion`. For an interrupted
owned render, repeat the identical command with `--resume`; do not alter a
job's sources, asset inputs, plan, executable, controls or destination. Each
atomic frame receipt binds the actual PNG hash/dimensions, actual Blender
camera position/orientation, water clock, exact rational source-frame/sample
and hashes of all seven source modules (scene, base renderer, worker, planner,
host entrypoint, FFmpeg helper and package initialization). Changed auxiliary
source fails closed even if the scene script itself did not change. Existing
mismatched/unverified frame outputs are quarantined, not silently accepted.
The host independently revalidates all frame files and receipts and exact
asset credit set. The silent MP4 is created atomically, using the existing
BT.709 scale/VUI/container metadata controls and decoded verification of H.264,
1920×1080, 24 FPS, yuv420p, exact duration and single video-only stream. No
unverified existing movie is overwritten. Frame PNGs and MP4 remain private.

The isolated probe's **source-only readiness** was verified using 17 passing
pure math/binding tests, including default no-dispatch mode, exact source
clock, all auxiliary source-file mutations, executable identity, job and
frame integrity, pose look direction, reduced motion and rejection of bad
movie metadata through a mocked ffprobe response. The actual approved binary
and asset manifest were independently checked and a real plan/job built in
memory without creating the output directory. Existing scene-construction
pose receipts were also checked against the new independent direction
validator. This does **not** claim any actual frames were rendered/encoded
by this new entrypoint before the GPU lane is transferred.
