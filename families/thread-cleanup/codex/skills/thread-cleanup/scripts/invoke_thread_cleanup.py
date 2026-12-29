"""Reviewed exact conversation deletion; Codex mutations use its app-server API."""

import argparse
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
from uuid import UUID


class CleanupError(RuntimeError):
    pass


class ActiveClaudeError(CleanupError):
    pass


class CodexRPCRejectedError(CleanupError):
    pass


_COMPLETE_DELETE_OUTCOMES = ("deleted", "already_missing")


def _record_step(errors, step, fn):
    try:
        return True, fn()
    except Exception as exc:
        errors.append({"step": step, "error": str(exc)})
        return False, None


def digest(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(part)
    return result.hexdigest()


def exact_id(value):
    if str(UUID(value)) != value:
        raise CleanupError("Use a complete canonical UUID, not a shortened ID or title")
    return value


def readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=0)


def filesystem():
    """Reuse the installed exact-handle deletion primitive, not a shell sweep."""
    active = Path(os.environ.get("LOCALAPPDATA", "")) / "Tools/transactional-cleanup/active.json"
    if not active.is_file():
        raise CleanupError("Installed transactional-cleanup filesystem runtime is required")
    source = Path(json.loads(active.read_text(encoding="utf-8"))["source"])
    if not (source / "agent_toolbelt_transactional_cleanup/filesystem.py").is_file():
        raise CleanupError("Installed exact-handle deletion runtime is incomplete")
    sys.path.insert(0, str(source))
    from agent_toolbelt_transactional_cleanup import filesystem as fs
    return fs


def _lstat_optional(path):
    try:
        return os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise CleanupError(f"Cannot inspect path metadata: {path}") from exc


def _path_exists(path):
    return _lstat_optional(path) is not None


def _scandir_entries(directory):
    try:
        with os.scandir(directory) as it:
            return list(it)
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError as exc:
        raise CleanupError(f"Cannot list directory: {directory}") from exc


def _walk_files_matching(root, predicate):
    if _lstat_optional(root) is None:
        return []
    found = []
    stack = [Path(root)]
    while stack:
        current = stack.pop()
        for entry in _scandir_entries(current):
            entry_path = Path(entry.path)
            st = _lstat_optional(entry_path)
            if st is None:
                continue
            if stat.S_ISDIR(st.st_mode) and not (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400):
                stack.append(entry_path)
            elif predicate(entry.name):
                found.append(entry_path)
    return found


def table_rows(home, thread_id):
    """Inventory targeted app data without printing bodies or altering databases."""
    result = []
    for database in ("state_5.sqlite", "thread_history_1.sqlite", "goals_1.sqlite", "queue_1.sqlite", "memories_1.sqlite"):
        path = Path(home) / database
        if not _path_exists(path):
            continue
        with closing(readonly(path)) as conn:
            conn.execute("BEGIN")
            for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
                quoted = '"' + table.replace('"', '""') + '"'
                columns = [r[1] for r in conn.execute(f"PRAGMA table_info({quoted})")]
                keys = [k for k in ("thread_id", "source_thread_id", "parent_thread_id", "child_thread_id") if k in columns]
                if table == "threads" and "id" in columns:
                    keys.append("id")
                if not keys:
                    continue
                where = " OR ".join(f'"{k}"=?' for k in keys)
                hashes = []
                for row in conn.execute(f"SELECT * FROM {quoted} WHERE {where}", [thread_id] * len(keys)):
                    raw = json.dumps(row, default=lambda v: {"hex": v.hex()}, sort_keys=True).encode()
                    hashes.append(hashlib.sha256(raw).hexdigest())
                result.append({"database": database, "table": table, "rows": len(hashes),
                               "rows_sha256": hashlib.sha256("".join(sorted(hashes)).encode()).hexdigest()})
    return result


def safe_file(path, home):
    path, home = Path(path).absolute(), Path(home).resolve()
    if not path.is_relative_to(home):
        raise CleanupError("Conversation path escaped its application home")
    for item in (path, *path.parents):
        if item == home:
            break
        if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & 0x400:
            raise CleanupError("Reparse/symlink conversation paths are not supported")
    stat = path.stat()
    return {"path": str(path), "bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns,
            "sha256": digest(path), **(filesystem().identity(path) if os.name == "nt" else {})}


def _is_history_filename(name):
    cf = name.casefold()
    return cf.endswith(".jsonl") or cf.endswith(".jsonl.zst")


def _normalize_win_path(path):
    raw = str(path)
    if raw[:8].casefold() == "\\\\?\\unc\\":
        return Path("\\\\" + raw[8:])
    if len(raw) >= 6 and raw.startswith("\\\\?\\") and raw[4].isalpha() and raw[5] == ":":
        return Path(raw[4:])
    return Path(path)


def _history_variants(path):
    p = _normalize_win_path(path)
    variants = [p]
    if p.name.casefold().endswith(".zst"):
        variants.append(p.with_name(p.name[:-4]))
    else:
        variants.append(p.with_name(p.name + ".zst"))
    return variants


def _canonical_uuid_ci(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = str(UUID(value))
    except ValueError:
        return None
    if parsed != value.casefold():
        return None
    return parsed


def _codex_registered_claims(home):
    claims = {}
    candidates = {}
    with closing(readonly(Path(home) / "state_5.sqlite")) as conn:
        for tid, path in conn.execute("SELECT id,rollout_path FROM threads"):
            for variant in _history_variants(path):
                key = os.path.normcase(os.path.abspath(variant))
                claims.setdefault(key, set()).add(tid)
                candidates.setdefault(key, variant)
    return claims, candidates


def _codex_history_inventory(home):
    claims, candidates = _codex_registered_claims(home)
    for name in ("sessions", "archived_sessions"):
        for path in _walk_files_matching(Path(home) / name, _is_history_filename):
            key = os.path.normcase(os.path.abspath(path))
            candidates.setdefault(key, path)
    entries = []
    for key, path in candidates.items():
        outcome, meta = _read_history_header(path)
        if outcome == "missing":
            continue
        entries.append({
            "key": key,
            "path": path,
            "claimed_by": claims.get(key, set()),
            "outcome": outcome,
            "meta": meta,
        })
    return entries


def codex_snapshot(home, thread_id):
    tid_cf = thread_id.casefold()
    with closing(readonly(Path(home) / "state_5.sqlite")) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM threads WHERE id=?", (thread_id,)).fetchone()
        if row is None:
            raise CleanupError("Codex thread not found")
        children = [r[0] for r in conn.execute("SELECT child_thread_id FROM thread_spawn_edges WHERE parent_thread_id=? ORDER BY child_thread_id", (thread_id,))]
    selected_files = []
    unchecked = []
    unresolved = []
    dependents = {}
    for entry in _codex_history_inventory(home):
        path = entry["path"]
        claimed_cf = {c.casefold(): c for c in entry["claimed_by"]}
        claimed_by_t = tid_cf in claimed_cf
        other_claims = sorted(c for cf, c in claimed_cf.items() if cf != tid_cf)
        if entry["outcome"] == "unchecked":
            if claimed_by_t and other_claims:
                raise CleanupError(f"Rollout {path} is also claimed by thread(s): {', '.join(other_claims)}")
            unchecked.append(str(path))
            continue
        meta = entry["meta"]
        header_id = meta["id"]
        header_is_t = header_id == tid_cf
        if claimed_by_t and not header_is_t:
            raise CleanupError(f"Rollout {path} claimed by {thread_id} has conflicting header id {header_id}")
        if (header_is_t or claimed_by_t) and other_claims:
            raise CleanupError(f"Rollout {path} is also claimed by thread(s): {', '.join(other_claims)}")
        if header_is_t:
            if claimed_by_t or tid_cf in path.name.casefold():
                selected_files.append(path)
            else:
                unresolved.append(str(path))
            continue
        if meta["forked_from_id"] == tid_cf and header_id not in dependents:
            dependents[header_id] = {
                "thread_id": header_id,
                "source_thread_id": thread_id,
                "fork_boundary": meta["fork_boundary"],
            }
    return {"id": thread_id, "name": row["name"] if "name" in row.keys() else row["title"],
            "archived": bool(row["archived"]), "children": children,
            "fork_dependents": sorted(dependents.values(), key=lambda r: r["thread_id"]),
            "unchecked_histories": sorted(set(unchecked)),
            "unresolved_histories": sorted(set(unresolved)),
            "files": [safe_file(p, home) for p in sorted(selected_files) if _path_exists(p)],
            "database_rows": table_rows(home, thread_id)}


MAX_FORK_HEADER_BYTES = 16 * 1024 * 1024


def _read_history_header(path):
    p = Path(path)
    st = _lstat_optional(p)
    if st is None:
        return ("missing", None)
    try:
        from compression import zstd as _zstd
    except ImportError:
        _zstd = None
    is_zst = p.suffix.casefold() == ".zst"
    if is_zst and _zstd is None:
        return ("unchecked", None)
    read_errors = (OSError, EOFError, _zstd.ZstdError) if _zstd is not None else (OSError, EOFError)
    try:
        opener = _zstd.open if is_zst else Path.open
        with opener(p, "rb") as stream:
            raw = stream.readline(MAX_FORK_HEADER_BYTES + 1)
    except (FileNotFoundError, NotADirectoryError):
        return ("missing", None)
    except read_errors as exc:
        raise CleanupError(f"Unreadable rollout history: {p}") from exc
    if len(raw) > MAX_FORK_HEADER_BYTES:
        raise CleanupError(f"Rollout header exceeds size limit: {p}")
    if len(raw) == 0:
        raise CleanupError(f"Unreadable empty rollout header: {p}")
    try:
        header = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise CleanupError(f"Unreadable rollout header: {p}") from exc
    if not isinstance(header, dict) or header.get("type") != "session_meta":
        raise CleanupError(f"Unreadable rollout header: {p}")
    payload = header.get("payload")
    if not isinstance(payload, dict):
        raise CleanupError(f"Unreadable rollout header: {p}")
    payload_id = _canonical_uuid_ci(payload.get("id"))
    if payload_id is None:
        raise CleanupError(f"Invalid payload.id in rollout header: {p}")
    raw_parent = payload.get("forked_from_id")
    if raw_parent is None:
        forked_from_id = None
    else:
        forked_from_id = _canonical_uuid_ci(raw_parent)
        if forked_from_id is None:
            raise CleanupError(f"Invalid forked_from_id in rollout header: {p}")
    return ("header", {
        "id": payload_id,
        "forked_from_id": forked_from_id,
        "fork_boundary": payload.get("forked_from_ordinal_exclusive"),
    })


def fork_dependents(home, thread_id, unchecked=None):
    tid_cf = thread_id.casefold()
    dependents = {}
    for entry in _codex_history_inventory(home):
        if entry["outcome"] == "unchecked":
            if unchecked is not None:
                unchecked.append(str(entry["path"]))
            continue
        meta = entry["meta"]
        dep_id = meta["id"]
        if dep_id == tid_cf:
            continue
        if meta["forked_from_id"] == tid_cf and dep_id not in dependents:
            dependents[dep_id] = {
                "thread_id": dep_id,
                "source_thread_id": thread_id,
                "fork_boundary": meta["fork_boundary"],
            }
    return sorted(dependents.values(), key=lambda r: r["thread_id"])


def claude_snapshot(home, thread_id):
    home = Path(home)
    projects = []
    for entry in _scandir_entries(home / "projects"):
        candidate = Path(entry.path) / f"{thread_id}.jsonl"
        st = _lstat_optional(candidate)
        if st is not None:
            projects.append(candidate)
    if len(projects) != 1:
        raise CleanupError("Claude session must resolve to one exact project history")
    main = projects[0]
    paths = {main}
    owned_roots = [main.with_suffix(""), home / "file-history" / thread_id,
                   home / "session-env" / thread_id, home / "tasks" / thread_id]
    directories = []
    for root in owned_roots:
        root_st = _lstat_optional(root)
        if root_st is None:
            continue
        if stat.S_ISLNK(root_st.st_mode) or getattr(root_st, "st_file_attributes", 0) & 0x400:
            raise CleanupError("Linked session directory is not supported")
        if stat.S_ISDIR(root_st.st_mode):
            directories.append({"path": str(root), **filesystem().identity(root)})
            stack = [root]
            while stack:
                current = stack.pop()
                for entry in _scandir_entries(current):
                    entry_path = Path(entry.path)
                    est = _lstat_optional(entry_path)
                    if est is None:
                        continue
                    if stat.S_ISLNK(est.st_mode) or getattr(est, "st_file_attributes", 0) & 0x400:
                        raise CleanupError("Linked session directory is not supported")
                    if stat.S_ISDIR(est.st_mode):
                        directories.append({"path": str(entry_path), **filesystem().identity(entry_path)})
                        stack.append(entry_path)
                    else:
                        paths.add(entry_path)
    for p in (home / "debug" / f"{thread_id}.txt", home / f"security_warnings_state_{thread_id}.json"):
        st = _lstat_optional(p)
        if st is not None and not stat.S_ISDIR(st.st_mode):
            paths.add(p)
    return {"id": thread_id, "files": [safe_file(p, home) for p in sorted(paths)],
            "directories": sorted(directories, key=lambda p: p["path"]),
            "database_rows": [], "shared_indexes": [str(home / "history.jsonl"), str(main.parent / "sessions-index.json")]}


def windows_processes():
    """Fresh native PID/name census; read command lines only for Claude launchers."""
    try:
        import psutil
    except ImportError as exc:
        raise CleanupError("Native Windows activity checks require the bundle's pinned psutil requirement") from exc
    processes = {pid: {"ProcessId": pid} for pid in psutil.pids()}
    psutil.process_iter.cache_clear()
    for process in psutil.process_iter(["pid", "name"]):
        try:
            name = (process.info.get("name") or "").casefold()
            if name not in ("claude.exe", "node.exe"):
                continue
            processes[process.pid] = {"ProcessId": process.pid, "Name": name,
                                      "CommandLine": " ".join(process.cmdline())}
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied as exc:
            raise CleanupError("A Claude/Node process cannot be inspected; preserve selected histories") from exc
    return list(processes.values())


def _session_file_pid(path):
    stem = path.stem
    if stem.isascii() and stem.isdigit():
        pid = int(stem)
        if pid > 0:
            return pid
    return None


def _json_pid(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        pid = int(value)
        return pid if pid > 0 else None
    return None


def _canonical_uuid(value):
    if not isinstance(value, str):
        return None
    try:
        return exact_id(value)
    except (CleanupError, ValueError):
        return None


def live_claude_ids(home):
    ids = set()
    if os.name != "nt":
        raise CleanupError("Live Claude registration verification is Windows-only")
    # Process identity matters; no elapsed-age or missing-registration inference.
    before_processes = windows_processes()
    observed = []
    for entry in _scandir_entries(Path(home) / "sessions"):
        if not entry.name.casefold().endswith(".json"):
            continue
        path = Path(entry.path)
        try:
            text = path.read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            continue
        except UnicodeDecodeError:
            record = None
        except OSError as exc:
            raise CleanupError(f"Unreadable live Claude session registration: {path}") from exc
        else:
            try:
                record = json.loads(text)
            except ValueError:
                record = None
        observed.append((path, record))
    after_processes = windows_processes()
    all_processes = before_processes + after_processes
    by_pid = {r["ProcessId"] for r in all_processes}
    for path, record in observed:
        stem_pid = _session_file_pid(path)
        inner_pid = _json_pid(record.get("pid")) if isinstance(record, dict) else None
        session_id = _canonical_uuid(record.get("sessionId")) if isinstance(record, dict) else None
        valid_record = inner_pid is not None and session_id is not None
        candidate_pids = {p for p in (stem_pid, inner_pid) if p is not None}
        any_running = any(p in by_pid for p in candidate_pids)
        if not valid_record:
            if stem_pid is None or any_running:
                raise CleanupError(f"Unreadable live Claude session registration: {path}")
            continue
        if stem_pid is not None and stem_pid in by_pid and inner_pid != stem_pid:
            raise CleanupError(f"Contradictory live Claude session registration: {path}")
        if inner_pid in by_pid:
            ids.add(session_id)
    # Explicit command references catch forks that still read an older history.
    for process in all_processes:
        command = process.get("CommandLine")
        name = (process.get("Name") or "").casefold()
        is_claude = name == "claude.exe" or (name == "node.exe" and command and "@anthropic-ai" in command.casefold() and "claude-code" in command.casefold())
        if is_claude and command:
            ids.update(re.findall(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", command))
    return sorted(value for value in ids if value)


class CodexRPC:
    def __init__(self, executable, home):
        env = os.environ.copy()
        env["CODEX_HOME"] = str(Path(home).resolve())
        self.process = subprocess.Popen([str(executable), "app-server", "--listen", "stdio://"],
                                        env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        self.counter = 0
        try:
            self.request("initialize", {"clientInfo": {"name": "thread_cleanup", "version": "0.1.0"},
                                        "capabilities": {"experimentalApi": True, "explicitGatewayOauth": True}})
            self.process.stdin.write(json.dumps({"method": "initialized"}) + "\n")
            self.process.stdin.flush()
        except BaseException:
            self.close()
            raise

    def request(self, method, params):
        self.counter += 1
        self.process.stdin.write(json.dumps({"id": self.counter, "method": method, "params": params}) + "\n")
        self.process.stdin.flush()
        for line in self.process.stdout:
            packet = json.loads(line)
            if packet.get("id") == self.counter and ("result" in packet or "error" in packet):
                if "error" in packet:
                    raise CodexRPCRejectedError(f"Codex {method} rejected: {packet['error'].get('message', 'RPC error')}")
                return packet["result"]
            if "id" in packet and "method" in packet:
                raise CleanupError("Unexpected app-server approval/request; no implicit approval is permitted")
        raise CleanupError("Codex app-server closed before returning a result")

    def close(self):
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.wait()


def plan(system, home, thread_id, protected=()):
    exact_id(thread_id)
    if thread_id in set(protected) | {os.environ.get("CODEX_THREAD_ID"), os.environ.get("CLAUDE_SESSION_ID")}:
        raise CleanupError("This session is protected/current")
    snapshot = codex_snapshot(home, thread_id) if system == "codex" else claude_snapshot(home, thread_id)
    return {"schema": "thread_cleanup.plan.v1", "system": system, "home": str(Path(home).resolve()),
            "protected_ids": sorted(protected), "snapshot": snapshot,
            "permanent_deletion": True, "authority_required": "explicit exact conversation retirement"}


def _codex_post_delete(home, tid, packet, post_delete_errors):
    ok_queue, orphan_revisions = _record_step(
        post_delete_errors, "prune_orphan_queue_revision", lambda: prune_orphan_queue_revision(home, tid)
    )
    orphan_revisions = orphan_revisions if ok_queue else 0
    ok_recall, recall_cache = _record_step(
        post_delete_errors, "purge_recall_cache", lambda: purge_recall_cache(home, tid)
    )
    if not ok_recall:
        recall_cache = {"ok": False, "failure_kind": "recall_purge_exception"}
    elif not isinstance(recall_cache, dict):
        post_delete_errors.append({"step": "purge_recall_cache", "error": "Recall purge returned non-object"})
        recall_cache = {"ok": False, "failure_kind": "recall_purge_invalid_response"}
    ok_rows, all_rows = _record_step(post_delete_errors, "table_rows", lambda: table_rows(home, tid))
    if ok_rows and not isinstance(all_rows, list):
        post_delete_errors.append({"step": "table_rows", "error": "Row inventory returned non-list"})
        ok_rows = False
    rows = [r for r in all_rows if isinstance(r, dict) and r.get("rows")] if ok_rows else []
    rollout_cleanup = []
    if ok_rows and not rows:
        ok_fs, fs = _record_step(post_delete_errors, "filesystem", filesystem)
        if ok_fs:
            for member in packet["snapshot"]["files"]:
                ok_exists, exists = _record_step(
                    post_delete_errors,
                    f"residual_exists:{member['path']}",
                    lambda m=member: _path_exists(Path(m["path"])),
                )
                if not ok_exists:
                    rollout_cleanup.append({"path": member["path"], "outcome": "metadata_unreadable", "deleted_bytes": 0})
                    continue
                if not exists:
                    continue
                ok_claims, claims_pair = _record_step(
                    post_delete_errors,
                    f"residual_claims:{member['path']}",
                    lambda: _codex_registered_claims(home),
                )
                if not ok_claims or not (isinstance(claims_pair, tuple) and len(claims_pair) == 2 and isinstance(claims_pair[0], dict)):
                    if ok_claims:
                        post_delete_errors.append({"step": f"residual_claims:{member['path']}", "error": "Invalid claims result"})
                    rollout_cleanup.append({"path": member["path"], "outcome": "registration_unreadable", "deleted_bytes": 0})
                    continue
                claims, _ = claims_pair
                key = os.path.normcase(os.path.abspath(_normalize_win_path(member["path"])))
                if claims.get(key):
                    rollout_cleanup.append({"path": member["path"], "outcome": "claimed_by_another_thread", "deleted_bytes": 0})
                    continue

                def _delete_member(m=member):
                    target = Path(m["path"]).absolute()
                    if not any(target.is_relative_to(home / root) for root in ("sessions", "archived_sessions")):
                        raise CleanupError("Reviewed residual is outside exact rollout roots")
                    outcome, reclaimed = fs.delete_exact(m | {"content_sha256": m["sha256"]})
                    return outcome, reclaimed

                ok_del, del_res = _record_step(post_delete_errors, f"delete_exact:{member['path']}", _delete_member)
                if not ok_del:
                    rollout_cleanup.append({"path": member["path"], "outcome": "delete_failed", "deleted_bytes": 0})
                    continue
                outcome, reclaimed = del_res
                rollout_cleanup.append({"path": member["path"], "outcome": outcome, "deleted_bytes": reclaimed})
    residual_set = set()
    for f in packet["snapshot"]["files"]:
        ok_f, f_exists = _record_step(
            post_delete_errors, f"final_exists:{f['path']}", lambda p=f["path"]: _path_exists(Path(p))
        )
        if not ok_f or f_exists:
            residual_set.add(f["path"])
    unchecked_residuals = set()
    tid_cf = tid.casefold()
    residual_scan_error = None
    try:
        for entry in _codex_history_inventory(home):
            if entry["outcome"] == "unchecked":
                unchecked_residuals.add(str(entry["path"]))
            elif entry["outcome"] == "header" and entry["meta"]["id"] == tid_cf:
                residual_set.add(str(entry["path"]))
    except Exception as exc:
        residual_scan_error = str(exc)
        post_delete_errors.append({"step": "final_scan", "error": str(exc)})
    residual_files = sorted(residual_set)
    unchecked_list = sorted(unchecked_residuals)
    return {"thread_id": tid, "application_delete_completed": True, "database_residuals": rows,
            "file_residuals": residual_files, "unchecked_residuals": unchecked_list,
            "residual_scan_error": residual_scan_error, "post_delete_errors": post_delete_errors,
            "complete": (
                not post_delete_errors
                and residual_scan_error is None
                and not rows
                and not residual_files
                and not unchecked_list
                and recall_cache.get("ok", False)
                and all(r["outcome"] in _COMPLETE_DELETE_OUTCOMES for r in rollout_cleanup)
            ),
            "recall_cache": recall_cache,
            "earlier_rollout_cleanup": rollout_cleanup,
            "database_compacted": False, "application_history_sql_mutated": False,
            "orphan_queue_revision_rows_deleted": orphan_revisions,
            "direct_sql_mutation": bool(orphan_revisions)}


def delete_codex(packet, executable, activity):
    if packet.get("schema") != "thread_cleanup.plan.v1" or packet["system"] != "codex":
        raise CleanupError("Expected a reviewed Codex deletion plan")
    tid, home = packet["snapshot"]["id"], Path(packet["home"])
    exact_id(tid)
    if tid in set(packet["protected_ids"]) | {os.environ.get("CODEX_THREAD_ID")}:
        raise CleanupError("Protected/current thread")
    if activity.get("thread_id") != tid or activity.get("source") != "codex_task_api" or activity.get("status") not in ("idle", "notLoaded", "completed", "failed", "cancelled", "closed"):
        raise CleanupError("Fresh owning-app inactive status evidence is required")
    if packet["snapshot"]["children"]:
        raise CleanupError("Delete verified inactive children first, then review this parent again")
    if packet["snapshot"].get("fork_dependents"):
        raise CleanupError("Surviving forks still reference this history: " + ", ".join(r["thread_id"] for r in packet["snapshot"]["fork_dependents"]))
    if packet["snapshot"].get("unchecked_histories"):
        raise CleanupError(
            "Compressed histories could not be checked for fork dependents (Python 3.14 or later is required): "
            + ", ".join(packet["snapshot"]["unchecked_histories"])
        )
    if packet["snapshot"].get("unresolved_histories"):
        raise CleanupError(
            "Unresolved histories naming this thread require review: "
            + ", ".join(packet["snapshot"]["unresolved_histories"])
        )
    rpc = CodexRPC(executable, home)
    rpc_closed = False
    delete_sent = False
    post_delete_errors = []
    try:
        if packet["snapshot"] != codex_snapshot(home, tid):
            raise CleanupError("Selected history changed after review; inspect a new plan")
        delete_sent = True
        rpc.request("thread/delete", {"threadId": tid})
    except CodexRPCRejectedError:
        raise
    except Exception as exc:
        if not delete_sent:
            raise
        post_delete_errors.append({"step": "thread_delete", "error": str(exc)})
        rpc_closed = True
        _record_step(post_delete_errors, "rpc_close", rpc.close)
        return {"thread_id": tid, "application_delete_completed": None, "database_residuals": [],
                "file_residuals": [], "unchecked_residuals": [], "residual_scan_error": None,
                "post_delete_errors": post_delete_errors, "complete": False, "recall_cache": None,
                "earlier_rollout_cleanup": [], "database_compacted": False,
                "application_history_sql_mutated": False, "orphan_queue_revision_rows_deleted": 0,
                "direct_sql_mutation": False}
    else:
        rpc_closed = True
        _record_step(post_delete_errors, "rpc_close", rpc.close)
    finally:
        if not rpc_closed:
            rpc.close()
    return _codex_post_delete(home, tid, packet, post_delete_errors)


def purge_recall_cache(home, tid):
    if not _path_exists(Path(home) / "cache/codex-thread-recall/index.sqlite"):
        return {"ok": True, "cache_exists": False}
    wrapper = Path(home) / "skills/codex-thread-recall/scripts/invoke_codex_thread_recall.py"
    if not wrapper.is_file():
        return {"ok": False, "failure_kind": "installed_recall_helper_missing"}
    result = subprocess.run([sys.executable, "-B", str(wrapper), "--codex-home", str(home),
                             "--thread-id", tid, "purge-thread-cache", "--confirm-thread-id", tid],
                            capture_output=True, text=True, encoding="utf-8")
    try:
        output = json.loads(result.stdout)
    except ValueError:
        return {"ok": False, "failure_kind": "recall_purge_invalid_response"}
    if not isinstance(output, dict):
        return {"ok": False, "failure_kind": "recall_purge_invalid_response"}
    return output


def prune_orphan_queue_revision(home, tid):
    """Known app deletion omission: remove only content-free orphan queue revisions."""
    path = Path(home) / "queue_1.sqlite"
    if not _path_exists(path):
        return 0
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True, timeout=0)) as queue:
        queue.execute("BEGIN IMMEDIATE")
        columns = [(r[1], r[2]) for r in queue.execute("PRAGMA table_info(queued_thread_revisions)")]
        if columns != [("revision", "INTEGER"), ("thread_id", "TEXT")]:
            raise CleanupError("Unknown queue revision schema; no orphan SQL cleanup performed")
        with closing(readonly(Path(home) / "state_5.sqlite")) as state:
            if state.execute("SELECT 1 FROM threads WHERE id=?", (tid,)).fetchone():
                raise CleanupError("Thread still exists; orphan revision removal is forbidden")
        if queue.execute("SELECT 1 FROM queued_items WHERE thread_id=?", (tid,)).fetchone():
            raise CleanupError("Queued content remains; no orphan revision removal is allowed")
        count = queue.execute("DELETE FROM queued_thread_revisions WHERE thread_id=?", (tid,)).rowcount
        queue.commit()
        return count


def prune_index(path, tid):
    """Exclude concurrent appenders while editing only matching session rows."""
    if not _path_exists(path):
        return 0
    import ctypes
    import msvcrt
    fs = filesystem()
    fs.check_chain(path)
    opened = fs.kernel.CreateFileW(str(path), 0xC0000000, 0, None, 3, 0x00200000, None)
    if opened == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    # fd owns the handle after successful transfer.
    fd = msvcrt.open_osfhandle(opened, os.O_RDWR | os.O_BINARY)
    with os.fdopen(fd, "r+b") as stream:
        original = stream.read()
        if path.name == "history.jsonl":
            lines = original.splitlines(keepends=True)
            records = [json.loads(line) for line in lines if line.strip()]
            if len(records) != len(lines):
                raise CleanupError("Unexpected blank/shared history format; index preserved")
            kept = [line for line, record in zip(lines, records) if record.get("sessionId") != tid]
            updated = b"".join(kept)
            removed = len(lines) - len(kept)
        else:
            data = json.loads(original)
            if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
                raise CleanupError("Unsupported Claude session-index format; preserved")
            old = data["entries"]
            data["entries"] = [r for r in old if r.get("sessionId") != tid]
            removed = len(old) - len(data["entries"])
            updated = (json.dumps(data, indent=2) + "\n").encode()
        if removed:
            try:
                stream.seek(0)
                stream.write(updated)
                stream.truncate()
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.seek(0)
                stream.write(original)
                stream.truncate()
                stream.flush()
                os.fsync(stream.fileno())
                raise
        return removed


def delete_claude(packet, resume=False):
    if packet.get("schema") != "thread_cleanup.plan.v1" or packet["system"] != "claude":
        raise CleanupError("Expected a reviewed Claude deletion plan")
    tid, home = packet["snapshot"]["id"], Path(packet["home"])
    if tid in set(packet["protected_ids"]) | {os.environ.get("CLAUDE_SESSION_ID")}:
        raise CleanupError("Protected/current Claude session")
    if tid in live_claude_ids(home):
        raise ActiveClaudeError("Claude session has a live registration or command reference")
    if not resume and packet["snapshot"] != claude_snapshot(home, tid):
        raise CleanupError("Session artifacts changed after review; create a new plan")
    if resume:
        mains = [Path(r["path"]) for r in packet["snapshot"]["files"] if Path(r["path"]).name == tid + ".jsonl" and Path(r["path"]).parent.parent == home / "projects"]
        if len(mains) != 1:
            raise CleanupError("Original plan does not bind an exact Claude project session")
        roots = (mains[0].with_suffix(""), home / "file-history" / tid, home / "session-env" / tid, home / "tasks" / tid)
        exact = (mains[0], home / "debug" / (tid + ".txt"), home / ("security_warnings_state_" + tid + ".json"))
        for member in packet["snapshot"]["files"] + packet["snapshot"]["directories"]:
            path = Path(member["path"])
            if path not in exact and not any(path == root or path.is_relative_to(root) for root in roots):
                raise CleanupError("Resume plan includes an out-of-scope artifact")
    fs = filesystem()
    if tid in live_claude_ids(home):
        raise ActiveClaudeError("Claude session has a live registration or command reference")
    post_delete_errors = []
    indexes = []
    any_index_changed = False
    index_failed = False
    # Prune indexes first: a sharing violation before any index change raises with histories intact.
    for path in packet["snapshot"]["shared_indexes"]:
        try:
            removed = prune_index(Path(path), tid)
        except Exception as exc:
            if not any_index_changed:
                raise
            post_delete_errors.append({"step": f"prune_index:{path}", "error": str(exc)})
            index_failed = True
            break
        indexes.append({"path": path, "removed_entries": removed})
        if removed:
            any_index_changed = True
    results = []
    if not index_failed:
        for member in packet["snapshot"]["files"]:
            ok, res = _record_step(
                post_delete_errors,
                f"delete_file:{member['path']}",
                lambda m=member: fs.delete_exact(m | {"content_sha256": m["sha256"],
                                                      "allow_hardlinks": m.get("links", 1) > 1}),
            )
            if ok:
                outcome, reclaimed = res
                results.append({"path": member["path"], "outcome": outcome, "deleted_bytes": reclaimed})
            else:
                results.append({"path": member["path"], "outcome": "error", "deleted_bytes": 0})
        for member in sorted(packet["snapshot"]["directories"], key=lambda r: len(r["path"]), reverse=True):
            ok, res = _record_step(
                post_delete_errors,
                f"delete_dir:{member['path']}",
                lambda m=member: fs.delete_exact(m),
            )
            if ok:
                outcome, reclaimed = res
                results.append({"path": member["path"], "outcome": outcome, "deleted_bytes": reclaimed})
            else:
                results.append({"path": member["path"], "outcome": "error", "deleted_bytes": 0})
    complete = (
        not index_failed
        and not post_delete_errors
        and all(r["outcome"] in _COMPLETE_DELETE_OUTCOMES for r in results)
    )
    return {"thread_id": tid, "complete": complete, "members": results, "indexes": indexes,
            "post_delete_errors": post_delete_errors, "direct_sql_mutation": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("plan")
    inspect.add_argument("--system", choices=("codex", "claude"), required=True)
    inspect.add_argument("--home", required=True)
    inspect.add_argument("--thread-id", required=True)
    inspect.add_argument("--protect-id", action="append", default=[])
    inspect.add_argument("--output", required=True)
    apply = commands.add_parser("delete-codex")
    apply.add_argument("--plan", required=True)
    apply.add_argument("--plan-sha256", required=True)
    apply.add_argument("--activity-evidence", required=True)
    apply.add_argument("--codex-executable", required=True)
    apply.add_argument("--confirm-thread-id", required=True)
    claude = commands.add_parser("delete-claude")
    claude.add_argument("--plan", required=True)
    claude.add_argument("--plan-sha256", required=True)
    claude.add_argument("--confirm-thread-id", required=True)
    claude.add_argument("--resume", action="store_true", help="Retry only original reviewed residual names; new files survive")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            result = plan(args.system, args.home, args.thread_id, args.protect_id)
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            with output.open("x", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2)
            result = {"plan": str(output), "plan_sha256": digest(output), "thread_id": args.thread_id,
                      "files": len(result["snapshot"]["files"]), "children": result["snapshot"].get("children", [])}
        else:
            if digest(args.plan) != args.plan_sha256:
                raise CleanupError("Reviewed plan digest mismatch")
            packet = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            if packet["snapshot"]["id"] != args.confirm_thread_id:
                raise CleanupError("Exact confirmation ID mismatch")
            if args.command == "delete-codex":
                evidence = json.loads(Path(args.activity_evidence).read_text(encoding="utf-8"))
                if evidence.get("plan_sha256") != args.plan_sha256:
                    raise CleanupError("Activity evidence is not bound to this reviewed plan")
                result = delete_codex(packet, args.codex_executable, evidence)
            else:
                result = delete_claude(packet, resume=args.resume)
        print(json.dumps({"ok": result.get("complete", True), "result": result}, indent=2))
        return 0 if result.get("complete", True) else 1
    except (CleanupError, ValueError, KeyError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
        print(json.dumps({"ok": False, "failure_kind": "thread_cleanup_blocked", "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
