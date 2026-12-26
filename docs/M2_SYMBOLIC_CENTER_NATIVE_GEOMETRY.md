# Seven symbolic center native geometry (source-only)

This independent native Blender construction provider consumes the exact
`CenterSequence`, `CenterSelection` and `AppearanceSpec` contracts in
`src/ocf_video/symbolic_centers.py` and `appearance.py` from #7. It is
separate from OCF Energy Ball and distinct REBAL. Nothing in this proof
asserts anatomical location, measured energy, physiological effects,
required color associations, or clinical benefit. The center names and
positions are conceptual visual references, not body measurements.

- Select one center individually or a unique ordered subset/all seven with
  the existing progression contract.
- Each marker reuses its saved stable logical ID and exact selection
  fingerprint, independent of other markers. A native preview instance
  cannot silently substitute an appearance when action state changes.
- An optional seated non-realistic silhouette provides context; the abstract
  mode presents only the conceptual marker in a neutral stage. The source
  normalized Z coordinate is mapped consistently to the figure height.
  Display-only forward projection prevents marker occlusion without
  changing the separately recorded conceptual anchor.
- Color is independently chosen for each center, with neutral color when no
  explicit RGB is selected. No color is asserted to be mandatory. Material
  maps to three bounded symbolic glow styles, roughness to halo falloff,
  textures to static subtle procedural variations, and opacity to visibility.
  Zero opacity shows no marker or subject (no-image mode); the selection
  remains unchanged for later return.
- Optional 12-second ±3% decorative size drift is off by default. It takes
  only the existing explicit visual hold clock, never inferred speech timing,
  a sensed breath, wall time, or an assumed practice duration. Index-only
  state remains static, and reduced motion freezes the marker while holding
  exact source progression. No flashes, rapid pulse, physical breath
  instructions, or automatic mental action.
- No external artwork, shader import, music, recording, downloads, or data
  source. Native geometric framing, source identity and exact state are
  tested with actual Blender in background CPU-only construction.

## Verification

Run with the locally admitted Blender 5.2.6 LTS in CPU-only construction
mode:

```sh
blender --background --factory-startup --disable-autoexec --threads 2 \
  --python-exit-code 1 --python tests/manual/symbolic_center_scene_smoke.py
```

The test covers all seven individually; ordered progression with independently
specified colors, texture/glow and one no-image center; both silhouette and
abstract modes with normal and reduced motion; actual native marker identity,
frame bounds and camera-ray visibility; exact seek/position; and fail-closed
changed identity. No renderer engine or GPU context is initialized.
This is not an admitted visual provider or shipped app feature. Native stills
and temporal composition, separate explicit proof timing, actual-device
integration and final quality remain required gates.
