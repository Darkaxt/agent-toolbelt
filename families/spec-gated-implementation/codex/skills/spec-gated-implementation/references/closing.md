# Closing a stage and the plan

Read this when a stage is verified and about to close, and before you call the whole plan complete. "Section"
numbers mean SKILL.md.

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

## Complete Only At Zero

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
    Review Focus line deliberately. A manager also names who did each part, as in an audit
    brief (auditor skill, "Who did it"), and the reviewers check it, also for later fixes. Grade findings by their effect on a real user;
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
