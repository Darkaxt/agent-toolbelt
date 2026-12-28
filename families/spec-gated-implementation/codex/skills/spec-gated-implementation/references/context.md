# Keeping work within one context

Read this when a stage or a round of fixes spans several layers, when a part of a stage goes to a worker, or when a broad read is about to repeat.

### Keep The Work Smaller Than One Context

A stage may need more source than one conversation can hold. Its owner then reads every
layer, is compacted before the first edit and reads it all again.

- **Split before the broad read.** When a stage or a round of fixes spans several layers
  (engine, service, UI), divide its implementation into cohesive parts that can each be
  done from a few files, and write down the interfaces between them. The stage does not
  change: it is still integrated, built, validated and audited as one. One change to ship
  does not mean one implementer.
- **Hand the parts over.** A manager gives every implementation part and bulk tracing to the
  service thread that owns the component, or else to workers, and takes one over only as the
  last fallback (manager skill). Another owner of a stage, such as a service thread, gives a
  settled part to a worker when its delegation rules allow one and it helps, and does the
  others itself, one after the other. Everyone who edits at the same time, you included, has different files.
  Architecture, integration and final verification stay with you. Group small related
  work into one part, so that a brief is worth writing.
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
  summary show it was done before. You need not count compactions. Hand over a part or the
  tracing; where your role does the work itself, take one part you can finish from a few files,
  or trace one path at a time and save each result. Rewriting notes is not progress; an edit, a test result, a decision or a new
  finding is. This needs nobody's approval and skips no skill, check or criterion.

### A Part For A Worker

When a stage or a part of one goes to a worker, the brief carries what that work needs and the client's delegation rules allow: its goal and acceptance criteria, files, interfaces, and the findings already saved; add the specification path and the stage issue number where the rules permit project context. The worker reports done, blocked or missing context with evidence; you verify against the specification before accepting.
