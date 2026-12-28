---
name: auditor
description: Managers only. Use before starting work on a product or project for the first time or on a feature based on another program (approach audit of the specification and plan), before any deployment of changed behavior, and when the owner says "audit". A deployment is anything that puts new code where the owner uses it - a release, an install or activation, publishing, merging to an auto-deployed branch, and also copying a built binary, add-on, plugin, mod, script or config into the folder or device it runs from (a game or app folder, a tools folder, a phone), including each reinstall in a fix-and-retest loop. One flagship auditor at high effort validates the feature against its specification, hunts bugs and flags maintenance debt; the deployment is authorized only on its AUTHORIZE verdict, or deferred to the next quota reset when quota is low.
license: MIT
metadata:
  version: "0.10.0"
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

## Approach audit: before the first work on a product or from an original

The first time a manager starts building a product (a new project, a rewrite, a
port, an add-on or tool for something new, or the first work on an existing product
no audit has been recorded for), the auditor reviews the approach before any code is
written. A wrong approach is cheapest to fix before the first line.

- Skip it for one-off scripts and throwaway experiments that will never be
  deployed; the first deployment audit covers those if they ever are.
- Write the specification and the staged plan first (spec-gated-implementation),
  commit them, and request the audit with `head` at that commit. When
  `request_audit` reports no earlier audit for the project, give `base` as the
  empty tree (`4b825dc642cb6eb9a060e54bf8d69288fbee4904`) for a new repository, or
  the commit the existing code stands at. An AUTHORIZE here becomes the base for
  the first deployment audit, which then covers only the code written since.
- In a product already audited, the range since the last audited commit may hold code
  too: the brief names it and the auditor audits it as usual, so the next base is right.
- Use the same brief, reply format and thread. The brief says "Approach audit"
  and holds the request, the specification, the plan, the platform and owner
  constraints (language, frameworks, gates), what already exists, and the options
  you rejected with why. Existing code at `base` is reviewed only for whether the
  plan fits it, not audited line by line.
- Ask:
  1. Does the plan meet every requirement, and can each criterion actually be
     verified as planned?
     For work based on an original, first open the original and check the list of what
     it offers, then the plan against the list ("Work based on an original" below).
  2. Optimal solution: is this the best route to the outcome, or can it be
     improved? Judge the plan itself: its architecture, the order and split of its
     stages, where risk is retired, what gets proven first. If a different set of
     stages, a different design or a different data source would reach the solution
     more reliably or with less rework, say so and lay that route out. The auditor
     may search the web and read public documentation to compare approaches.
  3. Which assumptions are unproven (file formats, memory layouts, APIs, platform
     behavior), and what cheap probe would prove each one before the build depends
     on it?
  4. Which conditions would a real user hit first that the plan does not cover?
- BLOCK means "revise the plan first", with evidence for a better approach or a
  missing requirement. Revise, commit, and send the diff as a follow-up round, as
  for code. Work that does not depend on the disputed part may start meanwhile.
- A quota deferral does not hold the work: start it, and the deferred audit then
  reviews the plan together with what was built. Exception: for work based on an
  original, start only what does not depend on the list (an engine, for example). Its
  pages and controls wait until the list has been audited, also after `pending`, and
  also when other deployments go ahead.

## Work based on an original

For a port, migration, replacement or integration of an existing program, and anything
the owner asked for as "like X" or "inspired by X", the auditor checks the owner's
request before the specification. A specification that shrank the request passes every
one of its own criteria. (2026-12-26: a migration "as it is now" was authorized after
17 rounds with the engine ported and much of the old panel missing, because nobody had
listed the old panel and the brief did not ask.)

- The manager gives the owner's words, the original (source, version and where it runs)
  and the list of what it offers (spec-gated-implementation, "Work Based On An
  Original"), with pictures of the original's windows, tabs and menus.
- The auditor opens the original itself and lists what a user can do, set and see there
  **before** it reads the manager's list. On later audits it reuses its list and rechecks
  only the rows a change touches; a change that touches none needs no comparison.
- **Approach audit:** it compares the list with the original and the plan with the list.
  Nothing is built yet, so it asks for no pictures of our program.
- **Deployment audit:** it compares the source with the list, row by row. It needs no
  build either: the manager adds pictures of ours when it has them, and otherwise compares
  both running programs, window by window, after the build and before it tells the owner
  the work is complete. A row missing then goes back as a follow-up round.
- Layout and style may differ. A function, value, range, state or command may be missing
  only when a better feature for the same job is **already in place** in our product and
  the list names it and says why it is better, or when the owner's own quoted words leave
  it out. The auditor judges whether it really is better. A `Ruling:`, a plan for later or
  "not needed" is no reason.
- Blockers: a missing row without such a reason, a specification narrower than the
  request, and no list at all.
- A partial release is allowed when the brief, the release notes and the message to the
  owner (both given to the auditor) all call it partial and list what is missing, and
  nothing in it offers to retire the original. The listed gaps in the program then don't
  block. An incomplete list or a specification narrower than the request still does.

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

## Decide with request_audit

Write the brief (below) to a file in your task scratch folder, then call Reframe's
`request_audit` thread tool (Reframe 0.11.0-claudegpt.225 and later):

```text
request_audit { project: <name>, head: <sha to ship>, brief_file: <absolute brief path>,
                repo_dir: <repository folder>, base: <last audited sha, optional>,
                request: <the owner's words>, reference: <the original, or "none"> }
```

`request` and `reference` (Reframe 0.11.0-claudegpt.260 on, required there; before, put both
in the brief) are what the auditor checks first. `request` quotes the owner, one quote per
change in the range; for work he did not ask for, say so ("own fix: ..."). `reference`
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
arguments.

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

## The brief

The brief stands on its own (reframe-threads template) and carries:

- **Role:** "You are the pre-deployment auditor. Read-only for code: no edits,
  commits, pushes, installs or deployments, and no threads or agents of your own.
  Your one write is GitHub issues and comments for your findings (enable the
  repository's Issues first if they are disabled)."
- **Where:** the absolute repository path, the base commit (last audited deployment)
  and the head commit or worktree to ship, and the deployment target.
- **Request:** the owner's own words, and the original the work is based on with the
  list of what it offers and its pictures, or "none" ("Work based on an original"). Say
  whether this is an approach audit, a full release or a partial one; for a partial one add
  the text of the release notes and of the message to the owner.
- **Where it applies:** the list of ways in and siblings ("Everywhere the change applies").
- **Intent:** the specification, its acceptance criteria, and for
  spec-gated work the stage issues' `Ruling:` lines and the Review Focus list.
- **Checks already run** with their results, so it does not repeat them, and
  any still running (their results follow in the next round).
- **Still open:** Reframe appends the repository's open `audit` issues (pass
  `repo_dir`), so the auditor rechecks those instead of re-auditing old code. In
  a project without GitHub, list the open findings from your ledger instead.
- **Out of scope:** what this deployment deliberately does not change.
- **Allowed:** reading anything in the repository; running the project's existing
  tests and read-only commands through its gates; a throwaway reproduction under
  the scratch folder you name. No new test suites.
- **Ask:**
  1. Compare the change, and the specification, with the owner's request and with the
     original, as in "Work based on an original". Then validate each acceptance
     criterion: met, not met or unverified, with evidence.
  2. For each capability the range adds, changes or fixes, and each distinct behavior
     change or fix taken from upstream, search the source yourself, not limited to the
     manager's list: where else would a user expect this? Look at every way into the
     product (window, command line, MCP tools, remote access, automation, service, import
     and export, restore and retry) and every sibling that does the same job, also those
     with separate code and no link to the change yet. Compare with the list.
     - Planned work (an approach audit, or that part of a mixed range): does the plan cover
       each place and its check? Nothing has to be built.
     - Source changes: follow each path to its result and read the check results there are.
       Checks the brief names as waiting for the build are pending, not missing.

     Block on a place that is neither covered nor validly excused, on an unexplained
     difference for the same action under the same conditions, and on a missing list; one
     line is enough for a small fix. A gap from before that the range does not touch is a
     should. Valid reasons: the job does not exist there, it already behaves this way, the
     platform cannot do it, its permissions exclude it on purpose, or the owner's quoted
     words leave it out. "Not supported there yet", "upstream didn't touch it" and "later"
     are none. In a partial release, gaps named in the brief, the release notes and the
     message to the owner do not block.
  3. Find bugs in the change.
  4. Find bugs in code the change calls, replaces or depends on that will bite once
     this ships, including pre-existing ones.
  5. Check each Review Focus line deliberately.
  6. Flag maintenance debt in the changed code and the code it touches: duplicated
     logic, dead or obsolete paths, stacked workarounds, state owned in two places,
     complexity that already makes the next change harder. At most five per audit,
     most valuable first, each naming the concrete burden.
  7. Apply the size ratchet (below) to the brief's size report, or run its git
     steps when the brief has none.
  Not style or taste: a maintenance finding cites the code and what it costs, not
  a preference for cleaner-looking code. Ask for a test only by naming the
  realistic regression it catches and why the existing checks miss it.
- **Reply format**, exactly:

```text
VERDICT: AUTHORIZE | BLOCK at <commit reviewed> for <request id>
Request: met | partial, declared | narrower - <what is missing>. Original: <n> rows compared, <m> left out for a better feature in place, <k> missing | none.
Places: <n> checked, <m> not applicable, <k> missing - <which> | no list.
Criteria: R1 met - <evidence>; R2 unverified - <why>; ...
A1 [blocker|should|maintenance|nit] [new|pre-existing] <file>:<line> <issue>. Evidence: <how it fails>. Fix: <smallest fix, deletion preferred>.
```

  BLOCK when any blocker is open, a criterion is not met or the request is not met. Every finding cites a
  file and line and how it fails (for maintenance: what it costs); a finding
  without evidence is a nit at most. Maintenance findings never block.

## Size ratchet

Large files cost every later change: each agent that edits them reads all of them.
Debt may not grow, existing debt shrinks on a budget, and no deployment waits for
an unrelated split.

**The report.** request_audit with `repo_dir` (Reframe 0.11.0-claudegpt.228 and
later) adds a size report to the brief, measured at the audited head (and base)
through git, never the working tree, which is often on another branch. Without
one (older Reframe, the audit is outside Reframe, or the brief says "Size report:
not run") the auditor runs the same steps:

```text
git ls-tree -r -l <head>                        # bytes per file at head
git ls-tree -r -l <base>                        # bytes per file at base
git diff --find-renames --numstat <base> <head> # renames, splits, growth
git log --since=90.days --name-only --format= <head>   # churn per file
git cat-file -p <head>:<path>                   # only for oversize files: lines, longest function
```

**Limits.** Defaults, overridable per repository in `.audit-size.toml` at its root:

```toml
max_file_bytes = 49152      # a source file over 48 KB is oversize
max_file_lines = 1000       # or over 1000 lines, whichever comes first
max_function_lines = 150    # longest function or method, by simple per-language heuristics
growth_slack_bytes = 2048   # growth of an oversize file that is tolerated per deployment
exclude = []                # extra globs, added to the defaults below
```

Bytes come first because line counts mislead on long lines. Always excluded: lock
files, vendored and dependency trees (`vendor/`, `third_party/`, `node_modules/`),
generated files (`*.g.*`, `*_pb2.py`, `*.min.*`, files marked generated in their
header) and binary assets. Test files are reported but never ratcheted.

**Ratchet (base..head).** Evidence for a blocker, one finding per file:
- a source file over a limit that the range creates, or that it pushes over a limit;
- an already-oversize file that grows by more than `growth_slack_bytes`;
- a new function over `max_function_lines` in the range.

A split is not growth: a file the range creates is exempt when a file in the same
range shrank by at least as many bytes (with `--find-renames` for moves). The
auditor proposes the blocker; the manager rules on it like any other (it may
defer one, with a reason). The usual fix is to split the file in the same
deployment, while the change is fresh. With no base (a project's first audit)
there is no ratchet verdict, only hotspots.

**Existing debt.** Hotspots are oversize files ranked by bytes × commits in the last
90 days. The auditor files or updates one `audit:maintenance` issue per hotspot,
for the top three at most, inside its five maintenance findings. They never block.
The manager splits them in its consolidation work, starting with the hottest, and
always when a change already has to edit that file heavily.

## Issues

When the repository has a GitHub remote, the auditor files its findings there, so
they outlive its context and the next audit starts from them:

- If the repository has Issues disabled, it enables them
  (`gh repo edit <owner>/<repo> --enable-issues`) and files there. That is the
  one repository setting it may change; it never falls back to delivering the
  findings only in the verdict because Issues were off.

- One issue per blocker, should or maintenance finding, labelled `audit` and
  `audit:blocker`, `audit:should` or `audit:maintenance` (it creates the labels if
  missing). The body holds the severity,
  new or pre-existing, file and line, evidence, the smallest fix and the audited
  range `<base>..<head>`. Nits stay in the report.
- It searches the open `audit` issues first: the same defect gets a comment on the
  existing issue, never a duplicate.
- On later rounds and audits it comments `resolved` or `still open` on the issues it
  rechecks, and reopens one that was closed without a working fix. It leaves the
  manager's `audit:deferred` relabelling alone and does not count those as blockers. It does not
  reopen one the manager closed as overruled after weighing its rebuttal; it may
  add a comment that it still disagrees.
- Public repositories: nothing from outside the repository in issue text (local
  paths, host names, other projects, credentials).
- The verdict names each finding's issue number. Only without a GitHub remote, or
  when enabling Issues fails (it names the error in the verdict), do the findings
  stay in the verdict for the manager to keep in its ledger.

The `audit` labels are the auditor's. The manager still opens its own issues when
the owner asks or when it judges one worthwhile.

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
