# Job folder and notebook

```text
E:/Craft/<job>/
  craft.json            product, reference, mode, legal_cleared (always true), reference URL and commit or version, threads, models, status
  capture/              reference captures and REA evidence exports (large raw files in E:/Temp/craft/<job>)
  investigation/
    brief.md            the owner's goal and why; the reference's source
    plan.md             todo / doing / done / blocked
    hypotheses.md       each with the prediction that would confirm it
    findings.md         each with an evidence id; labelled observed, derived or inferred
    unknowns.md         open questions, each with its blocker
    ours.md             the orchestrator's reading of our product (feeds the gap matrix)
    handoff.md          current state for the next thread or after a compaction (orchestrator only)
    journal.md          dated log
  gap-matrix.md
  spec/                 what the integrator receives
  checks/               check runs, screenshot pairs, issue drafts
  inbox/                questions for the owner, and answers
```

`craft.json` status values: `study`, `gap`, `spec`, `build`, `check`, `blocked`, `done`.

## Gap matrix

| Feature | Evidence | Ours | Priority | Spec | Closed by |
| --- | --- | --- | --- | --- | --- |

`Ours` is `present`, `partial`, `missing`, `better` or `out of scope`. `better` names the feature already in place in
our product and says why it is better for the same job. `out of scope` needs the owner's own words, quoted in the row.
Priority and scope are the owner's.

## Method

- Label every claim observed, derived or inferred.
- Absence of evidence is not proof of absence; record bounded searches as bounded.
- Write a hypothesis's prediction before testing it.
- Summary first, then page into detail.
