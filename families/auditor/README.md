# Auditor

Instruction-only pre-deployment gate. Before a change ships, one flagship model
(Astra 6.3, or Fable when Astra's quota is under its floor) audits it at high
effort in the manager's persistent auditor thread: it validates the acceptance criteria and hunts
bugs and maintenance debt in the change and in the code it touches, then answers `AUTHORIZE` or
`BLOCK` with evidenced findings. No scores. Follow-up rounds recheck only the fixes and
continue until the blockers close; on a finding the manager judges wrong after
evidence on both sides, the manager's ruling stands and is reported, so the
owner is never asked to settle an audit. The auditor decides
whether a finding holds this release or is deferred, also for faults that workers came across; a deferred one
is labelled `audit:deferred` and fixed with the next stage. When both quotas are
under 25% and neither resets within 32 hours, the deployment proceeds and one audit of everything since the last
audited deployment is scheduled for the next quota reset.

For work based on an existing program the auditor compares the change with the owner's own words and
with that program itself, not only with the specification.

It also checks that a change reached everywhere it applies: every way into the feature and every
sibling product, against the list the manager makes before the audit.

Only manager threads (opened by the owner) deploy; the auditor thread belongs to
the manager, and other threads hand their verified changes to it.

Two skills: `codex/skills/auditor` for the manager (when an audit is needed, requesting it, acting on the verdict)
and `codex/skills/auditor-role` for the auditor thread (limits, checks, issues, reply format). The manager's brief
names the second one. Each `SKILL.md` is short enough to stay in context. Install both folders in
Codex or a Claude-compatible personal skill root.

Review discipline adapted from `sol-loop` in t3dotgg/tstack (https://github.com/t3dotgg/tstack).
