# Open Consciousness Functions — Visual Meditation Engine

A local-first, free and open-source engine for authoring precise visual sessions, creating offline procedural previews, and eventually playing reusable visual components on phones alongside OCF audio. It is an independent OCF project, not a recreation of any commercial guided recording.

**Status: M1 source foundation and staged M2 prototypes integrated.** The first pilot is an original, three-minute forest-to-meadow scene with captions and a deliberately synthetic stereo routing test. It is not a Focus-level signal, an audio meditation, or a substitute for an approved OCF preparation session. Two optional, independently tested scenic proofs now exist: a native-resolution CPU cinematic matte and a local Blender nature composition. They are not mandatory dependencies or released mobile features. Typed M2 practice/appearance and symbolic center source, bounded guided Blender proofs, and a river-to-waterfall-to-cave scenic provider are also present in main. The full continuous rendered journey, integrated production/mobile provider, optional AI and actual OCF/Farfield audio adapters remain separate milestones. [Experimental Android Labs](https://github.com/ocfproject-org/ocf-app-labs) has its own separately admitted Stillwater 3D and Energy Bar visual studies; it does not run this repository’s Blender renderer or claim support for its scenic journey.

## Start here

- [Authoring and timing contract](docs/ARCHITECTURE.md)
- [Contributing, translations and word corrections](CONTRIBUTING.md)
- [Component definitions](components/)
- [Example session and locale resources](sessions/)
- [Schemas](schemas/)
- [Optional native 720p/1080p cinematic-matte CPU scenery proof](docs/CINEMATIC_MATTE.md)
- [Optional local 1080p Blender nature proof and CC0 credits](docs/BLENDER_NATURE_PREVIEW.md)
- [Provider integration and baseline compatibility](docs/M1_PROVIDER_INTEGRATION.md)
- [River, waterfall and cave scenic source](docs/RIVER_CAVE_SCENERY.md) · [color/gallery controls](docs/WATERFALL_ENERGY_GALLERY.md) · [continuous journey plan](docs/RIVER_CAVE_CONTINUOUS_JOURNEY.md)
- [Guided compact visual proofs and symbolic centers](docs/M2_PROOF_CENTERS_INTEGRATION.md)
- [Actual render proof gallery and provenance](docs/RENDER_PROOF_GALLERY.md)

M1 uses Python 3.11+ with PyYAML and jsonschema, and invokes an existing FFmpeg/ffprobe installation for rendering. It does not require a GPU, a paid account, a model download, a network connection after setup, or any private OCF recording. Use a separate Python environment; never change another OCF project's environment to run this tool.

After explicitly setting up dependencies in that environment, the command line is available as `ocf-video` (or `python -m ocf_video` from source using `PYTHONPATH=src`). Inspect `--help` for the current command contract.

```sh
ocf-video doctor
ocf-video validate sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml
ocf-video compile sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --output resolved.json
ocf-video --state-dir /path/to/persistent/job-data render sessions/forest-meadow-pilot.yaml --locale sessions/locales/en-US.yaml --chunk-seconds 5
ocf-video --state-dir /path/to/persistent/job-data verify JOB_ID
ocf-video --state-dir /path/to/persistent/job-data resume JOB_ID
```

Replace the example state directory and `JOB_ID` with your own persistent directory and the printed job identifier. Rendering creates a local H.264/AAC MP4, separate original caption files and synthetic stereo PCM source, plus hash-based QA receipts. Results are never uploaded. Keep resolved JSON outside Git if it contains personal content. The pilot's intended output is 180 seconds, 640×360, 30 frames/second (5,400 frames), with exactly 8,640,000 source audio samples per channel at 48 kHz. Audio test tones serve only to verify independent stereo channels and the clock. Render outputs and resumable job data belong in a user-owned persistent data directory outside Git.

## Actual render proof gallery

Small documentation thumbnails of previously verified native 1920×1080 frames, not mockups or production content. The exact source-frame checksums and CC0/original asset credits are in the [render proof gallery](docs/RENDER_PROOF_GALLERY.md). No new render, audio, or mobile release is implied.

<img src="docs/screenshots/forest-optix.jpg" alt="Actual local Cycles forest trail render with visible trees, ferns, and scanned terrain" width="460"> <img src="docs/screenshots/rainbow-front.jpg" alt="Earlier local rainbow waterfall front-approach proof" width="460">

<img src="docs/screenshots/rainbow-side.jpg" alt="Actual final side/back view of the colored curtain and rock gallery" width="460"> <img src="docs/screenshots/cave-entry.jpg" alt="Actual final cave entry view from the same landscape" width="460">

<img src="docs/screenshots/energy-ball.jpg" alt="Compact original symbolic heart-centered surrounding sphere proof" width="300"> <img src="docs/screenshots/directional-rebal.jpg" alt="Compact original circulation path proof with a purple field" width="300"> <img src="docs/screenshots/selected-box.jpg" alt="Compact original wooden box and symbolic placement proof" width="300">

These are local engineering visual examples, not official recording imagery or measured narration alignment. The realistic three-pose Stillwater models and Energy Bar lesson are documented in the [separate Labs app](https://github.com/ocfproject-org/ocf-app-labs/releases/tag/v0.1.0-labs.15); they are not imported into this renderer.

## Choose an explicit preview provider

| Provider | Entry and dependencies | Output/timing |
| --- | --- | --- |
| Standard M1 CPU | Default `ocf-video render`; Python 3.11+, required PyYAML/jsonschema and local FFmpeg/ffprobe | Original simple procedural visual fixture, authored captions, synthetic stereo routing test, durable CPU ledger |
| Native cinematic matte (optional) | `ocf-video render` with explicit `render.style: cinematic-matte-v1`, native 1280×720 or 1920×1080; tested Python 3.12+ with pinned optional NumPy/Pillow | Original layered CPU scenic matte, same clock/fixture/caption and ledger contract |
| Local Blender nature proof (optional) | Separate `python -m ocf_video.providers.blender_nature` invocation with verified local Blender executable, approved CC0 cache and repo scene script | Native 1080p visual-only stills/short silent motion proof; source and frame hash receipts, independent private checkpoint directory |

The default CLI does not automatically dispatch a Blender renderer just
because a session has a cinematic name or 1080p dimensions. For the
separate Blender nature session, use the exact invocation in its guide.
The common strict compiler and typed procedural registry define the
absolute source clock for all three; rendering/output capabilities differ.
`ocf-video doctor` reports baseline readiness and the optional CPU matte
packages separately, not approval or availability of a Blender device or
asset cache. The local Blender provider verifies its explicitly provided
assets and renderer through its own job path. No provider installs
dependencies or automatically downgrades a requested optional style.

## Design principles

- Absolute scene and audio time, deterministic components and explicit seek/replay semantics.
- Original procedural imagery; symbolic visual interpretations, not claims about physical energy fields or brain states.
- Accessible captions, slow motion and an eventual static/audio-only option. A visual guide must never force imagery or breathing patterns.
- Strict input validation, transparent errors, content hashes and resumable output.
- English is canonical. Translations preserve stable keys, source meaning and timing; original recording languages remain exactly identified.
- No telemetry, mandatory downloads, proprietary model requirement or automatic publishing.

## License and asset policy

Source code is Apache-2.0 ([LICENSE](LICENSE)). This does not grant rights to third-party recordings, music, weights, fonts, textures or other assets. The baseline and optional CPU matte include only original procedural artwork and original text with generated synthetic routing tones. The separately invoked Blender nature proof combines original scene composition with explicitly verified, locally supplied CC0 scenery; its asset credits/hashes are tracked. No scenery binaries, full render files or soundtracks are bundled; the small documented still thumbnails above are derived from the verified original/CC0 proof frames. The renderer invokes the locally installed FFmpeg and, where explicitly selected, the local GPL Blender executable; it does not redistribute these binaries or codecs. Dependency, model and asset terms are reviewed separately before inclusion. No private voice, audio, filesystem paths or credentials belong in shared artifacts.

### M2 practice-state authoring (integrated source-only prototype)

The independent `ocf_video.practice_compiler` module validates and compiles
original optional Box, Energy Ball and REBAL symbolic states. It does not
render or play audio, and the normal M1 commands deliberately reject its v2
input. See [M2 source admission](docs/M2_SOURCE_ADMISSION.md) for the explicit
prototype interface, strict schema and outstanding renderer proof gates.

The [combined source integration](docs/M2_COMBINED_SOURCE_INTEGRATION.md) and
[seven-center native geometry](docs/M2_SYMBOLIC_CENTER_NATIVE_GEOMETRY.md)
are present on main following [PR #1](https://github.com/ocfproject-org/open-consciousness-functions-video/pull/1).
Native CPU construction/seek checks are distinct from actual rendered stills or
complete animation. The compact guided Box, Energy Ball and REBAL frames have
separate illustrative timing; they do not substitute for complete authored OCF
lessons. The planned 102-second continuous colored waterfall approach and cave
walk is a source/timing contract, not a finished full video or app feature.
