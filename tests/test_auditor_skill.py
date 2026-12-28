import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "families" / "auditor" / "codex" / "skills" / "auditor"
SCRIPT = SKILL_ROOT / "scripts" / "auditor_plan.py"
NOW = 1_800_000_000
SESSION = "11111111-2222-3333-4444-555555555555"


def window(remaining, resets_in_h, minutes=10080):
    return {"status": "current", "remainingPercent": remaining, "windowMinutes": minutes,
            "resetsAt": NOW + resets_in_h * 3600}


def provider(pid, *windows, state="available"):
    return {"id": pid, "state": state, "windows": list(windows)}


class AuditorSkillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.threads = [{"id": SESSION, "name": "Manager", "provider": "claude", "model": "opus", "status": "busy"}]
        (self.tmp / "brief.md").write_text("Audit brief", encoding="utf-8")

    def run_plan(self, codex, claude, session=SESSION, issues=None):
        (self.tmp / "threads.json").write_text(json.dumps({"threads": self.threads}), encoding="utf-8")
        (self.tmp / "quota.json").write_text(json.dumps({"quota": {"providers": [codex, claude]}}), encoding="utf-8")
        out = subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "--project", "demo", "--base", "abc123",
             "--brief-file", str(self.tmp / "brief.md"), "--quota-file", str(self.tmp / "quota.json"),
             "--reframe-dir", str(self.tmp), "--session", session, "--now", str(NOW)]
            + (["--issues-file", str(self.write_issues(issues))] if issues is not None else []),
            capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def write_issues(self, issues):
        path = self.tmp / "issues.json"
        path.write_text(json.dumps(issues), encoding="utf-8")
        return path

    def test_open_audit_issues_go_into_the_brief(self):
        issues = [{"number": 7, "title": "Crash on empty input",
                   "labels": [{"name": "audit"}, {"name": "audit:blocker"}]}]
        result = self.run_plan(provider("codex", window(80, 50)), provider("claude", window(40, 20)), issues=issues)
        self.assertEqual(result["open_audit_issues"], [7])
        self.assertIn("#7 [blocker] Crash on empty input", result["calls"][0]["args"]["prompt"])

    def test_deferred_label_wins_in_brief(self):
        issues = [{"number": 9, "title": "Slow scan", "labels": [{"name": "audit"}, {"name": "audit:blocker"}, {"name": "audit:deferred"}]}]
        result = self.run_plan(provider("codex", window(80, 50)), provider("claude", window(40, 20)), issues=issues)
        self.assertIn("#9 [deferred] Slow scan", result["calls"][0]["args"]["prompt"])

    def test_skill_text(self):
        files = [SKILL_ROOT / "SKILL.md", *sorted((SKILL_ROOT / "references").glob("*.md"))]
        text = " ".join(" ".join(p.read_text(encoding="utf-8") for p in files).split())
        for phrase in ("VERDICT: AUTHORIZE | BLOCK", "no round cap and no stop for the owner",
                       "after that your ruling stands", "audit:deferred", "Never a regular-tier substitute",
                       "scripts/auditor_plan.py", "audit:maintenance", "Maintenance findings never block"):
            self.assertIn(phrase, text)
        self.assertNotIn("/10", text)

    def test_astra_goes_first_even_with_less_weekly_quota(self):
        result = self.run_plan(provider("codex", window(40, 50)), provider("claude", window(80, 20)))
        self.assertEqual(result["decision"], "launch")
        call = result["calls"][0]
        self.assertEqual(call["tool"], "open_thread")
        self.assertEqual(call["args"]["name"], "Manager Auditor")
        self.assertEqual((call["args"]["provider"], call["args"]["model"], call["args"]["reasoning_effort"]),
                         ("openai", "gpt-6.3-astra", "high"))

    def test_wake_existing_thread_and_fix_drifted_model(self):
        self.threads.append({"id": "x", "name": "Manager Auditor", "provider": "claude", "model": "opus",
                             "effort": "high", "status": "idle"})
        result = self.run_plan(provider("codex", window(20, 50)), provider("claude", window(60, 20)))
        self.assertEqual(result["decision"], "wake")
        self.assertEqual([c["tool"] for c in result["calls"]], ["set_thread_model", "message_thread"])
        self.assertTrue(result["calls"][1]["args"]["wake"])
        self.assertIn("do not re-audit unchanged code", result["calls"][1]["args"]["message"])
        self.assertIn("abc123", result["calls"][1]["args"]["message"])
        self.assertEqual(result["calls"][1]["args"]["provider"], "claude")

    def test_owner_made_project_auditor_is_reused(self):
        self.threads.append({"id": "y", "name": "De Mo Auditor", "provider": "openai", "model": "gpt-6.3-astra",
                             "effort": "high", "status": "idle"})
        result = self.run_plan(provider("codex", window(80, 50)), provider("claude", window(40, 20)))
        self.assertEqual(result["decision"], "wake")
        self.assertEqual([c["tool"] for c in result["calls"]], ["message_thread"])
        self.assertEqual(result["calls"][0]["args"]["name"], "De Mo Auditor")

    def test_service_thread_is_refused_and_pointed_to_its_manager(self):
        self.threads.append({"id": "svc", "name": "Backend", "provider": "claude", "openedBy": SESSION})
        self.threads.append({"id": "wrk", "name": "Worker", "provider": "openai", "openedBy": "svc"})
        (self.tmp / "threads.json").write_text(json.dumps({"threads": self.threads}), encoding="utf-8")
        result = self.run_plan(provider("codex", window(80, 50)), provider("claude", window(40, 20)), session="wrk")
        self.assertEqual(result["decision"], "refuse")
        self.assertEqual(result["manager"], "Manager")
        self.assertEqual(result["calls"], [])

    def test_another_managers_auditor_is_not_reused(self):
        self.threads.append({"id": "other", "name": "Other"})
        self.threads.append({"id": "z", "name": "Demo Auditor", "provider": "openai", "model": "gpt-6.3-astra",
                             "effort": "high", "openedBy": "other"})
        result = self.run_plan(provider("codex", window(80, 50)), provider("claude", window(40, 20)))
        self.assertEqual(result["decision"], "launch")
        self.assertEqual(result["calls"][0]["args"]["name"], "Manager Auditor")

    def test_short_window_blocks_a_seat(self):
        result = self.run_plan(provider("codex", window(90, 50), window(5, 2, minutes=300)),
                               provider("claude", window(30, 20)))
        self.assertEqual(result["calls"][0]["args"]["model"], "fable")

    def test_defer_to_earliest_reset_date(self):
        result = self.run_plan(provider("codex", window(20, 50)), provider("claude", window(10, 40)))
        self.assertEqual(result["decision"], "defer")
        call = result["calls"][0]
        self.assertEqual(call["tool"], "schedule_task")
        self.assertEqual(call["args"]["name"], "Audit demo")
        self.assertTrue(call["args"]["rrule"].endswith(";COUNT=1"))
        from datetime import datetime
        when = datetime.fromtimestamp(NOW + 40 * 3600 + 300)
        self.assertIn(f"BYMONTHDAY={when.day};BYHOUR={when.hour};BYMINUTE={when.minute}", call["args"]["rrule"])

    def test_reset_credits_keep_a_below_floor_seat_eligible(self):
        codex = provider("codex", window(10, 50))
        codex["resetCredits"] = 2
        result = self.run_plan(codex, provider("claude", window(5, 50)))
        self.assertEqual(result["decision"], "launch")
        self.assertEqual(result["calls"][0]["args"]["model"], "gpt-6.3-astra")

    def test_pending_deferral_is_not_duplicated(self):
        task = self.tmp / "tasks" / "audit-demo"
        task.mkdir(parents=True)
        (task / "automation.toml").write_text(
            f'name = "Audit demo"\nstatus = "ACTIVE"\nrrule = "FREQ=MONTHLY;COUNT=1"\ntarget_thread_id = "{SESSION}"\n',
            encoding="utf-8")
        result = self.run_plan(provider("codex", window(20, 50)), provider("claude", window(10, 40)))
        self.assertEqual(result["decision"], "pending")
        self.assertEqual(result["calls"], [])

    def test_unknown_quota_is_not_full(self):
        result = self.run_plan(provider("codex", state="stale"), provider("claude", window(10, 40)))
        self.assertEqual(result["decision"], "defer")

    def test_floors_are_lifted_in_the_last_32_hours_but_not_for_a_used_up_window(self):
        for hours, codex_left, expected in ((31, 3, "launch"), (31, 0.2, "launch"), (33, 3, "defer"), (31, 0, "defer")):
            with self.subTest(hours=hours, left=codex_left):
                result = self.run_plan(provider("codex", window(codex_left, hours)), provider("claude", window(5, 90)))
                self.assertEqual(result["decision"], expected)

    def test_resets_in_milliseconds(self):
        def ms(left, hours):
            return {**window(left, hours), "resetsAt": (NOW + hours * 3600) * 1000}
        result = self.run_plan(provider("codex", ms(3, 31)), provider("claude", ms(5, 90)))
        self.assertEqual(result["decision"], "launch")
        result = self.run_plan(provider("codex", ms(3, 50)), provider("claude", ms(5, 90)))
        self.assertIn(";COUNT=1", result["calls"][0]["args"]["rrule"])

    def test_seat_above_its_floors_goes_before_one_on_reset_credits(self):
        codex = provider("codex", window(10, 50))
        codex["resetCredits"] = 1
        result = self.run_plan(codex, provider("claude", window(60, 50)))
        self.assertEqual(result["calls"][0]["args"]["model"], "fable")


if __name__ == "__main__":
    unittest.main()
