---
name: auditor
description: Managers only. Use before starting work on a product or project for the first time or on a feature based on another program (approach audit of the specification and plan), before any deployment of changed behavior, and when the owner says "audit". A deployment is anything that puts new code where the owner uses it - a release, an install or activation, publishing, merging to an auto-deployed branch, and also copying a built binary, add-on, plugin, mod, script or config into the folder or device it runs from (a game or app folder, a tools folder, a phone), including each reinstall in a fix-and-retest loop. One flagship auditor at high effort validates the feature against its specification, hunts bugs and flags maintenance debt; the deployment is authorized only on its AUTHORIZE verdict, or deferred to the next quota reset when quota is low.
license: MIT
metadata:
  kind: management
  roles: "manager"
  version: "0.11.0"
  compatibility: Needs Reframe 0.11.0-claudegpt.225+ (request_audit) or, before it, Python 3.11+ for the fallback script; LLM Coordinator usage quota.
---

# Auditor

One flagship model at high effort reads the change that is about to ship and
answers one question: may this deploy? It validates the feature against what was
asked, looks for bugs in the change and in the code it touches, and flags the
maintenance debt it finds there. No council, no scores, no rounds chasing a number.

The auditor is one persistent thread per manager and seat, so it remembers what it
already cleared: each audit covers only what changed since the last audited
deployment and the code that change touches, never the whole codebase again.

Review discipline adapted from the `sol-loop` skill in t3dotgg/tstack
(https://github.com/t3dotgg/tstack).

## Who

Only manager threads deploy, and the auditor belongs to the manager. A manager is a
thread the owner opened, or moved to the top level of Reframe's sidebar (Reframe
0.11.0-claudegpt.252 on); service threads, workers and reviewers were opened by
another thread. They never deploy or run this skill: they hand the verified change
to their manager, with the specification, acceptance criteria, stage issues and check
results the brief needs, and the manager audits and deploys it. request_audit
refuses any other thread and names its manager.

## When

- Before the first implementation work on a product or project: the approach audit
  below. Once per product, not per feature.
- Before the pages and controls of anything based on an original (a port, migration,
  replacement, integration, "like X", "inspired by X"), also in a product audited
  before: an approach audit of the list of what the original offers and of the plan
  for it. Once per original; when a later change takes in more of it, only those rows.
- Before every deployment of changed behavior: a release, installing or activating
  a build on the owner's machine, publishing a package or skill, merging to a branch
  that deploys itself. A fix-forward hotfix is audited too; its diff is small.
- Copying a build into the place it runs is a deployment too, however informal:
  a `cp` of a DLL, add-on, plugin or mod into a game or application folder, a
  script or binary into a tools folder, an APK onto a phone. A project with no
  release process, a personal tool or a playtest loop gets no exemption. In a
  fix-and-retest loop, audit each reinstall; its diff since the last audited one
  is small, so the round is quick. (2026-12-21: a game add-on was reinstalled
  several times by file copy with no audit because nothing looked like a release.)
- Audit what is new since the last audited deployment, as one diff. Several changes
  going out together get one audit, not one each.
- Skip it for changes that alter no executable behavior: docs, comments, release
  notes, version bumps alone.
- The owner can waive it for one named deployment ("deploy without audit"). Nobody
  else can, and a waiver does not carry over to the next one.
- In spec-gated work the audit is the final fresh review (its step 6) when the
  outcome deploys; do not also run the GPT and Gemini reviewer pair.

## Approach audit, and work based on an original

**Read [approach and originals](references/approach-and-originals.md) before either.** What binds:

- Before the first work on a product, and before the pages and controls of anything based on an
  original, commit the specification and plan and request an approach audit. BLOCK means revise
  the plan first; work that doesn't depend on the disputed part may start.
- For work based on an original the auditor checks the owner's own words and the original
  before the specification, against the list of everything the original offers. A row may be
  missing only when a better feature for the same job is already in place, or his quoted words
  leave it out. No list, or a specification narrower than the request, is a blocker.
- A quota deferral doesn't hold the work, except the pages and controls based on an original:
  they wait until their list has been audited.

## Everywhere the change applies

A feature is often wired to one path while the others are forgotten, and an improvement
to one sibling product is not mirrored in the other. The manager settles this before the
audit; the auditor checks it and is not the first to look. The rules for the list and for
valid reasons are in spec-gated-implementation, "Everywhere It Applies". The auditor sees
only the brief, so the brief's Ask carries its part.

- The manager gives the list for each capability the range adds, changes or fixes, and for
  each distinct change in behavior and each fix taken from upstream (not per commit, not
  for mechanical edits): every way in and every sibling, with its requirement and check, or
  the reason it does not apply. For a small fix one line in the brief or commit is the
  list; never block for its form.
- **Approach audit:** the list and the planned checks; there is no result yet.
- **Deployment audit:** each path followed through the source to its result, and the check
  results that exist. The brief names the checks that wait for the build; the manager runs
  them before it tells the owner the work is complete, and a source fix goes back as a
  follow-up round.
- Blockers: a place where the change applies that is neither done nor validly excused; an
  unexplained difference between two places for the same action under the same conditions
  (a difference its permissions, platform or requirements call for is not one); and no
  list at all. A gap from before that the range does not touch is a should.
- A partial release may leave places out when the brief, the release notes and the message
  to the owner all name them. They stay open as tracked deferrals. This never excuses a
  missing row of an original.

## Order: audit the source, then build once

The auditor reads source; it needs no build. Building first and auditing after
wastes a build every time the audit blocks (owner, 2026-12-20).

- Request the audit as soon as the source to ship is committed. Do not hold it for
  the release build, packaging or long test runs.
- Quick, cheap checks may run alongside it; say in the brief which are still
  running and send their results in the next round. A build already running when
  you request the audit may finish and count as evidence.
- Fix rounds go to the auditor as source diffs. Do not rebuild between rounds.
- Build, package and run the release checks once, after AUTHORIZE, from the
  audited commit. Only a failure there changes the source again, and that fix
  goes back to the auditor as a follow-up round before shipping.

## Request the audit

1. Write the brief with **[the brief](references/brief.md)**: role and limits, where, the owner's
   request, where it applies, intent, checks run and still running, what is out of scope, the Ask
   and the exact reply format. The auditor sees nothing else.
2. Call Reframe's `request_audit`:

```text
request_audit { project: <name>, head: <sha to ship>, brief_file: <absolute brief path>,
                repo_dir: <repository folder>, base: <last audited sha, optional>,
                request: <the owner's words>, reference: <the original, or "none"> }
```

   `request` quotes the owner, one quote per change; for work he didn't ask for say "own fix: ...".
   `reference` names the original, its version, source, where it runs and the path of its list.
3. Act on the answer. Reframe picks the seat (Astra 6.3 first, then Fable) and opens or wakes the
   auditor: never do that by hand.
   - `launch`, `wake`: it has the brief.
   - `model`: call again once Reframe says the change was applied; ask the owner when he opened
     that auditor.
   - `defer`, `pending`: the deployment goes ahead. Record `Audit deferred to <run_at>: quota` and
     tell the owner.
   - An error that names your manager: hand the change to it. Quota unreadable: call again, and
     don't deploy on an unaudited range.

   For anything else, the seats' quota rules, or a missing tool (`scripts/auditor_plan.py`), read
   [request_audit in detail](references/request-audit.md). Never a regular-tier substitute, and never a
   thread per deployment.
4. Get each verdict, also after a follow-up round, with
   `request_audit { project, status: true, wait: true }`; after 25 minutes call it again. The same
   report may also arrive as a message.

The verdict starts with `VERDICT: AUTHORIZE | BLOCK at <commit> for <request id>`. Findings are
`blocker`, `should`, `maintenance` or `nit`; Maintenance findings never block. The auditor files
them as GitHub issues labelled `audit`. Files that grow past the limits are blockers too: see the
[size ratchet](references/size-ratchet.md).

## Acting on the verdict

- Verify every finding against the code yourself, reproducing it when that is cheap.
  The auditor's confidence alone decides nothing.
- **You set the severity.** The auditor's label is a proposal: for each confirmed
  blocker, decide whether it blocks this release or is deferred. Defer one that
  this change does not introduce or make worse, or whose fix would hold back a
  release that is otherwise better for the user. To defer, relabel the issue
  `audit:deferred` (it stays open; create the label if missing) and comment why and which later release fixes
  it. The open issue is the tracker: it is fixed in that release, and the next
  audit's brief lists it. Never defer a regression this change introduces, data
  loss or a security hole.
- Fix confirmed blockers and shoulds, pre-existing ones included: a bug found is a
  bug fixed. A pre-existing should that is large may ship in the next release, but
  it is fixed, not just reported. Nits are your call.
- Maintenance issues do not hold the release. Address them in a later one: batch
  related ones into a refactoring change (in spec-gated work, a consolidation stage
  when the stage-closure assessment agrees), and close each by that commit or with
  the evidence that it is not worth the change.
- Every audit issue ends one of two ways: closed by the commit that fixes it
  (`Fixes #n`), or closed with a comment giving the evidence that it is not a bug,
  also sent to the auditor. Never close one silently or because it is old.
- If fixing the findings grows the change well beyond what was asked, do not stop
  to ask: fix the blockers in this release, move large non-blocking fixes to the
  next one under their issues, and say so in your report.
- **Follow-up rounds** go to the same thread: the fix diff and the finding IDs you
  addressed or declined (issue numbers where filed). The auditor rechecks only those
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

## Deploy and finish

- Deploy only on AUTHORIZE for the exact commit audited, or when every remaining
  blocker is one you overruled with recorded evidence (or under a quota deferral
  above). An open `audit:blocker` issue you have neither overruled nor relabelled
  `audit:deferred` blocks deployment. A later change to what
  ships needs at least a follow-up round on that diff.
- Record one line in the release notes or ledger: `Audited by <model> at <sha>:
  AUTHORIZE (<n> findings fixed, <m> declined)`, or `OVERRULED A3, A5` instead of
  `AUTHORIZE` when you deployed over remaining blockers, and `deferred #n` for each
  blocker you deferred.
- The auditor thread is persistent: do not delete it. Keep the lessons (a recurring
  bug class is worth a project note) and clean the audit's scratch, the brief file
  included.
