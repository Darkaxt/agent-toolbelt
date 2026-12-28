# The audit brief

Read this whenever you write a brief. The auditor sees only the brief, so copy its role, limits, Ask
and reply format; don't point to this file.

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
