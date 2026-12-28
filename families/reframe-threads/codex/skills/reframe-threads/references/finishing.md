# Finishing, closing and cleaning up

Read this when a delegated thread reports or stops on an error, before you close a thread, on a `[Reframe weekly cleanup]` message, and when you
need something said before a compaction.

## A Gemini thread that stopped on an error

If a Gemini thread's turn ends on an error from Google's model server, Reframe has it continue once by itself. A
second error in a row comes to you as `[Reframe: the Gemini thread "X" you opened stopped twice in a row on an error
...]`: tell it to go on with message_thread, give the work to another thread, or close it.

## Finishing a delegation (required)

A delegation is complete only after all four steps. Do them without being asked.

1. **Check the delivery.** Look at the actual result yourself: files, overlays, test or CI output. If it fell short,
   send a message_thread with what to fix. A manager takes it over only as the last fallback (manager skill);
   another role as its effort ladder says. Don't close a thread whose work you still need.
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
   user in one line what was delivered, what was learned and that the threads are deleted. Service threads and
   auditors are the exception: they are persistent (delegation standard), so keep them and leave them idle or paused.

## close_thread

Close threads when their work is used, or as soon as the user asks.

- `action`: `end` (the default) stops it but keeps it in the list, resumable. `archive` ends it and zips its
  conversation. `delete` removes it for good, and only works on threads you opened.
- On threads you opened there's no confirmation popup; on others the user confirms in Reframe.
- Close several at once with `names: [...]`. **Never send one request per thread.** One message reports the
  outcome of all of them.
- You cannot close your own thread.
- After a delivery the default is `delete` (see "Finishing a delegation"); service threads and auditors are kept.

## Weekly Temp cleanup

A message starting with `[Reframe weekly cleanup]` lists Temp folders you made that nobody has touched for at least a
week (to the manager thread: folders of threads that no longer exist). Do it, then go back to what you were doing:

- Consolidate what is still needed into one folder per task; remove the litter (scratch, temporary clones and
  worktrees, build output, captures, downloads, old releases already published on GitHub) with transactional-cleanup
  where you have it. Keep deliverables, anything still in use and other threads' folders.
- To keep a folder out of future rounds (and off the Disk tab's forgotten list), put a file named `.reframe-keep` in
  it with one line saying why. Use it for folders that must stay, not to skip the tidying. Give it an end when there is
  one (.263 on), as its first line, with the reason below: `until: 2027-01-31`, `until: release 1.2.0` (once the
  folder's own repository has published it) or `keep: last 3` (of the folders beside it whose names differ only in
  version or date). Without such a line the folder is kept for good. The round names your folders past their end;
  Reframe deletes none itself.
- Reply only if something needs the user.

## A thread's conversation before its last compaction

Reframe moves the part of a Claude or GPT thread's transcript that Claude Code no longer reads (everything before the
last compaction except what a resume still needs) to `<transcript folder>/<session id>/history/history.jsonl`, the
same JSON lines in order; `index.md` beside it lists each moved turn with its time and line. The session id is
`$CLAUDE_CODE_SESSION_ID`, or the conversationId from list_threads. To find something said earlier, grep that file
(and the transcript) rather than asking the user. The chat view still shows the whole conversation.
