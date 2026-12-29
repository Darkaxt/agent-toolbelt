import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing, nullcontext
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "families/thread-cleanup/codex/skills/thread-cleanup/scripts/invoke_thread_cleanup.py"
SPEC = importlib.util.spec_from_file_location("thread_cleanup", HELPER)
cleanup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cleanup)
ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
EXE = Path(os.environ.get("APPDATA", "")) / "npm/node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x86_64-pc-windows-msvc/bin/codex.exe"


class CleanupTests(unittest.TestCase):
    def test_short_and_noncanonical_ids_rejected(self):
        for value in ("aaaaaaaa", "../history", ID.upper()):
            with self.assertRaises((cleanup.CleanupError, ValueError)):
                cleanup.exact_id(value)

    def test_protected_and_current_thread_cannot_be_planned(self):
        with patch.dict(os.environ, {"CODEX_THREAD_ID": ID}):
            with self.assertRaises(cleanup.CleanupError):
                cleanup.plan("codex", "does-not-exist", ID)
        with self.assertRaises(cleanup.CleanupError):
            cleanup.plan("claude", "does-not-exist", ID, [ID])

    def test_claude_plan_is_exact_and_does_not_copy_other_sessions(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            project = home / "projects/example"
            project.mkdir(parents=True)
            (project / f"{ID}.jsonl").write_text('{"sessionId":"' + ID + '"}\n')
            (project / f"{OTHER}.jsonl").write_text("preserve")
            children = project / ID / "subagents"
            children.mkdir(parents=True)
            (children / "agent-1.jsonl").write_text("owned child history")
            packet = cleanup.plan("claude", home, ID, [OTHER])
            self.assertEqual(len(packet["snapshot"]["files"]), 2)
            self.assertFalse(any(OTHER in p["path"] for p in packet["snapshot"]["files"]))
            self.assertTrue((project / f"{OTHER}.jsonl").exists())

    def test_codex_delete_blocks_missing_activity_before_rpc(self):
        packet = {"schema": "thread_cleanup.plan.v1", "system": "codex", "home": "unused",
                  "snapshot": {"id": ID}, "protected_ids": []}
        with patch.object(cleanup, "CodexRPC") as rpc:
            with self.assertRaises(cleanup.CleanupError):
                cleanup.delete_codex(packet, "unused", {"thread_id": ID, "status": "active"})
            rpc.assert_not_called()

    @unittest.skipUnless(EXE.exists(), "Installed Codex app-server required for isolated lifecycle test")
    def test_real_app_server_deletes_rollout_and_database_rows(self):
        with nullcontext(tempfile.mkdtemp(dir="D:/Temp", prefix="thread-cleanup-fixture-")) as value:
            print(f"Fixture cleanup required: {value}", flush=True)
            home = Path(value) / "codex-home"
            home.mkdir()
            rpc = cleanup.CodexRPC(EXE, home)
            try:
                started = rpc.request("thread/start", {"cwd": value})
                tid = started["thread"]["id"]
                rpc.request("thread/archive", {"threadId": tid})
            finally:
                rpc.close()
            # Synthetic database-only item: must be removed by the supported API.
            with closing(sqlite3.connect(home / "thread_history_1.sqlite")) as c:
                c.execute("CREATE TABLE IF NOT EXISTS deletion_fixture(thread_id TEXT,value TEXT)")
                c.execute("INSERT INTO deletion_fixture VALUES (?,?)", (OTHER, "unrelated"))
                c.execute("INSERT INTO thread_turns(thread_id,turn_id,rollout_ordinal,status) VALUES (?,?,?,?)", (tid, "fixture-turn", 0, "completed"))
                c.execute("INSERT INTO thread_items(thread_id,turn_id,item_id,rollout_ordinal,created_at_ms,item_json) VALUES (?,?,?,?,?,?)",
                          (tid, "fixture-turn", "fixture-item", 0, 0, '{"type":"agentMessage","text":"database-only fixture"}'))
                c.commit()
            with closing(sqlite3.connect(home / "memories_1.sqlite")) as c:
                c.execute("INSERT INTO stage1_outputs(thread_id,source_updated_at,raw_memory,rollout_summary,generated_at) VALUES (?,0,'fixture memory','fixture summary',0)", (tid,))
                c.commit()
            with closing(sqlite3.connect(home / "queue_1.sqlite")) as c:
                c.execute("INSERT INTO queued_thread_revisions(thread_id) VALUES (?)", (tid,))
                c.commit()
            earlier = home / "archived_sessions" / f"rollout-earlier-{tid}.jsonl"
            earlier.write_text(json.dumps({"type": "session_meta", "payload": {"id": tid}}) + "\n")
            packet = cleanup.plan("codex", home, tid)
            self.assertTrue(any(r["table"] == "thread_items" and r["rows"] == 1 for r in packet["snapshot"]["database_rows"]))
            result = cleanup.delete_codex(packet, EXE, {"source": "codex_task_api", "thread_id": tid, "status": "notLoaded"})
            self.assertTrue(result["application_delete_completed"])
            self.assertEqual(result["file_residuals"], [])
            self.assertEqual(result["database_residuals"], [])
            with closing(cleanup.readonly(home / "thread_history_1.sqlite")) as c:
                self.assertEqual(c.execute("SELECT value FROM deletion_fixture").fetchone()[0], "unrelated")

    def test_claude_exact_deletion_preserves_other_history_and_index_rows(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            project = home / "projects/example"
            project.mkdir(parents=True)
            (project / f"{ID}.jsonl").write_text('{"sessionId":"' + ID + '"}\n')
            (project / f"{OTHER}.jsonl").write_text("unrelated history")
            history = home / "history.jsonl"
            history.write_text(json.dumps({"sessionId": ID, "display": "remove"}) + "\n" +
                               json.dumps({"sessionId": OTHER, "display": "preserve"}) + "\n")
            packet = cleanup.plan("claude", home, ID, [OTHER])
            with patch.object(cleanup, "live_claude_ids", return_value=[]):
                result = cleanup.delete_claude(packet)
            self.assertTrue(result["complete"], result)
            self.assertFalse((project / f"{ID}.jsonl").exists())
            self.assertEqual((project / f"{OTHER}.jsonl").read_text(), "unrelated history")
            self.assertEqual(json.loads(history.read_text())["sessionId"], OTHER)

    def test_claude_live_registration_blocks_before_deletion(self):
        packet = {"schema": "thread_cleanup.plan.v1", "system": "claude", "home": "unused",
                  "snapshot": {"id": ID}, "protected_ids": []}
        with patch.object(cleanup, "live_claude_ids", return_value=[ID]):
            with self.assertRaises(cleanup.CleanupError):
                cleanup.delete_claude(packet)

    def test_claude_hardlinked_history_name_does_not_delete_other_link(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            project = home / "projects/example"
            project.mkdir(parents=True)
            (project / f"{ID}.jsonl").write_text("fixture")
            original = home / "unrelated-original.txt"
            original.write_text("preserve original")
            saved = home / "file-history" / ID
            saved.mkdir(parents=True)
            os.link(original, saved / "saved@v1")
            packet = cleanup.plan("claude", home, ID)
            with patch.object(cleanup, "live_claude_ids", return_value=[]):
                result = cleanup.delete_claude(packet)
            self.assertTrue(result["complete"], result)
            self.assertEqual(original.read_text(), "preserve original")

    def test_live_detection_ignores_the_cleanup_shells_own_uuid_arguments(self):
        processes = [{"Name": "pwsh.exe", "ProcessId": 1, "CommandLine": f"python C:/.claude/skills/thread-cleanup/script.py --confirm-thread-id {ID}"},
                     {"Name": "claude.exe", "ProcessId": 2, "CommandLine": f"claude --resume {OTHER}"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            with patch.object(cleanup, "windows_processes", return_value=processes):
                self.assertEqual(cleanup.live_claude_ids(Path(value)), [OTHER])

    def test_live_detection_passes_over_empty_or_unreadable_dead_session_files(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "2.json").write_text(json.dumps({"pid": 2, "sessionId": OTHER}), encoding="utf-8")
            (sessions / "99991.json").write_text("", encoding="utf-8")
            (sessions / "99992.json").write_text("{truncated", encoding="utf-8")
            (sessions / "99993.json").write_text("[]", encoding="utf-8")
            (sessions / "99994.json").write_text(json.dumps({"pid": True, "sessionId": ID}), encoding="utf-8")
            (sessions / "99995.json").write_text(json.dumps({"pid": 99995, "sessionId": ""}), encoding="utf-8")
            with patch.object(cleanup, "windows_processes", return_value=processes):
                self.assertEqual(cleanup.live_claude_ids(home), [OTHER])

    def test_live_detection_refuses_unreadable_session_file_for_live_pid(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        for content in ("", "{truncated", "[]", json.dumps({"pid": 2}), json.dumps({"pid": True, "sessionId": ID})):
            with self.subTest(content=content):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    home = Path(value)
                    sessions = home / "sessions"
                    sessions.mkdir()
                    bad = sessions / "2.json"
                    bad.write_text(content, encoding="utf-8")
                    with patch.object(cleanup, "windows_processes", return_value=processes):
                        with self.assertRaisesRegex(cleanup.CleanupError, "2\\.json"):
                            cleanup.live_claude_ids(home)

    def test_live_detection_refuses_unreadable_session_file_with_non_pid_name(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "unknown.json").write_text("", encoding="utf-8")
            with patch.object(cleanup, "windows_processes", return_value=processes):
                with self.assertRaisesRegex(cleanup.CleanupError, "unknown\\.json"):
                    cleanup.live_claude_ids(home)

    def test_live_detection_refuses_unusable_record_with_live_inner_pid(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "999.json").write_text(json.dumps({"pid": 2}), encoding="utf-8")
            with patch.object(cleanup, "windows_processes", return_value=processes):
                with self.assertRaisesRegex(cleanup.CleanupError, "999\\.json"):
                    cleanup.live_claude_ids(home)

    def test_live_detection_passes_over_vanished_session_file(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            vanishing = sessions / "2.json"
            vanishing.write_text("", encoding="utf-8")
            original_read_text = Path.read_text

            def vanish_on_read(self, *args, **kwargs):
                if self == vanishing:
                    raise FileNotFoundError(str(self))
                return original_read_text(self, *args, **kwargs)

            with patch.object(cleanup, "windows_processes", return_value=processes), \
                 patch.object(Path, "read_text", vanish_on_read):
                self.assertEqual(cleanup.live_claude_ids(home), [])

    def test_access_errors_on_lstat_scandir_and_open_refuse_naming_path(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            rollout = home / "denied.jsonl"
            rollout.write_text(json.dumps({"type": "session_meta", "payload": {"id": OTHER}}) + "\n", encoding="utf-8")
            with closing(sqlite3.connect(home / "state_5.sqlite")) as c:
                c.execute("CREATE TABLE threads(id TEXT,name TEXT,archived INTEGER,rollout_path TEXT)")
                c.execute("CREATE TABLE thread_spawn_edges(parent_thread_id TEXT,child_thread_id TEXT)")
                c.execute("INSERT INTO threads VALUES (?,?,?,?)", (ID, "main", 0, str(rollout)))
                c.execute("INSERT INTO threads VALUES (?,?,?,?)", (OTHER, "other", 0, str(rollout)))
                c.commit()

            real_lstat = os.lstat

            def deny_lstat(path, *args, **kwargs):
                if Path(path) == rollout:
                    raise PermissionError(13, "Access denied", str(path))
                return real_lstat(path, *args, **kwargs)

            with patch.object(os, "lstat", deny_lstat):
                with self.assertRaisesRegex(cleanup.CleanupError, "denied\\.jsonl"):
                    cleanup.fork_dependents(home, ID)

            real_open = Path.open

            def deny_open(self, *args, **kwargs):
                if self == rollout:
                    raise PermissionError(13, "Access denied", str(self))
                return real_open(self, *args, **kwargs)

            with patch.object(Path, "open", deny_open):
                with self.assertRaisesRegex(cleanup.CleanupError, "denied\\.jsonl"):
                    cleanup.fork_dependents(home, ID)

            archived = home / "archived_sessions"
            archived.mkdir()
            real_scandir = os.scandir

            def deny_scandir(path, *args, **kwargs):
                if Path(path) == archived:
                    raise PermissionError(13, "Access denied", str(path))
                return real_scandir(path, *args, **kwargs)

            with patch.object(os, "scandir", deny_scandir):
                with self.assertRaisesRegex(cleanup.CleanupError, "archived_sessions"):
                    cleanup.codex_snapshot(home, ID)

            sessions = home / "sessions"
            sessions.mkdir()
            sess_file = sessions / "99999.json"
            sess_file.write_text("{}", encoding="utf-8")

            def deny_sessions_scandir(path, *args, **kwargs):
                if Path(path) == sessions:
                    raise PermissionError(13, "Access denied", str(path))
                return real_scandir(path, *args, **kwargs)

            with patch.object(cleanup, "windows_processes", return_value=[]), \
                 patch.object(os, "scandir", deny_sessions_scandir):
                with self.assertRaisesRegex(cleanup.CleanupError, "sessions"):
                    cleanup.live_claude_ids(home)

            real_read_text = Path.read_text

            def deny_read_text(self, *args, **kwargs):
                if self == sess_file:
                    raise PermissionError(13, "Access denied", str(self))
                return real_read_text(self, *args, **kwargs)

            with patch.object(cleanup, "windows_processes", return_value=[]), \
                 patch.object(Path, "read_text", deny_read_text):
                with self.assertRaisesRegex(cleanup.CleanupError, "99999\\.json"):
                    cleanup.live_claude_ids(home)

    def test_live_detection_catches_process_started_between_census_and_listing(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "2.json").write_text("", encoding="utf-8")
            with patch.object(
                cleanup,
                "windows_processes",
                side_effect=[[], [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]],
            ):
                with self.assertRaisesRegex(cleanup.CleanupError, "2\\.json"):
                    cleanup.live_claude_ids(home)

    def test_delete_claude_blocks_when_registration_appears_just_before_mutation(self):
        for resume in (False, True):
            with self.subTest(resume=resume):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    home = Path(value)
                    project = home / "projects/example"
                    project.mkdir(parents=True)
                    main = project / f"{ID}.jsonl"
                    main.write_text('{"sessionId":"' + ID + '"}\n', encoding="utf-8")
                    history = home / "history.jsonl"
                    original_history = json.dumps({"sessionId": ID, "display": "keep"}) + "\n"
                    history.write_text(original_history, encoding="utf-8")
                    packet = cleanup.plan("claude", home, ID)
                    with patch.object(cleanup, "live_claude_ids", side_effect=[[], [ID]]):
                        with self.assertRaises(cleanup.ActiveClaudeError):
                            cleanup.delete_claude(packet, resume=resume)
                    self.assertTrue(main.exists())
                    self.assertEqual(history.read_text(encoding="utf-8"), original_history)

    def test_live_detection_accepts_integer_float_pid_and_refuses_malformed_live_records(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "999.json").write_text(json.dumps({"pid": 2.0, "sessionId": OTHER}), encoding="utf-8")
            with patch.object(cleanup, "windows_processes", return_value=processes):
                self.assertEqual(cleanup.live_claude_ids(home), [OTHER])

        bad_cases = [
            ("999.json", {"pid": 2.0, "sessionId": "not-a-uuid"}),
            ("2.json", {"pid": 2, "sessionId": "not-a-uuid"}),
            ("2.json", {"pid": 2, "sessionId": f" {ID} "}),
            ("2.json", {"pid": 999, "sessionId": "not-a-uuid"}),
            ("2.json", {"pid": 999, "sessionId": OTHER}),
        ]
        for filename, payload in bad_cases:
            with self.subTest(filename=filename, payload=payload):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    home = Path(value)
                    sessions = home / "sessions"
                    sessions.mkdir()
                    (sessions / filename).write_text(json.dumps(payload), encoding="utf-8")
                    with patch.object(cleanup, "windows_processes", return_value=processes):
                        with self.assertRaisesRegex(cleanup.CleanupError, filename.replace(".", "\\.")):
                            cleanup.live_claude_ids(home)

    def test_delete_codex_rechecks_snapshot_after_rpc_startup_and_closes_on_drift(self):
        from unittest.mock import Mock
        packet = {
            "schema": "thread_cleanup.plan.v1",
            "system": "codex",
            "home": "unused",
            "protected_ids": [],
            "snapshot": {"id": ID, "children": [], "fork_dependents": [], "unchecked_histories": [], "files": []},
        }
        rpc_instance = Mock()
        events = []

        def fake_rpc_ctor(*args, **kwargs):
            events.append("rpc_start")
            return rpc_instance

        def fake_snapshot(*args, **kwargs):
            events.append("snapshot")
            return {"id": ID, "children": [], "fork_dependents": [], "unchecked_histories": [], "files": [{"path": "changed"}]}

        with patch.object(cleanup, "CodexRPC", side_effect=fake_rpc_ctor), \
             patch.object(cleanup, "codex_snapshot", side_effect=fake_snapshot):
            with self.assertRaisesRegex(cleanup.CleanupError, "changed after review"):
                cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
        self.assertEqual(events, ["rpc_start", "snapshot"])
        rpc_instance.request.assert_not_called()
        rpc_instance.close.assert_called_once()

    def test_post_delete_helpers_refuse_access_denied_lstat_and_preserve_claude_history(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            recall_db = home / "cache/codex-thread-recall/index.sqlite"
            recall_db.parent.mkdir(parents=True)
            recall_db.write_bytes(b"")
            queue_db = home / "queue_1.sqlite"
            queue_db.write_bytes(b"")
            project = home / "projects/example"
            project.mkdir(parents=True)
            main = project / f"{ID}.jsonl"
            main.write_text('{"sessionId":"' + ID + '"}\n', encoding="utf-8")
            history = home / "history.jsonl"
            history.write_text(json.dumps({"sessionId": ID, "display": "keep"}) + "\n", encoding="utf-8")
            packet = cleanup.plan("claude", home, ID)

            real_lstat = os.lstat

            def deny_target(target):
                def _lstat(path, *args, **kwargs):
                    if Path(path) == target:
                        raise PermissionError(13, "Access denied", str(path))
                    return real_lstat(path, *args, **kwargs)
                return _lstat

            with patch.object(os, "lstat", deny_target(recall_db)):
                with self.assertRaisesRegex(cleanup.CleanupError, "index\\.sqlite"):
                    cleanup.purge_recall_cache(home, ID)

            with patch.object(os, "lstat", deny_target(queue_db)):
                with self.assertRaisesRegex(cleanup.CleanupError, "queue_1\\.sqlite"):
                    cleanup.prune_orphan_queue_revision(home, ID)

            with patch.object(os, "lstat", deny_target(history)):
                with self.assertRaisesRegex(cleanup.CleanupError, "history\\.jsonl"):
                    cleanup.prune_index(history, ID)

            with patch.object(cleanup, "live_claude_ids", return_value=[]), \
                 patch.object(os, "lstat", deny_target(history)):
                with self.assertRaisesRegex(cleanup.CleanupError, "history\\.jsonl"):
                    cleanup.delete_claude(packet)
            self.assertTrue(main.exists())

    def test_delete_claude_second_index_and_member_failures_return_report_and_resume_completes(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            project = home / "projects/example"
            project.mkdir(parents=True)
            main = project / f"{ID}.jsonl"
            main.write_text('{"sessionId":"' + ID + '"}\n', encoding="utf-8")
            extra = home / "debug" / f"{ID}.txt"
            extra.parent.mkdir(parents=True)
            extra.write_text("debug log", encoding="utf-8")
            history = home / "history.jsonl"
            history.write_text(json.dumps({"sessionId": ID, "display": "remove"}) + "\n", encoding="utf-8")
            sindex = project / "sessions-index.json"
            sindex.write_text(json.dumps({"entries": [{"sessionId": ID}]}), encoding="utf-8")
            packet = cleanup.plan("claude", home, ID)

            real_prune = cleanup.prune_index

            def fail_second_index(path, tid):
                if Path(path) == sindex:
                    raise PermissionError("index locked")
                return real_prune(path, tid)

            with patch.object(cleanup, "live_claude_ids", return_value=[]), \
                 patch.object(cleanup, "prune_index", side_effect=fail_second_index):
                result = cleanup.delete_claude(packet)
            self.assertFalse(result["complete"])
            self.assertEqual(len(result["indexes"]), 1)
            self.assertTrue(any("sessions-index.json" in e["step"] for e in result["post_delete_errors"]))
            self.assertTrue(main.exists())
            self.assertTrue(extra.exists())

            # Now let both indexes succeed, fail one member in the middle, verify other member deleted, then --resume completes.
            real_fs = cleanup.filesystem()
            real_delete_exact = real_fs.delete_exact
            fail_once = {"done": False}

            def fail_extra_once(member):
                if Path(member["path"]) == extra and not fail_once["done"]:
                    fail_once["done"] = True
                    raise PermissionError("file locked")
                return real_delete_exact(member)

            with patch.object(cleanup, "live_claude_ids", return_value=[]), \
                 patch.object(cleanup, "filesystem", return_value=real_fs), \
                 patch.object(real_fs, "delete_exact", side_effect=fail_extra_once):
                partial = cleanup.delete_claude(packet, resume=True)
            self.assertFalse(partial["complete"])
            self.assertFalse(main.exists())
            self.assertTrue(extra.exists())
            self.assertTrue(any("debug" in e["step"] for e in partial["post_delete_errors"]))

            with patch.object(cleanup, "live_claude_ids", return_value=[]):
                resumed = cleanup.delete_claude(packet, resume=True)
            self.assertTrue(resumed["complete"], resumed)
            self.assertEqual(resumed["post_delete_errors"], [])
            self.assertFalse(extra.exists())

    def test_case_insensitive_registration_and_rollout_discovery(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "2.JSON").write_text(json.dumps({"pid": 2, "sessionId": ID}), encoding="utf-8")
            with patch.object(cleanup, "windows_processes", return_value=processes):
                self.assertEqual(cleanup.live_claude_ids(home), [ID])

        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            main_rollout = home / "sessions" / f"rollout-main-{ID}.jsonl"
            main_rollout.parent.mkdir(parents=True)
            main_rollout.write_text(json.dumps({"type": "session_meta", "payload": {"id": ID}}) + "\n", encoding="utf-8")
            upper_earlier = home / "archived_sessions" / f"ROLLOUT-{ID.upper()}.JSONL"
            upper_earlier.parent.mkdir(parents=True)
            upper_earlier.write_text(json.dumps({"type": "session_meta", "payload": {"id": ID}}) + "\n", encoding="utf-8")
            with closing(sqlite3.connect(home / "state_5.sqlite")) as c:
                c.execute("CREATE TABLE threads(id TEXT,name TEXT,archived INTEGER,rollout_path TEXT)")
                c.execute("CREATE TABLE thread_spawn_edges(parent_thread_id TEXT,child_thread_id TEXT)")
                c.execute("INSERT INTO threads VALUES (?,?,?,?)", (ID, "main", 0, str(main_rollout)))
                c.commit()
            packet = cleanup.plan("codex", home, ID)
            self.assertIn(str(upper_earlier), [f["path"] for f in packet["snapshot"]["files"]])

    def test_live_detection_handles_truncated_utf8_session_registration(self):
        processes = [{"Name": "claude.exe", "ProcessId": 2, "CommandLine": "claude"}]
        bad_utf8 = b'{"pid": 99999, "note": "\xc3'
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "99999.json").write_bytes(bad_utf8)
            with patch.object(cleanup, "windows_processes", return_value=processes):
                self.assertEqual(cleanup.live_claude_ids(home), [])

        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            home = Path(value)
            sessions = home / "sessions"
            sessions.mkdir()
            (sessions / "2.json").write_bytes(bad_utf8)
            with patch.object(cleanup, "windows_processes", return_value=processes):
                with self.assertRaisesRegex(cleanup.CleanupError, "2\\.json"):
                    cleanup.live_claude_ids(home)


class NativeActivityTests(unittest.TestCase):
    def native(self, processes, pids=()):
        from types import SimpleNamespace
        from unittest.mock import Mock
        iterator = Mock(return_value=iter(processes))
        iterator.cache_clear = Mock()
        return SimpleNamespace(pids=lambda: list(pids), process_iter=iterator,
                               NoSuchProcess=ProcessLookupError, AccessDenied=PermissionError)

    def process(self, pid, name, command=None, error=None):
        from types import SimpleNamespace
        from unittest.mock import Mock
        return SimpleNamespace(pid=pid, info={"pid": pid, "name": name},
                               cmdline=Mock(return_value=command or [], side_effect=error))

    def test_native_census_reads_only_relevant_commands_and_preserves_all_registration_pids(self):
        import sys
        shell = self.process(1, "pwsh.exe", ["script", ID])
        claude = self.process(2, "CLAUDE.EXE", ["claude", "--resume", OTHER])
        native = self.native([shell, claude], [1, 2, 99])
        with patch.dict(sys.modules, {"psutil": native}), patch.object(cleanup.subprocess, "run") as shell_run:
            rows = cleanup.windows_processes()
        self.assertEqual({r["ProcessId"] for r in rows}, {1, 2, 99})
        shell.cmdline.assert_not_called()
        claude.cmdline.assert_called_once()
        native.process_iter.cache_clear.assert_called_once()
        shell_run.assert_not_called()

    def test_vanished_process_is_ignored_but_unreadable_launcher_preserves_histories(self):
        import sys
        with patch.dict(sys.modules, {"psutil": self.native([self.process(2, "node.exe", error=ProcessLookupError())])}):
            cleanup.windows_processes()
        with patch.dict(sys.modules, {"psutil": self.native([self.process(2, "claude.exe", error=PermissionError())])}):
            with self.assertRaisesRegex(cleanup.CleanupError, "cannot be inspected"):
                cleanup.windows_processes()

    def test_missing_native_dependency_fails_closed(self):
        import sys
        with patch.dict(sys.modules, {"psutil": None}):
            with self.assertRaisesRegex(cleanup.CleanupError, "psutil"):
                cleanup.windows_processes()


if __name__ == "__main__":
    unittest.main()
