# Craft

Study a reference product, build what it does into one of our products, and check the result against it, as
Reframe role threads: a Claude orchestrator, a GPT reverser and a Gemini integrator. Deep mode studies shipped
binaries through REA behind the LLM Coordinator gate. Method and module list adapted from
storytold/craft-anything (Apache-2.0/MIT); no code from it.

One canonical instruction-only skill works with Claude, Codex/GPT and Gemini (agy):

`codex/skills/craft`

Copy that folder to `~/.claude/skills/craft`, `~/.agents/skills/craft` (required for Gemini threads) and
`~/.codex/skills/craft`. It has no runtime package or CLI; it relies on Reframe's thread tools, the Coordinator
gates, REA, Claude in Chrome, approach-recovery-ledger and transactional-cleanup.

The design is `docs/superpowers/specs/2026-12-07-craft-design.md`.
