---
name: spec-gated-implementation
description: Use for non-trivial implementation work that must start from a specification, proceed through a compact staged plan, reuse existing user authorization, track each stage and bug as a GitHub issue, reconcile every stage against the specification, and close all blockers and tracked deferrals before completion.
license: MIT
metadata:
  version: "0.10.0"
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

A port, migration, replacement or integration of an existing program, and anything
asked for as "like X", "inspired by X" or "as X does it", starts from what X offers,
not from a summary of it:

1. **List the original before writing requirements**, in a document beside the
   specification: one row for every function, value and range, state shown, command,
   shortcut, menu entry and message a user can reach. Take them from its source and
   from the running program (each window, tab, menu and dialog, with pictures), not
   from memory. An engine or data layer without its pages is a part, not the feature.
2. **Give every row a requirement**, or mark it left out. Layout, style and wording
   follow our product; what the user can do and see does not shrink.
3. **A row may be left out only when a better feature for the same job is already in
   place in our product.** The row names that feature and says why it is better. A plan
   to build one later, "nothing needs it", "rarely used" or effort is no reason. This
   holds for "inspired by" as much as for "migrate". Any other omission needs the
   user's own words, quoted in the row; a `Ruling:` cannot leave a row out.
4. **Compare again at the end**, row by row and side by side with pictures of both, and
   tell the user every row left out with its reason.

A part may be released earlier when it is of use alone. Call it partial in the release
notes and to the user, list the rows still missing, and keep the stage open. Do not
offer to retire or switch off the original before every row is settled.

In every product, also one audited before, the auditor skill's approach audit checks the
list and the plan before the pages and controls are written. A later change to the same
module updates the rows it touches; it needs no new list.

The craft skill does this as a job of its own for a large reference product; its gap
matrix is this list, under the same rules.

### Everywhere It Applies

A feature wired to one path, or an improvement made in one of two sibling products, is
unfinished work that looks finished. When you add, change or fix a capability, or take in
an upstream change, list in the specification every place it applies **before** you
implement:

- **Ways in:** whatever the product already has for the same job or its result: window,
  command line, MCP tools, remote access, automation, background service, import and
  export, restore and retry.
- **Siblings:** every other game, app, platform, edition or integration in the project
  that does the same job, also when the request or upstream names only one.

1. **Start from what the user wants to do**, not from the changed code. Ask of every way in
   and every sibling whether a user could expect this there, then look in the source:
   command and tool registrations, the code that handles comparable inputs or actions,
   and the callers. A place that does the same job through separate code and has no link
   to the change yet is the one most often missed (torrents added to the window, while
   the MCP and remote downloads took only links).
2. **Give every place a requirement**, or mark it not applicable with a reason and what
   you looked at. Good reasons: the job does not exist there; it already behaves this way
   (name where); the platform cannot do it (say what you checked); its permissions exclude
   it on purpose; the owner's own words leave it out. "It doesn't support that yet",
   "upstream didn't touch it", "only one was mentioned", effort or a plan for later is no
   reason, and a `Ruling:` cannot supply one.
3. **Share the code** where the places can call the same behavior, and keep each one's
   permissions and compatibility. Where they cannot, make the matching change in each
   sibling, adapted to how it works, not copied.
4. **Plan one focused check per place that has a requirement**: does the user get the
   result there, not only is it connected. Shared logic is tested once. Before the source
   audit, follow each path through the source to its result and run what the compilation
   boundary already allows. Checks that need the build, a package or a device run after
   it and pass before you call the work complete; a source fix they cause goes back to
   the auditor.

A place assigned to a later stage is a tracked deferral like any other: open, and required
before completion. For an upstream merge, make the list for each distinct change in
behavior and each fix, not per commit, not for mechanical edits, and not once for the whole
merge. The rule itself adds no new way in and no permission; one the owner asks for is
ordinary scope. For a small fix the list is one line in the commit or issue.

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

### Track Status In GitHub Issues, Never In The Plan

The specification says what is required and the plan says how the work is divided.
Neither holds status: no checkmarks, percentages, dates, "done" or "next" notes,
or progress logs. Status written into plan entries goes stale, contradicts itself
and cannot be picked up after a compaction or handover. The issues are the only
record of status, called the **stage issue** below.

- **Set up when the plan is agreed, before implementing:** one milestone per plan
  and one issue per stage, labelled `stage` (create missing labels). Search for
  existing issues first. The body links the specification and plan and holds the
  objective, dependencies, the required evidence, and one checkbox per acceptance
  criterion with its requirement ID.
- **Status:** open without a status label is not started, `stage:active` is the one
  ACTIVE stage, `stage:blocked` is BLOCKED, closed is verified complete.
- **Current state:** keep a short `Current state` section at the top of the body and
  edit it in place: what is done, what remains, the next action. Update it at
  meaningful checkpoints and always before pausing or handing over.
- **History goes in comments:** rulings, failures and their causes, source readiness,
  verification evidence. Tick a criterion only with its evidence in a comment.
- **Bugs** found along the way get their own issue, linked to the stage issue when
  they affect it. One fixed at once within the stage needs only its commit.
- **Closing:** only after the stage's reconciliation passes, with a comment naming the
  commits and evidence. Reopen the issue if a later regression invalidates it.
- **Resuming** after a compaction, handover or pause: read the milestone's open issues
  and the active stage issue first, then check them against the repository.
- **One writer:** the thread that owns the plan updates stage issues; workers report
  to it. In a public repository keep local paths, credentials, private data and
  other projects out of issues.

**In a Reframe thread with the `update_stage` tool** (Reframe 0.11.0-claudegpt.256 on) use it for these updates instead of
`gh`. Name the stage once (`issue: "owner/repo#12"`, plus `repository` when your folder is not the checkout).

- At a checkpoint and before you pause or hand over, give only what changed: `next`, `remaining`, `done`, `waiting_for`
  (one line each), `decision` with its reason, `met` with the evidence per criterion ID. Reframe adds the branch, commit,
  CI result, last audit verdict and scheduled task itself, and posts decisions and evidence as comments.
- `status`: `active`, `blocked` (needs `waiting_for`) or `done`, which closes the issue and is refused while a criterion is
  unticked. So start each checkbox with its ID (`- [ ] R4.2 ...`).
- After a compaction Reframe gives you a short note with the stage; without fields the tool returns it from GitHub. A
  Gemini thread gets the note with its second model call after a compaction, so it calls the tool without fields first.
- When you committed after the last update and end your turn, Reframe asks once for an update (.257 on). Do it and stop.
- Handing over: the next owner calls it with `issue` and `take_over: true`. Offline updates are kept and sent later.
- The stage's milestone, objective and criteria are still set up and edited with `gh`.

Without a GitHub remote, create a private repository when standing instructions
allow it. Otherwise keep one separate status file with the same content, never the
plan. For an existing plan that carries status, move the status into issues once,
checked against the actual code, and delete it from the plan.

Plan source implementation separately from compiled acceptance. By default,
compilation and executable application validation wait until **all required source
changes and integration of the current stage are ready**, not merely one helper,
component or partial feature. Each stage ends with its build and validation, so
problems surface one stage at a time. A smaller verification scope does not open
this gate early. A user-specified stricter boundary remains binding.

### Keep The Work Smaller Than One Context

A stage may need more source than one conversation can hold. Its owner then reads every
layer, is compacted before the first edit and reads it all again.

- **Split before the broad read.** When a stage or a round of fixes spans several layers
  (engine, service, UI), divide its implementation into cohesive parts that can each be
  done from a few files, and write down the interfaces between them. The stage does not
  change: it is still integrated, built, validated and audited as one. One change to ship
  does not mean one implementer.
- **Hand over or go one by one.** Give a settled part or bulk tracing to a worker when your
  client's delegation rules allow one and it helps; otherwise do the parts yourself, one
  after the other. Everyone who edits at the same time, you included, has different files.
  Architecture, integration and final verification stay with you. Don't cut work so small
  that briefing costs more than doing it.
- **Save findings while you read**, after each layer and not only at the end, so that a
  compaction in the middle loses little: files and lines, what they do, decisions, and the
  commit you read them at. They go in a comment on the stage issue (on the bug's issue when
  there is no stage). The next action stays in the one place that holds it, the issue's
  `Current state` or `update_stage`'s `next`, and points to that comment. Workers and other
  threads report theirs to the owner of the stage.
- **After a compaction** reload the mandatory skills, read the issue, and check the saved
  findings against the current commit, the diff and who is working on what now. Then take the
  next bounded action you are authorized for: usually an edit, otherwise one specific
  question, a check or a handoff. Read what that action needs. New evidence is always a
  reason to read more; not remembering is not.
- **Change the approach when a broad read repeats.** The sign is that you are about to read
  the same layers again for the same unresolved action, while your findings, the diff or the
  summary show it was done before. You need not count compactions. Take one part you can
  finish from a few files, hand over another, or trace one path at a time and save each
  result. Rewriting notes is not progress; an edit, a test result, a decision or a new
  finding is. This needs nobody's approval and skips no skill, check or criterion.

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

### Cohesive Implementation And Verification

Formal validation is feature-complete only, and the project-wide compilation
boundary below also applies. Implement the specification-defined
feature's required behavior, wiring and integration before acceptance validation.
Do not validate micro-implementations as checkpoints or rename an incomplete
component a feature or vertical slice to bypass this rule. A narrow vertical
slice qualifies only when it fully implements a feature already defined by the
specification/current-stage criteria; missing parts remain advancement blockers.
Implementation complete means the required paths are present and integrated,
not that correctness has already been proven. Validation determines correctness;
a failed check returns the same feature to implementation and affected revalidation.

Prefer cohesive patches over fragmented micro-implementations and repeated
edit/test/report cycles. Cohesive means one meaningful integrated outcome, not a
line-count quota or permission to mix stages or unrelated changes. Once a real
vertical slice is integrated in source, finish the remaining source-stage criteria
rather than repeatedly
reopening verified parts. Avoid speculative micro-optimizations, abstractions and
optional edge-case work while required integration remains unfinished.

Batch related edits and write meaningful test-first reproductions when useful;
do not execute a reproduction that compiles or runs the application before the
stage's source boundary. Source inspection, navigation and non-building
text/schema checks remain available. Diagnostic feedback is not feature
validation, stage acceptance or a completion claim. It must not become repeated
component build/device/report ceremonies. Use the smallest credible affected checks
after the boundary opens. An interim diagnostic must answer a concrete question;
do not relabel micro-validation as diagnostics to evade either boundary.
Reuse inspected current-task results only when relevant code, configuration,
environment, dependencies and integration conditions are unchanged and no
applicable requirement mandates a new run. Otherwise rerun affected checks.
Stage closure, a new report or a commit alone does not invalidate evidence or
require the full suite. Broaden checks when risk or an explicit requirement
requires it. Required integration and recovery checks must not be skipped to
make a patch appear efficient.

### Compilation Boundary And Original Tickets

Before a stage's first build, reconcile that stage's complete implementation against
the authoritative specification. Record once in a stage issue comment:

- the exact project/scope and stable source-stage IDs from the agreed plan;
- required behavior, platform guards, wiring, dependencies and integrations now
  present in source, with file/interface evidence and no known implementation gaps;
- tests prepared, checks still unexecuted, and the actual source revision or
  content fingerprint to which the first compilation will apply;
- the smallest credible build/validation scope and its launch path.

Call this **source ready for validation**, never verified, finished or delivered.
Untested correctness is unknown; do not invent a passing result to open the gate.
This is an auditable readiness record, not a new user-approval checkpoint.

Do not compile, run compiled tests or launch the changing application during
source implementation. This includes cargo check/test/clippy, test --no-run,
IDE build tasks, build-on-launch wrappers, packaging, hooks and CI that compile
indirectly. Inspect the real command chain before invoking a helper. Use an
already-built executable only after checking its source applicability and the
user's validation boundary; use supported no-build/no-restore modes when suitable.
Do not push or trigger a hook/workflow that compiles before readiness. Do not
disable required checks to manufacture permission to run them early.

Where Coordinator exposes readiness tickets, submit the recorded project, plan,
source-stage ID and source evidence, receive its ticket, and consume that exact
ticket through the managed compilation launcher. Do not invent IDs, rename a
stage, create a micro-stage, reset the plan or switch launchers to evade a duplicate
stage rejection. A refusal means finish source work or resolve the recorded
readiness mismatch; it is not permission to compile directly.

After a failed build, preserve the original ticket, attempt, result and diagnostic
evidence. Reopen the affected implementation honestly, collect the known related
gaps and finish their cohesive correction before revalidation. A supported
failure-linked correction uses the **original ticket**, the exact failed attempt,
changed-source evidence and the narrow affected checks. It does not create a
fresh stage/build ticket, silently replay an operation, erase a failure, or permit
an edit/full-build loop. A cancelled, running, successful or uncertain attempt
cannot be presented as a known failed build to obtain another compilation.
Respect an explicit user suspension even for such a correction.

Reuse current applicable build outputs and evidence. Two small corrections after
a valid first build normally need affected package/target checks, not another
whole-project build. Broaden only for concrete integration risk, invalidated
evidence or an actual release requirement. Documentation/report changes alone
do not invalidate a binary; honor real source-stamp/package requirements and
batch the required final source changes before producing the delivery artifact.

### Truthful Progress

Keep stage status separate from source readiness and validation state. Report
source implemented but unvalidated, validation running (original operation ID),
failed (observed cause and remaining correction), or verified (applicable result).
Only verified acceptance closes the stage. Never claim finished implementation
while known wiring/platform/integration work remains, report an old green result
as current, or repeat a stale completion claim while doing more implementation.
Correct an invalidated earlier claim immediately and update the stage issue.
When status is unchanged, say so; compilation time is not delivered progress.

Instruction validation and ticket admission do not prove that another active
chat loaded this skill, obeyed it, or implemented its declared source correctly.

### Stage-Closure Refactoring Assessment

After a stage is fully implemented and verified, assess accumulated design debt
once at its closure boundary, and once at final reconciliation. This is a
lightweight assessment, not automatic refactoring. Reuse an unchanged assessment
at final reconciliation; do not repeat an audit or create a new report merely
because the stage or task is closing. Record evidence and the scheduling decision
in the stage issue. No material finding means advance normally
without a consolidation stage.

Limit inspection to the implemented scope and known upcoming dependencies. Look
for duplicated business logic, stacked workarounds, conflicting state ownership,
obsolete implementation paths, or complexity demonstrably obstructing a required
integration. Cite the concrete behavior/code and maintenance burden or dependency
risk, not merely a preference for cleaner-looking code. Assessment does not authorize
scope expansion: refactoring must serve an existing specification requirement or
explicitly authorized maintenance. Optional opportunities are not missing required
work; do not turn them into mandatory tracked deferrals or silently add requirements.

Fixes necessary for current acceptance remain current-stage blockers: keep the
stage ACTIVE and resolve/reverify them before completion. Required consolidation
that current acceptance does not depend on may belong to a named later stage
under the existing deferral rules, before its dependent work and before overall
completion. Preserve the one ACTIVE stage limit and actual prerequisites. Do not
use consolidation to escape unfinished work or casually reopen completed stages
for cosmetic polishing. A genuine regression still requires affected reconciliation.

Schedule a bounded consolidation stage only when material evidence and existing
authority justify it. Batch related debt rather than refactoring after every
stage. Specify the problems, affected components, requirement/authority basis,
preserved behavior and safety/recovery contracts, observable acceptance criteria,
and verification of affected complete workflows. Examples of outcomes are one
authoritative state owner or removal of a proven obsolete path, not a line-count
or abstraction-count target. Stop when its acceptance criteria pass; do not expand
into another improvement hunt. No numerical cadence or periodic rewrites. Do not
add speculative abstractions or new features; performance work requires evidence
of a relevant bottleneck and existing authorization, or an explicit requirement.

Verify the complete consolidation outcome, not each internal edit. Do not validate
individual cleanup edits as checkpoints. Revalidate affected complete workflows
and update invalidated evidence in the stage issue; reuse unaffected applicable evidence.
There are no unrelated full-suite reruns or new approval/delegation requirements.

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
