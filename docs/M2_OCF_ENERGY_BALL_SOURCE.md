# Canonical OCF Energy Ball: separate source-only mapping

This source contract follows the owner's reviewed OCF-original exercise,
not a handheld sphere, reconstructed Monroe exercise, generic wire-field
preview, physical effect or audio recording. Historical M1 and generic M2
sources/output remain unchanged. No renderer or provider is admitted by this
module. The owner's script approval is not listening or release approval.

## Exact source provenance

Core commit `a1771a505e84324eb923080ac95fd035c169744b`:

- [`locales/en-US/OCF-EXP-007-Energy-Ball.yaml`](https://github.com/ocfproject-org/open-consciousness-functions/blob/a1771a505e84324eb923080ac95fd035c169744b/locales/en-US/OCF-EXP-007-Energy-Ball.yaml), blob `239c1e7b01cd2c4e4cc8809d5b6a260736d764b0`.
- [`docs/ENERGY_BALL.md`](https://github.com/ocfproject-org/open-consciousness-functions/blob/a1771a505e84324eb923080ac95fd035c169744b/docs/ENERGY_BALL.md), blob `c803405c6c899f3745fb59722ee038c31ad63f43`.
- [`OCF-TPL-STAGE-HPLUS-ENERGY-BALL-LEARN-002`](https://github.com/ocfproject-org/open-consciousness-functions/blob/a1771a505e84324eb923080ac95fd035c169744b/audio/templates/stages/OCF-TPL-STAGE-HPLUS-ENERGY-BALL-LEARN-002.yaml), blob `ad00e0cfd39a6c57c5dd9620844b458cec894a11`.
- [`OCF-TPL-STAGE-HPLUS-ENERGY-BALL-003`](https://github.com/ocfproject-org/open-consciousness-functions/blob/a1771a505e84324eb923080ac95fd035c169744b/audio/templates/stages/OCF-TPL-STAGE-HPLUS-ENERGY-BALL-003.yaml), blob `cc9c3c2fa7e76a71b8f46d3c2210ada4bf49bfd7`; optional locale `fbc248861fe7fdbfaa547557dc00dc7f33d750ba`, inherited `OCF-PACING-HPLUS-STANDARD-004` blob `3b7214c98f04610174026c97321a524eb19fdf8c`. Core `scripts/ocf_tools/session.py::_apply_pacing_keys` resolves non-DSP pacing keys to `timing.pause_after`, so reminder practice is 15 seconds after measured begin speech and completion pause 3 seconds after measured completion speech.

The source module references stable narration keys and stage IDs rather than
duplicating English wording or guessing speech duration. Unknown/replaced
source revisions require separate review instead of silently accepting them.

## Source semantic mapping

| Exact lesson event | Symbolic optional illustration | Authored post-speech pause |
|---|---|---:|
| `detailed` | Small sun at heart center, no image required | 5 s |
| `healing-2` | One whole surrounding sphere, centered on person | 5 s |
| `healing-3` | Optional smooth enlargement in all directions | 5 s |
| `healing-4` | Chosen smooth continuous turn | 5 s |
| `healing-5` | Visible, transparent, or no appearance; optional color | 5 s |
| `healing-6` | Choose open extent or closer concentrated whole-body extent | 5 s |
| `healing-start` | Healing/restoration intention, no treatment claim | **60 s** |
| `withdrawal` | Choose to gather entire sphere through heart or retain unchanged | **10 s** |
| `rehearsal` | If withdrawn, form familiar ball again; otherwise same application | 5 s |
| `protection-2` | Protection/balance intention, no physical protection claim | 5 s |
| `protection-3` | Size, color, quality independently selectable | 5 s |
| `protection-4` | Optional chosen larger surrounding space | 5 s |
| `protection-start` | Continue selected expanded ball and intention | **60 s** |
| `continuation` | Retain selected state; optional deliberate withdrawal | 5 s |

No special breathing, posture, eye closure, sensation, imagery, color or
motion is required. The rendered symbolic radius is relative to the whole
body (`1` surrounds it, `.08` illustrates a heart seed and `0` indicates
withdrawn). Render-safe bounds `1–4` and `0–6` turns/minute are illustrative
coordinate/comfort limits, never limits on personal mental practice. No
health, measurable energy, physical protection or outcome is claimed.

The pure `BallState`/`apply_lifecycle` simulation records one application
identity. Hearing or reading either cue, hearing optional Energize, closing
Access, sleep, waking, closer and playback completion do nothing to state.
Only caller-declared deliberate Inflate establishes or renews: existing
ball is exactly unchanged (no stacking, reset or automatic enlargement).
Caller-declared deliberate Deflate withdraws the entire active application
at any extent; learned availability remains unchanged. A later deliberate
fresh invocation establishes a familiar personal ball with a new identity.
These are illustrative state transitions, never actual listener invocation
or a detector of internal mental state. The reminder variant is separate
from the lesson and does not repeat it; `reminder_state` is inert without
an explicit caller-declared symbolic action.

## Time and seek

`authored_plan('lesson'|'reminder')` returns an unresolved source-only record.
All speech durations and absolute bounds are absent until caller supplies
complete exact 48kHz measured `(start_sample, speech_end_sample)` pairs for
all narrated event IDs via `resolve_measured_plan`. The first two minute-long
practices begin after measured end-of-speech (“Begin now”), and the ten-second
withdrawal interval is exact whether withdrawal is chosen or not. Unknown,
incomplete, inconsistent/gapped/overlapping source measurements fail closed.
This adapter cannot independently confirm that caller data came from measured
audio; synthetic tests are labeled as such. No guessed duration, no synthesized
or fetched audio, and no word-level timing claim.

`lesson_pose(stage_id, progress, LessonChoices(...))` is a pure normalized
illustration, not source playback time. It returns center/shape, phase,
application identity, whole-body enclosure, radius, appearance/color,
rotation, intention and quality. A caller-supplied illustrative stage clock
and prior angle integrate smooth rotation deterministically; absent that
explicit clock angle is unresolved. `pose_at_sample` binds the stage-level
illustrative convention to an exact measured source plan: opening pose holds
during speech and transition runs within the authored post-speech pause.
It does not infer word-level anchors. Reduced motion freezes each active
representative pose and spin, preserving actual completion and branch
semantics. Reverse seeks reproduce exact state. Actual native visual proof,
real narration synchronization, static fallback and renderer admission remain
separate review gates.

## Independent appearance selection and REBAL

`appearance.AppearanceSpec` uses fixed kind/style/material/texture allowlists,
bounded optional RGB, opacity, roughness and texture strength; no external
paths, arbitrary shaders, programs or assets. `AppearanceSelection` carries
one immutable logical object ID; `with_spec` keeps it when style/material/
texture/color changes. Exact normalized saved JSON roundtrips and a SHA-256
selection fingerprint bind the choice, separately from authored actions,
geometry and time. A provider must explicitly declare its supported subset
and apply the selection to the same actual instance before animation. Source
choice identity is not an actual scene/render receipt. Canonical OCF Energy
Ball remains a surrounding sphere, not an interchangeable generic REBAL.

`rebal_visual` is a distinct optional symbolic visual, not the OCF-authored
lesson. The user may choose color or leave it unselected; white/protection
and purple/healing are optional example suggestions, overridden by any
explicit RGB, not prescribed meanings. Its direction is independent of color:
right-to-left decreases X crossing the front-facing arc as seen by an external
viewer facing the figure (+X viewer-right, +Y toward viewer, +Z up). The
closed illustrative path goes crown-out, outside/down spiral, feet-return,
then inner path back to crown. Opposite direction mirrors X, not meaning.
The flow clock is an explicit bounded illustrative loop, not authored
narration, synchronization or physiological measurement; reduced motion
freezes it. All these source-only contracts require actual provider proof.
