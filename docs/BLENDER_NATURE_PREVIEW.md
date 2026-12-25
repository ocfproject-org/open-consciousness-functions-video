# Optional original Blender nature proof

This is a separate **local 1080p visual-only** renderer experiment, not a
replacement for the CPU-safe M1 pilot or a released Flutter mobile feature.
The original source composition is a metric, winding path from a conifer
grove into a sunlit meadow with layered understory, rolling wooded hills,
real scanned fern/rock/log/tree/flower assets, fine original grass geometry,
and textured terrain. The eye-level camera is independently authored at
1.60 m, 32 mm focal length. No imported environment scene or source recording,
private voice, music, or diffusion model is used.

The exact original 3-minute source pilot is untouched. The separate
`sessions/forest-meadow-cinematic-preview.yaml` declares 1920×1080 at 24 FPS,
normal motion and a slow 0.22 m/s source path speed. Its camera pose is a
function of the compiler's absolute sample/frame clock and the built-in
`nature_journey`/rest/return registry state. A meadow anchor in the same
terrain is used after the authored scene transition. Reduced-motion source
state still scales the camera motion as the existing registry defines it.

## Licenses and optional tools

- Own source: Apache-2.0. Blender portable 5.2.6 LTS build `7ff2de0bb2c1`,
  GPL-licensed separate executable, explicitly installed/downloaded by
  permission outside the repository. Not bundled; no network or installer
  invocation by this provider.
- [Poly Haven](https://polyhaven.com) CC0 inputs. The exact approved
  [asset manifest and credits](../assets/credits/poly-haven-nature-v1.json)
  lists 67 binary members of 12 CC0 assets with SHA-256, byte count, source
  URLs and original authors. Total 487,086,870 bytes. The exact manifest
  fingerprint is pinned in the source. No binary assets or outputs are
  committed. The scene imports only lower LOD1/LOD2 fir meshes and bounded
  model variants, checks each actual texture path, rejects executable
  material nodes, and uses shared meshes and batched lightweight cards.
  Forest Grove HDRI is approved but not used in this composition; Alps Field
  HDRI illuminates a separately authored sky. All actually used asset
  credits and relative texture paths are recorded in the scene receipt.
  The grass/litter base is an original summer-color adaptation of the
  cleared scanned surface; the path and actual normal/roughness detail
  remain parameterized. Original fine grass geometry is not an asset scan.
- Headless Blender is invoked with `--background --factory-startup
  --disable-autoexec`; only local verified asset libraries are appended.
  EEVEE preview and optional exact personal RTX 3060 OptiX Cycles still
  are separate tiers. No GPU or model download is triggered.
- The synthetic stereo audio declaration is present in the authored schema
  but this visual proof does **not** render soundtrack or narration. The
  clip is silent and not a Focus signal or official function.

## Reproduce actual stills

Use the existing project Python environment and already approved portable
Blender and CC0 cache. Specify the executable/cache paths explicitly and
choose a new private output directory outside the source checkout.

```sh
PYTHONPATH=src python -m ocf_video.providers.blender_nature \
  --blender "$BLENDER" --assets "$OCF_NATURE_ASSET_CACHE" \
  --session sessions/forest-meadow-cinematic-preview.yaml \
  --locale sessions/locales/en-US.yaml --script renderers/blender/nature_scene.py \
  --output "$PRIVATE_OUTPUT_DIRECTORY" --still-ms 2000 60000 \
  --samples 40 --engine eevee
```

This builds the same scene once and renders a forest and meadow view at the
selected exact source positions. Output contains genuine 1920×1080 PNG
frames, local job and Blender logs, exact source/asset/mesh/clock/camera
receipt, and output frame hashes. Preserve the output for private review;
this command does not publish or overwrite an existing preview directory.

A still inspection is not evidence of mobile live rendering or actual
three-minute production-video quality. Validate physical GPU memory,
camera continuity, and actual encoded frame count on the selected host.

## Bounded source-timed motion proof

The motion tier uses EEVEE (separate from the optional 32-sample denoised
OptiX Cycles hero stills). Enable screen-space GI and stronger directional
shadow contrast to approximate the same light and composition at manageable
cost. No claim of frame/pixel parity with path tracing.

Use the same command and exact source, with `--clip-ms 41000 9000
--samples 16 --engine eevee` instead of `--still-ms`. The result is a
nine-second source interval at 24 FPS (216 genuine 1920×1080 Blender frames).
The first four seconds follow the winding path using declared 0.22 m/s
registry state, then the original source's three-second in-range smoothstep
crossfade begins at absolute 45 s, with the exact previous rendered frame
held as the outgoing endpoint. Two seconds of the meadow follow. No frame
length is subtracted; source sample/frame timestamps are retained. This
short proof uses the same original terrain and assets as the hero stills;
it is not an encoded full-length session.

Each frame is atomically checkpointed by its exact source state, file size
and SHA-256 in the private output directory. `--resume` with the same
renderer settings/source/script/asset manifest/positions and the exact
local Blender executable SHA-256 and reported version/build verify
complete frames and only render missing or corrupt ones. The combined
provider also hashes its relevant host/compiler modules, canonical schemas,
Python/compiler dependency versions, and any explicitly declared local
scene helpers (use `--aux-source PATH` once per Python helper under the
scene script directory). No helper file is executed or resolved from
authoring YAML by this identity step. Auxiliary source paths are bounded,
regular, non-symlink files; the host rejects mismatches before probing a
replacement executable or launching a new render. An older private job
lacking the new exact tool/source identity must use its original provider
revision rather than rewriting a receipt or mixing frames from a different
backend. The previously reviewed v4 proof remains unchanged. Any incomplete owned
frame is preserved as an orphan rather than silently overwritten. Job
validation requires a 4 GB free disk reserve and bounds the rendered PNG
sequence to 2 GB; the proof is limited to 360 frames and one local renderer.
FFmpeg consumes the verified frame sequence and exact preceding endpoint,
composites the source dissolve, and encodes silent H.264 1080p with explicit
BT.709 narrow-range color metadata. FFprobe must confirm frame count, FPS,
duration and no audio track before the final output is promoted. Outputs,
logs and private job state remain local.

## Measured prototype acceptance (2026-12-25)

These are intentionally limited measurements from one personal RTX 3060
Laptop GPU (6 GB VRAM, driver 620.85.02), not estimates for other hardware
or production throughput. Portable Blender version 5.2.6 LTS, build
7ff2de0bb2c1. The exact scene source for the Cycles hero stills was commit
321652a735e77b8e0e53efb9cb4825e9ca50beed; motion provider/source was
43d4a71c5f9f87792f1d3c2dda0ac2f8527bf337. No rendered frame, model, texture,
private file or executable is included in the repository.

| Check | Actual observed result |
| --- | --- |
| Approved assets | Manifest SHA-256 846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c, all 67 files independently hashed, 487,086,870 bytes |
| Scene build | 274 linked fir trees (24 LOD1, 250 LOD2), 12 saplings, 316 ferns, 34 moss rocks, one log, 28,733 scanned grass cards, 64 scanned flower instances and 134,386 original finer blades; exact counts vary with authored seed |
| EEVEE stills | Both genuine 1920×1080 frames rendered at 40 samples in 22.213s total after scene setup at the same process start; visually reviewed and refined |
| Cycles stills | Actual 1920×1080 forest and meadow, sequential 32 samples with OptiX denoising; forest saved at 39.549s from process start, including 12.924s to renderer initialization; sampled GPU 2,088 MiB for the renderer, 62°C. Real dappled shadows/foliage detail are stronger than EEVEE motion tier. |
| Motion | 216 original, not interpolated, 1920×1080 EEVEE 16-sample frames rendered in 10m18.9s total; source 41–50s at 24 FPS. Sampled GPU memory around 2.6 GB; one 88.03°C sample fell to 82.91°C on recheck and GPU cooled to 58°C after exit. |
| Independent encoded QA | One H.264 video stream, zero audio, exact 216 decoded frames, 24 FPS, 9.000s, BT.709 limited range; 31,697,716-byte MP4 and actual decoded 8-frame visual review |
| Source-driven camera | 0.873738 m actual recorded travel in first 96 frames, fixed 1.60 m eye height; exact outgoing endpoint held through smoothstep source dissolve; existing rest/return state, calm meadow hold |
| Frame continuity | Descriptive, low-resolution decoded-luma analysis: max adjacent frame mean change 0.658/255, forest first/final luma mean absolute difference 20.66/255, crossfade entry/exit pair differences 0.035/0.622. This is not a medical or perceptual safety guarantee. |
| Resume | Exact existing owned frame checkpoint replayed with logged reuse, matching SHA-256 **and** file modification time; not rendered a second time. |
| Source regression suite | 70 tests and 91 subtests passed locally, including 4 optional Blender-provider pure source-clock tests and actual small original CPU/FFmpeg restart/tamper integration; approved source test inputs only. |

The two hero stills and nine-second encoded silent preview were privately
delivered for review; this documentation records evidence without publishing
their media. Current source receipt fingerprints:

- Cycles forest PNG: 4dc4633238d3e9c67c9f0146fcb0b4ad9594ffe4e21282e12a5ef68dbf2a11d3
- Cycles meadow PNG: 7d5f9c1965663c5a3cc8e98d6311ca5f75730ce46befc1e0aac87e70cec53586
- Silent 9-second motion MP4: c43673c37b9f2623c51c6e0174d154c9ab5787fa217868d0e99e8f862a2f0e87
- Motion receipt: 260253c37351085d7a9e9e41d167321dadbf73dfec576e6c23f4ea2df153b5f8
- Render frame/asset receipt: b0a52a13f0cb87cebadf36f826277a171c135d8fd369169b8d57098939be00b7
- Independent visual QA: 445aa192afcb3ea8017388c7c846080c20f1d2da2e72f614d0755faecdd92405

The render intentionally has no separate wind animation, spoken content,
music, Focus signal, mobile or actual installed-device acceptance. The
preview renderer's visual quality is still below the physically traced
hero tier. Do not estimate real-time GPU rendering or interpret the
temperature observations as a universal safe threshold. The 32-sample
Cycles setup/first-frame observation is not a measured continuous-animation
benchmark. Approve longer or higher-cost render plans separately; preserve
the procedural/mobile baseline. Completed output movies are never silently
overwritten; resume is for matching private checkpoints, not replacement of
a previously verified final film.
