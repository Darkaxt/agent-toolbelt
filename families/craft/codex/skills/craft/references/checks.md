# Checks

The orchestrator runs the checks after each build, on our built branch and, where a reference observation is needed,
against the study's evidence.

| Check | Route |
| --- | --- |
| `website` | Claude in Chrome at three widths (390, 768, 1440 px); screenshot each |
| `app` | Windows Sandbox gate with the WinApp CLI, or desktop-access-gate screenshots for an installed build |
| `game` | desktop-access-gate or Android emulator gate, scripted input |
| `mechanics` | a scripted scenario through the `app`/`game` route, compared step by step with the reference observation |
| `screenshot` | side-by-side pairs (reference, ours), reviewed by the orchestrator; pixel diff only when useful |
| `a11y_floor` | WinApp UI automation tree, Android view hierarchy, or Chrome accessibility tree: names, roles, focus order |
| `carry_over` | re-check every `present` row of the gap matrix after each build |
| `plugin_check` | the product's own plugin or extension tests through its gate |
| `self_test` | the product's test suite through its gate |
| `runs` | launch and smoke through the matching gate: starts, no crash, clean exit |
| `own` | the product owner's acceptance criteria from the product's own spec |
| `website_language` | Chrome checks with the page in each supported language |

## Filing mismatches

Each mismatch becomes an issue in the product's tracker (or `checks/<n>.md` if it has none): what we do, what we
should do, the gap-matrix row, and the reference evidence next to our observation (screenshot pair, captured
output, evidence id). In a public repository the issue carries only our observation, the expected behaviour and
the evidence id: no reference captures, decompiled code or reverser findings; those stay in the job folder.
