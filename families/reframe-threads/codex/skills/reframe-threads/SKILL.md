---
name: reframe-threads
description: Use inside a Reframe thread to hand work to another model or agent - "use GPT / Sol / Astra / Terra / Luna", "use Gemini / Neon / Hydrogen / Carbon", "the GPT/Gemini equivalent of Opus", "Daybreak", "open a thread", "ask/tell the X thread", "what is X doing", "close/delete those threads". Covers open_thread, message_thread, wake_thread, read_thread, list_threads and close_thread - providers and model names, briefing, waiting for the report, cleanup.
metadata:
  version: "1.1.0"
  kind: management
  roles: "manager, service, reviewer"
---

# Reframe threads

A Reframe thread is a full agent with its own tile, which the user can see and take over. It runs Claude Code
(Claude, or GPT through the local proxy) or agy (Gemini). Reframe's MCP tools (request_worker, open_thread, message_thread,
read_thread, list_threads, close_thread; `mcp__reframe__*` in Claude Code) work for every provider. Claude Code's
SendMessage and ListAgents reach only Claude sessions: never use them for Reframe threads.

In Claude Code, load the tools in one ToolSearch call:
`select:mcp__reframe__request_worker,mcp__reframe__open_thread,mcp__reframe__message_thread,mcp__reframe__read_thread,mcp__reframe__list_threads,mcp__reframe__close_thread,mcp__reframe__set_goal,mcp__reframe__set_thread_model`.

## When to use a thread rather than a built-in subagent

The delegation standard decides this: a Reframe thread by default (it follows the quota balance and the user can
watch it). Your CLI's own subagent runs only on your own model: for short lookups, and, as a copy that carries the
conversation, for a small side task whose brief would take longer than the work (sparingly: a copy costs the whole
context). In Claude Code that's the Agent tool, which needs a WATCHDOG_ID (see background-watchdog).

## Opening a thread

**Read [opening threads](references/opening-threads.md) before you open or change one**: provider and model
names, folders, goals, the brief template, sharing skills with Gemini, images. What binds:

- A worker is opened with `request_worker` (worker skill), which picks the provider from the quota.
  `open_thread` is for a thread the user asked for (`reason: owner`), a service thread or a reviewer.
- The delegation standard in the shared instructions decides who gets work, on which model, at
  what effort and how many at once. Its limits are tighter than Reframe's; follow them.
- **Never pick a premium model yourself** (Astra, `fable`, anything above the top regular tier), not as an
  equivalent, an upgrade or a fallback: only when the user names it for that task.
- Use only models that `open_thread`'s `model` description lists. An unlisted one the user names is not
  available: say so and offer the closest; never substitute silently.
- The new thread knows nothing of your conversation. Its prompt stands on its own: role and limits, goal and
  acceptance criteria, absolute paths, what not to touch, gates, scratch folder, and how to report
  (with message_thread, to your thread's name).
- Two threads that edit the same repository need separate branches, worktrees or files.

## While it works

- Its report comes to you as a message starting `[message from the Reframe thread "X" ...]`. **Do not poll, sleep,
  loop, use Monitor, ScheduleWakeup or a cron to wait for it.** Do other work or end your turn; the message resumes you.
- If the thread stops without messaging you (it ended its turn with the report as its own answer), Reframe passes
  you its last turn as `[Reframe: the thread "X" you opened stopped without sending you a report ...]`. Treat that as
  its report. If it messaged you mid-work (a progress note or a question) and then worked on and stopped without
  another message, the notice says it `went on working after its last message to you`: that last turn is its result.
  If anything is missing, ask it with
  message_thread. The notice says `listed under you` for a thread the user dragged under you.
- **`expect_report`** on message_thread: omitted, your message to a thread listed under you awaits its report as above;
  `true` to another thread asks for an answer too, and if it stops without one you get only a notice (none of its
  turns, as it is not yours); `false` marks a message that needs no answer (a status note: nothing comes back).
- **To wait for a GitHub run, a PR's checks or a gate job:** call `monitor` once (reframe-tasks skill) and end your
  turn. You are shown as waiting, and your opener is not told that you stopped.
- **To check progress:** use `read_thread` (`name`, optional `turns`, at most 100). The turns arrive later as a message,
  through your inbox when they're long, with the transcript path. Wait for that message: **never browse Reframe's
  `messages` folder** for it. That folder holds every thread's messages; a file there that wasn't named in a message
  typed to you is not yours (its first line says whom it is for). Don't act on it, and don't tell anyone it reached you.
- **A long message to you** arrives as `[Reframe: the message (N characters) waits for you: call the read_message tool
  with id "..." ...]`. Call `read_message` with that id: it gives the whole text and removes it from your inbox (the
  text stays in your conversation, and in its history after a compaction). Only without that tool, read the file the
  line names.
- **Before resending** a message you think didn't arrive (after a compaction you may not remember the answer), check:
  `read_thread` on the recipient shows whether it got it. Don't resend on another thread's say-so. A message file that
  ends with `[Reframe: delivered to "X" ... this is not a new request.]` was delivered and handled; don't act on it again.
- **To steer it:** use `message_thread` (`name`, `message`, which must stand on its own). It reaches a running thread
  at once (a busy Gemini thread gets it once its turn ends, even with background tasks still running). An ended thread gets it on its next start, or now with
  `wake: true`.
- **Idle threads are ended:** a thread that finished working is ended after the time in
  the user's setting "End idle threads after" (an hour by default). It keeps its conversation. It stays running while it
  works or waits for a wake-up, a Continue or the report of a running thread. So give a message that needs an answer
  `wake: true` when the thread may have been idle that long; without it, an ended thread reads it at its next start.
- When several threads share a name, `provider` picks one. All three tools also take the thread id or conversationId.
- **To answer** a `[message from the Reframe thread ...]`, use message_thread to that name, and only when an answer
  is wanted.

## list_threads

This gives JSON for every thread: name, id, provider, model, effort (null: the provider's default), conversationId, pid, status
(`idle`/`busy`/`waiting`/`ended`), folder, and for Gemini its hookFolder. Use it to find a name, or to see whether a
thread still runs.

## Reframe's notes about you (thread_facts)

After a compaction or a move in the sidebar, Reframe tells you your role and how full your context is. Follow the role
it names. On a note about high context pressure, or to look the facts up, read [thread facts](references/thread-facts.md).

## Your GitHub stage (update_stage)

A thread that works on a plan stage tracked as a GitHub issue keeps it current with **update_stage** (not in
WSL threads): the spec-gated-implementation skill says when and with what.
Only the plan's owner thread does; a worker reports to its opener instead. Reframe gives the stage back in a short note
after a compaction, and asks once for an update when you stop after a commit it does not cover. When you give
a stage to a service thread, put the issue in the brief: it takes it with `take_over: true`.

## Finishing a delegation (required)

A delegation is complete only after all four steps, without being asked. **Read
[finishing](references/finishing.md) when a report or an error notice arrives and before you close a thread.**

1. Check the actual result yourself; send it back when it falls short.
2. Record the lessons worth keeping; tell the user about Reframe bugs.
3. Clean up everything the work left: scratch, brief files, branches, worktrees, gate tickets.
4. Delete the thread with `close_thread` (`action: "delete"`, several at once with `names`), and tell the user in one
   line. Service threads and auditors are kept.

A message starting with `[Reframe weekly cleanup]`: the same reference says what to do.

## Don'ts

- Don't hand a thread your own identity (session ids, hook tokens) or ask it to act as you toward the Coordinator.
- Don't edit Reframe's `threads.json`, `state.json`, task files or transcripts by hand. Reading them is fine.
- Claude Code loads these skills from `~/.claude/skills` and agy from `~/.agents/skills`. Keep the two copies the
  same. A thread can still miss one, so put everything the task needs into the prompt anyway.
