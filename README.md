# Open Consciousness Functions — Visual Meditation Engine

A local-first, free and open-source engine for authoring precise visual sessions, creating offline procedural previews, and eventually playing reusable visual components on phones alongside OCF audio. It is an independent OCF project, not a recreation of any commercial guided recording.

**Status: M1 foundation development.** The first pilot is an original, three-minute forest-to-meadow scene with captions and a deliberately synthetic stereo routing test. It is not a Focus-level signal, an audio meditation, or a substitute for an approved OCF preparation session. Two optional, independently tested scenic proofs now exist: a native-resolution CPU cinematic matte and a local Blender nature composition. They are not mandatory dependencies or released mobile features. Reusable preparation components, Three.js/Dart mobile integration, optional AI and actual OCF/Farfield audio adapters remain later milestones.

## Start here

- [Authoring and timing contract](docs/ARCHITECTURE.md)
- [Contributing, translations and word corrections](CONTRIBUTING.md)
- [Component definitions](components/)
- [Example session and locale resources](sessions/)
- [Schemas](schemas/)
- [Optional native 720p/1080p cinematic-matte CPU scenery proof](docs/CINEMATIC_MATTE.md)
- [Optional local 1080p Blender nature proof and CC0 credits](docs/BLENDER_NATURE_PREVIEW.md)
- [Provider integration and baseline compatibility](docs/M1_PROVIDER_INTEGRATION.md)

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

Source code is Apache-2.0 ([LICENSE](LICENSE)). This does not grant rights to third-party recordings, music, weights, fonts, textures or other assets. The baseline and optional CPU matte include only original procedural artwork and original text with generated synthetic routing tones. The separately invoked Blender nature proof combines original scene composition with explicitly verified, locally supplied CC0 scenery; its asset credits/hashes are tracked, but binary assets and preview media are not bundled. The renderer invokes the locally installed FFmpeg and, where explicitly selected, the local GPL Blender executable; it does not redistribute these binaries or codecs. Dependency, model and asset terms are reviewed separately before inclusion. No private voice, audio, filesystem paths or credentials belong in shared artifacts.

### M2 practice-state authoring (source-only draft)

The independent `ocf_video.practice_compiler` module validates and compiles
original optional Box, Energy Ball and REBAL symbolic states. It does not
render or play audio, and the normal M1 commands deliberately reject its v2
input. See [M2 source admission](docs/M2_SOURCE_ADMISSION.md) for the explicit
prototype interface, strict schema and outstanding renderer proof gates.
