# Status in GitHub issues

Read this when you set up a plan's issues, take a stage over, or first update a stage.

### Track Status In GitHub Issues, Never In The Plan

The specification says what is required and the plan says how the work is divided.
Neither holds status: no checkmarks, percentages, dates, "done" or "next" notes,
or progress logs. Status written into plan entries goes stale, contradicts itself
and cannot be picked up after a compaction or handover. The issues are the only
record of status, called the **stage issue** below.

- **Set up when the plan is agreed, before implementing:** one milestone per plan
  and one issue per stage, labelled `stage` (create missing labels). Search for
  existing issues first. The body links the specification and plan and holds the
  objective, dependencies, the required evidence, and one checkbox per acceptance
  criterion with its requirement ID.
- **Status:** open without a status label is not started, `stage:active` is the one
  ACTIVE stage, `stage:blocked` is BLOCKED, closed is verified complete. Set `stage:active`
  before the stage's first edit or brief. First list the repository's open `stage:active`
  issues in all milestones, and the open bugs and audit blockers of delivered stages: [gaps](gaps.md),
  "One Stage At A Time", says which of them come first. Work on a stage without the label is a mistake to correct at once.
- **Current state:** keep a short `Current state` section at the top of the body and
  edit it in place: what is done, what remains, the next action. Update it at
  meaningful checkpoints and always before pausing or handing over.
- **History goes in comments:** rulings, failures and their causes, source readiness,
  verification evidence. Tick a criterion only with its evidence in a comment.
  A check with made-up data, devices or programs proves the logic, not the result: write "made-up only" beside it, run it
  for real where you can, and tell the user what was never tried for real. Don't close the stage as complete before that.
- **Bugs** found along the way get their own issue, linked to the stage issue when
  they affect it. One fixed at once within the stage needs only its commit.
- **Closing:** only after the stage's reconciliation passes, with a comment naming the
  commits and evidence. Reopen the issue if a later regression invalidates it.
- **Resuming** after a compaction, handover or pause: read the milestone's open issues
  and the active stage issue first, then check them against the repository.
- **One writer:** the thread that owns the plan updates stage issues; workers report
  to it. In a public repository keep local paths, credentials, private data and
  other projects out of issues.

### Issues Hold Facts About The Project

The owner, 2026-12-31: "I don't need self-moral opinion inserts in my issues". This holds for titles, headings, bodies,
comments and the fields of `update_stage`, in stage, bug and audit issues, whichever model writes them.

- **Write:** the requested outcome, observed facts, evidence someone can repeat, technical constraints, effect, what
  remains and how it is checked. Example: "The public page returned HTTP 200, the separate data service 401. Fetching
  reviews in the app is not verified."
- **Leave out:** personal judgments, lectures, self-justification and accounts of why an agent would not do something.
- **Say whose it is.** Keep the owner's decisions (quoted), proposals and an agent's limits apart. A `Ruling:` is a project
  decision: an agent's own limit or preference is never one, and never becomes a restriction or wish of the owner.
- **Work that did not happen** stays visible: name the step that is open and what would complete it. A fallback is not
  acceptance, and its criterion stays unticked. Tell the owner directly, in your thread, what you did not do and why.
- Real safety, privacy and permission requirements, failed checks and uncertainties stay in, stated as facts.

**In a Reframe thread with the `update_stage` tool** (Reframe 0.11.0-claudegpt.256 on) use it for these updates instead of
`gh`. Name the stage once (`issue: "owner/repo#12"`, plus `repository` when your folder is not the checkout).

- At a checkpoint and before you pause or hand over, give only what changed: `next`, `remaining`, `done`, `waiting_for`
  (one line each), `decision` with its reason, `met` with the evidence per criterion ID. Reframe adds the branch, commit,
  CI result, last audit verdict and scheduled task itself, and posts decisions and evidence as comments.
- `status`: `active`, `blocked` (needs `waiting_for`) or `done`, which closes the issue and is refused while a criterion is
  unticked. So start each checkbox with its ID (`- [ ] R4.2 ...`).
- After a compaction Reframe gives you a short note with the stage; without fields the tool returns it from GitHub. A
  Gemini thread gets the note with its second model call after a compaction, so it calls the tool without fields first.
- When you committed after the last update and end your turn, Reframe asks once for an update (.257 on). Do it and stop.
- Handing over: the next owner calls it with `issue` and `take_over: true`. Offline updates are kept and sent later.
- The stage's milestone, objective and criteria are still set up and edited with `gh`.

Without a GitHub remote, create a private repository when standing instructions
allow it. Otherwise keep one separate status file with the same content, never the
plan. For an existing plan that carries status, move the status into issues once,
checked against the actual code, and delete it from the plan.
