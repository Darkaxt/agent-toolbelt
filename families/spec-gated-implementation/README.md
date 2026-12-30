# Specification-Gated Implementation

Instruction-only workflow for multi-stage implementation controlled by an authoritative specification.

This family intentionally has no runtime package or CLI. Its canonical cross-agent skill is:

`codex/skills/spec-gated-implementation`

Install that same folder in Codex or a Claude-compatible personal skill root. The workflow requires repeated specification reconciliation, blocker closure before stage advancement, and zero tracked deferrals before completion.

Version 0.13.0 limits a project to one stage at a time across plans, branches and workers:
broken delivered work comes first, and a free worker is no reason to start the next stage.

Version 0.7.0 adds how to keep the stage issue current with Reframe's `update_stage` tool.

Version 0.11.1 is a short core with the binding rules, meant to stay in context, plus `references/` for the
procedures. It carries the label `metadata.kind: management`.

Version 0.10.0 keeps a stage workable in one context: split implementation by the files it
needs, save findings while reading, and change the approach when the same broad read
repeats.

Version 0.9.0 adds the list of everywhere a change applies: every way into the feature and
every sibling product, each with a requirement or a reason, also for upstream merges.

Version 0.8.0 adds work based on an original: list everything it offers first, and leave a row out only when a better feature is already in place.

Version 0.6.0 moves all status out of the plan: one GitHub milestone per plan and one
issue per stage hold the current state, rulings, evidence and deferrals.

Version 0.5.3 requests that audit as soon as the source is complete; the release
build and package run once, after it authorizes.

Version 0.5.2 makes the auditor skill's pre-deployment audit the final fresh
review when the outcome is deployed, instead of a separate reviewer pair.

Version 0.5.1 places the compilation boundary at the end of each stage, matching
how the owner works: a stage builds and validates once its source is complete,
never per helper or component, and no longer waits for every authorized stage.

Version 0.5.0 takes over the useful parts of the retired superpowers plan skills
(writing-plans, executing-plans, subagent-driven-development): recorded rulings
instead of stalls, explicit interfaces between dependent stages, a short Review
Focus list of untested failure modes, a fresh final review that checks them, and
a self-contained brief when a stage is delegated.

Version 0.4.0 requires whole-scope source readiness before compilation or executable
application validation, including indirect builds in launchers, hooks and CI.
It distinguishes source readiness from verified completion, preserves the original
managed ticket for documented failure-linked corrections, and rejects stage-ID
renaming as a way around duplicate admission. This is instruction guidance; it
does not claim runtime enforcement or hot-reload in another active chat.

The workflow includes a lightweight refactoring assessment at verified stage closure
and final reconciliation, not automatic refactoring after every stage. Material,
authorized debt may justify a bounded consolidation stage with preserved behavior,
observable acceptance and affected complete-workflow verification. Current acceptance
fixes stay current-stage blockers; required later work uses named-stage deferrals.
Assessments are recorded in the stage issue; unchanged evidence does not need another audit.

The workflow distinguishes advancement blockers from a genuinely BLOCKED stage,
preserves standing parking/dependency rules, and favors cohesive integrated patches.
Verification is evidence- and risk-driven: reuse inspected applicable results,
rerun affected checks when needed, and never skip required integration/recovery.
Deferrals belong to named stages; an empty remediation stage is not required.
Existing tasks should explicitly reread updated guidance instead of assuming that
deploying a file hot-reloads a running operation.
