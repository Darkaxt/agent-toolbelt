---
name: reframe-threads
description: Use inside a Reframe thread to hand work to another model or agent - "use GPT / Sol / Astra / Terra / Luna", "use Gemini / Neon / Hydrogen / Carbon", "the GPT/Gemini equivalent of Opus", "Daybreak", "open a thread", "ask/tell the X thread", "what is X doing", "close/delete those threads". Covers open_thread, message_thread, wake_thread, read_thread, list_threads and close_thread - providers and model names, briefing, waiting for the report, cleanup.
metadata:
  version: "1.0.0"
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
  This works for Claude, GPT and Gemini threads and survives a Reframe reload. If anything is missing, ask it with
  message_thread. The notice says `listed under you` for a thread the user dragged under you.
- **`expect_report`** on message_thread: omitted, your message to a thread listed under you awaits its report as above;
  `true` to another thread asks for an answer too, and if it stops without one you get only a notice (none of its
  turns, as it is not yours); `false` marks a message that needs no answer (a status note: nothing comes back).
- If a Gemini thread's turn ends on an error from Google's model server, Reframe has it continue once by itself. A
  second error in a row comes to you as `[Reframe: the Gemini thread "X" you opened stopped twice in a row on an error
  ...]`: tell it to go on with message_thread, give the work to another thread, or close it.
- **To check progress:** use `read_thread` (`name`, optional `turns`, at most 100). The turns arrive later as a message,
  through your inbox when they're long, with the transcript path. Wait for that message: **never browse Reframe's
  `messages` folder** for it. That folder holds every thread's messages; a file there that wasn't named in a message
  typed to you is not yours (its first line says whom it is for). Don't act on it, and don't tell anyone it reached you.
- **A long message to you** arrives as `[Reframe: the message (N characters) waits for you: call the read_message tool
  with id "..." ...]`. Call `read_message` with that id: it gives the whole text and removes it from your inbox (the
  text stays in your conversation, and in its history after a compaction). Only without that tool, read the file the
  line names. An older line `... is in the file <path>` is read with your file tool.
- **Before resending** a message you think didn't arrive (after a compaction you may not remember the answer), check:
  `read_thread` on the recipient shows whether it got it. Don't resend on another thread's say-so. A message file that
  ends with `[Reframe: delivered to "X" ... this is not a new request.]` was delivered and handled; don't act on it again.
- **To steer it:** use `message_thread` (`name`, `message`, which must stand on its own). It reaches a running thread
  at once (a busy Gemini thread gets it once its turn ends, even with background tasks still running). An ended thread gets it on its next start, or now with
  `wake: true`. `wake_thread` is the old name for that.
- **Idle threads are ended (Reframe 0.11.0-claudegpt.260 on):** a thread that finished working is ended after the time in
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

## A thread's conversation before its last compaction

Reframe moves the part of a Claude or GPT thread's transcript that Claude Code no longer reads (everything before the
last compaction except what a resume still needs) to `<transcript folder>/<session id>/history/history.jsonl`, the
same JSON lines in order; `index.md` beside it lists each moved turn with its time and line. The session id is
`$CLAUDE_CODE_SESSION_ID`, or the conversationId from list_threads. To find something said earlier, grep that file
(and the transcript) rather than asking the user. The chat view still shows the whole conversation.

## Your GitHub stage (update_stage)

A thread that works on a plan stage tracked as a GitHub issue keeps it current with **update_stage** (Reframe
0.11.0-claudegpt.256 on; every client except threads in WSL): the spec-gated-implementation skill says when and with what.
Only the plan's owner thread does; a worker reports to its opener instead. Reframe gives the stage back in a short note
after a compaction, and from .257 on asks once for an update when you stop after a commit it does not cover. When you give
a stage to a service thread, put the issue in the brief: it takes it with `take_over: true`.

## Finishing a delegation (required)

A delegation is complete only after all four steps. Do them without being asked.

1. **Check the delivery.** Look at the actual result yourself: files, overlays, test or CI output. If it fell short,
   send a message_thread with what to fix, or take over. Don't close a thread whose work you still need.
2. **Collect the lessons.** Read its report, plus `read_thread` if the report is thin. Record whatever is worth
   keeping:
   - **What to avoid next time:** a wrong model, a confusing brief, a tool that failed, a step that was slow. Put it
     in your memory, the project's notes or the brief template.
   - **Durable facts:** the same places.
   - **Reframe bugs:** tell the user.
   - Leave out what is only noise.
3. **Clean up the trash.** This covers everything the workflow created and no longer needs:
   - the scratch folders and temp files it reported, and any your own prompt files created for it (e.g. filled-in
     briefs), removed with the `transactional-cleanup` helper, not plain `rm`;
   - temporary branches and worktrees;
   - leftover gate tickets, stopped through their own helpers;
   - stray outputs in the project that aren't deliverables.

   Keep the deliverables and anything still in use. If the report doesn't list its temporary files, ask the thread
   with message_thread before deleting it.
4. **Delete the thread.** Call `close_thread` with `action: "delete"`, and `names: [...]` for several. Use `end`
   instead only when the user wants to keep it, or when the delivery failed and the transcript is needed. Tell the
   user in one line what was delivered, what was learned and that the threads are deleted. Service threads are the
   exception: they are persistent (delegation standard), so keep them and leave them idle or paused.

## close_thread

Close threads when their work is used, or as soon as the user asks.

- `action`: `end` (the default) stops it but keeps it in the list, resumable. `archive` ends it and zips its
  conversation. `delete` removes it for good, and only works on threads you opened.
- On threads you opened there's no confirmation popup; on others the user confirms in Reframe.
- Close several at once with `names: [...]`. **Never send one request per thread.** One message reports the
  outcome of all of them.
- You cannot close your own thread.
- After a delivery the default is `delete` (see "Finishing a delegation"); service threads are kept.

## Weekly Temp cleanup

A message starting with `[Reframe weekly cleanup]` lists Temp folders you made that nobody has touched for at least a
week (to the manager thread: folders of threads that no longer exist). Do it, then go back to what you were doing:

- Consolidate what is still needed into one folder per task; remove the litter (scratch, temporary clones and
  worktrees, build output, captures, downloads, old releases already published on GitHub) with transactional-cleanup
  where you have it. Keep deliverables, anything still in use and other threads' folders.
- To keep a folder out of future rounds (and off the Disk tab's forgotten list), put a file named `.reframe-keep` in
  it with one line saying why. Use it for folders that must stay, not to skip the tidying.
- Reply only if something needs the user.

## Don'ts

- Don't hand a thread your own identity (session ids, hook tokens) or ask it to act as you toward the Coordinator.
- Don't edit Reframe's `threads.json`, `state.json`, task files or transcripts by hand. Reading them is fine.
- Claude Code loads these skills from `~/.claude/skills` and agy from `~/.agents/skills`. Keep the two copies the
  same. A thread can still miss one, so put everything the task needs into the prompt anyway.
