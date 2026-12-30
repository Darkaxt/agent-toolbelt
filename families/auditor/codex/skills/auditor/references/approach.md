# Approach audits and work based on an original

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
- Use the same thread and the same kind of brief ([requesting](requesting.md)). It says "Approach audit"
  and holds the request, the specification, the plan, the platform and owner
  constraints (language, frameworks, gates), what already exists, and the options
  you rejected with why. Existing code at `base` is reviewed only for whether the
  plan fits it, not audited line by line.
- BLOCK means "revise the plan first", with evidence for a better approach or a
  missing requirement. Revise, commit, and send the diff as a follow-up round, as
  for code. Work that does not depend on the disputed part may start meanwhile.
- A quota deferral does not hold the work: start it, and the deferred audit then
  reviews the plan together with what was built. Exception: for work based on an
  original, start only what does not depend on the list (an engine, for example). Its
  pages and controls wait until the list has been audited, also after `pending`, and
  also when other deployments go ahead.

## Work based on an original: your part

For a port, migration, replacement or integration of an existing program, and anything
the owner asked for as "like X" or "inspired by X", the auditor checks the owner's
request before the specification. A specification that shrank the request passes every
one of its own criteria. (2026-12-26: a migration "as it is now" was authorized after
17 rounds with the engine ported and much of the old panel missing, because nobody had
listed the old panel and the brief did not ask.)

- The manager gives the owner's words, the original (source, version and where it runs)
  and the list of what it offers (spec-gated-implementation, "Work Based On An
  Original"), with pictures of the original's windows, tabs and menus.
- After the build, compare every screen of both programs in pairs of pictures (spec-gated-implementation,
  "Work Based On An Original", step 4) before you tell the owner the work is complete. Pictures of some pages in
  the brief excuse none of the others; reuse only a finished comparison of a screen that has not changed since. A
  difference without a valid reason goes back as a follow-up round.
- What the auditor accepts as a reason for a missing row, and when a partial release is allowed, is in the
  auditor-role skill, "Work based on an original". Read it before you leave a row out.
