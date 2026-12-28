# Size ratchet

Read this when the brief has no size report, or to rule on a size finding or split a file.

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
