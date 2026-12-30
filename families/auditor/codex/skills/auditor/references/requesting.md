# Requesting an audit

## The brief

The brief stands on its own (reframe-threads template) and carries:

- **Role:** "You are the pre-deployment auditor. Before anything else read the auditor-role skill in full
  (`auditor-role` in your skills folder, or <absolute path of its SKILL.md>), also when you read it before
  this request or were compacted since: it holds your limits, what to check, the issue rules and the
  reply format." Give the path you checked exists.
- **Where:** the absolute repository path, the base commit (last audited deployment)
  and the head commit or worktree to ship, and the deployment target.
- **Request:** the owner's own words, and the original the work is based on with the
  list of what it offers and its pictures, or "none" ([approach audits](approach.md)). Say
  whether this is an approach audit, a full release or a partial one; for a partial one add
  the text of the release notes and of the message to the owner.
- **Standing requests:** what the owner asked of the product as a whole, quoted with dates, from the
  top of the specification; in every audit, also when this change is about something else. If the
  specification has no such list, recover it first (spec-gated-implementation, planning). "None found"
  names where you looked, "not readable" what is missing.
- **Where it applies:** the list of ways in and siblings, from "Everywhere the change applies" below.
- **Intent:** the specification, its acceptance criteria, and for
  spec-gated work the stage issues' `Ruling:` lines and the Review Focus list.
- **Checks already run** with their results, so it does not repeat them, and
  any still running (their results follow in the next round).
- **Who did it:** each implementation part with its worker or service thread and commits. For a part
  you did yourself, its `Own work:` line (manager skill), when and where you told the owner (thread and
  time, issue link), the commit of your first edit, and where the failed attempts or quota figures are.
- **Still open:** Reframe appends the repository's open `audit` issues (pass
  `repo_dir`), so the auditor rechecks those instead of re-auditing old code. In
  a project without GitHub, list the open findings from your ledger instead. For each one
  this range doesn't fix, name the stage issue or dated task that has it; one without blocks.
- **Found on the way:** every possible fault a worker, service thread, test or you came across and that is not fixed, with
  who found it, file and line and how it fails; also each fix in the range that no request, criterion or finding asked for.
  Don't leave one out, grade it or start on it: the auditor decides. "None" when there are none. Later ones go in
  the next round's message.
- **Out of scope:** what this deployment deliberately does not change.
- **Scratch:** the exact folder for a throwaway reproduction, and any limit tighter than those in the
  auditor-role skill.
- **Ask:** only questions you add this time. The standing ones are in the auditor-role skill. The brief never
  widens the auditor's limits or drops a standing check.

## Everywhere the change applies: your part

- Give the list for each capability the range adds, changes or fixes, and for
  each distinct change in behavior and each fix taken from upstream (not per commit, not
  for mechanical edits): every way in and every sibling, with its requirement and check, or
  the reason it does not apply. For a small fix one line in the brief or commit is the
  list; never block for its form.
- For a new source, provider, format, device, model or the like, the list also has one row per thing those
  already in place offer: the shared workflow or path that gives it to the new one, and its check. A row
  served by a separate menu, page or pipeline is a gap.
- For a deployment audit, name the checks that wait for the build, and run them before you tell the
  owner the work is complete. A source fix they cause goes back as a follow-up round.
- Only a partial release the owner asked for in his own words may leave places out, and only when the brief, the release notes and the message to the owner
  all name them. Each is a criterion in the next stage's issue before you request the audit.

## Decide with request_audit

Write the brief (above) to a file in your task scratch folder, then call Reframe's
`request_audit` thread tool (Reframe 0.11.0-claudegpt.225 and later):

```text
request_audit { project: <name>, head: <sha to ship>, brief_file: <absolute brief path>,
                repo_dir: <repository folder>, base: <last audited sha, optional>,
                request: <the owner's words>, reference: <the original, or "none"> }
```

`request` and `reference` (Reframe 0.11.0-claudegpt.260 on, required there; before, put both
in the brief) are what the auditor checks first. `request` quotes the owner, one quote per
change in the range, then his standing requests; for work he did not ask for, say so ("own fix: ..."). `reference`
names the original, its version, where its source is and where it runs, and the path of
the list. With several changes, label them alike in both (`A: ... B: ...`) and give each
its original or "none"; "none" alone only when nothing in the range is based on another
program. Reframe keeps both for a deferred or pending audit and adds them to the brief of
the next one.

Reframe reads the quota, its threads and tasks, decides, and carries the decision
out itself. Do not open, message or reconfigure the auditor by hand. The answer
starts with the decision:

- **launch:** no auditor thread yet; Reframe opened `<your thread name> Auditor`
  with the brief.
- **wake:** an auditor thread exists on the chosen provider (`<your thread name>
  Auditor`, or `<project> Auditor`, matched ignoring case and spaces); Reframe gave it
  the brief, by thread id. If an auditor you opened was on another effort, Reframe
  also asked for the change, and the answer warns that a running auditor may start
  at its previous effort: do not call again. An auditor the owner opened on another
  effort keeps it; the answer says so, so ask him if it should change.
- **model:** the auditor runs on another model. One you opened: Reframe asked for
  the change and sends nothing else; call `request_audit` again once Reframe's
  message says it was applied. One the owner opened: nothing was sent or changed;
  ask the owner to switch it, then call again. (Reframe before
  0.11.0-claudegpt.232 also answered this for another effort.)
- **defer:** quota is low; Reframe scheduled the audit once at the actual reset
  date. The deployment goes ahead. Record `Audit deferred to <run_at>: quota` in
  the release notes or ledger and tell the owner.
- **pending:** a deferred audit for this project is already scheduled and covers
  everything since the last audited deployment. The deployment goes ahead. After `defer`
  and `pending` alike, pages and controls based on an original still wait for the audit
  of their list.
- A tool error that names your manager means you are not a manager: hand the
  change to it.
- A tool error saying the quota could not be read (Reframe 0.11.0-claudegpt.235 and
  later): nothing was sent or scheduled. Call again; if it keeps failing, report
  the range that is still unaudited and do not deploy on it.

`base` defaults to the last commit an auditor authorized for this project and
manager. With `repo_dir`, the open `audit` issues are appended to the brief. Each
request has an id, which the brief's last lines give the auditor; its verdict line
names it, and Reframe records the verdict in its audit ledger.
`request_audit { project, status: true }` reports the last request, its verdict with
the whole report and the last authorized commit.

**Get each verdict by asking (Reframe .241 on).** After `launch` or `wake`, and after
each follow-up round you send, call `request_audit { project, status: true, wait: true }`.
The call waits until a verdict you were not given yet is recorded (up to 25 minutes,
then it says the audit still runs: call it again) and returns the report as its
answer. Do not rely only on the auditor's message: Reframe may hold it while it
believes the owner is writing in your prompt. The same report may still arrive as a
message afterwards; it is not another verdict.

Without the tool (Reframe before .225), run `python -B scripts/auditor_plan.py
--project <name> --base <last audited sha> --brief-file <brief path>` from this
skill's folder and make the Reframe `calls` it prints, in order, with the given
arguments. It needs a Reframe thread's session and registers nothing, so first add a line `Request id:
<project>-<head sha>` to the brief for the verdict line, and record the verdict in the release notes or ledger
yourself. Outside Reframe neither works: hand the change to a manager thread, or report the range as unaudited and
do not deploy it.

What Reframe applies (the owner named these models for this role, so the
delegation standard's premium rule is satisfied):

| Seat | Quota | Thread |
|---|---|---|
| Astra 6.3 | `codex` weekly | provider `openai`, model `gpt-6.3-astra`, effort `high` |
| Fable | `claude` weekly | provider `claude`, model `fable`, effort `high` |

- Astra first, Fable second (0.11.0-claudegpt.255 on; before, the seat with more weekly
  left). A seat is eligible with 25% or more weekly left and no current short window
  under 10%. In the last 32 hours before its weekly reset these floors don't apply: quota
  left at a reset is lost, so only a used-up window blocks it.
- Below the floors a seat also stays eligible while its provider reports rate-limit reset
  credits (`resetCredits`, Codex only): the owner can reset the limits when they run
  out. Reframe never spends a credit. A seat above its floors goes before one eligible
  only through credits.
- Only windows with `status: current` count; a missing or `not_reported` one is unknown,
  never full.
- No eligible seat: defer to the earliest moment one becomes eligible (its window's
  `resetsAt`, plus five minutes). Never a regular-tier substitute.
- Never open a per-deployment thread (`audit-<project>-<sha>`): each seat keeps one
  persistent auditor thread per manager. Only an auditor the owner made or this
  manager opened is reused, never another manager's. Astra's and Fable's threads
  share the name and are told apart by provider.
- If Reframe reports that opening the auditor on the chosen model failed, use the other seat if it is eligible,
  otherwise defer by hand to its reset, and tell the owner.
- When a deferred task runs, it calls `request_audit` again with the range since the
  last audited deployment and the acceptance criteria of every deployment in it, and
  with every list and plan that waits for its approach audit.
  Its findings are fixed and shipped in the next deployment, audited normally.
