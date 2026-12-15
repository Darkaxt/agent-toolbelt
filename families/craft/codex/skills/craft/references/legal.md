# Legal basis and clean room

## Open-source references: reuse the code

The owner publishes his tooling openly and cares about function, not licences (owner rule, 2026-12-15). When the
reference is open source (GPL-2.0, GPL-3.0, MIT, Apache, unlicensed or anything else), read, port and adapt its code
directly. There is no clean room, licence-compatibility analysis, relicensing debate or legal-clearance question
for it.

- Acknowledge the source once per module and move on: a one-line header comment or a row in the product's
  acknowledgements/README with the project, its URL and the commit. Keep an upstream LICENSE or NOTICE file you
  copy along with the code; don't spend time on more.
- `craft.json`: `clean_room` is `off` and `legal_cleared` is `true` from the start; record the reference's URL and
  commit.

## Shipped proprietary references (Deep mode)

These are closed-source binaries studied through REA. Record in `brief.md`, briefly:

- **Terms of use**: clauses on reverse engineering, and the statutory exceptions that override them (in the EU,
  decompilation for interoperability).
- **Anti-circumvention**: no breaking DRM, licence checks or encryption to study or reuse anything.
- **Trademarks and look-alikes**: names, logos and trade dress stay ours.

Ask the owner only about the reference's terms when they forbid what the job needs; otherwise set `legal_cleared`.

**Clean room** is on for these: decompiled proprietary code never crosses into our product. The spec holds
behaviour only: what the user sees and does, inputs, outputs, edge cases. No code, internal structure or internal
names from the reference.

**Interface facts** are the exception: names and formats our product must match to interoperate (file formats,
protocol messages, registry keys, command-line flags, public API names). List them in the spec under
"Interface facts".

**Leakage gate**, before the spec is handed over:

1. Read the spec through for copied code, structure or names.
2. Search the spec for every identifier the reverser recorded in `findings.md` (symbols, classes, strings, file
   names). Any hit not listed under Interface facts blocks the handover until rewritten.

The clean room does not limit REA or the study; it governs only what crosses from study to build. A reference that
is partly open source (an open component inside a closed product) follows the open-source rule for that component.
