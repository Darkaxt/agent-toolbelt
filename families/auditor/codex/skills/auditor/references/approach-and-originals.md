# Approach audits and work based on an original

Read this before an approach audit, and before any audit of work based on an existing program.

## Approach audit: before the first work on a product or from an original

The first time a manager starts building a product (a new project, a rewrite, a
port, an add-on or tool for something new, or the first work on an existing product
no audit has been recorded for), the auditor reviews the approach before any code is
written. A wrong approach is cheapest to fix before the first line.

- Skip it for one-off scripts and throwaway experiments that will never be
  deployed; the first deployment audit covers those if they ever are.
- Write the specification and the staged plan first (spec-gated-implementation),
  commit them, and request the audit with `head` at that commit. When
  `request_audit` reports no earlier audit for the project, give `base` as the
  empty tree (`4b825dc642cb6eb9a060e54bf8d69288fbee4904`) for a new repository, or
  the commit the existing code stands at. An AUTHORIZE here becomes the base for
  the first deployment audit, which then covers only the code written since.
- In a product already audited, the range since the last audited commit may hold code
  too: the brief names it and the auditor audits it as usual, so the next base is right.
- Use the same brief, reply format and thread. The brief says "Approach audit"
  and holds the request, the specification, the plan, the platform and owner
  constraints (language, frameworks, gates), what already exists, and the options
  you rejected with why. Existing code at `base` is reviewed only for whether the
  plan fits it, not audited line by line.
- Ask:
  1. Does the plan meet every requirement, and can each criterion actually be
     verified as planned?
     For work based on an original, first open the original and check the list of what
     it offers, then the plan against the list ("Work based on an original" below).
  2. Optimal solution: is this the best route to the outcome, or can it be
     improved? Judge the plan itself: its architecture, the order and split of its
     stages, where risk is retired, what gets proven first. If a different set of
     stages, a different design or a different data source would reach the solution
     more reliably or with less rework, say so and lay that route out. The auditor
     may search the web and read public documentation to compare approaches.
  3. Which assumptions are unproven (file formats, memory layouts, APIs, platform
     behavior), and what cheap probe would prove each one before the build depends
     on it?
  4. Which conditions would a real user hit first that the plan does not cover?
- BLOCK means "revise the plan first", with evidence for a better approach or a
  missing requirement. Revise, commit, and send the diff as a follow-up round, as
  for code. Work that does not depend on the disputed part may start meanwhile.
- A quota deferral does not hold the work: start it, and the deferred audit then
  reviews the plan together with what was built. Exception: for work based on an
  original, start only what does not depend on the list (an engine, for example). Its
  pages and controls wait until the list has been audited, also after `pending`, and
  also when other deployments go ahead.

## Work based on an original

For a port, migration, replacement or integration of an existing program, and anything
the owner asked for as "like X" or "inspired by X", the auditor checks the owner's
request before the specification. A specification that shrank the request passes every
one of its own criteria. (2026-12-26: a migration "as it is now" was authorized after
17 rounds with the engine ported and much of the old panel missing, because nobody had
listed the old panel and the brief did not ask.)

- The manager gives the owner's words, the original (source, version and where it runs)
  and the list of what it offers (spec-gated-implementation, "Work Based On An
  Original"), with pictures of the original's windows, tabs and menus.
- The auditor opens the original itself and lists what a user can do, set and see there
  **before** it reads the manager's list. On later audits it reuses its list and rechecks
  only the rows a change touches; a change that touches none needs no comparison.
- **Approach audit:** it compares the list with the original and the plan with the list.
  Nothing is built yet, so it asks for no pictures of our program.
- **Deployment audit:** it compares the source with the list, row by row. It needs no
  build either: the manager adds pictures of ours when it has them, and otherwise compares
  both running programs, window by window, after the build and before it tells the owner
  the work is complete. A row missing then goes back as a follow-up round.
- Layout and style may differ. A function, value, range, state or command may be missing
  only when a better feature for the same job is **already in place** in our product and
  the list names it and says why it is better, or when the owner's own quoted words leave
  it out. The auditor judges whether it really is better. A `Ruling:`, a plan for later or
  "not needed" is no reason.
- Blockers: a missing row without such a reason, a specification narrower than the
  request, and no list at all.
- A partial release is allowed when the brief, the release notes and the message to the
  owner (both given to the auditor) all call it partial and list what is missing, and
  nothing in it offers to retire the original. The listed gaps in the program then don't
  block. An incomplete list or a specification narrower than the request still does.
