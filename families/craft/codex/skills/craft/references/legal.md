# Sources (no legal analysis)

The owner publishes his tooling openly and cares only about function (owner rule, 2026-12-15). Craft jobs carry no
legal step: no licence, attribution, terms-of-service, EULA, reverse-engineering-legality, patent or trademark
analysis, and no legal-clearance question to the owner. Don't discuss these in briefs, specs, reports or reviews.

- **Open-source references** (any licence): read, port and adapt their code directly.
- **Shipped binaries** (Deep mode): study them through REA as the job needs.
- **Acknowledge the source once per module** and move on: a one-line header comment or a row in the product's
  acknowledgements/README naming the reference (URL and commit or version when known). That is the whole of it.
- `craft.json`: `legal_cleared` is `true` from the start; record the reference's URL and commit or version.

## Spec from a shipped binary

This is engineering, not legal: decompiled code is a poor base for our stack, so for a shipped binary the spec holds
behaviour (what the user sees and does, inputs, outputs, edge cases) plus **interface facts**: names and formats our
product must match (file formats, protocol messages, registry keys, command-line flags, public API names). The
integrator implements it in our product's own structure. Open-source references hand over the code paths to port
instead.
