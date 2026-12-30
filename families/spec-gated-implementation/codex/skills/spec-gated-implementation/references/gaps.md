# Blockers, parking and deferrals

Read this before you start a stage or hand out work while one is open, mark a stage BLOCKED, move required work to another stage, or advance with a known gap.

### One Stage At A Time

The owner, 2026-12-30, about streamed videos being built while the torrent downloads were still broken: "What
part of this is staged deployment?!"

- **One ACTIVE stage per project,** not per plan, milestone, branch, worker or thread. Only a component that
  another manager audits and releases counts by itself.
- **The next stage starts when this one is delivered:** its criteria verified and, when it ships,
  released under the auditor skill's deployment rules, which also cover a waived or deferred audit.
  "Written, waiting for its test run" or "blocked by an audit finding" is not delivered. Until then nothing of a later stage
  is coded, tested, tried out or handed to anyone, also not in a separate branch or in different files.
  Specifying and planning later stages is allowed when the current one does not wait for you.
- **A stage ships once and whole.** The owner, 2026-12-30: "spliting multiple stages in pieces and have every single one
  of the corrupted is not what I asked for". No release carries a part of a stage, and none goes out with a known
  blocker of that stage deferred. A stage too big to deliver at once is planned as smaller stages, each complete and
  usable by itself, before it starts, not cut up when it takes long. Repairs of delivered work ship on their own.
  A partial release needs the user's own words.
- **Broken delivered work comes first.** Before a stage starts, look at the open bugs and `audit:blocker`
  issues of everything already delivered. A confirmed defect the user can meet in normal use is
  fixed and released first, and reopens its stage when it breaks a criterion of it. The user can order it otherwise.
  A fault found only by reading code, or one that needs a situation he is not in, is not this: it goes with
  the next stage, unless it can cost him data or expose something in the way he uses the product. That one is repaired
  next, by itself.
- **Postponed findings go with the next stage.** Its issue lists every open audit finding of the product, of any
  level, as a criterion before its first edit (related small ones together); they are built, checked and shipped with it.
- **One version at a time.** The owner, 2026-12-30: "Why are you implementing several versions at the same time" and
  "Claude is prioritizing burning tokens over the actual work" (three apps in progress, and one app's next version begun
  because workers were free). The next version of an app starts after the current one is released; a repair of what is released is not a version here and ships at once. Apps that get
  the same change and are released separately go one after the other: build, audit and release the first, then the next, with
  everything its audit found already fixed there. Until then each app still to come is a criterion in the next
  stage's issue and is named in the brief, the release notes and the message to the owner, as for a partial release
  (his words above ask for this order). The delivery in progress has the one `stage:active` label.
- **A free worker place** goes to whatever delivers the current stage sooner: its remaining parts, tests that can
  already run, reproductions, checks of a delivery. If there is nothing, it stays free.
- **Parking** a BLOCKED stage (below) is the only way to the next one without delivering. Waiting for a worker, a
  build, a test run or an audit round is not BLOCKED.
- **Only a step of the user is left:** tell him the step, in plain words, as soon as he can take it, and again in the
  next report until he answers. An issue that says "waiting for the user" has not asked him. When the thing a BLOCKED
  stage waits for is delivered, update that stage the same day.
- **You find a second stage in progress:** stop its work, commit what is there on its own branch, note it in its issue,
  and put everyone on the first one. It does not go along in the first one's release.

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
