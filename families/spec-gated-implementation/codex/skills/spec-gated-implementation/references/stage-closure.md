# Stage-closure refactoring assessment

Read this when a stage is verified and about to close, and at the final reconciliation.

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
