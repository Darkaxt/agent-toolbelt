# Opening threads

Read this before `open_thread`, `move_thread`, `rename_thread`, `set_goal` or `set_thread_model`, before any
image work through a thread, and before you give work to a Gemini thread. A worker is opened with
`request_worker` instead (worker skill).

## Picking provider and model

Map the user's words straight onto these values. Do not search config files, model caches, the proxy or the
antigravity-cli plugin for model names. The models that exist are the ones `open_thread`'s own `model` description lists: Reframe fills it from what the subscriptions actually offer (agy's and the proxy's model lists, refreshed daily). Use only a model listed there; the table below is the usual mapping.

| User says | provider | model | reasoning_effort |
| --- | --- | --- | --- |
| GPT, Sol, ChatGPT, OpenAI | openai | `gpt-6.2-sol` (or the one named: `gpt-6.1-sol`, `gpt-6.1-terra`, `gpt-6-luna`, and `gpt-6.3-astra` only when named; add `-fast` for the fast variant) | as asked, else omit |
| Gemini, Neon | gemini | `gemini-4-neon` | low to xhigh |
| Hydrogen | gemini | `gemini-4-hydrogen` | low to xhigh |
| Carbon | gemini | `gemini-4-carbon` | low to high |
| Claude, Opus, Sonnet, Haiku | claude | `opus` / `sonnet` / `haiku` (Reframe .247 on: Opus 5.6, Sonnet 5.6, Haiku 5.5) | as asked |

**Who gets the work, on which model and at what effort is decided by the delegation standard**
(in the shared instructions, CLAUDE.md and GEMINI.md): roles (manager,
service thread, reviewers, workers), limits, provider choice by subscription quota, the effort ladder and refusals.
For a worker you pick no provider: `request_worker` does it from the quota (worker skill; Reframe .255 on).
This skill covers only the mechanics. The table above only maps the names the user or the standard gives to
`open_thread` values.

The user's tier names (for "the same on GPT/Gemini/Claude" or "the Gemini equivalent of Opus"): Sol = Opus = Neon,
Terra = Sonnet = Hydrogen, Luna = Haiku = Carbon. Check the model is in `open_thread`'s list first; if not, take the
nearest listed one in that provider and say so.

**Premium models (Astra `gpt-6.3-astra`, Claude's `fable`, and similar above the top regular tier) burn the user's
quotas: never pick them yourself**, not as an equivalent, an upgrade or a fallback. Open a thread on one only when
the user names it for that task.

- **Gemini:** give the family and the effort separately. Reframe builds agy's id itself (`gemini-4-neon` with
  `xhigh` runs `gemini-4-neon-xhigh`). There are no other variants to look up.
  A new Gemini thread first answers Reframe's short "this thread is starting" message with `ready`; your brief
  goes in as its second turn, which has `message_thread` (agy loads its tools only once its first turn starts).
- **OpenAI:** always name the model. The saved default can be outdated, and an unknown model fails at the first
  request (Reframe then tells you). Other ids from the proxy's `/v1/models` work too, but only when the user names one.
- **Unavailable models are refused.** If the user names a model `open_thread` does not list (an old one such as `gemini-4-argon` or `gemini-3.8-flash`), do not try it: the tool refuses it and answers with the available models. Tell the user it is not available and offer the closest listed one; never substitute silently.
- **Daybreak** ("GPT Daybreak", "Daybreak mode"): provider `openai`, model `gpt-6.1-sol-daybreak` (owner, 2026-12-27; before,
  GPT-6 Sol). In Codex, Daybreak is an access program (`daybreak_blue`) sent on top of the model. The proxy's `-daybreak` variant sends it,
  and exists only for models whose Codex catalog offers it (GPT-6.1 Sol, GPT-6 Astra, Sol and Luna, GPT-5.6; not `gpt-6.2-sol`; Astra only when the owner names it). Use it
  only when the user asks for Daybreak, or when the delegation standard's refusal rule picks it (a policy refusal
  goes, at the same effort, to Opus, and to Daybreak when Opus refused or is used up). If
  `gpt-6.1-sol-daybreak` is not in `open_thread`'s list, Daybreak is unavailable: say so. `gpt-daybreak-blue-latest` is a
  different model, not Daybreak mode: don't use it in its place.
- If a memory or an older instruction says not to use a provider and the user now asks for it, the current request
  wins for that task. Afterwards, update the memory so it matches the request.

## Images

- **Generating or editing an image with GPT's image model** doesn't need a thread. Claude and GPT threads have the
  ClaudeGPT ImageGen tools (`generate_image`, `edit_image`); follow the `claudegpt-imagegen` skill. That includes
  showing the full prompt before each call, never retrying a refused request, and inspecting the saved file. Do it
  yourself, or delegate it to a Claude or GPT thread and name that skill in the brief.
- **Gemini threads don't have those tools**: agy's MCP servers are Reframe's only. Never give a Gemini thread a
  GPT image task, and never copy `claudegpt-imagegen` to `~/.agents/skills`. A Gemini thread works on images with
  its own model and tools (for example image surgery, or selections through the photocraft skill), as its brief
  says.
- New images are generated with GPT's image model; Gemini only does refinement passes (delegation standard). If the
  user has said which model does which image step, keep to that split.

## open_thread

For threads that are not workers (a worker: `request_worker`, see the worker skill). `name` (short and descriptive,
unique while it runs), `prompt`, `provider` and `reason` are required. `reason` (Reframe .255 on) is `owner` (the user
asked for this thread or named its role), `service` (a persistent service thread) or `reviewer` (a review pair). `model` and
`reasoning_effort` are optional (the argument is `reasoning_effort`, not `effort`). Prompts over the size limit are
refused: put long details in a file and point to it.

With `reason` service, give `delivers` too (from Reframe 0.11.0.266 on; worker skill): the delivery this thread is
opened for. With reason owner it is optional; a reviewer takes none. A service thread has its own open delivery, apart
from its manager's.

**Goals (Reframe 0.11.0-claudegpt.214 on).** A worker on a batch (renders, a list of files, a migration) tends to stop
after each item and wait for you. Give it a `goal` in `request_worker` (in open_thread for a thread that is not a
worker), or later with **set_goal** (`name`, `goal`; an empty
goal clears it): the condition that must hold before it may stop, checkable from real state, e.g. "every image listed
in D:/x/plan.md exists in D:/x/out and the report is sent to Lead" (at most 4000 characters; point to a file for
details). You set goals only on threads listed under you (see "Working parent" below; the manager thread: on any); a
thread never sets or clears its own. Reframe types it in as the thread's own client `/goal`:
- **Claude and GPT threads** (Claude Code's `/goal`), at once, busy or idle: at each stop a check sends the thread back
  to work until the condition holds. It survives a resume. When truly blocked the thread pauses the goal (its
  pause_goal tool) and reports. Clearing sends `/goal clear`.
- **Gemini threads** (agy's `/goal`), once the thread is idle with your brief in: agy keeps it working until its model
  marks the goal complete. agy has no `/goal clear`, so clearing asks the thread to cancel its goal.
- Change or clear it with set_goal. Keep the report instruction in the brief: the goal keeps it working, the report
  still tells you it finished.

**set_thread_model (Reframe 0.11.0-claudegpt.217 on)** (`name`, plus `model`, `reasoning_effort` or both, named as in
open_thread) changes the model or effort of a thread listed under you (the manager thread: any), for example a reviewer
opened at the wrong effort. Use it instead of opening a replacement thread. The thread keeps its conversation: a
running Claude or GPT thread is given `/model` and `/effort` once idle; a running Gemini thread is restarted on the
new model once idle and resumes its conversation; a thread that isn't running takes it at its next start. A message
tells you the outcome, and another when the change has reached the thread.

**Folder.** The new thread starts in your own folder unless you give `folder` (an absolute path). Reframe takes
that folder only when the new thread's client already trusts it: a thread of the same client (Claude Code for Claude
and GPT, agy for Gemini) works or worked there, or the user trusted it in Claude Code. Any other folder would stop at
the trust prompt, so the thread then opens in your folder and Reframe tells you. Give `folder` when the work belongs
to another project, so its transcript lands in that project. Either way, put absolute paths in the prompt (e.g.
"edit D:/Projects/Other/src/x.py").

**move_thread** (`name`, `folder`) moves a Claude or GPT thread that started in the wrong folder (for example one
you opened for another project before `folder` existed) to a trusted folder: its transcript and session folder go
to that folder's project, its tasks stay with it, and a running thread resumes its own conversation there. It needs
the thread idle (a busy one is refused: ask again later). A thread not listed under you moves only after the user agrees
in Reframe's window. Moving changes only its folder, not where the sidebar lists it. A message tells you the outcome and the new transcript's path. Gemini threads aren't moved.

**rename_thread** (`name`, `new_name`) renames a thread whose name no longer fits its work (any provider). The list
and its tile show the new name and the thread tools reach it by it. Threads listed under you are renamed at once; any other
only after the user agrees in Reframe's window. A name another running thread already has is refused.

**Working parent (Reframe 0.11.0-claudegpt.242 on).** The thread a thread is listed under in the sidebar is its working
parent: its opener, unless the user dragged its row under another thread (or to the top level: none). The working
parent gets its reports and manages it (goal, model, name, folder). Deleting or archiving without a confirmation stays
with its opener. A thread at the top level is a manager: it runs its own audits with its own auditor, is no longer its
opener's auditor, and the opening depth below counts from it. A thread listed under another one is no manager, also
when the user opened it (.263 on): it hands its changes to its manager and cannot request audits.

**Limits.** These are Reframe's hard limits; the delegation standard's role limits are tighter and are the ones to
follow. Threads opening threads stop 3 levels below the user's thread, and one thread runs at most 6 threads it
opened at a time; past either, open_thread is refused with a message saying why (wait for a report, close finished
threads; a manager does not take the part over because of it: manager skill). When the new thread's prompt names a git repository another busy thread is editing,
Reframe tells you so: give the new thread its own branch or worktree, or files the other does not touch.

The new thread knows **nothing** of your conversation. The prompt must stand on its own:

```text
You are a Reframe thread opened by the thread "<your thread name>" as its <worker|reviewer|service thread>
(delegation standard: <the role's limits, e.g. "workers open nothing"; "review and report, don't edit the work">).
Task: <goal and acceptance criteria>.
Work on: <absolute paths; you start in my folder, so cd into them>. Do not touch: <paths, other repos, profiles, credentials>.
Rules: <gates to use (e.g. gate run ... --thread-name "<its own thread name>"), no local builds if CI-only,
no commits or pushes unless stated, no agents or threads beyond the role's limits>.
Scratch: put temporary files only under <exact scratch dir, e.g. E:/Temp/<task>/<thread>>.
When done or blocked, send a short report to "<your thread name>" with the message_thread tool. Call the tool;
writing the report as your final answer does not send it. Do this after every later request from me too
(add wake: true only if I must decide something now): the result, where it is, every temporary file, folder,
branch, worktree or gate ticket you created, and what went wrong or surprised you. If you have no such tool,
end with the report.
```

## Sharing skills with a Gemini thread

agy loads skills only from `~/.agents/skills`, which is registered in `~/.gemini/config/skills.json`. Never edit
that file: the LLM Coordinator thread wires it deliberately (absolute skill paths and single-skill Codex
folders) and its installer keeps `~/.agents/skills` current, so an edit breaks agy's skill loading. Most shared skills are already there: the Coordinator gates, transactional-cleanup, pipeline-gate,
photocraft and the other engines, playwright, and these two Reframe skills. GPT threads run Claude Code and share
your `~/.claude/skills`, so they need nothing extra.

Before you open a Gemini thread, list the skills its task needs and check each one:

1. **Already in `~/.agents/skills/<name>/SKILL.md`:** name it in the prompt ("follow the photocraft skill").
2. **Only in `~/.claude/skills/<name>` or a plugin's `skills/<name>`:** copy the whole skill folder to
   `~/.agents/skills/<name>` (`cp -r`), keeping the same name. Tell the user in one line which skill you shared.
   Don't copy Claude-only skills (background-watchdog, claude-context-*, claudegpt-imagegen, the Agent and Cron ones): their tools
   don't exist in agy. Put the rule they carry into the prompt instead.
3. **A skill that differs between the two folders:** the `~/.claude/skills` copy is current. Copy it over the
   other one so they're the same again, unless the `~/.agents` copy is managed by its own installer, as the
   Coordinator's gate skills are. Leave those alone.
4. **One-off guidance that isn't worth a skill:** have the prompt say "read <absolute path>/SKILL.md first". agy can
   read any file.

agy reads skills when a conversation starts, so share them **before** open_thread. A running Gemini thread gets a
new skill only through a message that points to the file.

## Threads start muted

Threads that another thread opens start **muted**: their sidebar row shows a crossed bell, and the user can click it.
