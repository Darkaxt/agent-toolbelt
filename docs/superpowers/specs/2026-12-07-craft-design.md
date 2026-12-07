# Craft: study, build and check as Reframe threads

Status: draft for owner approval (2026-12-07).
Prior art: storytold/craft-anything v0.6.1 (Rust, Apache/MIT). We reuse its method and modules, not its program.

## Intent

The owner already "crafts" features into his own products by hand: he studies another product, then reports
every issue he sees until his version matches (the latest case was GlassWire's features in Pathweft; UniGetUI is
next). That manual reporting is the bottleneck. Craft turns it into a repeatable workflow run by Reframe threads:
study a reference product, write down what it does, build the missing parts into our product, and check the result
against the reference, filing the differences as issues instead of the owner having to spot them.

The owner does not clone products from zero. The two use cases are:

1. **Absorb** features from a reference product into an existing product of ours (GlassWire into Pathweft).
2. **Original take**: start a new product of ours from an open-source base and reshape it.

The owner asked for support for **all** of Craft Anything's modules, organised in stages, and synced with the
Reframe thread.

## Goals

- One skill, `craft`, that any thread (Claude, GPT, Gemini) can load and follow.
- Three roles on three providers, set by the owner:
  - **Orchestrator: Claude.** Owns the job, the notebook, the gap matrix and the check step.
  - **Reverser: GPT**, `gpt-6.2-sol` at `low` effort. On a model refusal it is redirected to **GPT-6 Daybreak**
    (`gpt-6-sol` with the `daybreak_blue` access program; see Refusals).
  - **Integrator: Gemini Neon**, `gemini-4-neon` at `low`, or `medium` when the work needs it.
- Every Craft Anything study kind, build step and check kind has a mapped route on our tools (tables below).
- Deep mode is backed by REA through the Coordinator gate.
- The output the owner sees is a list of concrete, evidenced issues and a built change, not a chat log.

## Non-goals

- Running Craft Anything itself, its egui app, its `claude -p` integration or its permission-prompt tool.
- Cloning a product from zero as the main use case (the workflow still works for it, but nothing is tuned for it).
- Nested agents or nested CLI sessions. Threads are opened only by the orchestrator; role threads never open
  threads or agents.
- Replacing the product owner thread's release process.

## Anti-goals (failure even if it technically works)

- Clean-room leakage: the integrator sees reverser output beyond the written spec, or reference code is copied
  into our product.
- The owner still has to find the mismatches himself (checks that pass while the result visibly differs).
- Silent refusals: a reverser that stopped and the job carried on as if its findings were complete.
- Retrying a refused request in a cosmetically different form instead of routing it to Daybreak or recording it.
- Litter: captures, unpacked targets and worktrees left on C: or D: after the job.

## Constraints

- Coordinator gates for every heavy workload: REA (`gate run --tool rea`), Windows Sandbox, Android emulator and
  device, desktop access, Gradle/Rust/.NET builds, pipeline jobs.
- Browser checks use Claude in Chrome (the orchestrator is Claude).
- Storage: job state and evidence under `E:/Craft/<job>`, disposable unpacking and captures under `E:/Temp/craft/<job>`,
  I/O-heavy native scratch under `D:/Temp/craft/<job>` cleaned with transactional-cleanup on last use; finished
  jobs archived to G:.
- REA storage follows `E:/Tools/REA/STORAGE.md`; the REA launcher, hooks and Skyrim's Ghidra stay untouched.
- Gemini loads skills only from `~/.agents/skills`; the skill must be installed there before an integrator opens.
- No premium models (`gpt-6.2-astra`, `fable`) unless the owner names them. `gpt-daybreak-blue-latest` is not
  a Daybreak substitute.
- Private material (other products' internals, captures, Pathweft data) stays out of public repos; the skill
  bundle itself is public in agent-toolbelt and contains no job data.

## Approaches

1. **Our own skill, run as Reframe threads (chosen by the owner).** Craft Anything's method and module list,
   re-expressed as a skill; each role is a Reframe thread on its own provider; heavy work goes through our gates.
   Clean room is enforced by thread separation: the integrator thread receives only the spec file.
2. **Run Craft Anything and drive it.** Rejected: its agents are `claude -p` sessions outside our gates and
   Reframe, it is Claude-only, and its own docs admit its clean room is not a wall.
3. **A Coordinator feature (native orchestrator inside LLM Coordinator).** Rejected for now: heavier to build,
   duplicates what Reframe threads already give (visible tiles, takeover, messaging, refusal notices), and ties
   the workflow to one app's release cycle.

## Roles and threads

| Role | Thread | Provider / model | Sees | Writes |
| --- | --- | --- | --- | --- |
| Orchestrator | `craft-<job>` | claude / opus | everything | notebook, gap matrix, spec, issues, check results |
| Reverser | `craft-<job>-rev` | openai / `gpt-6.2-sol` low; fallback `gpt-6-sol-daybreak` | the reference target and its captures | study findings with evidence ids, into the notebook's study area only |
| Integrator | `craft-<job>-int` | gemini / `gemini-4-neon` low or medium | the spec and our product's source | code in a worktree branch of our product |

- The **product owner thread** (for example Pathweft) opens the orchestrator for a job. Without an owner thread,
  the manager thread ("LLM Coordinator") opens it.
- The orchestrator opens the reverser and integrator with `open_thread`, using the reframe-threads brief template,
  and closes them per its "Finishing a delegation" rules.
- The reverser never edits our product. The integrator never reads the reference target or the reverser's raw
  findings. The orchestrator writes the spec that crosses between them.
- Integrator effort: `low` for mapped, contained changes; `medium` when a gap spans several subsystems or the first
  `low` attempt failed its check. The orchestrator records the choice.
- Questions that only the owner can answer are batched to the opener (the product thread that opened the job),
  which asks the owner in its own chat and relays the answers: role threads start muted, so the owner does not
  talk in the orchestrator's tile. Craft Anything's "inbox" becomes `inbox/` files plus that relayed message.
  (Revised 2026-12-07 after the first real job, craft-pathweft-unigetui.)

## Modes

- **Open source**: the reference has public source. The reverser reads source with normal repository tools; no REA.
- **Deep**: the reference is a shipped binary or package. The reverser uses REA through the Coordinator gate for
  every target kind REA supports (table below), with runtime observation only where the brief allows it.
- **Clean room** (flag, either mode; **on by default for every job**, switched off only when the reference's licence
  explicitly lets us reuse its code in our product, e.g. MIT/Apache code into an MIT product with attribution): the spec contains behaviour only, never code, identifiers or structure copied from the
  reference. Before handing it over, the orchestrator checks the spec twice: a read-through, and a mechanical
  search of the spec for the reference's identifiers (symbol, class, string and file names the reverser recorded
  in `findings.md`). Any hit blocks the handover until rewritten, except
  identifiers the orchestrator marks as interface facts: names and formats our product must match to interoperate
  (file formats, protocol messages, registry keys, command-line flags, public API names). Those are allowed in the
  spec and listed in it as such.
- Clean room does not limit REA. REA is the reverser's study tool in Deep mode, with or without the clean room;
  the clean room only governs what crosses from study to build (the spec), which is the classic split between the
  team that reverses and the team that implements. The owner can set or clear the flag per job in
  `craft.json`.
- **Legal basis** (every job, in `brief.md`): the licence only governs copying the reference's code. The job also
  records the other limits that apply regardless of licence or clean room: EULA terms on reverse engineering and
  the statutory exceptions that override them (in the EU, decompilation for interoperability), anti-circumvention
  rules (no breaking DRM or licence checks), patents, and trademarks and look-alike branding. This is a checklist
  for the owner to decide on, not legal advice; a job the owner hasn't cleared stays at study.
- **Running the reference**: static study needs no extra permission. Running the reference product (Deep runtime
  observation) happens only inside a disposable Windows Sandbox guest or the Android emulator through their gates,
  never on the host desktop or a physical device, and only when the job's brief, approved by the owner when the
  job starts, says so.

## Study modules (Craft Anything's target kinds)

| Target kind | Open source route | Deep route (REA via gate) |
| --- | --- | --- |
| Native PE/ELF/Mach-O | source read | `open_binary` + Ghidra; PE tables, hardening |
| .NET | source read | `inspect_managed_artifact`; NativeAOT via Ghidra |
| Java / Maven / Gradle | source read | archive inventory, `inspect_maven_gradle_metadata` |
| Android | source read | `inspect_android_package`, `inspect_apk_signature`; runtime via android-emulator-gate |
| Apple | source read | `open_bundle_resources`, Mach-O tools |
| Electron / JS | source read | `analyze_javascript_application`, Electron targets |
| Website | Claude in Chrome reading | REA browser capture, HAR/SAZ inspection |
| Firmware | source read | `inspect_artifact` (UEFI, ESP32), firmware extraction where supported |
| Packet capture | n/a | `inspect_pcap_capture`, `inspect_packet_capture` |
| Database | schema read | `inspect_sqlite_database` |
| Game files (Unity/Unreal/Godot) | source read | `inspect_il2cpp_metadata`, native routes |
| Two versions compared | `git diff` between tags | REA comparison workflows (`compare_functions`, JS version compare) |

Where REA's host requirements are not met here (for example Linux-only TShark or sigrok routes), the reverser
records an Unknown with the blocker instead of improvising another tool.

## Gap matrix

The core artifact for our use cases. One row per reference feature: feature, evidence ids, our product's status
(`present`, `partial`, `missing`, `out of scope`), the owner's priority, the spec section and the issue or check
that closes it. The orchestrator builds it from study findings plus a read of our product; the owner sets priority
and scope in one batched question per study round.

## Build

- The integrator works in a git worktree of our product under `D:/Temp/craft/<job>/wt`, branched from the
  product's default branch, following that repository's AGENTS.md and gates.
- It builds and runs the product's tests through the product's gate (Gradle, Rust, .NET, pipeline).
- It commits in the worktree and reports; it does not push. The orchestrator pushes the branch (or hands it to the
  **product owner thread**), which reviews, merges and releases under its own rules. Craft never releases.
- Craft Anything's `stacks.toml` maps to the product's existing stack; for an original take, the orchestrator
  picks the stack per the owner's desktop rule (Rust backend, native WPF frontend; no web-rendered desktop UIs).

## Check

The orchestrator runs every check and files each mismatch as an issue in the product's repo (or the job's
`checks/` when the product has no tracker), with the reference evidence and our observation side by side. In a
public repo the issue carries only our observation, the expected behaviour and an evidence id; reference captures
and reverser findings stay in the job folder.

| Craft Anything check kind | Our route |
| --- | --- |
| website at three widths | Claude in Chrome, resized window, screenshots per width |
| app | Windows Sandbox gate (WinApp CLI), or desktop-access-gate screenshots for installed builds |
| game | desktop-access-gate or emulator, scripted input |
| mechanics | scripted scenario through the same app route, compared to the reference observation |
| screenshot | side-by-side screenshot pairs, reviewed by the orchestrator |
| a11y_floor | UI automation tree from the WinApp CLI / Android hierarchy; Chrome accessibility tree |
| carry_over | every `present` row in the gap matrix re-checked after each build |
| plugin_check | product's own plugin/extension tests through its gate |
| self_test | the product's test suite through its gate |
| runs | launch and smoke through the matching gate, no crash, clean exit |
| own | the product owner's own acceptance criteria from its spec |
| website_language | Chrome checks with the page in each supported language |

## Notebook and job layout

Kept from Craft Anything, under `E:/Craft/<job>/` (light text state on E:, per the owner's long-term storage rule; archived to G: when done):

```text
craft.json            job: product, reference, mode, clean-room flag, threads, models, status
capture/              reference captures and REA evidence exports (large raw captures in E:/Temp/craft/<job>)
investigation/
  brief.md            what the owner wants and why
  plan.md             todo / doing / done / blocked
  hypotheses.md       each with the prediction that would confirm it
  findings.md         each with evidence ids; labelled observed, derived or inferred
  unknowns.md         open questions, with the blocker
  handoff.md          state for the next thread or after compaction
  journal.md          dated log
gap-matrix.md
spec/                 what the integrator receives (clean room: behaviour only)
checks/               check runs, screenshots, issue drafts
inbox/                questions for the owner, and answers
```

Method rules carried over: label every claim observed, derived or inferred; absence of evidence is not proof;
predict, then verify; summary first, then page.

## Refusals

- The reverser's brief requires a report whose first line is `REFUSED: <what>` when the model refuses. Reframe's
  "stopped without sending you a report" notice is the fallback signal.
- On a refusal, the orchestrator records it in the approach-recovery-ledger (model, program `standard`, what was
  refused), then reopens the reverser with Daybreak for that study item only, and records the outcome.
- Daybreak is `gpt-6-sol` plus the `daybreak_blue` access program, exposed by the proxy as model id
  `gpt-6-sol-daybreak` (live 2026-12-07; Reframe 0.11.0-claudegpt.183 lists it). Until it is live, a refusal is
  recorded and the item is marked blocked in `unknowns.md`. No other model substitutes for it.
- A refusal on Daybreak too is final for that item: recorded, reported to the owner, never retried in another form.

## Distribution

- Source: `families/craft/` in agent-toolbelt, delivered through its normal PR and install procedure.
- Installed to `~/.claude/skills/craft` and `~/.agents/skills/craft`. Claude and GPT threads both run Claude Code
  and read `~/.claude/skills`; Gemini (agy) reads `~/.agents/skills`, which must hold it before an integrator opens.
- The skill text holds the method, role briefs (as templates), the module and check tables, and the layout. No
  job data.

## Stages

The whole staged list is the requested scope ("support for all the modules ... organize it in stages"). Stage 1
needs nothing from the owner. Stages 2, 3 and 6 are real jobs: each starts with one owner question (which
product and which features), and stage 3 runs only with Pathweft's owner thread. Stage 5 waits on the Reframe
thread's Daybreak id. A waiting stage does not block the independent ones.

1. **Skill and templates**: `families/craft` with SKILL.md, role brief templates, notebook templates, the module
   and check tables; installed to both roots. Done when a dry job can be laid out from the templates.
2. **Open-source absorb**: orchestrator + GPT reverser (source read) + Gemini integrator on a real job
   (proposal: UniGetUI features into a product the owner picks), through build and the `self_test`, `runs`,
   `carry_over` and `own` checks.
3. **Deep mode**: REA-backed study for the binary target kinds, run on GlassWire against Pathweft's gap matrix
   (study and gap matrix only; Pathweft's owner thread decides what gets built).
4. **Visual and platform checks**: website widths, app, screenshot, a11y_floor, game, mechanics, website_language,
   plugin_check via Chrome, Sandbox, desktop-access and emulator gates.
5. **Refusal routing**: wire the Daybreak fallback once the Reframe thread reports the model id live; until then
   refusals are recorded and blocked (stage 2 onwards already does this).
6. **Original take**: a job that starts a new product from an open-source base, using the same flow.

Each stage is synced with the Reframe thread where it touches Reframe (thread opening, refusal signal, Daybreak id,
Gemini skill loading).

## Left to the builder

- Exact wording of SKILL.md and the brief templates.
- How issues are filed per product (GitHub issue vs `checks/` file) when the product's AGENTS.md is silent.
- The screenshot comparison method (visual review by the orchestrator first; pixel diff only if it proves useful).
- Which UniGetUI features and which product for stage 2, confirmed with the owner when the stage starts.

## Calls I made (not decided by the owner)

- Orchestrator model `opus`; orchestrator also runs checks; product owner thread opens and releases.
- Job state under `E:/Craft/<job>`, archived to G:; scratch under E:/Temp and D:/Temp.
- Integrator `medium` only on cross-subsystem gaps or after a failed `low` attempt.
- Stage order and the stage 2 and 3 pilots.
- Clean room on by default for every job (off only when the licence allows reuse), with a mechanical identifier search as the leakage gate; a per-job legal-basis checklist the owner clears.
- Running a reference only in Sandbox or the emulator, and only when the job brief allows it.
- The integrator commits but never pushes; public issues carry no reference material.
- Job notes on E: rather than D:: they are small text files, and you asked for long-term storage on E: or G:.
  If you'd rather keep active job state on D: (the general storage rule), it's a one-line change.

## Revisions

- 2026-12-07, after the study stage of the first real job (pathweft-unigetui): role threads take the
  orchestrator's actual name as prefix (extra reversers `-rev2`...); studies are split into bounded items, parallel
  reversers get disjoint evidence-id prefixes; reverser items climb one ladder (Sol low, Sol medium, Neon low, Neon medium, then redesign the
  approach), any refusal goes to Daybreak at the refusing rung's effort and then redesign, never `high`; the orchestrator re-prompts reversers at each per-turn checkpoint; reverser files are
  append-only and `handoff.md`/`plan.md` are the orchestrator's; the reference clone is orchestrator-owned until study
  and checks end; `investigation/ours.md` holds the reading of our product.
- 2026-12-07, after the spec stage: a partial clean room (reuse of a named subset at a pinned commit, with
  attribution and a vendor manifest); a "candidate" label for public syntax the reference never exercises.
- 2026-12-07, after the first build: the integrator tests isolated from the product's real state and never
  runs host-writing scenarios outside the Sandbox gate; it pastes gate result JSON, since tickets are private.
