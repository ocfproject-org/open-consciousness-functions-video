# Continuous colored waterfall approach, rear gallery and cave

## Next source-only visual journey (not a rendered release)

The admitted provider retains the exact renderer sources from local proof
`775168a0a804dacaf43e0bb682146dc50e578c0c`; renderer source manifest SHA-256
`e8ad5ee6f6c6f77d911e2f5a9190b6867d00454a65445d77470ab7ac5abedc77`.
The earlier silent 12s gallery-to-cave proof (274–286s) crossed the cave
entrance; the curtain was behind its forward-facing camera and not in frame.
The separate front rainbow and amber/violet stills showed the selected
waterfall colors. Those are verified bounded proofs, not a full journey.

One future **continuous, 102s, 22.370m walk**, starts at absolute source
second 199 and ends just before 301 (source frames 4776…7223 inclusive,
2448 output frames at 24 fps; 48k reference samples 9,552,000…14,447,999).
No authored audio. Use one scene/seed, absolute source clock and existing
trajectory from `river_cave_plan.frame_at`; never restart shader time at an
output/chunk/region boundary. Coordinate elapsed journey time as
`source_frame - 4776`, not a replacement source-time clock. The plan
is an integration contract only, not an additional long-run probe preset.

| Actual source time | Journey elapsed | Source frame | What the traveler sees |
|---:|---:|---:|---|
| 199s | 0s | 4776 | Waterfall at comfortable centered front/oblique approach; 9/9 sampled curtain points visible |
| 220s | 21s | 5280 | Riverbank curves toward the cascades; 9/9 visible |
| 240s | 41s | 5760 | Fall moves toward left of frame as traveler rounds dry east bank; 9/9 visible |
| 250s | 51s | 6000 | At east edge near base; 9/9 visible |
| 259s | 60s | 6216 | Side/back; 8/9 visible |
| 264s | 65s | 6336 | Side/back moving into gallery; 4/9 still visible |
| 270s | 71s | 6480 | Gaze turns forward to stone gallery; curtain no longer in frame |
| 281s | 82s | 6744 | Same scene, source region label changes only |
| 282.583s | 83.583s | 6782 | Actual carved cave aperture crossed at y=57.6m |
| 286s | 87s | 6864 | Forward-facing cave entry |
| 300s | 101s | 7200 | Several metres inside cave; subdued natural lighting |

The existing gaze already meets this sequence; no gaze or render source
changes are needed. The actual Blender camera's 32mm frustum and first-hit
rays onto nine animated curtain sample vertices prove the visibility
anchors above (not a decoded video). Existing actual geometry admission
sampled 514 floor/forward/overhead locations: 1.59943–1.60053m eye-floor
clearance and no blockers. The entire future range has framewise speed
0.2101–0.2287m/s, maximum yaw 5.1512°/s and pitch 0.2026°/s; no teleport,
cut or crossfade. The preset is intentionally slow. The rainbow shader
phase moves downward over 24s; the visible approach alone spans over
two cycles. Physical position and gaze do not change with color.

## Labs/mobile handoff and release gates

- Keep all three regions in one scene and map scene time/poses to the
  existing exact transport clock. If the mobile backend uses segmented
  playback rather than runtime geometry, every contiguous chunk must
  bind the same source manifest, seed, asset manifest, absolute frame
  interval, color mode and hue; do not restart the water phase or
  introduce an arbitrary transition. A full 2448-frame run exceeds the
  present bounded scratch limit at typical PNG sizes. Plan verified
  contiguous ranges in a size-bounded rolling ledger or admission
  strategy; no dispatch is added by this document.
- Expose independent explicit natural/energy/rainbow mode; energy hue is
  finite degrees [0,360). Do not present this as measurement or
  synchronization to a Focus state. Existing source's reduced-motion
  behavior holds camera and phase at region entrance; mobile must
  deliberately select a single static poster for continuous journey
  reduced-motion mode instead of jumping between three region anchors.
- Preserve independent playback controls, saved setting behavior and
  offline accessibility. Keep a visible keyboard/accessibility-labeled
  motion control and no abrupt brightness/flash. No silent fallback to
  natural mode if an energy/rainbow pack is absent; report availability.
- Verify actual front rainbow temporal motion separately next when GPU
  authorized; then representative boundary pairs at the side/gallery
  and cave, full native source continuity, color/phase/metadata, decoded
  scene visibility and actual device UI/settings/playback. Currently
  source-only: no 102s movie, app integration, downloadable pack or real
  device verification. The current bounded probe remains a local
  developer tool, not a production mobile renderer.

## Approved external asset provenance

All extraneous landscapes, terrain, cave, rock mass, water geometry
and materials are original procedural construction. The 11 external
asset sets below are from the pre-existing admitted Poly Haven CC0 cache,
license [CC0](https://polyhaven.com/license). The exact official-API
manifest SHA-256 is
`846cbcc7fbb20e6bfb5ce1863e548dd7236764d8f01d84acd7e0f7561463351c`.
59 file-backed textures used, all validated against the approved manifest.
No new downloads, model or music. Do not bundle cache bytes until the
separate asset-admission/pack gate.

| Asset | Creator(s) from admitted manifest |
|---|---|
| [Fir Tree 01](https://polyhaven.com/a/fir_tree_01) | Rob Tuytel (photography), Rico Cilliers (modeling) |
| [Pine Sapling Small](https://polyhaven.com/a/pine_sapling_small) | Rob Tuytel (photography), Rico Cilliers (modeling) |
| [Fern 02](https://polyhaven.com/a/fern_02) | Rob Tuytel (scanning), Rico Cilliers (modeling) |
| [Grass Bermuda 01](https://polyhaven.com/a/grass_bermuda_01) | Rico Cilliers |
| [Rock Moss Set 01](https://polyhaven.com/a/rock_moss_set_01) | Kless Gyzen |
| [Flower Gazania](https://polyhaven.com/a/flower_gazania) | James Ray Cock (modeling), Jenelle van Heerden (photography) |
| [Dead Tree Trunk](https://polyhaven.com/a/dead_tree_trunk) | Rob Tuytel |
| [Forest Ground 05](https://polyhaven.com/a/forest_ground_05) | Charlotte Baglioni |
| [Stony Dirt Path](https://polyhaven.com/a/stony_dirt_path) | eye-candy.xyz |
| [Leafy Grass](https://polyhaven.com/a/leafy_grass) | Charlotte Baglioni |
| [Alps Field](https://polyhaven.com/a/alps_field) | Andreas Mischok |

CPU-only admission:
`tests/manual/river_cave_journey_visibility.py` uses local approved
Blender background geometry construction and true animated mesh ray
tests, never GPU initialization or render.
