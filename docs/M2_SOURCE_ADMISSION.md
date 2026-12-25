# M2 practice-state source admission draft

This is a **source-only** extension, not a release, playback feature, renderer,
medical model, or claim about physical energy or individual experience. It
imports the independently authored practice-state and original geometry seed
from root's `bdbb20733f3cd5c546ad16ffdfd711a120154157` (verified format-patch
SHA-256 `73f915eb3f305bb587d051782436997a0806a9c2608a31e4412b696d46f680d5`;
rebased commits `a35ebae` and `3ce5813`). Geometry/probe approval is separate.
This branch starts at the exact seven-job-green M1 integration `cec1237`.
No new media, assets, models, installer or GPU work is produced by this lane.

## Explicit authoring interface

```sh
PYTHONPATH=src python -m ocf_video.practice_compiler \
  sessions/practice-source-v2.yaml \
  --locale sessions/locales/practice-v2/en-US.yaml
```

This command writes canonical UTF-8 JSON to stdout only. It neither plays
or writes audio nor launches a renderer, network request, process, or plug-in.
The normal `ocf-video validate/compile/render` remains the exact M1 v1
interface and **rejects v2** before creating an admitted job. Existing M1
session/locale/registry/compiler/renderer source is unchanged. M2 explicitly
uses `schema_version: 2`, `render.style: practice-state-v1`, silent audio
metadata (`provider: silent`, `preset_ref: none`, 48kHz two-channel clock,
no voice), and `provider_admission: source-only-no-renderer-admitted` in the
compiled artifact. The source package does not accept the latter field from
untrusted authoring input. No fallback silently masquerades as a video.

The independent v2 schema is a strict Draft 2020-12 allowlist: one practice
layer per scene, z-order zero, one of four components, fixed symbolic stage
and matching box/energy still fallback IDs. `quality_tier` is merely an authored
preference (`static` or `laptop-preview`), not actual provider capability.
Each component has the exact parameter keys and allowed style values declared
in `session-v2.json` and semantic bounds/order enforced by `practice.validate`.
Box `open`, `place` (one symbolic item, maximum 12 per scene), `close`,
`settle` and energy `expand`, `hold`, `contract`, `settle`, plus REBAL-only
`circulate` while expanded, have no arbitrary event parameter overrides.
Energy period is 8–120s in exact integer ms, scales finite and ordered;
events last at least one second. The complete ordered event sequence must
pass validation, not just a single action. Gaps preserve completed state;
scene boundaries create a fresh symbolic state. Unknown types, source/asset
paths, provider IDs, executable modules, YAML tags/aliases, extra properties,
unknown layers, overlaps, ambiguous identity and out-of-bounds times reject.
No audio-derived anchors or measured narration are admitted. The source parser
reuses the existing bounded strict M1 YAML/JSON reader without changing it.

Scene intervals cover the declared duration exactly, global IDs across
session, scenes, layers, actions and caption slots are unique, and transitions
must remain inside adjacent scene bounds without adding duration. Caption
slots are authored, nonoverlapping, must have a frame at the selected FPS,
and must have exact selected/canonical locale key and revision parity. Locale
sibling names remain the fixed validated canonical `en-US.yaml` naming rule.
Only the English original fixture is delivered; a synthetic localized unit
fixture checks key and revision behavior, not translation quality. Captions
are optional user-facing aids; no audio narration is generated.

## Exact state and accessibility

The compiler uses rational `frame_boundary`, `frame_time_ms` and the common
48kHz source clock; frame/scene/event/caption ranges are half-open. The
80,000ms, 24,000/1,001 fps authored four-component test fixture is **1,919
frames** and **3,840,000 samples per channel on the logical clock only**.
No physical audio samples or frames are generated here. Its canonical CLI
JSON SHA-256, including one trailing newline, is
`abffde3030ba1331b05ac7fef19460b9a0d9e70aadcd0e02b3a9254c2dccb25f`.
A trusted in-process compiled result can be evaluated with
`state_at_frame(compiled, frame, reduced_motion=None)`: the response includes
exact rational source ms, floor source sample index, scene/stage, active
caption IDs and pure renderer-neutral state. It is not an import parser for
external compiled JSON, no plugin/provider dispatch. Paused or reverse seeks
return the same source-time state. Reduced motion uses representative static
poses within actions and no circulating animation, while semantic progress
and event/caption boundaries remain intact. Future rendered motion/resume,
static fallback, luminance/contrast, transition smoothness, actual user-facing
accessibility and mobile behavior require their own actual proofs. Nothing
in this source mandates visualization or changes normal breathing.

## Gates still required before renderer admission

The separately reviewed scene/provider must declare its precise version,
local approved dependencies/hashes, supported component/styles, exact
source frame/clock/layout behavior, reduced-motion/static fallback, license
and resource limits, and real output/resume verification. Do not enable
M2 on the normal M1 path, add unrestricted importable module/path selectors,
or claim readiness on compiler tests alone. After actual practice previews,
use a separate explicitly selected provider and separate job-identity route;
never mix old or new render receipts. The existing M1 v1 compiled fingerprint
remains `e84d082928bd9f7d0e7438e33bfb9efb65501e203dab0625e7a59fc998a74ca9`.
Historical rendered media/job receipts are untouched. Adding source files
can change a conservative backend source fingerprint for future jobs, and
must not bypass the existing cross-revision resume guard.
