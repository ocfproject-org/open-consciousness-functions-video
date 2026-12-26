# Selectable waterfall energy color and behind-waterfall gallery

This is the successor to the original river/cave preview. The original
uncolored waterfall proof retains its exact prior source and receipt in
its independent checkout; do not reuse those frames for this revised
landscape. The new geometry and color settings are bound to a new immutable
source manifest and job identity.

## Physical route, not a scene substitution

The first 40 m of the valley route stay unchanged. The walking trail
approaches the eastern bank, rounds the waterfall's dry outer edge,
and winds behind the curtain under a deliberately recessed bedrock gallery
before entering the actual arched cave under the same rock mass. The
headwater still connects to the same gravity-fed waterfall and plunge pool;
the upper bedrock overhang supports the headwater while the lower
rock face is recessed. The cave aperture is carved through the rock mesh.

The palette selector does not change water vertices, pose, route,
headwater connectivity or flow speed. The source-clock camera follows
the metric arc at about 0.22 m/s, at 1.6 m above the actual floor.
A slow spatial glance reveals the curtain from the side/back before
returning to the cave direction. The authored gallery turn is continuous
and bounded to <2.45° per 0.10 m (<5.4°/s at walking speed) with no wrap.
There is no environment swap, camera teleport, audio or arbitrary visual
claim. A full route takes 418 seconds, 10,032 source frames, 20,064,000
reference samples for future audio synchronization. Region boundaries
are at 185s and 281s. The cave is in the same 3D scene; the
`gallery-to-cave` proof is one continuous 12-s/288-frame source range
274–286s crossing the actual 281s boundary, with no crossfade.

## Water color controls

- `natural` retains the normal softly reflective/streaked water shader.
- `energy` selects a hue in degrees, 0 ≤ hue < 360, with muted
  shadow/midtone/light palette variation preserving silky water texture.
  A restrained non-flashing emission strength 0.065 affects only the
  waterfall surface. Invalid/nonfinite colors are rejected.
- `rainbow` blends six soft smooth hue stops with the same flowing
  texture. The phase moves downward along the cascade height over an
  exact 24-second source-clock cycle, with repeated red endpoint and
  eased continuous interpolation. Restrained emission 0.045; no flash.
- Reduced motion holds both the camera and water/phase at the region's
  entrance anchor. These are local source settings for a future UI;
  no app integration or claim of measured Focus linkage.

The actual frame receipt now binds `waterfall_color` mode/hue/phase, precise
camera orientation, water clock and original job/source hashes. Altering
either color option invalidates resume of a prior job.

## Bounded native proofs

Plan-only commands are safe and do not run Blender or produce media:

```sh
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --stills waterfall behind-waterfall gallery-center cave-entry cave-interior \
  --water-color rainbow
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --clip gallery-to-cave --water-color rainbow
PYTHONDONTWRITEBYTECODE=1 python renderers/blender/river_cave_probe.py \
  --stills waterfall --water-color energy --energy-hue-degrees 285
```

Only on the exclusive approved personal GPU add `--render --blender "$BLENDER"
--assets "$ASSETS" --output "$OUT" --engine eevee --samples 16`. Use a new
private output per color/purpose. Existing RTX3060 Vulkan device
`10de/2520/0`, no-fallback and ICD identity remain bound, with 3-second
telemetry and thermal stop/cool/same-job resume. No other GPU, external
download or audio.

Selected source-frame anchors at 24 fps:

| Still | Seconds | Frame | Scene |
|---|---:|---:|---|
| Waterfall front | 199 | 4776 | waterfall |
| Behind waterfall (side/back glimpse) | 259 | 6216 | waterfall |
| Gallery center | 277 | 6648 | waterfall |
| Cave entry | 286 | 6864 | cave |
| Cave interior | 321 | 7704 | cave |

The gallery-to-cave clip is source frame6576…6863, exactly 288 contiguous
frames, source time 274s…286s (exclusive end), silent native 1920×1080
H.264 BT.709 limited with independent decoded checks. This short preview
captures one part of the longer walk; it is not the full 418-second journey.

## Verified CPU/geometry admission

21 focused pure tests pass. Genuine local Blender 5.2.6 construction
without GPU rendering tested 514 actual sampled floor/forward/overhead camera
points along the entire path: actual camera-floor clearance
1.59943–1.60053m, zero eye or overhead blockers at sampled positions.
At a sampled physically central point behind waterfall, a physical ray from camera
(0.02181,57.00000,2.77010m) hits the genuine waterfall curtain mesh at
(-0.88510,54.37989,2.77010m), distance 2.77263m.
The actual rainbow node phase followed the source clock and held zero
in reduced motion; genuine energy material hue palettes at 20° and 210°
differ; out-of-order frame mesh/pose hashes preserved. Actual complete
construction took 9.10s/1,560,944KiB peak RSS. These are geometrical and
shader-node proof, not a rendered visual quality claim until native still/
motion acceptance. All 59 loaded textures belong to the previously
admitted CC0 cache. No new external assets.
