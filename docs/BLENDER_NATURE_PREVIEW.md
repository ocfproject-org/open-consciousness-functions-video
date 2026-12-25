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
renderer settings/source/script/asset manifest/positions verifies complete
frames and only renders missing or corrupt ones. Any incomplete owned
frame is preserved as an orphan rather than silently overwritten. Job
validation requires a 4 GB free disk reserve and bounds the rendered PNG
sequence to 2 GB; the proof is limited to 360 frames and one local renderer.
FFmpeg consumes the verified frame sequence and exact preceding endpoint,
composites the source dissolve, and encodes silent H.264 1080p with explicit
BT.709 narrow-range color metadata. FFprobe must confirm frame count, FPS,
duration and no audio track before the final output is promoted. Outputs,
logs and private job state remain local.
