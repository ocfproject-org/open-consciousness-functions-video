# Architecture and milestone scope

## Decision record

The visual engine is separate from OCF Core, Farfield, the app and website. The new Apache-2.0 repository avoids importing heavy visual dependencies into the existing audio and UI products. The production design has three distinct contracts: semantic timeline events, assets/pack provenance, and renderer implementations. This document distinguishes the M1 runnable foundation from future production features.

| Milestone | Scope | Acceptance boundary |
| --- | --- | --- |
| M1 | Strict YAML/JSON compiler, absolute clocks, a small procedural component registry, CPU-first pilot, offline fixture, CLI, resumable ledger and FFmpeg adapter; optional scenic quality proofs | Full 180 s baseline pilot, exact source timing and stereo, captions, invalid input / restart / corruption tests; separate native CPU matte and Blender scenery receipts without replacing the baseline |
| M2 | Conversion and transmutation boxes, comfortable resonant-tuning cues, REBAL, relaxation, Three.js and Blender component implementations | All typed actions, deterministic seek, reduced motion, selectable variants and actual visual review |
| M3 | Energy Bar Tool, original labeled body-map schematic, symbolic Focus transitions, timeless space and neutral exploration | Reviewed semantics, accessibility and component-level demonstrations |
| M4 | Actual approved OCF/Farfield adapters and consented audio, stems, localization and measured timing | Exact authorized source, L/R integrity, source-language and timing receipts, English regressions |
| M5 | Reusable verified offline pack and mobile hybrid runtime | Actual phone local playback with native audio master, seek/background/route recovery, thermal and sync measurements |
| M6 | Optional local AI nature references/short shots and approved models | Hardware and license review, measured local benchmark, continuity QA, procedural fallback always retained |
| M7 | Full original sessions, app/website catalog integration and releases | Full 20-minute E2E, signed/checksummed distribution only after approval, privacy, source/asset and device gates |

## Deterministic clock

Use absolute integer milliseconds from the authored session and a rational video frame rate; compile frame and 48 kHz stereo sample bounds from absolute positions. Scene/event intervals are half-open. The compiler rejects gaps, overlaps, unsupported actions and unresolved anchors instead of guessing. A visual transition blends within the scheduled interval; it does not shorten the total session. The pilot timeline is 0–45 s forest, 45–150 s meadow, 150–180 s return. Captions are original text, not translations of a source recording; measured narration is not part of M1.

Later audio integration must use the actual native playback sample clock rather than independent visual timers. Visual pause/seek and fallback never alter the audio signal. OCF preparation and Farfield transition behavior comes from authorized, versioned actual adapters; do not reconstruct signals or infer an unsupported Focus bed.

## Procedural and offline boundaries

The mandatory M1 foundation requires no visual model, Blender, Three.js, browser, mobile device, music, network provider or GPU. The deterministic registry evaluates state at absolute time. Original procedural scenes represent illustrative landscapes; no biometric, physiological or diagnostic interpretation is implied. Preview colors/motion should remain gentle. The optional native-resolution CPU matte shares the original CLI/ledger and the local Blender nature proof shares the source compiler and component state, using its own private verified frame checkpoint store. They remain explicitly separate renderer tiers, with the Blender proof using only the approved local CC0 cache and executable. The eventual Three.js live and broader Blender preparation component implementations should share semantic states but need not have identical pixels. Unsupported mobile graphics must have a static/prebuilt fallback without interrupting audio.

Future AI experiments are optional, local, explicitly opted in, and use only separately verified models/assets with provenance and licenses. No automatic model, private voice or media downloads. Hosted CPU source verification does not require remote GPU inference. No protected recordings, audio derived from copyrighted music, copyrighted melodies, or unauthorized voice synthesis.

## Durable work and release gates

The job store lives in a persistent user-selected state directory, not a temporary source checkout. A completed work unit is reusable only when its input identity and artifact hash match. Cancellation, timeout, invalid data, stale leases and corruption must remain observable. Avoid storing real local paths and private data in shared artifacts. Output generation does not publish; do not commit large media, model weights, private source assets, or runtime state.

Verification checks actual media via the available local FFmpeg tools, including exact source sample count, frame count, independent channels, encoded duration, and captions. Lossy AAC is not bit-identical to source PCM. Real phone/graphics performance and subjective review remain separate from CPU source checks. Any existing OCF Core/App/site integration is a separate approved change.
