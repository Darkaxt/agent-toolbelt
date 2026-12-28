---
name: spec-gated-implementation
description: Use for non-trivial implementation work that must start from a specification, proceed through a compact staged plan, reuse existing user authorization, track each stage and bug as a GitHub issue, reconcile every stage against the specification, and close all blockers and tracked deferrals before completion.
license: MIT
metadata:
  kind: management
  roles: "manager, service"
  version: "0.11.0"
  compatibility: Instruction-only workflow for Codex, Claude, and other agents that can maintain project documents and run verification.
---

# Specification-Gated Implementation

Keep the authoritative specification, not the staged plan, as the source of truth throughout implementation.

Skip this workflow for trivial one-step edits or purely read-only investigation. Use it for features, projects, migrations, and other multi-stage implementation where omissions can accumulate between stages.

Applicable standing instructions govern authority, stage statuses, parking and
delivery. This skill supplies reconciliation techniques, not permission to add
approvals, delegation, release authority or new scope.

## 1. Establish The Specification

Create or identify one authoritative specification document before implementation. Follow the repository's documentation conventions when they exist.

The specification must contain clear requirements and acceptance criteria. Give non-trivial requirements stable identifiers when that improves traceability.

Do not silently weaken, reinterpret, or remove a requirement. Only an explicit user decision can revise the specification's required behavior or scope, subject to higher-priority constraints. Ordinary wording corrections that preserve requirements do not require new approval.

Quote the user's request in his own words at the top of the specification. When the
specification is narrower than those words, the words count.

### Work Based On An Original

A port, migration, replacement or integration of an existing program, or "like X" and "inspired
by X", starts from a list of everything X offers. **Read [originals](references/originals.md) first.**
Every row gets a requirement; it may be left out only when a better feature for the same job is
already in place, or the user's quoted words leave it out. A `Ruling:` cannot. The list and the
plan pass the auditor skill's approach audit before the pages and controls are written.

### Everywhere It Applies

Before you add, change or fix a capability, or take in an upstream change, list in the specification
every place it applies: every **way in** a user could expect it (window, command line, MCP tools,
remote access, automation, background service, import and export, restore and retry), also separate
code with no link to the change yet, and every **sibling** product or platform in the project that does
the same job, also when the request or upstream names only one. Do this per distinct behavior change or
fix. Each place gets a requirement and one check of its actual result, or is marked not applicable
with a reason and what you looked at. "Not supported there yet", "upstream didn't touch it", effort,
"later" and a `Ruling:` are no reasons. It adds no new way in and no permission. A small fix needs one
line. How to search, valid reasons and when to check:
[everywhere and context](references/everywhere-and-context.md).

## 2. Derive A Compact Staged Plan

Create a simplified staged plan from the specification. For each stage, record:

- objective;
- specification requirements covered;
- intended changes and dependencies;
- verification evidence required.

Map every specification requirement to a stage. An unassigned requirement is a planning blocker.

When a stage depends on an earlier one, record the interface between them: what
the earlier stage produces (names, signatures, data formats, files) and what the
later one consumes. Check these against each other before starting the later
stage; a mismatch is a planning blocker, settled by a ruling (section 4).

Add a short **Review Focus** list: the three to five inputs or conditions the
specification implies but no planned check exercises, most likely to bite a real
user first (empty or huge input, a missing file, a second instance, an interrupted
run). Each line names the condition and the behavior a reasonable user expects.
Cover each with a check in its stage, or hand it to the final review.

Use complete specification-defined features as acceptance units, or complete
specified outcomes for non-feature work. Do not split one coherent feature into
component-only validation stages. If existing stage boundaries conflict with the
specification, reconcile them without weakening criteria or pulling unrelated
later-stage scope into the current stage.

### Status Lives In GitHub Issues, Never In The Plan

One milestone per plan and one issue per stage, labelled `stage`, set up before implementing. The
issue holds the only status: a short `Current state` (done, remaining, next action), one checkbox
per acceptance criterion, ticked only with its evidence in a comment. `stage:active` marks the one
ACTIVE stage, `stage:blocked` a BLOCKED one, closed means verified. Update it at checkpoints and always
before pausing or handing over; after a compaction read it first. Only the plan's owner writes it.
Bugs get their own issue. In Reframe use `update_stage`. Set-up, fields and handover:
[GitHub issues](references/github-issues.md).

### Keep The Work Smaller Than One Context

When a stage or a round of fixes spans several layers, split its implementation before the broad read
into cohesive parts that each need a few files, with their interfaces written down. The stage is
still integrated, built, validated and audited as one. Do the parts one by one or hand settled ones to
workers where the delegation rules allow it; whoever edits at the same time has different files. Save findings
while you read, in a comment on the stage issue. If you are about to read the same layers again for the
same unresolved action, change the approach instead ([how](references/everywhere-and-context.md)).

### Plan The Validation

Assign source-stage criteria that can be checked by source inspection, and map
every compiled/runtime criterion to the validation that closes its stage, after
that stage's source readiness. Preserve the actual required behavior and checks.
For an existing plan, record the user's timing instruction before reconciling
criteria; do not silently waive an existing criterion, mark an unverified stage
COMPLETE, fabricate a BLOCKED stage, or open parallel stages to escape it.

Update the stage issue at meaningful integration checkpoints. Do not create a new
document, artificial stage, issue or checkpoint report for each component or small edit.

For a manager's first work on a product, commit the specification and plan and run
the auditor skill's approach audit on them before implementing. Its findings revise
the plan like any other planning blocker. The same holds for work based on an original
in any product (section 1).

## 3. Reuse Existing Authorization

Review the current task history before asking for implementation approval.

- If the user already said to implement, proceed, go ahead, execute the plan, or create the specification and carry out the work, record the scope as `already_authorized` and continue.
- Authorization may have been given before the specification was written. It remains valid for the same scope.
- A request only to assess, review, design, or write a specification is not implementation authorization.
- If authorization is absent, stop after the specification and plan and ask once.
- Never ask again for the same approved scope. Ask only when a material scope or authority change is required.

## 4. Run The Stage Loop

For every stage:

1. Implement only the planned stage scope, with at most one ACTIVE stage.
2. Prioritize the narrowest required integrated workflow and its remaining acceptance criteria.
3. Check source-stage criteria by inspection. Open the compilation boundary below only after the stage's source reconciliation; then validate the integrated outcome against its assigned criteria and inspect actual evidence.
4. Re-read the authoritative specification, not only the plan.
5. Compare the delivered behavior and evidence with every applicable requirement.
6. Update the stage issue and classify every required gap as a `blocker` or `tracked_deferral`.
7. Resolve all blockers, rerun verification where needed within the compilation boundary, and reconcile again before ordinary advancement.
8. Complete deferrals in their assigned stages, before dependent work needs them.
9. Perform the stage-closure refactoring assessment below before ordinary advancement; resolve any current-acceptance finding within the current stage.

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

Keep long build and test output in a log file and read its tail and failures;
do not paste whole logs into the conversation.

### Implement, Build And Report

**Read [build and validate](references/build-and-validate.md) before a stage's first build or test run and
after a failed one.** What binds throughout:

- Formal validation is feature-complete only. Do not validate micro-implementations, and do not
  compile, run compiled tests or launch the changing application before the stage's source is
  complete and wired, also not indirectly (hooks, CI, launch wrappers). Text and schema checks are fine.
- Prefer cohesive patches over edit/test/report cycles. Avoid speculative abstractions and
  micro-optimizations while required integration is unfinished.
- Record **source ready for validation** in the stage issue before the first build. Use
  Coordinator's readiness tickets as issued; never rename a stage or switch launchers to get
  another build. A correction after a failed build uses the original ticket.
- Reuse results while the relevant code, configuration, environment, dependencies and integration
  are unchanged; otherwise rerun the affected checks, not the full suite. Never skip required
  integration and recovery checks.
- Report exactly what is true: source implemented but unvalidated, validation running, failed, or
  verified. Only verified acceptance closes a stage.

### Stage-Closure Assessment

When a stage is verified, and once at the end, look for real design debt in what it touched:
duplicated logic, stacked workarounds, state owned in two places, obsolete paths. Record the finding
and its schedule in the stage issue; with none, advance. Fixes the current acceptance needs are
blockers now; other consolidation needs evidence and existing authority. Before you schedule any, read
[stage closure](references/stage-closure.md).

## 5. Classify Gaps Correctly

### Blocker

Missing required work has exactly two categories: advancement blockers and
tracked deferrals. Do not introduce an unclassified unfinished-work bucket.

A blocker is missing work or a defect that prevents:

- a current-stage acceptance criterion from passing;
- required integration or verification from passing;
- resolution of a regression or safety failure in the current stage;
- an assigned prerequisite for dependent work from being satisfied.

A blocker blocks stage completion and ordinary advancement; it does not stop
implementation inside the stage. Implementable gaps keep the stage ACTIVE.
Blockers must be fixed before advancing, except for an explicitly justified
BLOCKED-stage parking transition under standing parking and dependency rules.

BLOCKED status requires an identified condition that cannot presently be resolved,
not merely unfinished, slow or difficult work. Record the affected criterion,
reason, internal/external cause, resolution condition and dependent work.
Parking is not completion: retain every criterion and resume when actionable.
Do not start dependent work whose prerequisite is unresolved. Keep at most one
ACTIVE stage, including after parking.

### Tracked Deferral

A `tracked_deferral` is required work assigned to a specifically named later stage.
Record its exact requirement, reason, destination stage, and verification method:
add it as a checkbox to the destination stage's issue and link it from the current one.
It is valid only when current-stage acceptance criteria do not depend on it and
the move preserves the specification, integration and verification requirements.
Otherwise it is an advancement blocker, not a deferral.

Deferral changes scheduling only. All required tracked deferrals must be
implemented in their assigned stage, before dependent work or final completion.
If real remaining work needs a named remediation stage, add one without opening
concurrent stages or weakening acceptance. No empty remediation stage is required.

If the work cannot be implemented, keep the plan incomplete unless the user explicitly revises the specification. Reclassifying required work as "out of scope" without that decision is prohibited.

## 6. Complete Only At Zero

Before claiming the plan complete:

1. Complete every required blocker and tracked deferral in its assigned stage or a justified named remediation stage.
2. Re-read and reconcile the full specification.
3. Confirm `blockers = 0` and `tracked_deferrals = 0`, with every stage issue in the milestone closed on evidence; then close the milestone.
4. Inspect end-to-end evidence applicable to the integrated result; run checks where evidence is missing or invalidated or an applicable requirement mandates them.
5. Perform the final refactoring assessment above, reusing unchanged stage-closure evidence; resolve any required finding under the same blocker/deferral rules, then repeat zero-gap reconciliation and affected verification.
6. For a non-trivial outcome, get one fresh review of the whole change, as the
    delegation standard defines reviewers (mechanical changes need only your own
    verification). Give the reviewers the specification, the diff or branch, the
    list of places where it applies, the stage issues' `Ruling:` lines and the Review Focus
    list, and ask them to look for places the list misses and to check each
    Review Focus line deliberately. Grade findings by their effect on a real user;
    fix required ones as blockers, and send a reason back for any you decline.
    When the outcome is deployed, the auditor skill's pre-deployment audit is this
    review: give the auditor the same inputs instead of opening a reviewer pair.
    Request it once the source is complete, before the release build and package,
    which run once after AUTHORIZE (auditor skill, "Order").
7. Report implementation evidence and any explicit user-approved specification revisions.

Final completion claims and delivery require this gate. Intermediate commits
remain allowed when applicable instructions permit them; they do not validate
an incomplete feature or close a stage. Deployment, release and sync follow their
actual authorization and repository requirements. "Tracked for later" is not completion.

For an existing task after instruction updates, explicitly reread the current
standing instructions and installed skill before continuing under the changed
wording. Successful deployment is not proof that an active task has loaded or
followed those instructions. Preserve its existing scope, authorization and work.

## Related Skills

- Use brainstorming when requirements or product direction are still ambiguous; its approved design becomes the specification here.
- When a stage or a part of one goes to a worker, the brief carries what that work needs and the client's delegation rules allow: its goal and acceptance criteria, files, interfaces, and the findings already saved; add the specification path and the stage issue number where the rules permit project context. The worker reports done, blocked or missing context with evidence; you verify against the specification before accepting.
- Use systematic-debugging for unexpected behavior or failing verification.
- Use verification-before-completion before any success claim.
