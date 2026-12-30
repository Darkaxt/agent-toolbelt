# Planning: specification and staged plan

Read this before you write or change a specification or a staged plan. "Section" numbers mean SKILL.md.

## The specification

Create or identify one authoritative specification document before implementation. Follow the repository's documentation conventions when they exist.

The specification must contain clear requirements and acceptance criteria. Give non-trivial requirements stable identifiers when that improves traceability.

**No invented limits.** A number, tolerance, benchmark or measurement is a criterion only when the user asked
for it, an original or a platform sets it, or something real breaks beyond it; the criterion names which.
**Performance** is no criterion of its own: no benchmarks, load tests or search for gains unless the user asks for a
performance audit. "Obvious perfomance bugs needs to be taken care of, but wasting my quota searching for gains when I
have other projects to worry about..." (the user, 2026-12-30). A freeze, a leak or work that visibly takes far too
long is such a bug: fix it, and check that it is gone. The user,
2026-12-30, about an hour-long benchmark repeated to meet tolerances the thread had written into its own
specification: "Which part of the pipeline requires a heavy benchmark?" Found one in a specification you wrote or
took over: take it out with a `Ruling:`, stop its run and go on. That weakens no requirement of the user.

Quote the user's request in his own words at the top of the specification. When the
specification is narrower than those words, the words count.

What he asks of the product as a whole (one workflow, simple menus, automatic choice)
holds for every later feature. Keep these requests in
their own list at the top of the specification, quoted with their dates, and check each
new design against all of them, not only against the request that started it. An older
specification without the list gets it with the next change, however small: search the
project's earlier conversation, issues and documents for his words. Write "none found" with
where you looked, or name what you could not read; never leave it empty.

### Work Based On An Original

A port, migration, replacement or integration of an existing program, and anything
asked for as "like X", "inspired by X" or "as X does it", starts from what X offers,
not from a summary of it:

1. **List the original before writing requirements**, in a document beside the
   specification: one row for every function, value and range, state shown, command,
   shortcut, menu entry and message a user can reach. Take them from its source and
   from the running program (each window, tab, menu and dialog, with pictures), not
   from memory. An engine or data layer without its pages is a part, not the feature.
2. **Give every row a requirement**, or mark it left out. Style and wording
   follow our product; what the user can do and see does not shrink, **screen by screen**: what the
   original shows or lets him operate at once on a screen is there at once on ours too. A function that
   moved to a settings page, another tab or a command is a difference, and needs a reason like step 3's.
3. **A row may be left out only when a better feature for the same job is already in
   place in our product.** The row names that feature and says why it is better. A plan
   to build one later, "nothing needs it", "rarely used" or effort is no reason. This
   holds for "inspired by" as much as for "migrate". Any other omission needs the
   user's own words, quoted in the row; a `Ruling:` cannot leave a row out.
4. **Compare again at the end**, row by row, and screen by screen with pictures of both at the
   same size and in the same state. Look at the pictures yourself and write down every difference
   per screen. Ticked rows and passed checks are not this comparison. (2026-12-30: 632 checks
   passed and every row was ticked, while the first page had hardly changed.) Then show the user
   the pairs, with every row left out and its reason, before you call it parity.

Deliver it whole ([gaps](gaps.md), "A stage ships once and whole"); a partial release needs the
user's own words. It is called partial in the release notes and to the user, lists the rows still
missing, and the stage stays open. Do not offer to retire or switch off the original before every
row and screen is settled.

In every product, also one audited before, the auditor skill's approach audit checks the
list and the plan before the pages and controls are written. A later change to the same
module updates the rows it touches; it needs no new list.

The craft skill does this as a job of its own for a large reference product; its gap
matrix is this list, under the same rules.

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
- **A new one of a kind** (source, provider, format, device, model): "each new source must
  be integrated in parity with what is already in place" (owner, 2026-12-29). List
  everything the ones in place offer, one row each: menus, collections and presets,
  automatic selection and fallback, status, repair, updates, download management,
  settings. The new one gets every row, in the same workflow; a single row may be left
  out for a reason of step 2 (a read-only provider has no write), named to the user where
  he meets it. A separate menu, page or pipeline for it is a missing row, however complete
  it is: a left-out row never justifies one, and restructuring existing code is part of
  the work, not a reason.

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

## The staged plan

Create a simplified staged plan from the specification. For each stage, record:

- objective;
- specification requirements covered;
- intended changes and dependencies;
- verification evidence required.

Map every specification requirement to a stage. An unassigned requirement is a planning blocker.

When a stage depends on an earlier one, record the interface between them: what
the earlier stage produces (names, signatures, data formats, files) and what the
later one consumes. Check these against each other before starting the later
stage; a mismatch is a planning blocker, settled by a ruling (section 2).

Add a short **Review Focus** list: the three to five inputs or conditions the
specification implies but no planned check exercises, most likely to bite a real
user first (empty or huge input, a missing file, a second instance, an interrupted
run). Each line names the condition and the behavior a reasonable user expects.
Cover each with a check in its stage, or hand it to the final review.

Use complete specification-defined features as acceptance units, or complete
specified outcomes for non-feature work. Do not split one coherent feature into
component-only validation stages. If existing stage boundaries conflict with the
specification, reconcile them without weakening criteria or pulling unrelated
later-stage scope into the current stage.

Plan source implementation separately from compiled acceptance. By default,
compilation and executable application validation wait until **all required source
changes and integration of the current stage are ready**, not merely one helper,
component or partial feature. Each stage ends with its build and validation, so
problems surface one stage at a time. A smaller verification scope does not open
this gate early. A user-specified stricter boundary remains binding.

Assign source-stage criteria that can be checked by source inspection, and map
every compiled/runtime criterion to the validation that closes its stage, after
that stage's source readiness. Preserve the actual required behavior and checks.
For an existing plan, record the user's timing instruction before reconciling
criteria; do not silently waive an existing criterion, mark an unverified stage
COMPLETE, fabricate a BLOCKED stage, or open parallel stages to escape it.

For a manager's first work on a product, commit the specification and plan and run
the auditor skill's approach audit on them before implementing. Its findings revise
the plan like any other planning blocker. The same holds for work based on an original
in any product ("Work Based On An Original" above).

## Reuse Existing Authorization

Review the current task history before asking for implementation approval.

- If the user already said to implement, proceed, go ahead, execute the plan, or create the specification and carry out the work, record the scope as `already_authorized` and continue.
- Authorization may have been given before the specification was written. It remains valid for the same scope.
- A request only to assess, review, design, or write a specification is not implementation authorization.
- If authorization is absent, stop after the specification and plan and ask once.
- Never ask again for the same approved scope. Ask only when a material scope or authority change is required.
