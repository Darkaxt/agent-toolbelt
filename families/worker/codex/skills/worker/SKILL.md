---
name: worker
description: For managers, service threads and reviewers. Use inside a Reframe thread before handing bounded work to a worker - mechanical edits, searches, isolated tests, reproductions, bulk reading, independent checks - and when a worker's report arrives. Reframe picks the provider from the subscription quota (request_worker); this skill covers what to hand over, the brief, checking the delivery, effort and retries, and cleaning up. Not for opening an auditor (auditor skill), a reviewer or a service thread (reframe-threads skill).
metadata:
  kind: management
  roles: "manager, service, reviewer"
---

# Worker

A worker is one Reframe thread for one bounded task. You keep the requirements and the
result; it does the legwork. Reframe chooses who runs it, so the choice follows the quota
and not a guess.

## Hand over or keep

- **Hand over:** mechanical edits, searches, isolated tests, reproductions, bulk reading and
  summaries, independent verification, an implementation whose design is settled.
- **Keep:** requirements, architecture, integration, final verification, releases and
  everything addressed to the owner.
- **A manager** hands over all implementation, wiring and fixes of any size included, and takes a
  part over only as the last fallback, with a recorded reason: the manager skill has the two
  cases. Knowing the code already is not one; that knowledge goes in the brief.
- **A service thread or reviewer** does the work itself when it needs most of what it already
  knows. When a compaction took that knowledge and it would read it all again, it hands the
  settled parts or the tracing over instead.
- **Use an inner agent** (your client's own subagent) for a lookup of a few minutes. Use one
  that is a copy of you, with this conversation (Claude Code's `fork`), for a small side task
  whose brief would take longer than the work. A copy carries the whole conversation on your
  model's quota and the owner can't watch it, so use it sparingly.
- A component with a service thread goes to that thread, not to a worker.
- Workers open nothing. A worker that needs more hands reports back.

## Open it: request_worker

Write the brief to a file in your task's scratch folder, then call Reframe's
`request_worker` (Reframe 0.11.0-claudegpt.255 and later):

```text
request_worker { name: <short, unique>, brief_file: <absolute path>,
                 folder: <its project's folder, optional>, reasoning_effort: <low if omitted>,
                 delivers: <owner/repo#number of the delivery>,
                 goal: <condition checkable from real state, for a batch, optional> }
```

**`delivers`**: the stage, bug fix or release this work is
part of, as `owner/repo#number`, `#number` with the folder's repository, or a short release name where there is no
GitHub repository. All parts, tests and audit fixes of one release name the same one, also when a fix has an issue of
its own; sibling apps released separately are separate ones. The first worker opens that delivery; a request for another
one is refused until it has ended. Two exceptions, shown to the owner: `beside: "owner: <his words>"` when he asked for
both, `beside: "repair: <released version and what is broken>"` for something already released.
It ends when its issue is closed, or with your next request: `previous: "released: <version>"` or `"parked: <reason>"`.
Say released only when it is, and park only a stage that is BLOCKED (spec-gated-implementation, gaps), never to get
the next one started. With several open, one line each, starting with its name: `owner/repo#12 released: 1.4.0`.
Stopping or deleting workers does not end it. Giving a worker new work with message_thread or wake_thread needs
`delivers` too when that work belongs to another delivery than its last, or its delivery has ended: same rule, same
exceptions, and a repair goes first. A closing word
goes with message_thread and `expect_report: false`.

Reframe reads the quota at that moment, picks the provider and its top regular model, puts
the worker's limits and the reporting rule above your brief, and opens the thread. The answer
names the provider and why, with the figures ("Gemini: 95% left, resets in 19 h"); so does
the thread's row. What it applies:

- Workers rotate between Gemini and Claude, spread over both when several work at once. A
  weekly reset within 2 days goes first, soonest first, as quota left at a reset is lost;
  otherwise the most weekly quota left per day until the reset.
- There is no minimum: a provider is out only while one of its windows is used up.
- OpenAI is kept for the auditor and is taken only when both others are used up.
- At most three of your workers work at the same time. One that has stopped and waits for
  your review does not count; one that waits with `monitor` does.
- Without a readable quota it guesses nothing: call again, or name a provider with a reason.

**Name a provider only for an exception**, with `reason`:

| `reason` | When |
|---|---|
| `owner` | the owner named the provider or model for this task |
| `image` | new images: GPT's image model; refinement passes: Gemini |
| `browser` | the work needs a browser that only one provider's rule covers |
| `refusal` | a policy refusal: same effort on Claude (`opus`); if that refused or is used up, `openai` with model `gpt-6.1-sol-daybreak` |

Never reword a request to get past a refusal. If both refuse, tell the owner.

`open_thread` is for the rest and needs its own `reason`: `owner`, `service` or `reviewer`.

## The brief

It knows nothing of your conversation. Reframe adds who opened it, that it opens nothing and
that it reports with message_thread. You write:

- **Task:** the outcome and the acceptance criteria, each checkable.
- **Where:** absolute paths, branch or worktree. Two threads never edit the same checkout:
  give it its own worktree or files.
- **Known already:** the decisions, facts and dead ends you have, with file and line. This
  saves more than any effort setting.
- **Not to touch:** paths, other repositories, credentials, live state.
- **Rules:** the gates its commands need, where builds run, whether it may commit and push. To wait
  for CI or a gate job it calls Reframe's `monitor` once, instead of polling or guessing a time: it goes on at
  once when the answer already has the result, and otherwise ends its turn.
- **Scratch:** one exact folder.
- **Only its task:** it fixes what the task names. Any other fault it comes across it leaves alone and reports: file,
  line, how it fails. A fault in the code it writes for the task is part of the task.
- **Report:** the result and where it is, the evidence (commands, output, file and line), each
  decision it took, every temporary file, branch, worktree or gate ticket, and what
  surprised it.

A Gemini worker loads skills from `~/.agents/skills` only. When any worker may land there
and needs a skill, check that it is in that folder first (reframe-threads, "Sharing skills").

## While it works

Do independent work or end your turn; the report arrives as a message. Don't poll. A worker that
waits with `monitor` is shown as waiting; you are not told that it stopped. Steer it
with message_thread, in one message with everything you have. If a message changes the
task, say what is replaced, and give `delivers` when it now works for another delivery.

## Check the delivery

1. Look at the result itself: the diff, the files, the test or CI output. The report is a
   claim; a worker's confidence, or "not installed", decides nothing.
2. Compare it with every acceptance criterion, then with what you know and the brief left out.
3. Other faults it reports are claims too. Don't start on them, order them fixed or tell the owner they hold the
   release: they go unjudged into the audit brief ("Found on the way"), and the auditor decides between blocker and
   deferral. The owner, 2026-12-30: "workers shouldn't have the power to misslead the manager". Extra fixes in the
   delivery: move separate ones to a branch until the auditor has decided, name the others in the brief.
4. Send all corrections together, numbered, each with how it fails.

**Effort and retries are your call**, as projects differ, and the project's own instructions go
first. Reframe neither changes nor counts them. The default ladder: start at `low`; when a result
fails because the task is complex, retry once at `medium` (set_thread_model keeps the
conversation); after that, take the task over (a manager as its manager skill says). When it failed for missing context, write a
better brief instead. The ladder belongs to the task: a fresh worker on another provider does
not restart it.

## Finish

Once the delivery is accepted: keep the lessons worth keeping, clean its scratch, branches,
worktrees and gate tickets, and delete the thread with close_thread (`action: "delete"`), several
in one call. Follow reframe-threads, "Finishing a delegation".
