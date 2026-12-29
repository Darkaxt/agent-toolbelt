from contextlib import closing
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "families/thread-cleanup/codex/skills/thread-cleanup/scripts/invoke_thread_cleanup.py"
SPEC = importlib.util.spec_from_file_location("thread_cleanup_rollouts_mod", HELPER)
cleanup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cleanup)

ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
OTHER = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
THIRD = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"


class CodexRolloutFixture:
    def __init__(self, root):
        self.root = Path(root)
        self.home = self.root / "home"
        self.sessions = self.home / "sessions"
        self.archived = self.home / "archived_sessions"
        self.sessions.mkdir(parents=True)
        self.archived.mkdir(parents=True)
        with closing(sqlite3.connect(self.home / "state_5.sqlite")) as conn:
            conn.execute("CREATE TABLE threads(id TEXT,name TEXT,archived INTEGER,rollout_path TEXT)")
            conn.execute("CREATE TABLE thread_spawn_edges(parent_thread_id TEXT,child_thread_id TEXT)")
            conn.commit()

    def add_thread(self, tid, rollout_path, *, name="thread", archived=0):
        with closing(sqlite3.connect(self.home / "state_5.sqlite")) as conn:
            conn.execute("INSERT INTO threads VALUES (?,?,?,?)", (tid, name, archived, str(rollout_path)))
            conn.commit()

    def update_rollout(self, tid, rollout_path):
        with closing(sqlite3.connect(self.home / "state_5.sqlite")) as conn:
            conn.execute("UPDATE threads SET rollout_path=? WHERE id=?", (str(rollout_path), tid))
            conn.commit()

    def delete_thread_row(self, tid):
        with closing(sqlite3.connect(self.home / "state_5.sqlite")) as conn:
            conn.execute("DELETE FROM threads WHERE id=?", (tid,))
            conn.commit()

    def write_meta(self, path, tid, *, forked_from_id=None, fork_boundary=None, padding=None, compress=False):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"id": tid}
        if forked_from_id is not None:
            payload["forked_from_id"] = forked_from_id
        if fork_boundary is not None:
            payload["forked_from_ordinal_exclusive"] = fork_boundary
        record = {"type": "session_meta", "payload": payload}
        if padding is not None:
            record["padding"] = padding
        raw = (json.dumps(record) + "\n").encode("utf-8")
        if compress:
            from compression import zstd
            path.write_bytes(zstd.compress(raw))
        else:
            path.write_bytes(raw)
        return path


class CodexRolloutTests(unittest.TestCase):
    def test_fork_dependencies_are_not_confused_with_spawn_edges(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            rollout = fx.write_meta(fx.home / "dependent.jsonl", OTHER, forked_from_id=ID, fork_boundary=42)
            fx.add_thread(OTHER, rollout)
            found = cleanup.fork_dependents(fx.home, ID)
            self.assertEqual(found[0]["thread_id"], OTHER)
            self.assertEqual(found[0]["fork_boundary"], 42)

    def test_fork_dependents_reads_first_line_over_65536_bytes(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            rollout = fx.write_meta(fx.home / "large-header.jsonl", OTHER, forked_from_id=ID, fork_boundary=7, padding="x" * 70000)
            fx.add_thread(OTHER, rollout)
            found = cleanup.fork_dependents(fx.home, ID)
            self.assertEqual(found, [{"thread_id": OTHER, "source_thread_id": ID, "fork_boundary": 7}])

    def test_fork_dependents_cut_lines_always_refuse(self):
        for name, content in (
            ("cut-with-id.jsonl", '{"payload":{"forked_from_id":"' + ID + '"'),
            ("cut-unrelated.jsonl", '{"payload":{"forked_from_id":"' + OTHER + '"'),
        ):
            with self.subTest(name=name):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    fx = CodexRolloutFixture(value)
                    cut = fx.home / name
                    cut.write_text(content, encoding="utf-8")
                    fx.add_thread(OTHER, cut)
                    with self.assertRaisesRegex(cleanup.CleanupError, name.replace(".", "\\.")):
                        cleanup.fork_dependents(fx.home, ID)

    def test_fork_dependents_skips_vanished_rollout(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            vanishing = fx.home / "vanishing.jsonl"
            vanishing.write_text("{}", encoding="utf-8")
            fx.add_thread(OTHER, vanishing)
            original_open = Path.open

            def vanish_on_open(self, *args, **kwargs):
                if self == vanishing:
                    raise FileNotFoundError(str(self))
                return original_open(self, *args, **kwargs)

            with patch.object(Path, "open", vanish_on_open):
                self.assertEqual(cleanup.fork_dependents(fx.home, ID), [])

    def test_fork_dependents_reads_zstd_compressed_rollout(self):
        try:
            from compression import zstd  # noqa: F401
        except ImportError:
            self.skipTest("compression.zstd requires Python 3.14+")
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            rollout = fx.write_meta(fx.home / "dependent.jsonl.zst", OTHER, forked_from_id=ID, fork_boundary=9, compress=True)
            fx.add_thread(OTHER, rollout)
            found = cleanup.fork_dependents(fx.home, ID)
            self.assertEqual(found, [{"thread_id": OTHER, "source_thread_id": ID, "fork_boundary": 9}])

    def test_fork_dependents_refuses_truncated_zstd_rollout(self):
        try:
            from compression import zstd
        except ImportError:
            self.skipTest("compression.zstd requires Python 3.14+")
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            rollout = fx.home / "truncated.jsonl.zst"
            payload = (json.dumps({"type": "session_meta", "payload": {"id": OTHER, "forked_from_id": ID}}) + "\n").encode("utf-8")
            compressed = zstd.compress(payload)
            rollout.write_bytes(compressed[: max(1, len(compressed) // 2)])
            fx.add_thread(OTHER, rollout)
            with self.assertRaisesRegex(cleanup.CleanupError, "truncated\\.jsonl\\.zst"):
                cleanup.fork_dependents(fx.home, ID)

    def test_codex_snapshot_records_unchecked_zst_and_delete_codex_refuses(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main_rollout = fx.write_meta(fx.home / "main.jsonl", ID)
            zst_rollout = fx.home / "compressed.jsonl.zst"
            zst_rollout.write_bytes(b"not-checked-without-zstd")
            fx.add_thread(ID, main_rollout, name="main")
            fx.add_thread(OTHER, zst_rollout, name="other")
            with patch.dict(sys.modules, {"compression": None, "compression.zstd": None}):
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertEqual(packet["snapshot"]["unchecked_histories"], [str(zst_rollout)])
                with patch.object(cleanup, "CodexRPC") as rpc:
                    with self.assertRaisesRegex(cleanup.CleanupError, "Python 3\\.14"):
                        cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                    rpc.assert_not_called()

    def test_fork_dependents_refuses_header_beyond_lowered_limit(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            rollout = fx.write_meta(fx.home / "beyond-limit.jsonl", OTHER, forked_from_id=ID, padding="x" * 200)
            fx.add_thread(OTHER, rollout)
            with patch.object(cleanup, "MAX_FORK_HEADER_BYTES", 64):
                with self.assertRaisesRegex(cleanup.CleanupError, "beyond-limit\\.jsonl"):
                    cleanup.fork_dependents(fx.home, ID)

    def test_fork_dependents_refuses_malformed_nested_empty_wrong_type_and_bad_utf8(self):
        cases = [
            ("cut-mid.jsonl", ('{"payload":{"forked_from_id":"' + ID[:13]).encode("utf-8")),
            ("nested-null-cut.jsonl", ('{"type":"session_meta","payload":{"extra":{"forked_from_id":null},"forked_from_id":"' + ID[:13]).encode("utf-8")),
            ("malformed-parent.jsonl", (json.dumps({"type": "session_meta", "payload": {"id": OTHER, "forked_from_id": "not-a-uuid"}}) + "\n").encode("utf-8")),
            ("empty.jsonl", b""),
            ("wrong-type.jsonl", (json.dumps({"type": "response_item", "payload": {"id": OTHER}}) + "\n").encode("utf-8")),
            ("invalid-id.jsonl", (json.dumps({"type": "session_meta", "payload": {"id": "short-id"}}) + "\n").encode("utf-8")),
            ("bad-utf8.jsonl", b'{"type":"session_meta","payload":{"id":"\xff\xfe"}}'),
        ]
        for filename, raw in cases:
            with self.subTest(filename=filename):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    fx = CodexRolloutFixture(value)
                    target = fx.home / filename
                    target.write_bytes(raw)
                    fx.add_thread(OTHER, target)
                    with self.assertRaisesRegex(cleanup.CleanupError, filename.replace(".", "\\.")):
                        cleanup.fork_dependents(fx.home, ID)

    def test_codex_snapshot_lists_earlier_zst_segment_and_blocks_when_unreadable(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main_rollout = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier_zst = fx.archived / f"rollout-earlier-{ID}.jsonl.zst"
            fx.add_thread(ID, main_rollout, name="main")
            try:
                from compression import zstd
            except ImportError:
                zstd = None

            if zstd is not None:
                fx.write_meta(earlier_zst, ID, compress=True)
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertIn(str(earlier_zst), [f["path"] for f in packet["snapshot"]["files"]])
                self.assertEqual(packet["snapshot"]["unchecked_histories"], [])
            else:
                earlier_zst.write_bytes(b"zst-bytes")

            with patch.dict(sys.modules, {"compression": None, "compression.zstd": None}):
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertIn(str(earlier_zst), packet["snapshot"]["unchecked_histories"])
                self.assertNotIn(str(earlier_zst), [f["path"] for f in packet["snapshot"]["files"]])
                with patch.object(cleanup, "CodexRPC") as rpc:
                    with self.assertRaisesRegex(cleanup.CleanupError, "Python 3\\.14"):
                        cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                    rpc.assert_not_called()

            if zstd is not None:
                earlier_zst.write_bytes(b"not-valid-zstd")
                with self.assertRaisesRegex(cleanup.CleanupError, "rollout-earlier-"):
                    cleanup.plan("codex", fx.home, ID)

    def test_fork_dependents_resolves_compressed_registered_path(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main_rollout = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            recorded = fx.archived / f"rollout-fork-{OTHER}.jsonl"
            compressed = recorded.with_name(recorded.name + ".zst")
            fx.add_thread(ID, main_rollout, name="main")
            fx.add_thread(OTHER, recorded, name="fork", archived=1)
            try:
                from compression import zstd
            except ImportError:
                zstd = None

            if zstd is not None:
                fx.write_meta(compressed, OTHER, forked_from_id=ID, fork_boundary=5, compress=True)
                found = cleanup.fork_dependents(fx.home, ID)
                self.assertEqual(found, [{"thread_id": OTHER, "source_thread_id": ID, "fork_boundary": 5}])
            else:
                compressed.write_bytes(b"zst-bytes")

            with patch.dict(sys.modules, {"compression": None, "compression.zstd": None}):
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertIn(str(compressed), packet["snapshot"]["unchecked_histories"])
                with patch.object(cleanup, "CodexRPC") as rpc:
                    with self.assertRaisesRegex(cleanup.CleanupError, "Python 3\\.14"):
                        cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                    rpc.assert_not_called()

    def test_codex_snapshot_resolves_compressed_selected_rollout(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            recorded = fx.archived / f"rollout-main-{ID}.jsonl"
            compressed = recorded.with_name(recorded.name + ".zst")
            fx.add_thread(ID, recorded, name="main", archived=1)
            try:
                from compression import zstd
            except ImportError:
                zstd = None

            if zstd is not None:
                fx.write_meta(compressed, ID, compress=True)
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertEqual([f["path"] for f in packet["snapshot"]["files"]], [str(compressed)])
            else:
                compressed.write_bytes(b"zst-bytes")

            with patch.dict(sys.modules, {"compression": None, "compression.zstd": None}):
                packet = cleanup.plan("codex", fx.home, ID)
                self.assertIn(str(compressed), packet["snapshot"]["unchecked_histories"])

    def test_fork_dependents_finds_unregistered_moved_and_deduplicates_both_names(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            fx.write_meta(fx.sessions / f"rollout-{OTHER}.jsonl", OTHER, forked_from_id=ID, fork_boundary=3)
            fx.write_meta(fx.archived / f"rollout-{THIRD}.jsonl", THIRD, forked_from_id=ID, fork_boundary=8)
            fx.write_meta(fx.sessions / f"rollout-{ID}.jsonl", ID)
            fx.add_thread(THIRD, fx.home / "missing-old-location.jsonl")
            found = cleanup.fork_dependents(fx.home, ID)
            self.assertEqual([r["thread_id"] for r in found], sorted([OTHER, THIRD]))

            try:
                from compression import zstd
            except ImportError:
                zstd = None
            if zstd is not None:
                fx.write_meta(fx.sessions / f"rollout-{OTHER}.jsonl.zst", OTHER, forked_from_id=ID, fork_boundary=3, compress=True)
                found_both = cleanup.fork_dependents(fx.home, ID)
                self.assertEqual([r["thread_id"] for r in found_both], sorted([OTHER, THIRD]))

    def test_win_extended_length_rollout_paths_normalize_and_still_enforce_home_boundary(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            outside = fx.root / "outside"
            outside.mkdir()
            main_plain = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fork_plain = fx.write_meta(fx.archived / f"rollout-fork-{OTHER}.jsonl", OTHER, forked_from_id=ID, fork_boundary=4)
            fx.add_thread(ID, "\\\\?\\" + str(main_plain.resolve()), name="main")
            fx.add_thread(OTHER, "\\\\?\\" + str(fork_plain.resolve()), name="fork", archived=1)

            packet = cleanup.plan("codex", fx.home, ID)
            self.assertEqual([f["path"] for f in packet["snapshot"]["files"]], [str(main_plain.resolve())])
            self.assertEqual(packet["snapshot"]["fork_dependents"], [{"thread_id": OTHER, "source_thread_id": ID, "fork_boundary": 4}])

            try:
                from compression import zstd
            except ImportError:
                zstd = None
            if zstd is not None:
                main_plain.unlink()
                main_zst = fx.write_meta(main_plain.with_name(main_plain.name + ".zst"), ID, compress=True)
                packet_zst = cleanup.plan("codex", fx.home, ID)
                self.assertEqual([f["path"] for f in packet_zst["snapshot"]["files"]], [str(main_zst.resolve())])

            escaped = fx.write_meta(outside / f"rollout-escaped-{ID}.jsonl", ID)
            fx.update_rollout(ID, "\\\\?\\" + str(escaped.resolve()))
            with self.assertRaisesRegex(cleanup.CleanupError, "escaped its application home"):
                cleanup.plan("codex", fx.home, ID)

    def test_selected_pointer_conflicting_header_refuses_at_plan(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            conflicting = fx.write_meta(fx.sessions / f"rollout-{ID}.jsonl", OTHER)
            fx.add_thread(ID, conflicting, name="selected")
            with self.assertRaisesRegex(cleanup.CleanupError, f"{ID}.*{OTHER}"):
                cleanup.plan("codex", fx.home, ID)

    def test_earlier_segment_claimed_by_other_thread_refuses_at_plan(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            fx.add_thread(OTHER, earlier, name="claimer")
            with self.assertRaisesRegex(cleanup.CleanupError, OTHER):
                cleanup.plan("codex", fx.home, ID)

            # With \\?\ prefix and different case
            fx.update_rollout(OTHER, "\\\\?\\" + str(earlier.resolve()).upper())
            with self.assertRaisesRegex(cleanup.CleanupError, OTHER):
                cleanup.plan("codex", fx.home, ID)

            # As .jsonl in DB while only .jsonl.zst exists on disk
            try:
                from compression import zstd
            except ImportError:
                zstd = None
            if zstd is not None:
                earlier.unlink()
                fx.write_meta(earlier.with_name(earlier.name + ".zst"), ID, compress=True)
                fx.update_rollout(OTHER, "\\\\?\\" + str(earlier.resolve()).upper())
                with self.assertRaisesRegex(cleanup.CleanupError, OTHER):
                    cleanup.plan("codex", fx.home, ID)

    def test_other_thread_claims_segment_after_planning_refuses_before_rpc(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            fx.add_thread(OTHER, earlier, name="late-claimer")
            rpc_instance = Mock()
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                with self.assertRaisesRegex(cleanup.CleanupError, OTHER):
                    cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            rpc_instance.request.assert_not_called()
            rpc_instance.close.assert_called_once()

    def test_other_thread_claims_segment_during_thread_delete_preserves_file_and_marks_incomplete(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)

            rpc_instance = Mock()

            def fake_request(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                    fx.add_thread(OTHER, earlier, name="mid-delete-claimer")
                return {}

            rpc_instance.request.side_effect = fake_request
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertFalse(result["complete"])
            self.assertTrue(earlier.exists())
            self.assertIn(str(earlier), result["file_residuals"])
            self.assertEqual(result["earlier_rollout_cleanup"], [{"path": str(earlier), "outcome": "claimed_by_another_thread", "deleted_bytes": 0}])

    def test_unnamed_segment_for_selected_thread_lists_in_unresolved_histories_and_blocks(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            unnamed = fx.write_meta(fx.archived / "earlier.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            self.assertEqual(packet["snapshot"]["unresolved_histories"], [str(unnamed)])
            self.assertNotIn(str(unnamed), [f["path"] for f in packet["snapshot"]["files"]])
            with patch.object(cleanup, "CodexRPC") as rpc:
                with self.assertRaisesRegex(cleanup.CleanupError, "earlier\\.jsonl"):
                    cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                rpc.assert_not_called()
            self.assertTrue(unnamed.exists())

    def test_normal_selected_thread_with_current_and_earlier_segment_deletes_completely(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            self.assertEqual(sorted(f["path"] for f in packet["snapshot"]["files"]), sorted([str(main), str(earlier)]))
            self.assertEqual(packet["snapshot"]["unresolved_histories"], [])

            rpc_instance = Mock()

            def fake_request(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                return {}

            rpc_instance.request.side_effect = fake_request
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertTrue(result["complete"], result)
            self.assertEqual(result["file_residuals"], [])
            self.assertEqual(result["unchecked_residuals"], [])
            self.assertEqual(result["post_delete_errors"], [])
            self.assertIsNone(result["residual_scan_error"])
            self.assertFalse(main.exists())
            self.assertFalse(earlier.exists())

    def test_newly_compressed_segment_during_thread_delete_reports_unchecked_or_file_residual(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            earlier_zst = earlier.with_name(earlier.name + ".zst")
            fx.add_thread(ID, main, name="selected")

            with patch.dict(sys.modules, {"compression": None, "compression.zstd": None}):
                packet = cleanup.plan("codex", fx.home, ID)
                rpc_instance = Mock()

                def fake_request_no_zstd(method, params):
                    if method == "thread/delete":
                        fx.delete_thread_row(ID)
                        main.unlink()
                        earlier.unlink()
                        earlier_zst.write_bytes(b"compressed-bytes")
                    return {}

                rpc_instance.request.side_effect = fake_request_no_zstd
                with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                    result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                self.assertTrue(result["application_delete_completed"])
                self.assertFalse(result["complete"])
                self.assertEqual(result["unchecked_residuals"], [str(earlier_zst)])
                self.assertTrue(earlier_zst.exists())

        try:
            from compression import zstd  # noqa: F401
        except ImportError:
            return
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            earlier_zst = earlier.with_name(earlier.name + ".zst")
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            rpc_instance = Mock()

            def fake_request_with_zstd(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                    earlier.unlink()
                    fx.write_meta(earlier_zst, ID, compress=True)
                return {}

            rpc_instance.request.side_effect = fake_request_with_zstd
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertTrue(result["application_delete_completed"])
            self.assertFalse(result["complete"])
            self.assertIn(str(earlier_zst), result["file_residuals"])
            self.assertTrue(earlier_zst.exists())

    def test_post_delete_step_failures_preserve_codex_report(self):
        steps = [
            "rpc_close",
            "prune_orphan_queue_revision",
            "purge_recall_cache",
            "table_rows",
            "residual_exists",
            "residual_claims",
            "delete_exact",
            "final_scan",
        ]
        for step in steps:
            with self.subTest(step=step):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    fx = CodexRolloutFixture(value)
                    main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
                    earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
                    fx.add_thread(ID, main, name="selected")
                    packet = cleanup.plan("codex", fx.home, ID)
                    after_delete = {"active": False}

                    rpc_instance = Mock()

                    def fake_request(method, params):
                        if method == "thread/delete":
                            fx.delete_thread_row(ID)
                            main.unlink()
                            after_delete["active"] = True
                        return {}

                    rpc_instance.request.side_effect = fake_request
                    if step == "rpc_close":
                        rpc_instance.close.side_effect = PermissionError("close failed")

                    real_path_exists = cleanup._path_exists
                    real_claims = cleanup._codex_registered_claims
                    real_inv = cleanup._codex_history_inventory
                    real_table_rows = cleanup.table_rows
                    real_fs = cleanup.filesystem

                    patches = [patch.object(cleanup, "CodexRPC", return_value=rpc_instance)]
                    if step == "prune_orphan_queue_revision":
                        patches.append(patch.object(cleanup, "prune_orphan_queue_revision", side_effect=sqlite3.OperationalError("queue locked")))
                    elif step == "purge_recall_cache":
                        patches.append(patch.object(cleanup, "purge_recall_cache", side_effect=PermissionError("recall denied")))
                    elif step == "table_rows":
                        patches.append(patch.object(cleanup, "table_rows", side_effect=lambda h, t: (_ for _ in ()).throw(sqlite3.OperationalError("db locked")) if after_delete["active"] else real_table_rows(h, t)))
                    elif step == "residual_exists":
                        patches.append(patch.object(cleanup, "_path_exists", side_effect=lambda p: (_ for _ in ()).throw(PermissionError("lstat denied")) if after_delete["active"] and Path(p) == earlier else real_path_exists(p)))
                    elif step == "residual_claims":
                        patches.append(patch.object(cleanup, "_codex_registered_claims", side_effect=lambda h: (_ for _ in ()).throw(sqlite3.OperationalError("claims locked")) if after_delete["active"] else real_claims(h)))
                    elif step == "delete_exact":
                        fake_fs_obj = Mock()
                        fake_fs_obj.delete_exact.side_effect = PermissionError("delete denied")
                        patches.append(patch.object(cleanup, "filesystem", side_effect=lambda: fake_fs_obj if after_delete["active"] else real_fs()))
                    elif step == "final_scan":
                        patches.append(patch.object(cleanup, "_codex_history_inventory", side_effect=lambda h: (_ for _ in ()).throw(PermissionError("scan denied")) if after_delete["active"] else real_inv(h)))

                    from contextlib import ExitStack
                    with ExitStack() as stack:
                        for p in patches:
                            stack.enter_context(p)
                        result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})

                    self.assertTrue(result["application_delete_completed"])
                    self.assertFalse(result["complete"])
                    self.assertTrue(any(step in e["step"] for e in result["post_delete_errors"]), result["post_delete_errors"])
                    if step == "table_rows":
                        self.assertTrue(earlier.exists())

    def test_thread_delete_connection_closed_returns_unknown_outcome_without_cleanup(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            rpc_instance = Mock()
            rpc_instance.request.side_effect = cleanup.CleanupError("Codex app-server closed before returning a result")
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance), \
                 patch.object(cleanup, "prune_orphan_queue_revision") as q_mock, \
                 patch.object(cleanup, "purge_recall_cache") as r_mock:
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertIsNone(result["application_delete_completed"])
            self.assertFalse(result["complete"])
            self.assertTrue(any(e["step"] == "thread_delete" for e in result["post_delete_errors"]))
            q_mock.assert_not_called()
            r_mock.assert_not_called()

    def test_thread_delete_explicit_rejection_still_raises(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            rpc_instance = Mock()
            rpc_instance.request.side_effect = cleanup.CodexRPCRejectedError("Codex thread/delete rejected: active")
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                with self.assertRaises(cleanup.CodexRPCRejectedError):
                    cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            rpc_instance.close.assert_called_once()

    def test_main_prints_post_delete_report_and_exits_one(self):
        import io
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            plan_path = fx.root / "plan.json"
            plan_path.write_text(json.dumps(cleanup.plan("codex", fx.home, ID)), encoding="utf-8")
            plan_sha = cleanup.digest(plan_path)
            ev_path = fx.root / "activity.json"
            ev_path.write_text(json.dumps({"source": "codex_task_api", "thread_id": ID, "status": "idle", "plan_sha256": plan_sha}), encoding="utf-8")
            rpc_instance = Mock()
            rpc_instance.request.side_effect = cleanup.CleanupError("Codex app-server closed before returning a result")
            buf = io.StringIO()
            argv = [
                "invoke_thread_cleanup.py", "delete-codex",
                "--plan", str(plan_path), "--plan-sha256", plan_sha,
                "--activity-evidence", str(ev_path), "--codex-executable", "unused",
                "--confirm-thread-id", ID,
            ]
            with patch.object(sys, "argv", argv), \
                 patch.object(cleanup, "CodexRPC", return_value=rpc_instance), \
                 redirect_stdout(buf):
                code = cleanup.main()
            self.assertEqual(code, 1)
            payload = json.loads(buf.getvalue())
            self.assertFalse(payload["ok"])
            self.assertNotIn("failure_kind", payload)
            self.assertIsNone(payload["result"]["application_delete_completed"])

    def test_recall_helper_non_object_json_returns_incomplete_report(self):
        from types import SimpleNamespace
        for stdout_text in ("[]", "null"):
            with self.subTest(stdout=stdout_text):
                with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
                    fx = CodexRolloutFixture(value)
                    main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
                    fx.add_thread(ID, main, name="selected")
                    recall_db = fx.home / "cache/codex-thread-recall/index.sqlite"
                    recall_db.parent.mkdir(parents=True)
                    recall_db.write_bytes(b"")
                    wrapper = fx.home / "skills/codex-thread-recall/scripts/invoke_codex_thread_recall.py"
                    wrapper.parent.mkdir(parents=True)
                    wrapper.write_text("# stub\n", encoding="utf-8")
                    packet = cleanup.plan("codex", fx.home, ID)

                    rpc_instance = Mock()

                    def fake_request(method, params):
                        if method == "thread/delete":
                            fx.delete_thread_row(ID)
                            main.unlink()
                        return {}

                    rpc_instance.request.side_effect = fake_request
                    with patch.object(cleanup, "CodexRPC", return_value=rpc_instance), \
                         patch.object(cleanup.subprocess, "run", return_value=SimpleNamespace(stdout=stdout_text, stderr="", returncode=0)):
                        result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
                    self.assertTrue(result["application_delete_completed"])
                    self.assertFalse(result["complete"])
                    self.assertEqual(result["recall_cache"], {"ok": False, "failure_kind": "recall_purge_invalid_response"})

    def test_keyboard_interrupt_during_thread_delete_closes_rpc_once_and_propagates(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            rpc_instance = Mock()
            rpc_instance.request.side_effect = KeyboardInterrupt("ctrl-c")
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                with self.assertRaises(KeyboardInterrupt):
                    cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            rpc_instance.close.assert_called_once()

    def test_delete_exact_locked_outcome_keeps_complete_false_even_if_file_vanishes(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            after_delete = {"active": False}

            rpc_instance = Mock()

            def fake_request(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                    after_delete["active"] = True
                return {}

            rpc_instance.request.side_effect = fake_request
            real_fs = cleanup.filesystem
            fake_fs_obj = Mock()

            def locked_then_vanish(member):
                earlier.unlink()
                return ("locked", 0)

            fake_fs_obj.delete_exact.side_effect = locked_then_vanish
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance), \
                 patch.object(cleanup, "filesystem", side_effect=lambda: fake_fs_obj if after_delete["active"] else real_fs()):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertTrue(result["application_delete_completed"])
            self.assertEqual(result["file_residuals"], [])
            self.assertEqual(result["earlier_rollout_cleanup"], [{"path": str(earlier), "outcome": "locked", "deleted_bytes": 0}])
            self.assertFalse(result["complete"])

    def test_malformed_history_during_thread_delete_returns_incomplete_report_with_error(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)
            in_progress = fx.sessions / "in-progress-write.jsonl"

            rpc_instance = Mock()

            def fake_request(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                    in_progress.write_text("{truncated", encoding="utf-8")
                return {}

            rpc_instance.request.side_effect = fake_request
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertTrue(result["application_delete_completed"])
            self.assertFalse(result["complete"])
            self.assertIsNotNone(result["residual_scan_error"])
            self.assertIn("in-progress-write.jsonl", result["residual_scan_error"])
            self.assertTrue(in_progress.exists())
            self.assertEqual(in_progress.read_text(encoding="utf-8"), "{truncated")

    def test_unreadable_registrations_after_thread_delete_keeps_residual_and_marks_incomplete(self):
        with tempfile.TemporaryDirectory(dir="D:/Temp") as value:
            fx = CodexRolloutFixture(value)
            main = fx.write_meta(fx.sessions / f"rollout-main-{ID}.jsonl", ID)
            earlier = fx.write_meta(fx.archived / f"rollout-earlier-{ID}.jsonl", ID)
            fx.add_thread(ID, main, name="selected")
            packet = cleanup.plan("codex", fx.home, ID)

            rpc_instance = Mock()
            real_claims = cleanup._codex_registered_claims
            after_delete = {"active": False}

            def fake_request(method, params):
                if method == "thread/delete":
                    fx.delete_thread_row(ID)
                    main.unlink()
                    after_delete["active"] = True
                return {}

            def fail_claims_after_delete(home):
                if after_delete["active"]:
                    raise sqlite3.OperationalError("database is locked")
                return real_claims(home)

            rpc_instance.request.side_effect = fake_request
            with patch.object(cleanup, "CodexRPC", return_value=rpc_instance), \
                 patch.object(cleanup, "_codex_registered_claims", side_effect=fail_claims_after_delete):
                result = cleanup.delete_codex(packet, "unused", {"source": "codex_task_api", "thread_id": ID, "status": "idle"})
            self.assertTrue(result["application_delete_completed"])
            self.assertFalse(result["complete"])
            self.assertTrue(earlier.exists())
            self.assertIn(str(earlier), result["file_residuals"])
            self.assertEqual(result["earlier_rollout_cleanup"], [{"path": str(earlier), "outcome": "registration_unreadable", "deleted_bytes": 0}])
            self.assertIsNotNone(result["residual_scan_error"])


if __name__ == "__main__":
    unittest.main()
