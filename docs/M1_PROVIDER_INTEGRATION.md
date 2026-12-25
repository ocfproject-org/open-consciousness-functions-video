# M1 renderer-provider integration

This source-only integration retains the independently reviewed branch
ancestry of the core M1 foundation (draft #1), native CPU cinematic matte
(draft #3), and original local Blender nature proof (draft #4). It does not
merge to protected main, replace any completed artifact, or introduce a
mandatory GPU/dependency. New coastal/river/waterfall/cave scene modules are
independent work and are not part of this integration.

## Contracts

All three providers share the strict authored session/locale compiler,
absolute integer-millisecond and rational frame boundaries, exact 48 kHz
sample clock, and allowlisted procedural component registry. The initial
registry is `nature_journey`, `environment_rest`, and `return_grounding`;
only known typed actions/parameters are admitted. No provider accepts
external executable scripts, paths or arbitrary renderer code from authored
YAML. Renderer identity is distinct from the scene's declared component
and audio identity.

- **Standard M1** is still the default if the optional authoring
  `render.style` key is absent. The original 640×360 example, English
  locale, 5,400-frame and 8,640,000-samples-per-channel 180-second clock
  remain unchanged.
- **Cinematic CPU matte** explicitly selects `render.style:
  cinematic-matte-v1`, native 720p/1080p, and the separately pinned
  optional NumPy/Pillow packages on Python 3.12+. It neither modifies
  baseline dependency installation nor silently downgrades if unavailable.
  It shares the baseline CPU CLI, synthetic stereo fixture, captions,
  durable ledger and exact media checks.
- **Blender nature** is invoked explicitly through
  `python -m ocf_video.providers.blender_nature`, not through
  `ocf-video render`. Its source is compatible with the common compiler,
  but the explicit module validates the external executable, cache and
  exact scene script/clock; the default CPU renderer does not identify it
  merely by the source filename/dimensions. The approved local CC0 cache
  has full provenance/asset byte hashes. The optional proof produces
  silent visual frames/short MP4 and separate source-clock and frame-hash
  receipts; no soundtrack or private recording. Actual local Blender and
  optional cinematic quality tests do not imply mobile, actual OCF audio
  or full 3D preparation-component acceptance.

The existing `ocf-video doctor` reports baseline readiness and separately
whether the exact optional CPU matte dependencies are installed. It does
not install, download, or independently verify a Blender installation or
asset cache. Use the explicit [local Blender provider guide](BLENDER_NATURE_PREVIEW.md)
and [CPU matte guide](CINEMATIC_MATTE.md) for their actual prerequisites,
render/profile controls and known limits.

## Preserve previous results

The original source did not include a `style` field; the compiler does
not insert one. The integrated standard scene renderer continues to use
the same deterministic procedural frame evaluation. Adding new renderer
source/dependency identities does intentionally change the CPU ledger's
exact backend fingerprint, so an old completed M1 job remains immutable:
verify its archived bytes/receipts, and use the original backend for an
actual resume or a distinct job identity for a new render. Never rewrite
the old backend hash to resume across a source/tool revision.

The Blender provider's existing private job is independently tied to its
explicit source clock, scene script hash, approved asset manifest, render
settings and per-frame source/PNG hashes. Its receipt is not a CPU-ledger
record. The integrated host additionally fingerprints the actual explicitly
selected Blender executable before launching it and includes that SHA-256,
its verified reported version/build, relevant host/compiler source and
dependency identities, and explicitly declared local scene auxiliary module
hashes in new job and verified receipts. Replacing a binary at the same
path, changing the renderer build or an auxiliary implementation is not
an admitted resume. The host compares stored source/tool-input identity
before probing or launching a replacement binary and rechecks actual scene
receipt revision and source hashes after execution. Auxiliary script paths
must be explicitly provided via repeatable `--aux-source` and kept under
the scene script directory; this is a fingerprint, not a dynamic code loader.
Jobs created by the earlier standalone provider do not have those new
fingerprint fields; preserve their existing bytes and use their exact
original provider/backend for an actual resume, rather than silently
migrating old checkpoints. The existing delivered v4 proof is unchanged. Preserve its exact source revision and already delivered visual
proof; merging provider source does not regenerate prior media or expose
private preview outputs. For any new scenic scene, use its own explicitly
recognized source/asset/renderer contract and independently verify actual
timing, quality, integrity and licensing before sharing.

## Independent source/receipt compatibility verification

An isolated integration of exact prior source commits retained all three
branches' ancestry without source-file conflicts:

- M1 #1 core: 8a642d01bd964af1193874ce04a0ed2f7f4152c0
- #3 optional CPU matte: 56feb3a1d15b272e327e19d9f83fdf650192b5c9
- #4 optional local Blender: 839906f03a1c777cbb70fe1587771af7f5ecdb66

Using the same existing local Python 3.12.3 environment, the original
#1 and the combined standard renderer were compared **for every one of
5,400 raw 640×360 RGB frames in bounded memory**, without regenerating
or writing an encoded movie. The complete raw sequence SHA-256 was
identical: 36164869bb1e601fadb5667de31c90bc884faa402ecadea91c0a40c48ffa8d56.
Selected reverse-order absolute seeks also matched. The original canonical
compiler-plus-newline SHA-256 remained
e84d082928bd9f7d0e7438e33bfb9efb65501e203dab0625e7a59fc998a74ca9,
storyboard bytes 37737acfcdd3ce6cbde5c0dd0ea603e965404d3f25f84921844cdd177c9be0ec,
and the synthetic one-second oscillator cycle bytes
968a575b37ce9140371ee11d92d857985a1d6f6f043d51e0a1367440451764f6.
This is an exact same-environment source-state comparison, not a claim of
cross-platform encoded media bit identity.

An independent read-only check against the original private proof
receipts rehashed all 43 baseline admitted artifacts and unchanged
original resume receipt, all 9 optional CPU matte artifacts, and all 216
original Blender PNG frames/pose states and encoded preview. Existing
compiled timeline hashes match the integrated compiler and Blender
clock planner; original source/backend and manifest identities remain
unchanged. No new preview media was produced. The baseline's archived
backend fingerprint equals the exact #1 backend but differs from the
combined backend, so the original strict no-cross-revision resume guard
remains essential.

Provider integration regression tests additionally protect all three
independently verified canonical compiled input fingerprints, the
unchanged original default in the absence of optional CPU matte
dependencies, separate Blender camera planning without invoking the CPU
renderer, and fail-closed Blender resume behavior before spawning an
external process when the stored job fingerprint does not match, including
a same-path replaced binary, a different renderer build and changed
explicit auxiliary module. Actual
visual quality, local GPU performance, and mobile behavior still require
their independent proofs.

## Draft lineage follow-through

This integration branch is not a protected merge or media release. It
retains exact #1/#3/#4 ancestry so that, after the combined source gates
and the owner's applicable merge approval, the core foundation feature
branch can absorb both independently tested stacks without squashing or
losing their provenance. Only then can superseded review drafts be
reconciled against the merged ancestry and verified unchanged artifact
identities; do not delete a source branch that still carries unique work
or that an independent scenic module depends on. Coastal and river
proofs use their own exact #4-derived source/asset/render identities and
will be integrated separately after their actual provider proofs. A
successful source check alone is not a decision to merge, retire a unique
draft, publish or render new media.

## Combined source gate

The complete combined local suite passed **78 tests and 97 subtests**, no
skips, using existing exact pinned optional CPU dependencies. The focused
cinematic/Blender/provider integration suite passed **12 tests and 11
subtests**. Original small synthetic CPU/FFmpeg restart/tamper tests were
exercised in their temporary test directories. No new preview or GPU render
was produced.

Hosted Windows 3.11 exposed scheduler-sensitive inherited subsecond
lease tests. Expiry and exclusivity now use a ledger-local controlled
wall clock and the worker test synchronizes with the actual committed
background heartbeat before advancing beyond the original lease. The
real abrupt subprocess termination/restart test remains a real-time
integration test; setup uses the production lease budget. No production
lease, cancellation, recovery or exclusivity logic changed.

The new Blender-tool guard is source-tested with mocked external dispatch:
the identical-path replaced binary, changed reported build, modified
auxiliary source, rejected internal symlink and prior job mismatch are
refused before renderer launch. A real read-only version probe on the
authorized local binary identified Blender 5.2.6 LTS, build
7ff2de0bb2c1, executable SHA-256
c5907a884f93fb077567b5fc68e6cc62d9fdc5f9e44641331c033ec17e986f17.
The earlier successful actual v4 resume and visual output are retained as
historical proof; no new rendering is used to claim runtime acceptance
under this revised job fingerprint.
