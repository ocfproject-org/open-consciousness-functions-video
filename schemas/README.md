# Versioned JSON Schemas

The canonical Draft 2020-12 JSON files are packaged as Python resources so
the same validation rules are used by a source checkout and installed wheel:

- [M1 session v1](../src/ocf_video/schemas/session-v1.json)
- [Locale v1](../src/ocf_video/schemas/locale-v1.json)

The session schema defines nested scenes, layers, typed parameters, events,
caption slots, fixture audio, and render/accessibility settings. Semantic
cross-reference, clock and locale validation is in the compiler.

These are transitional M1 schemas, not admission contracts for arbitrary
media or executable scene packs. Unimplemented features fail closed.
