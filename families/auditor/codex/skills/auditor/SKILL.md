---
name: auditor
description: Managers only. Use before starting work on a product or project for the first time or on a feature based on another program (approach audit of the specification and plan), before any deployment of changed behavior, and when the owner says "audit". A deployment is anything that puts new code where the owner uses it - a release, an install or activation, publishing, merging to an auto-deployed branch, and also copying a built binary, add-on, plugin, mod, script or config into the folder or device it runs from (a game or app folder, a tools folder, a phone), including each reinstall in a fix-and-retest loop. One flagship auditor at high effort validates the feature against its specification, hunts bugs and flags maintenance debt; the deployment is authorized only on its AUTHORIZE verdict, or deferred to the next quota reset when quota is low.
license: MIT
metadata:
  kind: management
  roles: "manager"
  version: "0.16.0"
  compatibility: Needs Reframe 0.11.0-claudegpt.225+ (request_audit) or, before it, Python 3.11+ for the fallback script; LLM Coordinator usage quota.
---

# Auditor

One flagship model at high effort reads the change that is about to ship and
answers one question: may this deploy? It validates the feature against what was
asked, looks for bugs in the change and in the code it touches, and flags the
maintenance debt it finds there. No council, no scores, no rounds chasing a number.

The auditor is one persistent thread per manager and seat, so it remembers what it
already cleared: each audit covers only what changed since the last audited
deployment and the code that change touches, never the whole codebase again.

Review discipline adapted from the `sol-loop` skill in t3dotgg/tstack
(https://github.com/t3dotgg/tstack).

## Who

Only manager threads deploy, and the auditor belongs to the manager. A manager is a
thread at the top level of Reframe's sidebar. A thread listed under another one is
none, also when the owner opened it (Reframe 0.11.0-claudegpt.263 on): service
threads, workers and reviewers never deploy or run this skill: they hand the verified change
to their manager, with the specification, acceptance criteria, stage issues and check
results the brief needs, and every other fault they came across, unfixed, and the manager audits and deploys it. request_audit
refuses any other thread and names its manager.

## When

- Before the first implementation work on a product or project: the approach audit
  below. Once per product, not per feature.
- Before the pages and controls of anything based on an original (a port, migration,
  replacement, integration, "like X", "inspired by X"), also in a product audited
  before: an approach audit of the list of what the original offers and of the plan
  for it. Once per original; when a later change takes in more of it, only those rows.
- Before every deployment of changed behavior: a release, installing or activating
  a build on the owner's machine, publishing a package or skill, merging to a branch
  that deploys itself. A fix-forward hotfix is audited too; its diff is small.
- Copying a build into the place it runs is a deployment too, however informal:
  a `cp` of a DLL, add-on, plugin or mod into a game or application folder, a
  script or binary into a tools folder, an APK onto a phone. A project with no
  release process, a personal tool or a playtest loop gets no exemption. In a
  fix-and-retest loop, audit each reinstall; its diff since the last audited one
  is small, so the round is quick. (2026-12-21: a game add-on was reinstalled
  several times by file copy with no audit because nothing looked like a release.)
- Audit what is new since the last audited deployment, as one diff. Changes that are
  finished at the same time get one audit, not one each. A finished change never waits for
  an unrelated one that is not: it ships whole, by itself.
- Skip it for changes that alter no executable behavior: docs, comments, release
  notes, version bumps alone.
- The owner can waive it for one named deployment ("deploy without audit"). Nobody
  else can, and a waiver does not carry over to the next one.
- In spec-gated work the audit is the final fresh review (its step 6) when the
  outcome deploys; do not also run the GPT and Gemini reviewer pair.

## Approach audit first

Before the first work on a product, and before the pages and controls of anything based on an existing
program, commit the specification and the plan and have them audited. Read [approach audits](references/approach.md)
then. A quota deferral doesn't hold the work, except those pages and controls.

## Order: audit the source, then build once

The auditor reads source; it needs no build. Building first and auditing after
wastes a build every time the audit blocks (owner, 2026-12-20).

- Request the audit as soon as the source to ship is committed. Do not hold it for
  the release build, packaging or long test runs.
- Quick, cheap checks may run alongside it; say in the brief which are still
  running and send their results in the next round. A build already running when
  you request the audit may finish and count as evidence.
- Fix rounds go to the auditor as source diffs. Do not rebuild between rounds.
- Build, package and run the release checks once, after AUTHORIZE, from the
  audited commit. Only a failure there changes the source again, and that fix
  goes back to the auditor as a follow-up round before shipping.

## No deployment without a verdict

- Deploy only on AUTHORIZE for the exact commit audited. The only exceptions: every remaining blocker is one
  you overruled as wrong with recorded evidence, `request_audit` answered `defer` or
  `pending`, or the owner waived this one deployment.
- A later change to what ships goes back to the auditor as a follow-up round first.
- Settle everywhere the change applies before the audit (spec-gated-implementation, "Everywhere It
  Applies"), and give the auditor the list. It checks the list; it is not the first to look.
- The auditor decides what blocks and what is deferred; you decide whether a finding is real, never the owner. Fix
  blockers now and deferred findings with the next stage. Hand it every fault anyone came across, unjudged.

## Read before you act

| Moment | Read |
|---|---|
| you are about to request an audit, or its answer is not `launch` or `wake` | [requesting](references/requesting.md): the brief and `request_audit` |
| a verdict arrives, and before you deploy on it | [the verdict](references/verdict.md): severity, fix rounds, issues, the release line |
| first work on a product, or work based on an original | [approach audits](references/approach.md) |

What the auditor itself checks, its limits and its reply format are in the **auditor-role** skill. The brief names
that skill; don't repeat it there.
