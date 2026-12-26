"""Decide the auditor's next step and print the exact Reframe call to make.

Reads the subscription quota (LLM Coordinator `usage quota` JSON) and Reframe's
threads.json and tasks folder. Prints one JSON object:

  decision  launch | wake | defer | pending | refuse
  calls     Reframe MCP calls to make, in order, as {"tool": ..., "args": {...}}

launch: no "<invoker> Auditor" thread exists on the chosen provider; open it.
wake:   it exists; message it the brief (and fix its model first if it drifted).
defer:  quota is low; schedule one audit at the actual reset date.
pending: a deferred audit for this project is already scheduled; nothing to do.
refuse: the caller is not a manager; hand the change to the named manager.

Usage:
  python -B auditor_plan.py --project NAME --base SHA --brief-file PATH
         [--repo-dir PATH] [--quota-file PATH] [--reframe-dir PATH] [--session ID] [--now UNIX]

--repo-dir appends the repository's open GitHub issues labelled "audit" to the
brief (through the gh CLI), so the auditor rechecks them.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

WEEKLY_FLOOR = 25.0   # owner rule: under 25% weekly the audit waits for the reset
SHORT_FLOOR = 10.0    # a current short window below this blocks until it resets
NO_FLOOR_HOURS = 32   # owner rule: no floors this close to the weekly reset, as unspent quota is lost
SEATS = {             # in order of preference
    # quota provider id -> Reframe seat
    "codex": {"provider": "openai", "model": "gpt-6.3-astra", "label": "Astra 6.3"},
    "claude": {"provider": "claude", "model": "fable", "label": "Fable"},
}
EFFORT = "high"


def load_quota(path):
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    client = Path(os.environ.get("LOCALAPPDATA", "")) / "Tools" / "llm-coordinator" / "bin" / "coordinator-client.exe"
    out = subprocess.run([str(client), "usage", "quota"], capture_output=True, text=True, check=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(out.stdout)


def seat_status(provider, now):
    """Return (eligible, weekly_remaining, eligible_at, note, credited) for one quota provider."""
    if provider is None:
        return False, None, None, "no current quota reading", False
    # Only the provider's main limit: other buckets are other models' limits. Resets may come in milliseconds.
    windows = [{**w, "resetsAt": w["resetsAt"] / 1000 if (w.get("resetsAt") or 0) > 1e12 else w.get("resetsAt")}
               for w in provider.get("windows", [])
               if w.get("status") == "current" and w.get("bucket", provider["id"]) == provider["id"]
               and w.get("remainingPercent") is not None and w.get("windowMinutes", 0) <= 10080]
    weekly = next(((float(w["remainingPercent"]), w.get("resetsAt"))
                   for w in windows if w.get("windowMinutes") == 10080), None)
    if weekly is None:
        return False, None, None, "weekly window not reported", False
    used_up = [w.get("resetsAt") for w in windows if float(w["remainingPercent"]) <= 0]
    if used_up:
        known = [r for r in used_up if r]
        return False, weekly[0], (max(known) if known else None), "used up", False
    if weekly[1] and 0 < weekly[1] - now <= NO_FLOOR_HOURS * 3600:
        return True, weekly[0], now, "ok; weekly reset within 32 h", False
    blocked_until = [w.get("resetsAt") for w in windows if float(w["remainingPercent"])
                     < (WEEKLY_FLOOR if w.get("windowMinutes") == 10080 else SHORT_FLOOR)]
    if blocked_until:
        # Owner rule: below the floors a seat stays eligible while its provider
        # reports rate-limit reset credits; the owner resets the limits, nothing
        # here spends a credit.
        if (provider.get("resetCredits") or 0) > 0:
            return True, weekly[0], now, "below floor; reset credits available", True
        known = [r for r in blocked_until if r]
        return False, weekly[0], (max(known) if known else None), "below floor", False
    return True, weekly[0], now, "ok", False


def open_audit_issues(repo_dir, issues_file):
    """Open issues labelled audit, or (None, reason) when they cannot be read."""
    if issues_file:
        return json.loads(Path(issues_file).read_text(encoding="utf-8")), None
    if not repo_dir:
        return None, "no --repo-dir"
    try:
        out = subprocess.run(
            ["gh", "issue", "list", "--label", "audit", "--state", "open", "--limit", "200",
             "--json", "number,title,labels"],
            cwd=repo_dir, capture_output=True, text=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"gh unavailable: {error}"
    if out.returncode != 0:
        return None, (out.stderr.strip().splitlines() or ["gh failed"])[-1]
    return json.loads(out.stdout or "[]"), None


def issues_text(issues):
    if not issues:
        return "Open audit issues: none."
    lines = ["Open audit issues (recheck these; comment resolved or still open):"]
    for issue in issues:
        labels = [l.get("name", "") for l in issue.get("labels", [])]
        levels = [l.split(":", 1)[1] for l in labels if l.startswith("audit:")]
        level = "deferred" if "deferred" in levels else (levels[0] if levels else "?")
        lines.append(f"- #{issue['number']} [{level}] {issue.get('title', '')}")
    return "\n".join(lines)


def threads(reframe_dir):
    data = json.loads((reframe_dir / "threads.json").read_text(encoding="utf-8"))
    items = data.get("threads", data)
    return list(items.values()) if isinstance(items, dict) else list(items)


def squash(text):
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def find_auditor(all_threads, provider, names, manager_id):
    """The manager's persistent auditor on this provider, matched ignoring case and spacing.

    Only an auditor the owner made or this manager opened counts.
    """
    wanted = [squash(n) + "auditor" for n in names]
    for key in wanted:
        for thread in all_threads:
            if (thread.get("provider") == provider and squash(thread.get("name", "")) == key
                    and thread.get("openedBy") in (None, "", manager_id)):
                return thread
    return None


def root_manager(all_threads, thread):
    """Walk openedBy up to the thread the owner opened: the manager."""
    by_id = {t.get("id"): t for t in all_threads}
    seen = set()
    while thread.get("openedBy") and thread["openedBy"] in by_id and thread["id"] not in seen:
        seen.add(thread["id"])
        thread = by_id[thread["openedBy"]]
    return thread


def pending_task(reframe_dir, task_name, session):
    """An ACTIVE task of this thread with this name that has runs left."""
    root = reframe_dir / "tasks"
    if not root.is_dir():
        return None
    for folder in root.iterdir():
        toml = folder / "automation.toml"
        if not toml.is_file():
            continue
        text = toml.read_text(encoding="utf-8")
        fields = dict(re.findall(r'^(\w+) = "([^"]*)"', text, flags=re.M))
        if fields.get("name") != task_name or fields.get("status") != "ACTIVE":
            continue
        if session and fields.get("target_thread_id") != session:
            continue
        count = re.search(r"COUNT=(\d+)", fields.get("rrule", ""))
        runs = 0
        runs_file = folder / "runs.json"
        if runs_file.is_file():
            runs = json.loads(runs_file.read_text(encoding="utf-8")).get("runs", 0)
        if count and runs >= int(count.group(1)):
            continue
        return folder.name
    return None


def once_rrule(when):
    """One run at a local date and time (within a month), as Reframe's rrule."""
    local = datetime.fromtimestamp(when)
    return f"FREQ=MONTHLY;BYMONTHDAY={local.day};BYHOUR={local.hour};BYMINUTE={local.minute};COUNT=1"


def plan(args, quota, reframe_dir, now):
    providers = {p["id"]: p for p in quota.get("quota", quota).get("providers", [])}
    me = next((t for t in threads(reframe_dir) if t.get("id") == args.session), None)
    if me is None:
        raise SystemExit(f"invoker thread {args.session!r} not found in threads.json")
    invoker = me["name"]
    if me.get("openedBy"):
        manager = root_manager(threads(reframe_dir), me)
        return {"invoker": invoker, "decision": "refuse", "calls": [],
                "manager": manager.get("name"),
                "reason": ("only manager threads (opened by the owner) deploy and run the audit; "
                           f"hand the verified change to {manager.get('name')!r} instead")}
    auditor_name = f"{invoker} Auditor"
    task_name = f"Audit {args.project}"

    seats = {}
    for quota_id, seat in SEATS.items():
        ok, weekly, eligible_at, note, credited = seat_status(providers.get(quota_id), now)
        seats[quota_id] = {**seat, "eligible": ok, "weekly_remaining": weekly,
                           "eligible_at": eligible_at, "note": note, "credited": credited}
    result = {"invoker": invoker, "auditor_thread": auditor_name, "seats": seats}

    eligible = [k for k, s in seats.items() if s["eligible"]]
    if not eligible:
        existing = pending_task(reframe_dir, task_name, args.session)
        if existing:
            result.update(decision="pending", reason=f"deferred audit already scheduled (task {existing})", calls=[])
            return result
        times = [s["eligible_at"] for s in seats.values() if s["eligible_at"]]
        when = (min(times) if times else now + 6 * 3600) + 5 * 60
        prompt = (f"Run the auditor skill for {args.project}: audit everything deployed since the last "
                  f"audited deployment {args.base}, using its scripts/auditor_plan.py again for the seat. "
                  f"Fix and ship what it finds in the next deployment, audited normally.")
        result.update(
            decision="defer",
            reason="weekly quota under the floor on both seats" if times else "no current quota reading; recheck",
            run_at=datetime.fromtimestamp(when).isoformat(timespec="minutes"),
            calls=[{"tool": "schedule_task", "args": {"name": task_name, "rrule": once_rrule(when), "prompt": prompt}}],
        )
        return result

    # In order of preference; one above its floors before one eligible only through reset credits.
    choice = min(eligible, key=lambda k: seats[k]["credited"])
    seat = seats[choice]
    brief = Path(args.brief_file).read_text(encoding="utf-8").strip()
    issues, issues_note = open_audit_issues(args.repo_dir, args.issues_file)
    if issues is not None:
        brief += "\n\n" + issues_text(issues)
        result["open_audit_issues"] = [i["number"] for i in issues]
    else:
        result["open_audit_issues"] = f"not read: {issues_note}"
    # "<invoker> Auditor" first, then a project auditor the owner made ("Splunk Voyager Auditor").
    thread = find_auditor(threads(reframe_dir), seat["provider"], [invoker, args.project], args.session)
    calls = []
    if thread is None:
        result["decision"] = "launch"
        calls.append({"tool": "open_thread", "args": {
            "name": auditor_name, "provider": seat["provider"], "model": seat["model"],
            "reasoning_effort": EFFORT, "reason": "owner", "prompt": (
                f"You are {invoker}'s persistent pre-deployment auditor. Later audits arrive as messages "
                "and cover only what changed since the previous audited deployment.\n\n" + brief)}})
    else:
        result["decision"] = "wake"
        auditor_name = thread["name"]
        result["auditor_thread"] = auditor_name
        if thread.get("model") != seat["model"] or (thread.get("effort") or EFFORT) != EFFORT:
            calls.append({"tool": "set_thread_model", "args": {
                "name": auditor_name, "model": seat["model"], "reasoning_effort": EFFORT}})
        calls.append({"tool": "message_thread", "args": {
            "name": auditor_name, "provider": seat["provider"], "wake": True,
            "message": (
                f"Next audit. Everything up to {args.base} was already audited (by you, or by the "
                "auditor on the other seat): do not re-audit unchanged code. Audit what changed since "
                f"{args.base} and the code it touches or depends on, and recheck the findings the brief "
                "lists as still open.\n\n" + brief)}})
        result["thread_status"] = thread.get("status")
    left = seat["weekly_remaining"]
    shown = "under 1%" if 0 < left < 1 else f"{left:.0f}%"
    result.update(reason=f"{seat['label']} has {shown} weekly left", calls=calls)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--project", required=True)
    parser.add_argument("--base", required=True, help="commit of the last audited deployment")
    parser.add_argument("--brief-file", required=True)
    parser.add_argument("--repo-dir", help="repository whose open audit issues go into the brief")
    parser.add_argument("--issues-file", help=argparse.SUPPRESS)
    parser.add_argument("--quota-file")
    parser.add_argument("--reframe-dir", default=os.environ.get("REFRAME_USER_DATA"))
    parser.add_argument("--session", default=os.environ.get("REFRAME_SESSION"))
    parser.add_argument("--now", type=float, default=None)
    args = parser.parse_args()
    if not args.reframe_dir or not args.session:
        raise SystemExit("needs REFRAME_USER_DATA and REFRAME_SESSION (run inside a Reframe thread) or --reframe-dir/--session")
    now = args.now if args.now is not None else time.time()
    result = plan(args, load_quota(args.quota_file), Path(args.reframe_dir), now)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
