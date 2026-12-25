# M1: authored session, clock and component contract

This is the CPU-first procedural **fixture** foundation, not a real Focus
profile, a reconstructed recording, or a measured narration edition.
No source document can invoke external programs, read arbitrary media,
load user shader code or fetch URLs.

## Author a session and locale

Start with [the original three-minute pilot](../sessions/forest-meadow-pilot.yaml)
and its [canonical English text](../sessions/locales/en-US.yaml). Keep separate
files for scene semantics and human-visible text. The schema resources live
in [the package](../src/ocf_video/schemas/): session and locale v1, JSON Schema
Draft 2020-12. [Root schema index](../schemas/README.md) describes the schema
boundary. The registry is in [registry.py](../src/ocf_video/registry.py).

- IDs are stable lower-case ASCII, 1–64 characters, starting with a letter:
  scene/event/narration IDs use hyphens; title and caption keys use underscores.
  Scene, event and narration IDs are unique within their respective namespaces
  for the whole session; layer IDs are unique within a scene. Never derive IDs
  from translated words. Scene order is authored; layer z-order then ID, event
  time then priority (default 0) then ID, and caption slot time then ID provide
  deterministic tie breaking.
- YAML is a single UTF-8 document, at most 1 MiB, with at most 100,000 parser
  events and depth 32. JSON is an accepted subset. Explicit tags, aliases,
  anchors, duplicate keys, non-string mapping keys, nonfinite values, executable
  content, unregistered IDs/actions and unknown fields fail closed. Quote text
  when necessary; numbers require JSON-style notation, booleans are lowercase
  true/false, and timing fields must be actual integers, not 30.0. No implicit
  dates or YAML 1.1 yes/no/on/off coercion.
- The declared session duration is positive and at most two hours. Positive
  scene ranges must exactly cover the session, without gaps or overlaps.
  Layers and actions are allowlisted. A scene's background and each layer's
  fallback must match its registered procedural component. The first milestone
  has only forest and meadow procedural backgrounds; there is no media importer.
- An event interval must fit its scene and be visible at the chosen FPS; two
  simultaneous/incompatible actions on one layer are rejected. Distinct layers
  may act simultaneously. Captions are non-overlapping authored narration
  slots contained within scenes and must occupy at least one frame. Measured
  speech timing and anchor resolution require a future authorized M4 adapter:
  M1 does not synthesize speech, silently shorten text or guess anchors.
- A transition begins within the **incoming** scene; a first-scene fade is
  permitted, but its positive length must fit that scene. A crossfade also
  needs a preceding scene of at least that length. It uses an in-range blend
  with a renderer-owned preceding endpoint/handle and never subtracts time
  from the authored session. Use type `none` only with duration zero. Renderer
  conformance and final mux timing are separate tests.
- The only admitted audio provider is the explicitly named synthetic
  `stereo-test-tone` fixture (48 kHz, two channels, narration voice `none`).
  No private paths or actual OCF/Farfield preset substitution.
- Accessibility accepts eyes_open, hybrid, and audio_only intent, with
  reduced motion, optional/on/off captions and normal-breathing override
  always enabled. Renderers must implement fallback/presentation behavior;
  validation alone does not prove device or accessibility acceptance.

## Exact time

The authoritative clock is 48,000 samples per second per channel. Source
times are integer milliseconds. At absolute time A, the first affected
sample is exactly 48 × A. For a rational visual FPS N/D, define

```
sample_boundary(A) = 48 * A
frame_boundary(A)  = ceil(A * N / (1000 * D))
frame_time_ms(i)   = i * 1000 * D / N
```

All ranges are half-open. Evaluate an event for frame i exactly when the
frame timestamp is inside the authored interval. The compiler reduces a
rational FPS using integer arithmetic before computing every boundary from
the absolute source timeline. It does not accumulate rounded scene lengths.
For non-frame-aligned end timestamps, total video frames cover the interval
with at most one-frame tail; the audio duration stays the authored exact
sample count. The CPU pilot is aligned at 30 FPS: 180,000 ms, 5,400 frames,
8,640,000 sample frames / samples per channel. Last visual frame starts at
179,966⅔ ms. A/V mux duration needs independent validation.

`compile_session(session_path: Path, locale_path: Path) -> dict` returns
a deterministic JSON-compatible resolved timeline. `canonical_json`
serializes with sorted keys, UTF-8 text and no nonfinite numbers. It is the
v1 reproducibility serialization (not a claim of RFC 8785 compliance).
Fields preserve validated authoring values and add:

- normalized `render.fps = {numerator,denominator}`, exact
  `clock = {frame_count,sample_count,sample_rate}`;
- each scene's `end_ms,start_frame,end_frame,start_sample,end_sample`;
- each event/narration's `absolute_start_ms,absolute_end_ms,start_frame,
  end_frame,start_sample,end_sample`, while retaining scene-relative
  `at_ms` and duration or slot length;
- locale ID/canonical revision, complete translations, exact ordered
  caption intervals/text, and `narration_timing: authored-caption-slots-only`.

## Deterministic procedural component state

All three registry definitions are version 1 and allow original built-in
fallback still IDs. The renderer-neutral entry point is
`registry.evaluate(component, parameters, events, scene_time_ms, seed,
reduced_motion=False)`. Pass only the current layer's events; time is
scene-relative and may be an exact Fraction from `frame_time_ms`. It returns
component/version/fallback/seed, phase (pending, active or settled),
event ID, progress, eased progress, camera distance, motion scale and
reduced-motion flag. Evaluation is pure; reverse seek, pause (same
sample time), resume, retry or repeat does not depend on prior frames.

- nature_journey / follow_path: `path_id: forest-path`, camera speed 0–0.5 m/s.
  Camera distance follows the absolute sum of elapsed active action durations;
  between actions it stays still. Reduced motion multiplies travel and motion
  by 0.25. This is symbolic procedural visual travel, not a physical place.
- environment_rest / settle: motion scale 0–1. Smoothstep settles to one
  quarter of authored motion, reduced further by 0.25 when selected.
- return_grounding / settle: motion scale 0–1, smoothly returns to zero;
  setting zero retains a stationary scene from the start.
- M1 action overrides must be empty. No state accumulation or arbitrary script.
  Static fallback and accessibility narration/visual controls in the renderer
  must remain separate from audio timing.

## Translation contributions

English `en-US.yaml` in the locale directory is canonical and unchanged by
other language submissions. Reuse all exact keys and canonical revision.
An alternate locale must be complete: the compiler reads its fixed
`en-US.yaml` sibling, validates identity and revision and both exact key
sets, and rejects missing or extra keys. There is no silent English
substitution. Keep caption text nonblank, single-line and under 4,096
characters. Optional pronunciation notes must reference known keys.
Translated *caption slots* are not translated spoken recordings. Actual
measured speech duration and retiming require a later verified adapter; do
not cut or speed up narration to squeeze it into an old slot.

To contribute without coding, send the locale, caption/title key or where
the text appears, original wording, corrected wording, rationale/context,
and whether a fluent/native speaker has reviewed it. A maintainer can apply
that correction in the complete source locale, preserving the canonical key
set and revision; machine-assisted wording is a draft until reviewed. A
copyable prompt:

> Review the complete visual session locale against its canonical en-US
> text. Preserve the exact stable key set, order of meaning, IDs, and
> canonical_revision. Apply these context-specific corrections: [key,
> before, after, reason]. Do not modify English, infer new cues, claim
> recorded translation, add guidance absent from source, or cut text merely
> to fit a caption slot. Return the complete corrected locale, a key-by-key
> diff and any unresolved meaning/timing questions for fluent review.

This milestone ships only the original English authoring pilot; the tests
exercise a clearly synthetic alternate-locale fixture and do not claim
production translations.

## Run compiler and registry tests

Use the project's documented isolated Python environment (PyYAML and
jsonschema versions are pinned by the packaging metadata). No GPU/model
dependencies are used here.

```sh
PYTHONPATH=src python -m unittest discover -s tests/unit -p 'test_*.py' -v
```

Tests verify the exact pilot counts, 30000/1001 FPS without drift, partition
of uneven absolute ranges, event ordering, malformed input, path/action
rejection, locale revision/parity, stable state under seek/repeat and
reduced motion. Real rendering, restart, actual audio sample/channel QA,
mobile capabilities and cross-platform installation are distinct gates.
