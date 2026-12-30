---
name: spec-gated-implementation
description: Use for non-trivial implementation work that must start from a specification, proceed through a compact staged plan, reuse existing user authorization, track each stage and bug as a GitHub issue, reconcile every stage against the specification, and close all blockers and tracked deferrals before completion.
license: MIT
metadata:
  kind: management
  roles: "manager, service"
  version: "0.13.4"
  compatibility: Instruction-only workflow for Codex, Claude, and other agents that can maintain project documents and run verification.
---

# Specification-Gated Implementation

Keep the authoritative specification, not the staged plan, as the source of truth throughout implementation.

Skip this workflow for trivial one-step edits or purely read-only investigation. Use it for features, projects, migrations and other multi-stage work.

Applicable standing instructions govern authority, stage statuses, parking and
delivery. This skill supplies reconciliation techniques, not permission to add
approvals, delegation, release authority or new scope.

## Read by phase

| Moment | Read |
|---|---|
| before you write or change a specification or plan, also for work based on an existing program | [planning](references/planning.md) |
| setting up, taking over or first updating stage issues | [GitHub issues](references/github-issues.md) |
| a stage spans several layers, a part goes to a worker, or the same broad read is about to repeat | [context](references/context.md) |
| before a stage's first build or test run, and after a failed one | [build and validate](references/build-and-validate.md) |
| before you start a stage or fill a free worker place, a gap stays open, or a stage cannot go on | [gaps](references/gaps.md) |
| a stage is verified, and before you call the plan complete | [closing](references/closing.md) |

The rest of this file binds all the time.

## 1. The Specification Rules

Do not silently weaken, reinterpret, or remove a requirement. Only an explicit user decision can revise the specification's required behavior or scope, subject to higher-priority constraints. Ordinary wording corrections that preserve requirements do not require new approval.

- **No implementation without a specification and a plan** in which every requirement has a stage. Authorization
  the user already gave for that scope stays valid: never ask for it again. A request only to assess, review,
  design or specify is not authorization: without one, stop after the plan and ask once. This also holds for a
  plan you resume or take over.
- **Updated instructions.** When the standing instructions or this skill changed during a task, reread them before
  you continue; its scope and authorization stay as they were.
- **Work based on an original** starts from the list of everything it offers. Leaving a row out follows the
  planning reference, never a `Ruling:`.
- **Everywhere it applies.** Before you add, change or fix something, or take in an upstream change, list every
  way in and every sibling product where a user could expect it, also places with separate code and no
  link to it yet. A new source, provider, format or the like gets all that those in place have, in the same workflow. Each gets a requirement and a check of its real result, or a valid reason. The planning
  reference says how to search and which reasons count; for a small fix the list is one line.
- **Status lives in the stage issues, never in the plan** or a local file: a short `Current state` with the next
  action, and one checkbox per criterion, ticked only with evidence. Update it at checkpoints and always before
  pausing or handing over, and read it first after a compaction. Only the plan's owner writes it.

Do not create a new document, stage, issue or checkpoint report for each component or small edit.

## 2. Run The Stage Loop

For every stage:

1. Implement only the planned stage scope, with at most one ACTIVE stage in the whole project, whoever does
   the work. Nothing of a later stage is built, tried or handed out before this one is delivered, and broken
   delivered work comes before any new stage. A free worker is no reason ([gaps](references/gaps.md)).
2. Prioritize the narrowest required integrated workflow and its remaining acceptance criteria.
3. Check source-stage criteria by inspection. Open the compilation boundary (section 3) only after the stage's source reconciliation; then validate the integrated outcome against its assigned criteria and inspect actual evidence.
4. Re-read the authoritative specification, not only the plan.
5. Compare the delivered behavior and evidence with every applicable requirement.
6. Update the stage issue and classify every required gap as a `blocker` or `tracked_deferral`.
7. Resolve all blockers, rerun verification where needed within the compilation boundary, and reconcile again before ordinary advancement.
8. Complete deferrals in their assigned stages, before dependent work needs them.
9. Perform the stage-closure refactoring assessment ([closing](references/closing.md)) before ordinary advancement; resolve any current-acceptance finding within the current stage.

Do not pass a stage merely because its tasks were checked off. The stage passes only when the specification comparison supports it.

### Rulings, Not Stalls

Conflicts, ambiguities and plan defects that the specification does not settle
are yours to decide; do not stop to ask. Leaving out part of an original, or a place
where the change applies, is not one of them (section 1). Record each one in a stage issue comment as
`Ruling: <what you decided> - <why> - <what it costs if wrong>` and continue.
A deviation from the plan without a ruling is a decision made in secret. Stop
and ask only for an irreversible or destructive action, a security-sensitive
action, a change to required behavior or scope (section 1), or a specification
so broken that every path forward is a guess.

Keep long build and test output in a log file; read its tail and failures.

## 3. Implement, Build And Report

- Validation is per complete feature. Do not compile, run compiled tests or launch the changing application
  before the stage's source is complete and wired, also not indirectly through hooks, CI or launch wrappers.
  Text and schema checks are fine. Each stage ends with its own build and validation.
- Record **source ready for validation** in the stage issue before the first build. A correction after a failed
  build uses the original ticket; never rename a stage or switch launchers to get another build.
- Reuse results while nothing relevant changed, otherwise rerun the affected checks; the full suite when risk or
  an explicit requirement calls for it. Never skip a required integration or recovery check.

### Truthful Progress

Keep stage status separate from source readiness and validation state. Report
source implemented but unvalidated, validation running (original operation ID),
failed (observed cause and remaining correction), or verified (applicable result).
Only verified acceptance closes the stage. Never claim finished implementation
while known wiring/platform/integration work remains, report an old green result
as current, or repeat a stale completion claim while doing more implementation.
Correct an invalidated earlier claim immediately and update the stage issue.
When status is unchanged, say so; compilation time is not delivered progress.

## 4. Classify Gaps Correctly

Missing required work is a `blocker` or a `tracked_deferral`; there is no third bucket. Read [gaps](references/gaps.md)
before you mark a stage BLOCKED, move required work to another stage, or advance with a known gap.

- A blocker keeps the stage open: fix it before advancing. BLOCKED needs a named condition that cannot be resolved
  now, not slow or difficult work, and dependent work does not start.
- A deferral has a named later stage, a reason and a check, sits as a checkbox in that stage's issue, and is only
  valid when nothing in the current stage depends on it. It is done before dependent work and before completion.
- Required work never becomes "out of scope" without the user's explicit decision.

## 5. No Completion Claim With Open Gaps

The plan is complete only when every stage issue is closed on evidence, the whole specification has been
reconciled again, blockers and tracked deferrals are both zero, and the fresh final review is done (the auditor
skill's audit when the outcome is deployed). The steps are in [closing](references/closing.md).

## Related Skills

- Use brainstorming when requirements or product direction are still ambiguous; its approved design becomes the specification here.
- Before a stage or a part of one goes to a worker, read [context](references/context.md) for its brief.
- Use systematic-debugging for unexpected behavior or failing verification.
- Use verification-before-completion before any success claim.
