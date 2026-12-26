# Seven symbolic centers: separate optional visual roadmap

The user requested each of the seven commonly named chakra centers be
selectable individually, or as a progressive sequence, with customizable
appearance. This separate source-only prototype is a conceptual visual
layout, not a physiological model, anatomical claim, medical recommendation,
canonical OCF exercise or authored narration. No color has a required meaning
and no visual, breath, attention, sensation or belief is mandatory.

`symbolic_centers` supplies stable IDs, localization label keys (no actual new
locale text claimed), approximate conceptual references, normalized silhouette
coordinates and pure state selection. The coordinate convention is compatible
with a small desktop/mobile renderer: X viewer-right, Y toward the external
viewer facing the silhouette, Z up, normalized feet -1 and crown +1. Positions
are intentionally conceptual, not measured sites in a person's body.

| ID | Conceptual reference | Z |
|---|---|---:|
| `chakra-root` | Base of body | -0.60 |
| `chakra-sacral` | Lower torso | -0.36 |
| `chakra-solar-plexus` | Upper abdomen | -0.08 |
| `chakra-heart` | Center of chest | 0.22 |
| `chakra-throat` | Throat | 0.48 |
| `chakra-third-eye` | Brow | 0.78 |
| `chakra-crown` | Top of head | 1.00 |

`CenterSequence.individual(center_id)` selects one center;
`CenterSequence.progressive()` selects all seven in bottom-to-top order.
A caller can construct a progressive ordered subset with explicitly chosen
appearance. Default RGB is unset, and the reusable `AppearanceSelection`
keeps each center's stable object ID and deterministic choice fingerprint.
Only enumerated abstract-field material/texture/style and bounded appearance
values are accepted; no external file, program or shader. Exact selection and
appearance roundtrip independently of time/action state. Renderer/provider
support of those choices is still a separate gate.

No timing is inferred from the request. With no authored holds, selection
uses `state_at_index`, and time-based selection rejects. A caller can supply
explicit integer millisecond visual holds, bounded to two hours total, for
half-open deterministic `state_at_ms` seeks. Those user-authored illustrative
holds are not narration cues or a guided physical practice. Future reviewed
guidance should supply actual text/anchors and accessible/static alternatives
before a real visual provider or mobile runtime is admitted. No actual media,
asset, model, device compatibility or health effect is claimed by these tests.
