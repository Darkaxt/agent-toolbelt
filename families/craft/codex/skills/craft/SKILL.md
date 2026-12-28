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
| Reverser | `<orch>-rev` (`-rev2`, ...) | openai / `gpt-6.2-sol`, `reasoning_effort` `low`; escalates per item along the ladder in "Driving the reverser" |
| Integrator | `<orch>-int` | gemini / `gemini-4-neon`, `low` (or `medium`, see roles) |

- The product's owner thread opens the orchestrator for a job; without one, the manager thread does. That thread is
  the **opener**.
- `<job>` is the job folder name, a lowercase slug of product and reference (`pathweft-unigetui`): the folder is
  `E:/Craft/<job>` and the orchestrator is `craft-<job>`. The opener picks it and puts it in the orchestrator brief;
  nobody renames it later. Role threads always take the orchestrator's **actual** thread name as prefix (`<orch>-rev`,
  `<orch>-int`); parallel or later reversers are `<orch>-rev2`, `<orch>-rev3` and so on.
- Threads opened by another thread start muted, and the owner talks in the opener's tile. So the orchestrator never
  asks the owner directly: it sends each batch of questions to the opener with `message_thread`, and the opener asks
  the owner in its own chat and sends the answers back.
- Only the orchestrator opens threads. Role threads open no threads, agents or nested CLI sessions.
- Claude and GPT threads read `~/.claude/skills`; Gemini reads only `~/.agents/skills`. Check that
  `~/.agents/skills/craft` exists before opening the integrator; agy reads skills when a conversation starts.

## Job flow

1. **Open the job.** Create the job folder from [notebook](references/notebook.md), write `brief.md` with the owner's
   goal and the reference's source (URL and commit or version). There is no legal step: no licence, ToS,
   attribution or reverse-engineering question ([sources](references/legal.md)). Write the owner's questions
   (which product, which features, whether the reference may be run) to
   `inbox/<n>.md` and send them to the opener in one message for the owner (see above); record the answers there.
2. **Study.** Open the reverser with the study brief. Open-source references are read as source; shipped binaries
   use Deep mode through REA. Routes per target kind are in [modules](references/modules.md). Findings come back as
   notebook entries with evidence ids.
3. **Gap matrix.** Read our product, then fill `gap-matrix.md` with our status: one row for every function, value and
   range, state, command, shortcut, menu entry and message of the features the owner asked for (spec-gated-implementation,
   "Work Based On An Original"), not one row per area. Ask the owner for priority, and for scope when his request
   leaves it open, in one message per study round, through `inbox/` as in step 1. Only his answer, quoted in the row,
   or a better feature already in place takes a row out; an unanswered row stays in.
4. **Spec.** Write `spec/` so that every row is present, better, out of scope by his words, or has a requirement. Send
   the matrix and the spec to the product's owner thread: its manager has them audited (auditor skill, approach audit)
   before the integrator builds pages or controls. For an open-source reference, point the integrator at the code to
   port. For a shipped binary, write behaviour plus interface facts ([sources](references/legal.md)).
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
prediction before testing it. Public syntax the reference never exercises (a CLI subcommand or API
call known only from documentation) is labelled candidate: unverified, and it needs a fixture or a cited document
before it becomes a contract in the spec. Read summaries first, then page into detail. The orchestrator keeps `handoff.md`
current so a compaction or a new thread can resume; role threads never write it.

## Driving the reverser

- **Bounded items.** Split a study into items one reverser can finish: one area or subsystem, a few checklist
  questions. A large reference (thousands of files) gets several reversers in parallel, split by area, each with
  its own evidence-id prefix (`R2A-`, `R2B-` ...) so their findings never collide.
- **Escalation ladder.** The owner set it himself for this role (2026-12-07), so it is a named exception to the
  delegation standard's worker rotation, retry and refusal rules: open reversers with `open_thread`
  and `reason: owner`. Every item starts on `gpt-6.2-sol` at `low`: it saves quota, and bounded items
  usually finish there. Escalate per item, never globally, and start the next item at the bottom again. The two kinds of
  failure take different paths:
  - *Did not deliver* (partial output twice, or a turn that ends with nothing written): end the thread and reopen the
    item on the next rung, `gpt-6.2-sol` `low` -> `gpt-6.2-sol` `medium` -> `gemini-4-neon` `low` -> `gemini-4-neon`
    `medium` -> redesign the approach.
  - *Refused* (`REFUSED:`) on any of those four rungs: reopen the item on Daybreak, `gpt-6.1-sol-daybreak`, at the effort
    of the rung that refused (`low` or `medium`), as in [refusals](references/refusals.md). A refusal is about what
    the item asks, not how hard it is, so an item that already needed `medium` keeps it. If Daybreak refuses or does not deliver, redesign the approach.
- **Never `high`.** On the Skyrim work it added noise, and low and medium gave about the same output.
- **Redesign the approach** means stop escalating and change the item: split it smaller, rescope it to the behaviour
  we need, or change the route (source reading or REA). Record why in the approach-recovery ledger and tell the
  owner. Record every rung and its reason in `journal.md` and the stage report.
- **Gemini rungs.** A Gemini reverser gets the same brief as its second turn (see roles.md) and must send its report
  with `message_thread`; its skills come from `~/.agents/skills`.
- **Several turns.** GPT reversers stop at a per-turn budget and checkpoint. Expect it: answer each checkpoint with a
  short continue message that restates the remaining items in priority order, and ask for a report only when the
  item is done or the thread nears its context limit.

## Storage

- Job state: `E:/Craft/<job>/` (small text files); archived to `G:/Archive/craft/<job>` when finished.
- Disposable unpacking and captures: `E:/Temp/craft/<job>/`. Native, I/O-heavy scratch (REA, builds, worktrees):
  `D:/Temp/craft/<job>/`, cleaned with transactional-cleanup on its last use.
- Other products' internals, captures and findings are private: summaries only in public places.
