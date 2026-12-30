# Acting on the verdict

## Findings and fix rounds

- Verify every finding against the code yourself, reproducing it when that is cheap.
  The auditor's confidence alone decides nothing.
- **The auditor decides what blocks and what is deferred.** The owner, 2026-12-30: "all potential issues should be handled
  to the auditor and it will decide between blockers or deferrals". You decide whether a finding is real. When you
  think it is filed too high or too low, send the facts (how he would meet it, or why he can't) in the next round;
  its answer holds. Don't fix a deferred finding in this release and don't ask the owner about it.
- **An old fault never holds a release,** whatever its kind, unless what ships fails because of it: it is already on the
  owner's devices. One the auditor marks "repair next" goes before the next stage, as a repair of its own on a task with a date.
- **Postponed findings are implemented with the next stage,** whatever their level: deferred findings (older
  `audit:should` ones too), maintenance, places a partial release left out. The owner, 2026-12-30: "the rule of thumb is that posponed findings
  should be implemented with the next stage" and "posponed findings should have clashed with the rule of never delaying
  a task without scheduling it" (some had been open for two weeks and 25 to 37 releases). An open issue or a label
  schedules nothing. Before you deploy, add each one as a checkbox to the issue of the product's next stage. No next
  stage planned: fix it now, or save a task with a date (`schedule_task`) that does it and link it in the issue.
  The auditor blocks a deployment while an older finding has neither. That stage is not complete and does not ship while one is
  open, and none is put off a second time unless the owner's own words say so. A repair released before it doesn't wait
  for them, also when a task's date has passed: that finding then goes first after the repair. Tell him in plain words what was deferred, and again when it is fixed.
- A fix that is already written and passes its checks is never left out to save an audit round. An unfinished one for a
  deferred finding stays on its branch for the next stage.
- Fix confirmed blockers in this release and deferred findings with the next stage: a bug found is a bug fixed, in that
  order. Nits are your call.
- **The first audit closes the release's scope.** (The owner, 2026-12-30, about seven finished features held for 21 hours
  through five rounds: "without any release in 12 hours... I don't even know what is it working on".) Later rounds
  hold only fixes for it.   When one independent change of several keeps blocking, take it out and ship the others, each whole; never a part of
  a stage.
- **After the second blocked round** tell the owner at once, in plain words: what he gets, what holds it, and what you
  change to get it out. Repeat it at every further block.
- Maintenance issues do not hold the release that finds them. Fix them with the next stage, related ones together as
  one criterion, or close them now with the evidence that they are not worth the change.
- Every audit issue ends one of two ways: closed by the commit that fixes it
  (`Fixes #n`), or closed with a comment giving the evidence that it is not a bug,
  also sent to the auditor. Never close one silently or because it is old.
- If fixing the findings grows the change well beyond what was asked, do not stop
  to ask: fix the blockers in this release, the rest goes to
  the next stage as above; say so in your report.
- **Follow-up rounds** go to the same thread: the fix diff and the finding IDs you
  addressed or declined (issue numbers where filed), and who did each fix, as in the brief
  ("Who did it"); a manager hands the fixes over too (manager skill). The auditor rechecks only those
  findings and the new diff, marks each `resolved` or `still open`, and gives a new
  verdict. Rounds continue until the remaining blockers are closed or deferred; each one costs
  only the fix diff, so there is no round cap and no stop for the owner. A blocker
  you agree with is fixed before deploying, however many rounds it takes.
- **A finding that keeps coming back.** Still open after two fix attempts: stop
  patching. Re-diagnose the root cause from evidence, and ask the auditor in the
  next round what fix would satisfy it. If you conclude the finding is wrong,
  decline it with evidence (issue comment and round message). If the auditor
  answers with new evidence, weigh it once more; after that your ruling stands.
  The manager decides here, not the owner: deploy, and name each overruled
  finding in the release notes and in your report.
- Ask the owner only when a fix needs authority you do not have (another owner's
  project, a user's device, deleting user data). That blocker holds the
  deployment; keep working on everything else meanwhile.
- **Size findings.** The usual fix is to split the file in the same deployment, while the change is fresh. Limits
  and exceptions are in the auditor-role skill, "Size ratchet". Split the hotspots it files in your
  next stage, starting with the hottest, and always when a change already has to edit that file heavily.
- The `audit` labels are the auditor's. Open your own issues when the owner asks or when you judge one
  worthwhile.

## Deploy and finish

- Deploy only on AUTHORIZE for the exact commit audited, or when every remaining
  blocker is one you overruled with recorded evidence (or under a quota deferral,
  [requesting](requesting.md)). An open `audit:blocker` issue that you have not overruled as wrong and the auditor has not
  relabelled `audit:deferred` blocks deployment. A later change to what
  ships needs at least a follow-up round on that diff.
- Record one line in the release notes or ledger: `Audited by <model> at <sha>:
  AUTHORIZE (<n> findings fixed, <m> declined)`, or `OVERRULED A3, A5` instead of
  `AUTHORIZE` when you deployed over remaining blockers, and `deferred #n` for each
  finding the auditor deferred.
- The auditor thread is persistent: do not delete it. Keep the lessons (a recurring
  bug class is worth a project note) and clean the audit's scratch, the brief file
  included.
