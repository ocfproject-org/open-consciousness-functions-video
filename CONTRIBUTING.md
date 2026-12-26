# Contributing to OCF Video

Thank you for helping make OCF's visual tools accessible. You can contribute without knowing any code or using a GPU.

## What to review

| Area | Source to change |
| --- | --- |
| Original session timing and scene actions | `sessions/*.yaml` |
| Words and captions | `sessions/locales/*.yaml` |
| Allowed parameters, timing and identifiers | `schemas/` and the corresponding compiler/registry implementation |
| Procedural renderer, job handling and CLI | `src/ocf_video/` |
| Validation, behavior and regressions | `tests/` |
| User and contributor instructions | `docs/`, this guide and README |

The checked-in English locale is the canonical source. Do not edit it when correcting another language. Keep all stable IDs, cue/action roles, scene order, times, and placeholders intact. Do not paste or reconstruct copyrighted guided recordings or soundtracks. If a translation needs more time, flag it for explicit review rather than shortening the wording or changing the audio clock silently.

## You can submit just one word or sentence

If you do not use Git, submit a GitHub issue with the following information. The maintainer can apply the correction and use AI to complete consistent terminology across affected translations.

```text
Language / locale:
Page, session, caption, or screen:
Stable text key (if known):
Current wording:
Suggested wording:
What the change means / why:
Other uses of the same term, if known:
Native-speaker review: yes / no / unsure
```

A screenshot or example helps if the key is unknown. Do not attach private recordings, personal practice notes, credentials, or other people's content.

## Copyable AI-assisted correction prompt

```text
Correct the OCF Video [LANGUAGE/LOCALE] translations using these reviewed
word fixes. Locate the exact canonical English keys and current locale source
files; use the source context to identify all affected occurrences. Keep
English unchanged. Preserve every stable key, placeholder, punctuation that
has a structural role, scene/caption ID, order and timing. Translate the
complete relevant text, not just one isolated word, and avoid adding claims or
instructions not present in the original. Distinguish the project's original
caption text from original audio or recorded wording.

Output a proposed before/after change list with filename, key, context,
reason, and native-review status. Flag ambiguity or longer text that may need
an explicitly retimed caption/narration slot. Run the current schema,
canonical-key parity and regression tests before proposing a PR. Do not
publish, modify canonical English, access private material or change timing.
Do not claim native review if it has not happened.
```

## Technical contribution workflow

1. Read the current schemas, example and relevant tests before changing source. Use a new isolated branch.
2. Use a separate environment. Dependencies and tools must be explicit; do not install models, download private media, or alter a working system setup for a routine test.
3. Author the change as readable YAML and/or code. Unknown, malformed or unsupported fields must fail clearly. Store output jobs outside the checkout; never commit generated videos, audio, cache data or user-specific paths.
4. Validate the complete locale/session and run the CPU test suite. For renderer changes, run a real FFmpeg fixture and inspect the frame count, source stereo sample count, channel identification, caption timing and actual visuals. Distinguish optional tool skips from passes. For interruptions, verify a restart and a corrupt-cache recovery.
5. Add/update relevant documentation with exact source locations and expected behavior. Ensure all previous English and other locale strings remain unchanged where not part of the request.
6. Submit a focused PR with tests, relevant exact version information, and any unresolved issues. Native-language or human visual review is a separate gate, not implied by passing automated tests. No automatic production publication.

The current M1 source is a foundation: later runtime, optional AI, original audio adapters, package import and a full locale rollout each have their own acceptance gates. See [Architecture](docs/ARCHITECTURE.md).
