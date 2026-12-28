# Finding every place, and keeping work within one context

Read the first part before you list the places a change applies to, the second when a stage or a round
of fixes spans several layers or a broad read is about to repeat.

### Everywhere It Applies

A feature wired to one path, or an improvement made in one of two sibling products, is
unfinished work that looks finished. When you add, change or fix a capability, or take in
an upstream change, list in the specification every place it applies **before** you
implement:

- **Ways in:** whatever the product already has for the same job or its result: window,
  command line, MCP tools, remote access, automation, background service, import and
  export, restore and retry.
- **Siblings:** every other game, app, platform, edition or integration in the project
  that does the same job, also when the request or upstream names only one.

1. **Start from what the user wants to do**, not from the changed code. Ask of every way in
   and every sibling whether a user could expect this there, then look in the source:
   command and tool registrations, the code that handles comparable inputs or actions,
   and the callers. A place that does the same job through separate code and has no link
   to the change yet is the one most often missed (torrents added to the window, while
   the MCP and remote downloads took only links).
2. **Give every place a requirement**, or mark it not applicable with a reason and what
   you looked at. Good reasons: the job does not exist there; it already behaves this way
   (name where); the platform cannot do it (say what you checked); its permissions exclude
   it on purpose; the owner's own words leave it out. "It doesn't support that yet",
   "upstream didn't touch it", "only one was mentioned", effort or a plan for later is no
   reason, and a `Ruling:` cannot supply one.
3. **Share the code** where the places can call the same behavior, and keep each one's
   permissions and compatibility. Where they cannot, make the matching change in each
   sibling, adapted to how it works, not copied.
4. **Plan one focused check per place that has a requirement**: does the user get the
   result there, not only is it connected. Shared logic is tested once. Before the source
   audit, follow each path through the source to its result and run what the compilation
   boundary already allows. Checks that need the build, a package or a device run after
   it and pass before you call the work complete; a source fix they cause goes back to
   the auditor.

A place assigned to a later stage is a tracked deferral like any other: open, and required
before completion. For an upstream merge, make the list for each distinct change in
behavior and each fix, not per commit, not for mechanical edits, and not once for the whole
merge. The rule itself adds no new way in and no permission; one the owner asks for is
ordinary scope. For a small fix the list is one line in the commit or issue.

### Keep The Work Smaller Than One Context

A stage may need more source than one conversation can hold. Its owner then reads every
layer, is compacted before the first edit and reads it all again.

- **Split before the broad read.** When a stage or a round of fixes spans several layers
  (engine, service, UI), divide its implementation into cohesive parts that can each be
  done from a few files, and write down the interfaces between them. The stage does not
  change: it is still integrated, built, validated and audited as one. One change to ship
  does not mean one implementer.
- **Hand over or go one by one.** Give a settled part or bulk tracing to a worker when your
  client's delegation rules allow one and it helps; otherwise do the parts yourself, one
  after the other. Everyone who edits at the same time, you included, has different files.
  Architecture, integration and final verification stay with you. Don't cut work so small
  that briefing costs more than doing it.
- **Save findings while you read**, after each layer and not only at the end, so that a
  compaction in the middle loses little: files and lines, what they do, decisions, and the
  commit you read them at. They go in a comment on the stage issue (on the bug's issue when
  there is no stage). The next action stays in the one place that holds it, the issue's
  `Current state` or `update_stage`'s `next`, and points to that comment. Workers and other
  threads report theirs to the owner of the stage.
- **After a compaction** check the mandatory skills, read the issue, and check the saved
  findings against the current commit, the diff and who is working on what now. Then take the
  next bounded action you are authorized for: usually an edit, otherwise one specific
  question, a check or a handoff. Read what that action needs. New evidence is always a
  reason to read more; not remembering is not.
- **Change the approach when a broad read repeats.** The sign is that you are about to read
  the same layers again for the same unresolved action, while your findings, the diff or the
  summary show it was done before. You need not count compactions. Take one part you can
  finish from a few files, hand over another, or trace one path at a time and save each
  result. Rewriting notes is not progress; an edit, a test result, a decision or a new
  finding is. This needs nobody's approval and skips no skill, check or criterion.
