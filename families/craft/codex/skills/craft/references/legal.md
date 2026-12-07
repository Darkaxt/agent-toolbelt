# Legal basis and clean room

This is a checklist for the owner to decide on, not legal advice.

## Legal basis (every job, in brief.md)

The licence only governs copying the reference's code. Record, for the owner's decision:

- **Licence**: what it allows (reuse with attribution, copyleft obligations, no licence at all for shipped products).
- **Terms of use**: clauses on reverse engineering, and the statutory exceptions that override them (in the EU,
  decompilation for interoperability).
- **Anti-circumvention**: no breaking DRM, licence checks or encryption to study or reuse anything.
- **Patents**: a rebuilt feature can still infringe; note known patents.
- **Trademarks and look-alikes**: names, logos and trade dress stay ours.

A job the owner hasn't cleared stays at study: no spec, no build. Set `legal_cleared` in `craft.json` when cleared.

## Clean room

On by default for every job. Off only when the reference's licence explicitly lets us reuse its code in our product
(for example MIT or Apache code into an MIT product, with attribution); record that licence in `craft.json`.

**Partial.** The owner can turn the clean room off for a named subset only (for example the per-package-manager
adapters, with UI and settings our own) when the licence allows reusing that code. Record in `craft.json` the
subset paths, the pinned commit and the licence (`clean_room`: `partial`). The integrator may read exactly those
paths at that commit, read-only. Code taken from them keeps an attribution header and is listed in a vendor manifest
in our repository (source, commit, licence, files). Everything outside the subset stays clean room: the leakage gate
runs on the whole spec, and identifiers from the subset pass only in the rows that build it.

With the clean room on, the spec holds behaviour only: what the user sees and does, inputs, outputs, edge cases.
No code, internal structure or internal names from the reference.

**Interface facts** are the exception: names and formats our product must match to interoperate (file formats,
protocol messages, registry keys, command-line flags, public API names). List them in the spec under
"Interface facts".

**Leakage gate**, before the spec is handed over:

1. Read the spec through for copied code, structure or names.
2. Search the spec for every identifier the reverser recorded in `findings.md` (symbols, classes, strings, file
   names). Any hit not listed under Interface facts blocks the handover until rewritten.

The clean room does not limit REA or the study; it governs only what crosses from study to build.
