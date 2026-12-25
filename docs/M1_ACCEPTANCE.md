# M1 local acceptance — original procedural pilot

This is a **development acceptance receipt**, not a production release, guided exercise, actual Focus audio, or a claim of completed mobile/AI support. The underlying integration source at the time of the run was `b014571be64ae32cf3fddfb96dbf423fa3358201`.

## Real local run (2026-12-25)

The actual CLI compiled the original authored example and ran all 43 durable DAG tasks, including 36 five-second H.264 scene chunks, independent synthetic stereo PCM, caption files, storyboard, final composition and hash/QA checks. Every task succeeded on its first attempt. A separate CLI invocation verified the complete artifact manifest and decoded media. A subsequent resume retained every admitted artifact's hash and attempt count, rather than re-rendering completed tasks.

| Check | Observed result |
| --- | --- |
| Original duration / frame rate / resolution | 180 s / 30 FPS / 640×360 |
| Exact decoded video frames | 5,400 |
| Stereo source sample rate / independent channels | 48 kHz / 2 |
| Exact WAV source samples per channel | 8,640,000 |
| MP4 audio **presentation** samples per channel | 8,640,000 |
| Ordinary AAC decoder trailing padding | 512 samples/channel, distinct from presentation interval |
| Synthetic fixture frequencies | Left 431 Hz; right 613 Hz; no measured channel swap |
| PCM source / AAC true peak | −32.0 / −31.2 dBTP |
| Scene boundaries | Frame 1,350 and 4,500; sampled decoded mean RGB boundary change 0.7753 and 0.8048 |
| Captions | Four original non-overlapping authored slots; SRT and WebVTT |
| Measured CLI wall time / maximum RSS | 28.28 s / 103,972 KiB on the verified reference laptop |
| Local complete source suite | 64 passed, 77 subtests passed |
| Local measured coverage baseline | 89.0588% statements (1,514/1,700); 79.5752% branches (487/612) |
| Independent visual check | 12 actual decoded frames; smooth forest/meadow fade, continuous still return |
| Local real corruption recovery | Deliberately corrupt synthetic six-second chunk; verification rejects; resume requeues only affected chunk, composition and QA |
| Full pilot artifacts | Retained in local persistent state; no media committed, no publication |

Environment: Python 3.12.3, PyYAML 6.0.3, jsonschema 4.26.0, FFmpeg/ffprobe 6.1.1, Linux x86-64, i7-11800H. The RTX 3060 Laptop GPU was independently detected with 6 GB VRAM, but the pilot used **CPU only**. The time and memory numbers are observations for this exact low-motion, low-resolution procedural pilot, not estimates for Blender, mobile graphics or AI generation.

A second review independently rehashed all 43 admitted task artifacts and compared four SRT/VTT caption texts and timing against the compiled source. It visually reviewed actual decoded scene starts, transition midpoint, meadow and return frames. Captions are separate, not burned into the video. The visual representation is intentionally minimal and only 2D.

The measured new-project coverage baseline is reported, not an agreed release floor. The existing Core gates of 89.5% statements and 84% branches are independent and unchanged.

The decoder padding is not a source or presentation duration failure. AAC is lossy; the three tested one-second windows preserve intended independent frequency/phase within measured tolerances, not bit-for-bit PCM. No listening claim, medical efficacy or broad visual safety claim is made. Actual frame sampling checks the first/last/middle and scene boundaries; this is not per-frame optical flow, a full cinematography assessment, or a mobile-device benchmark.

## Local artifact identities (engineering fixture)

| File | SHA-256 |
| --- | --- |
| pilot.mp4 | `5f37494a572caf757671292ccb0f607058a3397ea5c1e15f184bc81d60bdee36` |
| stereo-fixture.wav | `971f5d102718a4c9146e2fd54cc071c99b83b78a21306a274b42ae5f6ede9836` |
| captions.srt | `fb4f04ed3b9790de7ea847eab274f752862218a04fd37be9d48f9c52633452c6` |
| captions.vtt | `ddbeae7a2dee69c3b649e49776ae07d7393f366345101375784980e98d2e7088` |
| qa.json | `c9e26ee51b6f7e6ce93a761f707b0112999ababbf535139408caf6ef9e47c247` |

Hashes describe the actual local rendering, not a promise of byte-identical H.264/AAC output across versions or platforms. The compiler/clock and source-state evaluation are deterministic. The source and tests do not require or bundle external licensed scenery, music, narration, models or private media. Re-run using the README commands and your own persistent state directory.

## Remaining boundaries

- Cross-platform hosted CPU source verification must run on the final draft; optional FFmpeg skips are explicitly reported by platform.
- This is simple 2D raster scenery, not a 3D walk, real guided OCF preparation, or AI-generated cinematic journey.
- Actual OCF/Farfield audio, measured localized narration, all preparation components, GLB/Blender/Three.js and phone/runtime import are future milestones.
- A model, dependency installation on the personal machine, voice consent, production release or existing product integration requires its own authorization and acceptance gates.
