---
name: craft
description: Study a reference product, build what it does into one of our products, and check the result against it, as Reframe role threads (Claude orchestrator, GPT reverser, Gemini integrator). Use to absorb another product's features into an existing product of ours, or to start an original take from an open-source base. Deep mode studies shipped binaries through REA.
---

# Craft

Craft replaces hand-reported "make ours do what theirs does" work with a repeatable job: **study** a reference
product, write a **gap matrix** against our product, hand a **spec** to a builder, **build** in a worktree, and
**check** the result against the reference, filing every mismatch as an evidenced issue.

Two kinds of job:

- **Absorb**: bring a reference product's features into an existing product of ours.
- **Original take**: start a new product of ours from an open-source base and reshape it.

## Roles

Each role is its own Reframe thread (read the reframe-threads skill). Briefs are in
[roles](references/roles.md).

| Role | Thread name | provider / model |
| --- | --- | --- |
| Orchestrator | `craft-<job>` | claude / `opus` |
| Reverser | `craft-<job>-rev` | openai / `gpt-6.2-sol`, `reasoning_effort` `low`; `gpt-6-sol-daybreak` on refusal |
| Integrator | `craft-<job>-int` | gemini / `gemini-4-neon`, `low` (or `medium`, see roles) |

- The product's owner thread opens the orchestrator for a job; without one, the manager thread does.
- Only the orchestrator opens threads. Role threads open no threads, agents or nested CLI sessions.
- Claude and GPT threads read `~/.claude/skills`; Gemini reads only `~/.agents/skills`. Check that
  `~/.agents/skills/craft` exists before opening the integrator; agy reads skills when a conversation starts.

## Job flow

1. **Open the job.** Create the job folder from [notebook](references/notebook.md), write `brief.md` with the owner's
   goal, and fill in the legal basis from [legal](references/legal.md). Write the owner's questions (which product,
   which features, legal clearance, whether the reference may be run) to `inbox/<n>.md` and ask them in one chat
   message; record the answers there. A job without legal
   clearance stays at study.
2. **Study.** Open the reverser with the study brief. Open-source references are read as source; shipped binaries
   use Deep mode through REA. Routes per target kind are in [modules](references/modules.md). Findings come back as
   notebook entries with evidence ids.
3. **Gap matrix.** Read our product, then fill `gap-matrix.md`: one row per reference feature with our status. Ask
   the owner for priority and scope in one message per study round, through `inbox/` as in step 1.
4. **Spec.** Write `spec/` for the chosen rows. With the clean room on, apply the leakage gate in
   [legal](references/legal.md) before handing it over.
5. **Build.** Open the integrator with the spec and our product's paths. It works in a worktree, builds and tests
   through the product's gates, commits, and reports. The orchestrator pushes or hands the branch to the product's
   owner thread, which merges and releases. Craft never releases.
6. **Check.** Run every applicable check in [checks](references/checks.md), file mismatches, and loop back to 4
   for the failed rows. `carry_over` re-checks every `present` row after each build.
7. **Finish.** Close role threads (`close_thread` `delete`) after their delivery is checked, clean scratch with
   transactional-cleanup, set `craft.json` status, and archive the job folder to G:.

Refusals by the reverser follow [refusals](references/refusals.md).

## Method

Label every claim observed, derived or inferred. Absence of evidence is not proof of absence. State a hypothesis's
prediction before testing it. Read summaries first, then page into detail. Keep `handoff.md` current so a
compaction or a new thread can resume.

## Storage

- Job state: `E:/Craft/<job>/` (small text files); archived to `G:/Archive/craft/<job>` when finished.
- Disposable unpacking and captures: `E:/Temp/craft/<job>/`. Native, I/O-heavy scratch (REA, builds, worktrees):
  `D:/Temp/craft/<job>/`, cleaned with transactional-cleanup on its last use.
- Other products' internals, captures and findings are private: summaries only in public places.
