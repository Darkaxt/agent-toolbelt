---
name: auditor
description: Use before any deployment (release, install or activation, publish, merge to an auto-deployed branch) of changed behavior, and when the owner says "audit". One flagship auditor at high effort validates the feature against its specification and hunts bugs; the deployment is authorized only on its AUTHORIZE verdict, or deferred to the next quota reset when quota is low.
license: MIT
metadata:
  version: "0.1.0"
  compatibility: Instruction-only. Needs Reframe threads (open_thread, message_thread, close_thread) and the subscription-quota reading.
---

# Auditor

One flagship model, fresh context, high effort, reads the change that is about to
ship and answers one question: may this deploy? It validates the feature against
what was asked and looks for bugs in the change and in the code it touches. No
council, no scores, no rounds chasing a number.

Review discipline adapted from the `sol-loop` skill in t3dotgg/tstack
(https://github.com/t3dotgg/tstack).

## When

- Before every deployment of changed behavior: a release, installing or activating
  a build on the owner's machine, publishing a package or skill, merging to a branch
  that deploys itself. A fix-forward hotfix is audited too; its diff is small.
- Audit what is new since the last audited deployment, as one diff. Several changes
  going out together get one audit, not one each.
- Skip it for changes that alter no executable behavior: docs, comments, release
  notes, version bumps alone.
- The owner can waive it for one named deployment ("deploy without audit"). Nobody
  else can, and a waiver does not carry over to the next one.
- In spec-gated work the audit is the final fresh review (its step 6) when the
  outcome deploys; do not also run the GPT and Gemini reviewer pair.

## Pick the auditor

The owner named these models for this role, so the delegation standard's premium
rule is satisfied. Read `coordinator-client usage quota` and compare the weekly
windows:

| Auditor | Quota it uses | open_thread |
|---|---|---|
| Astra 6.3 | `codex` weekly | provider `openai`, model `gpt-6.3-astra`, `reasoning_effort: high` |
| Fable | `claude` weekly | provider `claude`, model `fable`, `reasoning_effort: high` |

- Take the one with more weekly quota left. A `stale` or `not_reported` reading is
  unknown, not full: prefer the provider with a current reading.
- If `open_thread` does not list the chosen model or refuses it, take the other one
  and say so.
- Never `xhigh` or `max`; never a `-fast` variant.

## Low quota: deploy now, audit at the reset

If the better of the two weekly windows has under 25% left (or neither has a
current reading), skip the audit for now and do not substitute a regular-tier
model. The deployment goes ahead, and the audit is deferred:

- Schedule one Reframe task (reframe-tasks skill, `schedule_task`) in your own
  thread for the earlier of the two weekly `resetsAt` times. Its prompt says: run
  the auditor skill for `<project>` on everything deployed since the last audited
  deployment `<sha>`, then fix and ship what it finds.
- If a deferred audit for this project is already scheduled, add nothing: it
  already covers everything since the last audited deployment.
- Record `Audit deferred to <reset time>: quota <n>%` in the release notes or
  ledger, and mention it in the report to the owner.
- When the task runs, read the quota again and pick the auditor as above. Brief it
  with every deployment in the range and the acceptance criteria of each. Its
  findings are fixed and shipped in the next deployment, audited normally.

## The brief

Open one thread per deployment, named `audit-<project>-<version or short sha>`.
Its prompt stands on its own (reframe-threads template) and carries:

- **Role:** "You are the pre-deployment auditor. Read-only: no edits, commits,
  pushes, installs or deployments, and no threads or agents of your own."
- **Where:** the absolute repository path, the base commit (last audited deployment)
  and the head commit or worktree to ship, and the deployment target.
- **Intent:** the specification or request, its acceptance criteria, and for
  spec-gated work the ledger's `Ruling:` lines and the Review Focus list.
- **Checks already run** with their results, so it does not repeat them.
- **Out of scope:** what this deployment deliberately does not change.
- **Allowed:** reading anything in the repository; running the project's existing
  tests and read-only commands through its gates; a throwaway reproduction under
  the scratch folder you name. No new test suites.
- **Ask:**
  1. Validate each acceptance criterion: met, not met or unverified, with evidence.
  2. Find bugs in the change.
  3. Find bugs in code the change calls, replaces or depends on that will bite once
     this ships, including pre-existing ones.
  4. Check each Review Focus line deliberately.
  Not style, not refactoring wishes. Ask for a test only by naming the realistic
  regression it catches and why the existing checks miss it.
- **Reply format**, exactly:

```text
VERDICT: AUTHORIZE | BLOCK
Criteria: R1 met - <evidence>; R2 unverified - <why>; ...
A1 [blocker|should|nit] [new|pre-existing] <file>:<line> <issue>. Evidence: <how it fails>. Fix: <smallest fix, deletion preferred>.
```

  BLOCK when any blocker is open or a criterion is not met. Every finding cites a
  file and line and how it fails; a finding without evidence is a nit at most.

## Acting on the verdict

- Verify every finding against the code yourself, reproducing it when that is cheap.
  The auditor's confidence alone decides nothing.
- Fix confirmed blockers and shoulds, pre-existing ones included: a bug found is a
  bug fixed. A pre-existing should that is large may ship in the next release, but
  it is fixed, not just reported. Nits are your call.
- Decline a finding only with a stated reason sent back to the auditor.
- If fixing the findings starts growing the change well beyond what was asked,
  stop and tell the owner instead of shipping a bigger change.
- **Follow-up rounds** go to the same thread: the fix diff and the finding IDs you
  addressed or declined. The auditor rechecks only those findings and the new
  diff, marks each `resolved` or `still open`, and gives a new verdict. At most two
  follow-up rounds. Still BLOCK after the third verdict: stop and give the owner
  the open blockers. Running out of rounds is never authorization.

## Deploy and finish

- Deploy only on AUTHORIZE for the exact commit audited (or under a quota deferral
  above). A later change to what
  ships needs at least a follow-up round on that diff.
- Record one line in the release notes or ledger: `Audited by <model> at <sha>:
  AUTHORIZE (<n> findings fixed, <m> declined)`.
- Finish the thread per reframe-threads: keep the lessons (a recurring bug class
  is worth a project note), clean its scratch, then `close_thread` with
  `action: "delete"`.
