from __future__ import annotations

from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import ctypes
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sqlite3
import stat
import subprocess

from . import filesystem as fs
from . import retirement
from . import legacy
from . import git_markers
from . import worktrees

POLICY = '2'
KINDS = ('temporary', 'compiler-output', 'package-cache', 'browser-artifact',
         'media-intermediate', 'test-output', 'generated-report', 'explicit-generated-output',
         'disposable-repository', 'retired-repository', 'generated-git-marker',
         'generated-dependency-repository')
GENERATED = {'__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache'}
RETRY = {'locked', 'failed', 'not_empty'}
# Rows a partially applied ticket never needs again. Members carrying signed
# worktree/retirement proofs, or belonging to a linked worktree, are kept.
RESOLVED_ROWS = '''transaction_id=? AND (result='deleted' OR decision='excluded')
    AND json_extract(item_json,'$.worktree_proof') IS NULL
    AND json_extract(item_json,'$.retirement_proof') IS NULL
    AND json_extract(item_json,'$.worktree_root') IS NULL'''
BATCH_SIZE = 256
BASELINE_SKIPPED = 'skipped_regenerated_only'
CLAIM_VERSION = 1


def now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def host():
    return digest([socket.gethostname(), os.environ.get('USERDOMAIN'), str(Path.home())])


def path_key(path: str | Path):
    return os.path.normcase(str(path)).casefold()


class CleanupError(Exception):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind


class Engine:
    def __init__(self, state: Path | str | None = None):
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / '.local/share'))
        self.root = fs.canonical(state or base / 'Tools/transactional-cleanup/state')
        fs.check_chain(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.key_path = self.root / 'key'
        try:
            with self.key_path.open('xb') as stream:
                stream.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
        self.key = self.key_path.read_bytes()
        if len(self.key) != 32:
            raise CleanupError('invalid_state', 'Invalid helper state key')
        self.db_path = self.root / 'state.sqlite3'
        self.repo_cache = {}
        self.repo_roots = {}
        self.serving_bare = set()
        self.historyless_cache = {}
        self.historyless_roots = []
        self._protected = None
        self._initialize()

    def connect(self):
        # WAL permits concurrent readers and short writers from disjoint cleanup jobs.
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        connection.execute('PRAGMA secure_delete=ON')
        return connection

    def _initialize(self):
        first = not self.db_path.exists()
        connection = sqlite3.connect(self.db_path, timeout=0)
        try:
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('PRAGMA synchronous=FULL')
            connection.execute('PRAGMA secure_delete=ON')
            if first:
                connection.execute('PRAGMA auto_vacuum=FULL')
                connection.execute('VACUUM')
            connection.executescript('''
                CREATE TABLE IF NOT EXISTS transactions (
                    transaction_id TEXT PRIMARY KEY, host TEXT NOT NULL, policy TEXT NOT NULL,
                    workspace TEXT NOT NULL, created_at TEXT NOT NULL, state TEXT NOT NULL,
                    roots_json TEXT NOT NULL, scan_mode TEXT NOT NULL, free_space_json TEXT NOT NULL,
                    discovery_json TEXT NOT NULL, manifest_created_at TEXT, manifest_sha256 TEXT,
                    ticket_id TEXT, candidate_count INTEGER NOT NULL DEFAULT 0,
                    candidate_bytes INTEGER NOT NULL DEFAULT 0, excluded_count INTEGER NOT NULL DEFAULT 0,
                    deleted_bytes INTEGER NOT NULL DEFAULT 0, result_counts_json TEXT NOT NULL DEFAULT '{}',
                    detail_retained INTEGER NOT NULL DEFAULT 1, completed_at TEXT,
                    active_operation TEXT, progress_phase TEXT, progress_processed INTEGER NOT NULL DEFAULT 0,
                    progress_total INTEGER, progress_bytes INTEGER NOT NULL DEFAULT 0,
                    progress_updated_at TEXT, owner_pid INTEGER
                );
                CREATE TABLE IF NOT EXISTS roots (
                    transaction_id TEXT NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL, path TEXT NOT NULL, path_key TEXT NOT NULL,
                    PRIMARY KEY (transaction_id, ordinal), UNIQUE (transaction_id, path_key)
                );
                CREATE TABLE IF NOT EXISTS registrations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transaction_id TEXT NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
                    path TEXT NOT NULL, path_key TEXT NOT NULL, kind TEXT NOT NULL,
                    evidence TEXT NOT NULL, regenerated INTEGER NOT NULL,
                    allow_hardlinks INTEGER NOT NULL DEFAULT 0,
                    allow_leaf_reparse INTEGER NOT NULL DEFAULT 0,
                    allow_disposable_repository INTEGER NOT NULL DEFAULT 0,
                    repository_identity TEXT,
                    allow_historyless_git INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS registrations_lookup ON registrations(transaction_id, path_key);
                CREATE TABLE IF NOT EXISTS baseline (
                    transaction_id TEXT NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
                    path_key TEXT NOT NULL, path TEXT NOT NULL, item_json TEXT NOT NULL,
                    PRIMARY KEY (transaction_id, path_key)
                );
                CREATE TABLE IF NOT EXISTS manifest (
                    transaction_id TEXT NOT NULL REFERENCES transactions(transaction_id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL, path_key TEXT NOT NULL, path TEXT NOT NULL,
                    item_json TEXT NOT NULL, decision TEXT NOT NULL, size INTEGER NOT NULL,
                    directory INTEGER NOT NULL, row_sha256 TEXT NOT NULL, row_mac TEXT NOT NULL,
                    result TEXT, deleted_bytes INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (transaction_id, ordinal), UNIQUE (transaction_id, path_key)
                );
                CREATE INDEX IF NOT EXISTS manifest_candidates
                    ON manifest(transaction_id, decision, result, directory, path);
                CREATE INDEX IF NOT EXISTS manifest_apply_order
                    ON manifest(transaction_id, decision, directory, -LENGTH(path), path);
                CREATE TABLE IF NOT EXISTS tickets (
                    ticket_id TEXT PRIMARY KEY,
                    transaction_id TEXT NOT NULL UNIQUE REFERENCES transactions(transaction_id) ON DELETE CASCADE,
                    host TEXT NOT NULL, policy TEXT NOT NULL, manifest_sha256 TEXT NOT NULL,
                    candidate_count INTEGER NOT NULL, state TEXT NOT NULL, issued_at TEXT NOT NULL,
                    deleted_bytes INTEGER NOT NULL DEFAULT 0, completed_at TEXT, ticket_mac TEXT NOT NULL
                );
            ''')
            registration_columns = {row[1] for row in connection.execute('PRAGMA table_info(registrations)')}
            if 'allow_disposable_repository' not in registration_columns:
                connection.execute('''ALTER TABLE registrations
                    ADD COLUMN allow_disposable_repository INTEGER NOT NULL DEFAULT 0''')
            if 'allow_historyless_git' not in registration_columns:
                connection.execute('''ALTER TABLE registrations
                    ADD COLUMN allow_historyless_git INTEGER NOT NULL DEFAULT 0''')
            if 'repository_identity' not in registration_columns:
                connection.execute('ALTER TABLE registrations ADD COLUMN repository_identity TEXT')
            if 'retirement_json' not in registration_columns:
                connection.execute('ALTER TABLE registrations ADD COLUMN retirement_json TEXT')
            if 'git_marker_json' not in registration_columns:
                connection.execute('ALTER TABLE registrations ADD COLUMN git_marker_json TEXT')
            if 'worktree_json' not in registration_columns:
                connection.execute('ALTER TABLE registrations ADD COLUMN worktree_json TEXT')
            ticket_columns = {row[1] for row in connection.execute('PRAGMA table_info(tickets)')}
            if 'worktree_recovery_json' not in ticket_columns:
                connection.execute('ALTER TABLE tickets ADD COLUMN worktree_recovery_json TEXT')
            if 'compaction_json' not in ticket_columns:
                connection.execute('ALTER TABLE tickets ADD COLUMN compaction_json TEXT')
            transaction_columns = {row[1] for row in connection.execute('PRAGMA table_info(transactions)')}
            if 'discard_reason' not in transaction_columns:
                connection.execute('ALTER TABLE transactions ADD COLUMN discard_reason TEXT')
            connection.commit()
        finally:
            connection.close()

    @contextmanager
    def _legacy_lock(self):
        fs.check_chain(self.root)
        with (self.root / 'operation.lock').open('a+b') as stream:
            if os.fstat(stream.fileno()).st_size == 0:
                stream.write(b'0')
                stream.flush()
            stream.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise CleanupError('state_busy', 'Another helper operation owns the state; inspect lock-free status') from exc
            try:
                yield
            finally:
                stream.seek(0)
                if os.name == 'nt':
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream, fcntl.LOCK_UN)

    @contextmanager
    def _coordination_lock(self):
        """Serialize only root-claim bookkeeping, never filesystem work."""
        if os.name == 'nt':
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
            kernel.CreateMutexW.restype = ctypes.c_void_p
            kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            kernel.WaitForSingleObject.restype = ctypes.c_uint
            kernel.ReleaseMutex.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            name = 'Local\\AgentToolbeltTransactionalCleanup-' + hashlib.sha256(
                str(self.root).casefold().encode()).hexdigest()
            handle = kernel.CreateMutexW(None, False, name)
            if not handle:
                raise ctypes.WinError(ctypes.get_last_error())
            result = kernel.WaitForSingleObject(handle, 0xFFFFFFFF)
            if result not in {0, 0x80}:
                kernel.CloseHandle(handle)
                raise CleanupError('state_busy', 'Unable to acquire cleanup coordination mutex')
            try:
                yield
            finally:
                kernel.ReleaseMutex(handle)
                kernel.CloseHandle(handle)
            return
        with (self.root / 'coordination.lock').open('a+b') as stream:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream, fcntl.LOCK_UN)

    @staticmethod
    def _lock_stream(stream, blocking=False):
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK if blocking else msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))

    @staticmethod
    def _unlock_stream(stream):
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_UN)

    @staticmethod
    def _roots_overlap(left, right):
        return any(fs.within(a, b) or fs.within(b, a) for a in left for b in right)

    def _remove_claim(self, directory):
        for name in ('claim.json', 'owner.lock'):
            (directory / name).unlink(missing_ok=True)
        try:
            directory.rmdir()
        except OSError:
            pass

    def _live_claims(self):
        claims_root = self.root / 'claims'
        claims_root.mkdir(exist_ok=True)
        live = []
        for directory in claims_root.iterdir():
            if not directory.is_dir():
                continue
            metadata_path, owner_path = directory / 'claim.json', directory / 'owner.lock'
            try:
                metadata = json.loads(metadata_path.read_text(encoding='utf-8'))
                owner = owner_path.open('a+b')
                if os.fstat(owner.fileno()).st_size == 0:
                    owner.write(b'0'); owner.flush()
                try:
                    self._lock_stream(owner)
                except OSError:
                    owner.close()
                    metadata['roots'] = [str(fs.canonical(value)) for value in metadata.get('roots', [])]
                    live.append(metadata)
                    continue
                self._unlock_stream(owner); owner.close()
            except (OSError, ValueError, json.JSONDecodeError):
                pass
            self._remove_claim(directory)
        return live

    @contextmanager
    def locked(self, roots=None, *, operation='mutation', transaction=None):
        """Claim disjoint target roots; no roots retains the legacy global lock API."""
        if roots is None:
            with self._legacy_lock():
                yield
            return
        roots = list(dict.fromkeys(str(fs.canonical(value)) for value in roots))
        canonical_roots = [Path(value) for value in roots]
        token = secrets.token_hex(16)
        claim_dir = self.root / 'claims' / token
        owner = None
        with self._coordination_lock():
            # Do not overlap a process still running the pre-root-claim runtime.
            try:
                with self._legacy_lock():
                    pass
            except CleanupError as exc:
                raise CleanupError('state_busy', 'A legacy helper operation owns the global state lock') from exc
            for claim in self._live_claims():
                other_roots = [Path(value) for value in claim['roots']]
                if self._roots_overlap(canonical_roots, other_roots):
                    raise CleanupError(
                        'target_busy',
                        f"Target overlaps active {claim.get('operation', 'operation')} "
                        f"for transaction {claim.get('transaction') or 'pending'}")
            claim_dir.mkdir(parents=True)
            owner = (claim_dir / 'owner.lock').open('a+b')
            owner.write(b'0'); owner.flush(); self._lock_stream(owner)
            metadata = {'version': CLAIM_VERSION, 'token': token, 'pid': os.getpid(),
                        'operation': operation, 'transaction': transaction,
                        'roots': roots, 'created_at': now()}
            (claim_dir / 'claim.json').write_text(json.dumps(metadata, ensure_ascii=True), encoding='utf-8')
        try:
            yield
        finally:
            with self._coordination_lock():
                if owner is not None:
                    self._unlock_stream(owner); owner.close()
                self._remove_claim(claim_dir)

    def begin_roots(self, workspace, scan_roots=None, include_known_temp_roots=False):
        workspace = fs.canonical(workspace)
        if scan_roots:
            roots = [str(fs.canonical(path)) for path in scan_roots]
        else:
            roots = [str(workspace)]
            if include_known_temp_roots:
                roots.extend(self._known_temp_roots())
        return list(dict.fromkeys(roots))

    def transaction_roots(self, transaction):
        return self.txn(transaction)['roots']

    def ticket_roots(self, ticket_id):
        connection = self.connect()
        try:
            ticket = self._ticket(connection, ticket_id)
            return self._payload(self._row(connection, ticket['transaction_id']))['roots'], ticket['transaction_id']
        finally:
            connection.close()

    @staticmethod
    def _empty_git_marker(path):
        try:
            fs.check_chain(path)
            if path.is_file():
                return path.stat().st_size == 0
            return path.is_dir() and not any(path.iterdir())
        except (OSError, ValueError):
            return False

    PROTECTION_VARIABLES = ('LOCALAPPDATA', 'SystemRoot', 'windir', 'TEMP', 'ProgramFiles',
                            'ProgramFiles(x86)', 'ProgramData', 'APPDATA', 'USERPROFILE', 'HOME')

    def _protected_paths(self):
        """Environment-derived protected roots, recomputed only when the environment changes."""
        environment = tuple(os.environ.get(name) for name in self.PROTECTION_VARIABLES)
        if self._protected is None or self._protected[0] != environment:
            home = Path.home()
            protected = [self.root, Path(__file__).absolute().parent]
            local = Path(os.environ.get('LOCALAPPDATA', home / '.local/share'))
            protected.append(fs.canonical(local / 'Tools/transactional-cleanup'))
            for var in ('SystemRoot', 'windir'):
                if os.environ.get(var):
                    protected.append(fs.canonical(os.environ[var]))
            for folder in ('.codex', '.agents', '.claude'):
                protected.append(home / folder)
            temp_roots = [Path('D:/Temp'), Path('E:/Temp')]
            if os.environ.get('TEMP'):
                temp_roots.append(fs.canonical(os.environ['TEMP']))
            if os.environ.get('LOCALAPPDATA'):
                temp_roots.append(fs.canonical(os.environ['LOCALAPPDATA']) / 'Temp')
            critical = {fs.canonical(os.environ[var]) for var in
                        ('ProgramFiles', 'ProgramFiles(x86)', 'ProgramData', 'LOCALAPPDATA', 'APPDATA')
                        if os.environ.get(var)}
            folded = [os.path.normcase(str(value)).rstrip('\\/') for value in protected]
            self._protected = (environment, ({home, home.parent}, folded, set(temp_roots), critical))
        return self._protected[1]

    def protection(self, path, *, allow_git_marker=False, check_ancestors=True, directory=None):
        """check_ancestors=False: the caller verifies every ancestor itself (scan
        descends only through non-reparse directories; delete_exact holds them).
        directory=False skips the repository-root probe for a known file."""
        path = fs.canonical(path)
        homes, protected, temp_roots, critical = self._protected_paths()
        if path == Path(path.anchor) or path in homes:
            return 'critical_root'
        key = os.path.normcase(str(path)).rstrip('\\/')
        if any(key == value or key.startswith(value + '\\') for value in protected):
            return 'protected_root'
        if any(value.startswith(key + '\\') for value in protected):
            return 'protected_ancestor'
        if path in temp_roots:
            return 'scan_root'
        if path in critical:
            return 'critical_root'
        parts = {part.casefold() for part in path.parts}
        # Windows boot, EFI, recovery and filesystem metadata are volume-root
        # trees, not arbitrary folders with those names deeper in a tree (for
        # example archive evidence named after a copied volume's folders).
        # SystemRoot is protected above.
        volume_child = path.parts[1].casefold() if len(path.parts) > 1 else ''
        if volume_child in {'$recycle.bin', 'system volume information', '$extend',
                            'boot', 'efi', 'recovery'}:
            return 'filesystem_or_repository_metadata'
        empty_leaf_marker = (path.name.casefold() == '.git'
                             and '.git' not in {part.casefold() for part in path.parent.parts}
                             and self._empty_git_marker(path))
        if '.git' in parts and not empty_leaf_marker and not allow_git_marker:
            return 'filesystem_or_repository_metadata'
        if (directory is not False and (path / '.git').exists()
                and not self._empty_git_marker(path / '.git') and not self._leaf_link(path)):
            # A .git seen through a leaf link belongs to the link target, which
            # cleanup never traverses; the link object itself is not a repository.
            return 'repository_root'
        if check_ancestors:
            try:
                fs.check_chain(path, allow_leaf_reparse=True)
            except ValueError:
                return 'reparse_point'
        return None

    @staticmethod
    def _leaf_link(path):
        try:
            return fs.reparse(path)
        except OSError:
            return False

    HISTORYLESS_ENTRY_LIMIT = 10000

    @staticmethod
    def _git_marker_of(path):
        """The outermost .git component of path, or path/.git for a work tree."""
        for index, part in enumerate(path.parts):
            if part.casefold() == '.git':
                return Path(*path.parts[:index + 1])
        marker = path / '.git'
        return marker if os.path.lexists(marker) else None

    def _historyless_scope(self, path):
        """The work tree a historyless authority covers: the registration itself,
        or the directory holding the .git marker that contains it."""
        for index, part in enumerate(path.parts):
            if part.casefold() == '.git':
                return Path(*path.parts[:index])
        return path

    def _objectless_tree(self, directory, top_level_links_forbidden=True):
        """Bounded walk that never follows links: False if any object file (or a
        link) exists under an objects directory, or a top-level commondir/gitdir
        delegates this Git directory to another repository."""
        seen, pending = 0, [(directory, False)]
        while pending:
            current, in_objects = pending.pop()
            with os.scandir(current) as entries:
                for entry in entries:
                    seen += 1
                    if seen > self.HISTORYLESS_ENTRY_LIMIT:
                        return False
                    name = entry.name.casefold()
                    if (top_level_links_forbidden and current == directory
                            and name in {'commondir', 'gitdir'}):
                        return False
                    inside = in_objects or name == 'objects'
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                        if inside:
                            return False
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        pending.append((Path(entry.path), inside))
                    elif inside:
                        return False
        return True

    @staticmethod
    def _pointer_within(source, value, scope):
        target = Path(value.strip())
        target = fs.canonical(target if target.is_absolute() else source.parent / target)
        return fs.within(target, scope)

    def _self_contained(self, marker, scope):
        """True when a Git directory's object store and every work tree it serves
        lie inside scope: no commondir delegation out of scope, no alternates
        outside scope, and no linked worktree registered outside scope."""
        for name in ('commondir', 'gitdir'):
            pointer = marker / name
            if os.path.lexists(pointer):
                if not pointer.is_file() or not self._pointer_within(
                        pointer, pointer.read_text(encoding='utf-8'), scope if name == 'gitdir' else marker):
                    return False
        alternates = marker / 'objects' / 'info' / 'alternates'
        if os.path.lexists(alternates):
            for line in alternates.read_text(encoding='utf-8').splitlines():
                if line.strip() and not line.startswith('#') and not self._pointer_within(
                        marker / 'objects' / 'x', line, scope):
                    return False
        worktrees_dir = marker / 'worktrees'
        if worktrees_dir.is_dir():
            for entry in os.scandir(worktrees_dir):
                gitdir = Path(entry.path) / 'gitdir'
                if os.path.lexists(gitdir):
                    target = gitdir.read_text(encoding='utf-8').strip()
                    if target and not self._pointer_within(gitdir, target, scope):
                        return False
        return True

    def _external_worktrees(self, marker, scope):
        """Live linked worktrees this Git directory serves outside scope. A
        registration whose work tree no longer exists is stale (git worktree prune
        would drop it) and does not count; an unreadable one fails closed."""
        found = []
        worktrees_dir = marker / 'worktrees'
        if not worktrees_dir.is_dir():
            return found
        for entry in os.scandir(worktrees_dir):
            gitdir = Path(entry.path) / 'gitdir'
            try:
                if not os.path.lexists(gitdir):
                    continue
                target = gitdir.read_text(encoding='utf-8').strip()
                if not target or self._pointer_within(gitdir, target, scope):
                    continue
                pointer = Path(target)
                pointer = pointer if pointer.is_absolute() else gitdir.parent / pointer
                if os.path.lexists(pointer):
                    found.append(str(fs.canonical(pointer.parent)))
            except (OSError, ValueError, UnicodeDecodeError):
                found.append(entry.path)
        return found

    @staticmethod
    def _is_bare_repository(path):
        """A folder that is itself a Git directory (git init --bare, a mirror):
        its own HEAD, objects and refs, no .git entry and no delegation elsewhere."""
        try:
            return ((path / 'HEAD').is_file() and (path / 'objects').is_dir() and (path / 'refs').is_dir()
                    and not any(fs.reparse(path / name) for name in ('HEAD', 'objects', 'refs'))
                    and not os.path.lexists(path / '.git') and not os.path.lexists(path / 'commondir'))
        except OSError:
            return False

    def _serves_outside_worktree(self, directory):
        """A bare repository whose live linked worktrees lie outside the folder
        being removed: deleting it would break them. .git trees have their own checks."""
        if (not os.path.lexists(directory / 'worktrees')
                or '.git' in {part.casefold() for part in directory.parts}
                or not self._is_bare_repository(directory)):
            return False
        try:
            return bool(self._external_worktrees(directory, self._historyless_root_for(directory) or directory))
        except OSError:
            return True

    def _historyless(self, marker, scope):
        """A .git marker inside scope that carries no object history: a plain
        directory with no object files, or a gitdir pointer whose target is
        missing or is itself historyless inside the same scope. Memoized per
        scan/apply run; review and apply each re-check the live tree."""
        key = (path_key(marker), path_key(scope))
        if key not in self.historyless_cache:
            self.historyless_cache[key] = False
            try:
                self.historyless_cache[key] = self._historyless_uncached(marker, scope)
            except (OSError, ValueError, UnicodeDecodeError):
                pass
        return self.historyless_cache[key]

    def _historyless_uncached(self, marker, scope):
        if marker.name.casefold() != '.git' or not fs.within(marker, scope) or marker == scope:
            return False
        fs.check_chain(marker)
        if marker.is_dir():
            # A repository nested strictly inside the authority (a test fixture,
            # a clone made by a finished task) is part of that generated output
            # when nothing outside the scope depends on or supplies its history.
            return self._objectless_tree(marker) or (
                marker.parent != scope and self._self_contained(marker, scope))
        if not marker.is_file() or marker.stat().st_size > 4096:
            return False
        lines = [line for line in marker.read_text(encoding='utf-8').splitlines() if line.strip()]
        if len(lines) != 1 or not lines[0].startswith('gitdir:'):
            return False
        target = Path(lines[0][len('gitdir:'):].strip())
        target = fs.canonical(target if target.is_absolute() else marker.parent / target)
        if not os.path.lexists(target):
            return True
        if not fs.within(target, scope):
            return False
        inner = self._git_marker_of(target)
        if inner is not None and inner != marker and fs.within(inner, scope) and inner.is_dir():
            return self._historyless(inner, scope)
        fs.check_chain(target)
        return target.is_dir() and self._objectless_tree(target, top_level_links_forbidden=False)

    def _historyless_root_for(self, path, roots=None):
        roots = self.historyless_roots if roots is None else roots
        return next((root for root in roots if fs.within(path, root)), None)

    def _historyless_override(self, path, roots=None):
        """The covering historyless authority when path's Git protection comes
        only from a historyless fixture marker inside that authority."""
        root = self._historyless_root_for(path, roots)
        marker = self._git_marker_of(path) if root is not None else None
        if marker is None or not fs.within(marker, root):
            return None
        return root if self._historyless(marker, root) else None

    def _repository_for(self, directory):
        """Nearest enclosing repository, memoized per directory for one scan or apply."""
        key = path_key(directory)
        if key not in self.repo_roots:
            marker = directory / '.git'
            # Empty regular markers carry no repository identity. Linked or nonempty
            # markers remain fail-closed; an actual ancestor repository still applies.
            # A historyless fixture marker under explicit authority is not a repository.
            if (marker.exists() and not self._empty_git_marker(marker)
                    and not (self._historyless_root_for(marker) is not None
                             and self._historyless(marker, self._historyless_root_for(marker)))):
                self.repo_roots[key] = directory
            elif self._serves_outside_worktree(directory):
                self.repo_roots[key] = directory
                self.serving_bare.add(directory)
            elif directory.parent == directory:
                self.repo_roots[key] = None
            else:
                self.repo_roots[key] = self._repository_for(directory.parent)
        return self.repo_roots[key]

    def _clear_repo_caches(self):
        self.repo_cache.clear()
        self.repo_roots.clear()
        self.serving_bare.clear()
        self.historyless_cache.clear()

    def git_reason(self, path, directory=None):
        if directory is None:
            directory = path.is_dir()
        repo = self._repository_for(path if directory else path.parent)
        if repo is None:
            return None
        if repo in self.serving_bare:
            return 'repository_has_external_worktree'
        if repo not in self.repo_cache:
            try:
                result = subprocess.run(['git', '-C', str(repo), 'ls-files', '-z', '--cached'],
                                        capture_output=True, check=True)
                self.repo_cache[repo] = {os.fsdecode(value).replace('\\', '/').casefold()
                                         for value in result.stdout.split(b'\0') if value}
            except (OSError, subprocess.CalledProcessError):
                self.repo_cache[repo] = None
        tracked = self.repo_cache[repo]
        relative = path.relative_to(repo).as_posix().casefold()
        if tracked is None:
            return 'git_unavailable'
        if relative in tracked or (directory and any(value.startswith(relative + '/') for value in tracked)):
            return 'git_tracked'
        return None

    def scan(self, roots, disposable_roots=(), git_marker_paths=()):
        """Yield metadata one object at a time; callers own bounded persistence."""
        disposable_roots = [fs.canonical(path) for path in disposable_roots]
        # Registering an uncovered ancestor legitimately extends coverage. Keep
        # that scope, but delegate each explicit root to its own traversal once.
        # This is O(root count) memory, not a per-inventory-member seen set.
        unique_roots = {}
        for root_value in roots:
            root = fs.canonical(root_value)
            unique_roots.setdefault(path_key(root), root)
        def children(directory, verified):
            # One directory listing tells plain files apart, so the repository
            # probe skips them (links keep it). A child of a
            # directory observed as non-reparse needs no per-file ancestor walk.
            with os.scandir(directory) as entries:
                return [(Path(entry.path), not entry.is_file(follow_symlinks=False), verified)
                        for entry in entries]

        for root_key, root in unique_roots.items():
            pending = [(root, None, False)]
            while pending:
                path, directory, verified = pending.pop()
                if not os.path.lexists(path):
                    continue
                member_key = path_key(path)
                if member_key != root_key and member_key in unique_roots:
                    continue
                key = str(path)
                reason = self.protection(path, allow_git_marker=key in git_marker_paths,
                                         check_ancestors=not verified,
                                         directory=directory)
                disposable_member = any(fs.within(path, root) for root in disposable_roots)
                if disposable_member and reason in {'repository_root', 'filesystem_or_repository_metadata'}:
                    reason = None
                historyless_root = self._historyless_root_for(path)
                historyless_marker = False
                if (historyless_root is not None
                        and reason in {'repository_root', 'filesystem_or_repository_metadata'}
                        and self._historyless_override(path) is not None):
                    reason, historyless_marker = None, True
                if reason:
                    item = {'path': key, 'excluded': reason}
                    if reason in {'repository_root', 'scan_root', 'protected_ancestor'}:
                        try:
                            # Descended without an identity check: verify this
                            # directory's chain once on behalf of its children.
                            if verified:
                                plain = not fs.reparse(path)
                            else:
                                try:
                                    fs.check_chain(path)
                                    plain = True
                                except ValueError:
                                    plain = False
                            pending.extend(children(path, plain))
                        except OSError as exc:
                            item['scan_error'] = type(exc).__name__
                    yield item
                    continue
                try:
                    info = fs.identity(path, allow_leaf_reparse=True, check_ancestors=not verified)
                except (OSError, ValueError) as exc:
                    yield {'path': key, 'excluded': type(exc).__name__}
                    continue
                item = {'path': key, **info}
                if historyless_root is not None:
                    item['historyless_git_root'] = str(historyless_root)
                    item['historyless_git_marker_member'] = historyless_marker
                if info['directory'] and not info['reparse']:
                    try:
                        pending.extend(children(path, True))
                    except (OSError, ValueError) as exc:
                        # Record one failed observation, rather than yielding a
                        # successful row and a second row with the same identity.
                        item.update(excluded=type(exc).__name__, scan_error=type(exc).__name__)
                yield item

    def _known_temp_roots(self):
        candidates = [Path(os.environ.get('TEMP', 'D:/Temp')), Path('D:/Temp'), Path('E:/Temp'),
                      Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local')) / 'Temp']
        return [str(fs.canonical(path)) for path in candidates if path.is_dir()]

    def _temp_roots(self):
        candidates = [Path('D:/Temp'), Path('E:/Temp')]
        if os.environ.get('TEMP'):
            candidates.append(fs.canonical(os.environ['TEMP']))
        if os.environ.get('LOCALAPPDATA'):
            candidates.append(fs.canonical(os.environ['LOCALAPPDATA']) / 'Temp')
        return list(dict.fromkeys(fs.canonical(path) for path in candidates))

    def _ntfs_scratch(self, path):
        """A strict descendant of a recognized Temp root on NTFS/ReFS (exFAT keeps
        regular-file-only cleanup)."""
        if not any(path != root and fs.within(path, root) for root in self._temp_roots()):
            return False
        try:
            return fs.identity(path, allow_leaf_reparse=True).get('filesystem') in {'NTFS', 'ReFS'}
        except (OSError, ValueError):
            return False

    def _validate_disposable_repository(self, path, expected_identity=None, require_git=True):
        path = fs.canonical(path)
        if not any(path != root and fs.within(path, root) for root in self._temp_roots()):
            raise CleanupError('disposable_repository_location',
                               'Disposable repositories must be strict descendants of a recognized Temp root')
        try:
            info = fs.identity(path)
        except (OSError, ValueError) as exc:
            raise CleanupError('disposable_repository_invalid',
                               'Disposable repository identity is unavailable') from exc
        if not info['directory'] or info['reparse'] or info['filesystem'] not in {'NTFS', 'ReFS'}:
            raise CleanupError('disposable_repository_invalid',
                               'Disposable repository must be a normal directory on NTFS or ReFS')
        if expected_identity is not None and info['identity'] != expected_identity:
            raise CleanupError('disposable_repository_replaced',
                               'Disposable repository root changed after authorization')
        if require_git:
            bare = self._is_bare_repository(path)
            marker = path if bare else path / '.git'
            try:
                if not marker.is_dir() or fs.reparse(marker):
                    raise CleanupError('disposable_repository_invalid',
                                       'Only standalone repositories with an internal .git directory '
                                       'and bare repositories are supported')
                outside = self._external_worktrees(marker, path)
                if outside:
                    raise CleanupError(
                        'disposable_repository_has_external_worktree',
                        'The repository serves linked worktrees outside the folder; deleting it would '
                        'break them. Remove those worktrees first (git worktree remove), then retry: '
                        + ', '.join(outside))
                if bare:
                    result = subprocess.run(
                        ['git', '-C', str(path), 'rev-parse', '--is-bare-repository', '--absolute-git-dir'],
                        capture_output=True, check=True, text=True)
                    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
                    if len(lines) != 2 or lines[0].casefold() != 'true' or fs.canonical(lines[1]) != path:
                        raise CleanupError('disposable_repository_invalid',
                                           'Git did not identify the exact registered path as a bare repository')
                    return info['identity']
                result = subprocess.run(
                    ['git', '-C', str(path), 'rev-parse', '--show-toplevel', '--is-inside-work-tree'],
                    capture_output=True, check=True, text=True)
                lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
                if ((len(lines) < 2 or fs.canonical(lines[0]) != path or lines[1].casefold() != 'true')
                        and not self._refless_clone(marker)):
                    raise CleanupError('disposable_repository_invalid',
                                       'Git did not identify the exact registered path as a working-tree root')
            except CleanupError:
                raise
            except subprocess.CalledProcessError as exc:
                if bare or not self._refless_clone(marker):
                    raise CleanupError('disposable_repository_invalid',
                                       'Git could not verify the disposable repository root') from exc
            except (OSError, ValueError) as exc:
                raise CleanupError('disposable_repository_invalid',
                                   'Git could not verify the disposable repository root') from exc
        return info['identity']

    # Top-level Git directory entries that name history, staged work or another
    # repository. Any of them means the directory is not a refless clone.
    REFLESS_FORBIDDEN = frozenset({'head', 'orig_head', 'fetch_head', 'merge_head', 'packed-refs',
                                   'index', 'logs', 'worktrees', 'modules', 'commondir', 'gitdir'})

    def _refless_clone(self, marker):
        """An interrupted clone's .git directory: Git does not recognize it (no
        HEAD) and no reference names any object it holds (no HEAD, packed-refs or
        file under refs), so nothing in it is reachable history. Bounded walk that
        never follows links; any link, staged index or worktree link fails closed."""
        try:
            seen, pending = 0, [(marker, False)]
            while pending:
                current, in_refs = pending.pop()
                with os.scandir(current) as entries:
                    for entry in entries:
                        seen += 1
                        if seen > self.HISTORYLESS_ENTRY_LIMIT:
                            return False
                        name = entry.name.casefold()
                        if current == marker and name in self.REFLESS_FORBIDDEN:
                            return False
                        info = entry.stat(follow_symlinks=False)
                        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                            return False
                        inside = in_refs or (current == marker and name == 'refs')
                        if stat.S_ISDIR(info.st_mode):
                            pending.append((Path(entry.path), inside))
                        elif inside:
                            return False
            return True
        except OSError:
            return False

    def _set_progress(self, connection, transaction, operation, phase, processed=0, total=None, processed_bytes=0):
        connection.execute('''UPDATE transactions SET active_operation=?, progress_phase=?,
            progress_processed=?, progress_total=?, progress_bytes=?, progress_updated_at=?, owner_pid=?
            WHERE transaction_id=?''',
                           (operation, phase, processed, total, processed_bytes, now(), os.getpid(), transaction))

    def _clear_progress(self, connection, transaction, phase='idle'):
        connection.execute('''UPDATE transactions SET active_operation=NULL, progress_phase=?,
            progress_updated_at=?, owner_pid=NULL WHERE transaction_id=?''', (phase, now(), transaction))

    def _insert_baseline(self, connection, transaction, roots):
        processed = processed_bytes = 0
        batch = []
        for item in self.scan(roots):
            batch.append((transaction, path_key(item['path']), item['path'], encoded(item).decode()))
            processed += 1
            processed_bytes += int(item.get('size', 0)) if not item.get('directory') else 0
            if len(batch) >= BATCH_SIZE:
                connection.executemany('INSERT OR REPLACE INTO baseline VALUES (?,?,?,?)', batch)
                self._set_progress(connection, transaction, 'begin', 'inventory', processed, None, processed_bytes)
                connection.commit()
                batch.clear()
        if batch:
            connection.executemany('INSERT OR REPLACE INTO baseline VALUES (?,?,?,?)', batch)
        return processed, processed_bytes

    def begin(self, workspace, scan_roots=None, include_known_temp_roots=False, baseline=True):
        """baseline=False skips the pre-existing inventory. Only callers that
        register every scan root with --regenerated may use it: regenerated
        authority is exactly what bypasses the pre-existing check, and register
        refuses any other registration on such a snapshot."""
        workspace = fs.canonical(workspace)
        if not workspace.is_dir():
            raise CleanupError('workspace_missing', 'Workspace must be an existing directory')
        if not baseline and (not scan_roots or include_known_temp_roots):
            raise CleanupError('baseline_required', 'Skipping the baseline requires explicit scan roots only')
        roots = self.begin_roots(workspace, scan_roots, include_known_temp_roots)
        if scan_roots:
            scan_mode = 'explicit'
        else:
            scan_mode = 'workspace'
            if include_known_temp_roots:
                scan_mode = 'workspace_and_known_temp'
        transaction = secrets.token_hex(16)
        free_space = {root: shutil.disk_usage(root).free for root in roots if Path(root).exists()}
        coverage = {'workspace': any(fs.within(workspace, Path(root)) for root in roots),
                    'known_or_explicit_roots': roots, 'explicit_registration': True,
                    'usn': 'unavailable_v2', 'etw': 'unavailable_v2', 'complete_host_coverage': False,
                    'baseline': 'inventoried' if baseline else BASELINE_SKIPPED}
        connection = self.connect()
        try:
            connection.execute('''INSERT INTO transactions
                (transaction_id,host,policy,workspace,created_at,state,roots_json,scan_mode,
                 free_space_json,discovery_json,active_operation,progress_phase,progress_updated_at,owner_pid)
                VALUES (?,?,?,?,?,'open',?,?,?,?,?,?,?,?)''',
                               (transaction, host(), POLICY, str(workspace), now(), encoded(roots).decode(),
                                scan_mode, encoded(free_space).decode(), encoded(coverage).decode(),
                                'begin', 'inventory', now(), os.getpid()))
            connection.executemany('INSERT INTO roots VALUES (?,?,?,?)',
                                   [(transaction, index, root, path_key(root)) for index, root in enumerate(roots)])
            connection.commit()
            processed, processed_bytes = (self._insert_baseline(connection, transaction, roots)
                                          if baseline else (0, 0))
            self._clear_progress(connection, transaction)
            connection.commit()
        except BaseException:
            try:
                self._clear_progress(connection, transaction, 'interrupted')
                connection.commit()
            except sqlite3.Error:
                pass
            raise
        finally:
            connection.close()
        payload = self.txn(transaction)
        return self.report('begin', payload, progress={'phase': 'idle', 'processed_items': processed,
                                                       'processed_bytes': processed_bytes})

    def _row(self, connection, transaction):
        row = connection.execute('SELECT * FROM transactions WHERE transaction_id=?', (transaction,)).fetchone()
        if row is None:
            raise CleanupError('invalid_state', 'Unknown helper transaction')
        if row['host'] != host() or row['policy'] != POLICY:
            raise CleanupError('invalid_state', 'Host or policy mismatch')
        return row

    def txn(self, transaction):
        connection = self.connect()
        try:
            return self._payload(self._row(connection, transaction))
        finally:
            connection.close()

    @staticmethod
    def _payload(row):
        return {'transaction_id': row['transaction_id'], 'host': row['host'], 'policy': row['policy'],
                'workspace': row['workspace'], 'created_at': row['created_at'], 'state': row['state'],
                'progress_updated_at': row['progress_updated_at'], 'manifest_created_at': row['manifest_created_at'],
                'roots': json.loads(row['roots_json']), 'scan_roots': json.loads(row['roots_json']),
                'scan_mode': row['scan_mode'], 'free_space': json.loads(row['free_space_json']),
                'discovery_coverage': json.loads(row['discovery_json']),
                'manifest_sha256': row['manifest_sha256'], 'ticket_id': row['ticket_id'],
                'candidate_count': row['candidate_count'], 'candidate_bytes': row['candidate_bytes'],
                'excluded_count': row['excluded_count'], 'deleted_bytes': row['deleted_bytes'],
                'result_counts': json.loads(row['result_counts_json']),
                'detail_retained': bool(row['detail_retained']), 'completed_at': row['completed_at']}

    def register(self, transaction, path, kind, evidence, regenerated=False,
                 allow_hardlinks=False, allow_leaf_reparse=False,
                 allow_disposable_repository=False, retirement_evidence=None,
                 confirm_retire_repository=None, confirm_git_marker=None,
                 dependency_evidence=None, confirm_dependency_repository=None,
                 allow_historyless_git=False):
        path = fs.canonical(path)
        reason = self.protection(path)
        special = (kind in {'disposable-repository', 'retired-repository', 'generated-git-marker',
                            'generated-dependency-repository'}
                   or allow_disposable_repository or retirement_evidence or confirm_retire_repository
                   or confirm_git_marker or dependency_evidence or confirm_dependency_repository)
        if regenerated and not special and self._ntfs_scratch(path):
            # Regenerated output below a Temp root is removed whole: nested
            # self-contained fixture/clone repositories and leaf link objects
            # (never their targets) are members, not protected leftovers.
            allow_historyless_git = allow_leaf_reparse = True
        if allow_historyless_git:
            scope = self._historyless_scope(path)
            if (not regenerated or kind in {'disposable-repository', 'retired-repository',
                                            'generated-git-marker', 'generated-dependency-repository'}
                    or allow_disposable_repository or retirement_evidence or confirm_retire_repository
                    or confirm_git_marker or dependency_evidence or confirm_dependency_repository
                    or not any(scope != root and fs.within(scope, root) for root in self._temp_roots())):
                raise CleanupError('historyless_git_contract',
                                   'Historyless Git authority requires --regenerated and a strict descendant of a Temp root')
            if reason in {'repository_root', 'filesystem_or_repository_metadata'}:
                self.historyless_cache.clear()
                if self._historyless_override(path, [scope]) is None:
                    raise CleanupError('protected_path', reason)
                reason = None
        if kind not in KINDS or not evidence.strip():
            raise CleanupError('provenance_required', 'Supply a generated artifact kind and concrete provenance')
        connection = self.connect()
        try:
            row = self._row(connection, transaction)
            if row['state'] != 'open':
                raise CleanupError('review_frozen', 'Registration is closed after review')
            if (not regenerated and json.loads(row['discovery_json'] or '{}').get('baseline')
                    == BASELINE_SKIPPED):
                raise CleanupError('regenerated_required',
                                   'This snapshot has no pre-existing inventory; only --regenerated registrations are accepted')
            roots = json.loads(row['roots_json'])
            repository_identity = None
            retirement_proof = None
            marker_proof = None
            worktree_proof = None
            if kind == 'generated-dependency-repository' or dependency_evidence or confirm_dependency_repository:
                if (kind != 'generated-dependency-repository' or not regenerated
                        or not dependency_evidence or not confirm_dependency_repository
                        or fs.canonical(confirm_dependency_repository) != path
                        or allow_hardlinks or allow_leaf_reparse or allow_disposable_repository
                        or retirement_evidence or confirm_retire_repository or confirm_git_marker):
                    raise CleanupError('dependency_authority_required',
                                       'Generated dependency cleanup requires evidence and exact root confirmation')
                if (reason != 'repository_root' or path == Path(row['workspace'])
                        or path_key(path) not in {path_key(root) for root in roots}):
                    raise CleanupError('dependency_exact_root_required', 'Use one exact generated clone scan root')
                loaded = retirement.load_evidence(dependency_evidence, path)
                if loaded.get('mode') != 'cmake-fetchcontent':
                    raise CleanupError('dependency_evidence_invalid', 'Expected CMake FetchContent provenance')
                retirement_proof = retirement.validate(path, loaded)
                repository_identity = retirement_proof['root_identity']
                reason = None
            elif kind == 'generated-git-marker' or confirm_git_marker:
                if (kind != 'generated-git-marker' or not regenerated or not confirm_git_marker
                        or fs.canonical(confirm_git_marker) != path or allow_hardlinks
                        or allow_leaf_reparse or allow_disposable_repository
                        or retirement_evidence or confirm_retire_repository):
                    raise CleanupError('git_marker_authority_required',
                                       'Generated Git markers require exact confirmation and --regenerated')
                try:
                    marker_proof = git_markers.validate(path)
                except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                    raise CleanupError('git_marker_invalid', 'Generated Git marker validation failed') from exc
                reason = self.protection(path, allow_git_marker=True)
            elif kind == 'retired-repository' or retirement_evidence or confirm_retire_repository:
                if (kind != 'retired-repository' or not regenerated or not retirement_evidence
                        or not confirm_retire_repository or allow_disposable_repository
                        or fs.canonical(confirm_retire_repository) != path):
                    raise CleanupError('retirement_authority_required',
                                       'Retirement requires its kind, --regenerated, evidence and exact root confirmation')
                workspace = Path(row['workspace'])
                if (reason != 'repository_root' or fs.within(workspace, path)
                        or fs.within(path, workspace)):
                    raise CleanupError('protected_path', reason or 'workspace_overlap')
                if path_key(path) not in {path_key(root) for root in roots}:
                    raise CleanupError('retirement_exact_root_required', 'Retired checkout must be an exact scan root')
                loaded = retirement.load_evidence(retirement_evidence, path)
                if loaded.get('mode') == 'cmake-fetchcontent':
                    raise CleanupError('retirement_evidence_invalid', 'Use the explicit generated-dependency contract')
                retirement_proof = retirement.validate(path, loaded)
                repository_identity = retirement_proof['root_identity']
                reason = None
            elif allow_disposable_repository:
                if kind != 'disposable-repository' or not regenerated:
                    raise CleanupError('disposable_repository_contract',
                                       'Disposable repository authority requires its artifact kind and --regenerated')
                if path == Path(row['workspace']):
                    raise CleanupError('protected_path', reason or 'workspace_root')
                # A bare repository has no .git entry, so protection() sees a plain folder.
                if reason != 'repository_root' and (reason or not self._is_bare_repository(path)):
                    raise CleanupError('protected_path', reason or 'not_a_repository_root')
                if path_key(path) not in {path_key(root) for root in roots}:
                    raise CleanupError('disposable_repository_contract',
                                       'Disposable repository must be an exact transaction scan root')
                if (path/'.git').is_file():
                    try:
                        worktree_proof = worktrees.validate(path, self._temp_roots())
                    except (ValueError, OSError) as exc:
                        raise CleanupError(getattr(exc, 'kind', 'worktree_invalid'), str(exc)) from exc
                    repository_identity = worktree_proof['root_identity']
                else:
                    repository_identity = self._validate_disposable_repository(path)
                reason = None
            elif kind == 'disposable-repository':
                raise CleanupError('disposable_repository_authority_required',
                                   'Use --allow-disposable-repository for a verified temporary clone')
            if reason or path == Path(row['workspace']):
                raise CleanupError('protected_path', reason or 'workspace_root')
            if not any(fs.within(path, Path(root)) for root in roots):
                roots.append(str(path))
                ordinal = connection.execute('SELECT COALESCE(MAX(ordinal),-1)+1 FROM roots WHERE transaction_id=?',
                                             (transaction,)).fetchone()[0]
                connection.execute('INSERT INTO roots VALUES (?,?,?,?)',
                                   (transaction, ordinal, str(path), path_key(path)))
                coverage = json.loads(row['discovery_json'])
                coverage['known_or_explicit_roots'] = roots
                connection.execute('UPDATE transactions SET roots_json=?,discovery_json=? WHERE transaction_id=?',
                                   (encoded(roots).decode(), encoded(coverage).decode(), transaction))
                # Do not retain a SQLite writer while the new root is traversed.
                connection.commit()
                self._insert_baseline(connection, transaction, [str(path)])
            connection.execute('''INSERT INTO registrations
                (transaction_id,path,path_key,kind,evidence,regenerated,allow_hardlinks,allow_leaf_reparse,
                 allow_disposable_repository,repository_identity,allow_historyless_git)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
                               (transaction, str(path), path_key(path), kind, evidence, int(regenerated),
                                int(allow_hardlinks), int(allow_leaf_reparse),
                                int(allow_disposable_repository), repository_identity,
                                int(allow_historyless_git)))
            if retirement_proof:
                connection.execute('UPDATE registrations SET retirement_json=? WHERE id=last_insert_rowid()',
                                   (encoded(retirement_proof).decode(),))
            if marker_proof:
                connection.execute('UPDATE registrations SET git_marker_json=? WHERE id=last_insert_rowid()',
                                   (encoded(marker_proof).decode(),))
            if worktree_proof:
                proof_text = encoded(worktree_proof).decode()
                connection.execute('UPDATE registrations SET worktree_json=? WHERE id=last_insert_rowid()',
                                   (proof_text,))
                # Only Git's verified private registration is added, never the
                # shared .git directory or another worktree's administrative root.
                metadata = worktree_proof['metadata']
                if metadata not in roots:
                    roots.append(metadata)
                    ordinal = connection.execute('SELECT COALESCE(MAX(ordinal),-1)+1 FROM roots WHERE transaction_id=?',
                                                 (transaction,)).fetchone()[0]
                    connection.execute('INSERT INTO roots VALUES (?,?,?,?)',
                                       (transaction, ordinal, metadata, path_key(metadata)))
                    coverage = json.loads(row['discovery_json'])
                    coverage['known_or_explicit_roots'] = roots
                    connection.execute('UPDATE transactions SET roots_json=?,discovery_json=? WHERE transaction_id=?',
                                       (encoded(roots).decode(), encoded(coverage).decode(), transaction))
                    connection.commit()
                    self._insert_baseline(connection, transaction, [metadata])
                connection.execute('''INSERT INTO registrations
                    (transaction_id,path,path_key,kind,evidence,regenerated,allow_disposable_repository,
                     repository_identity,worktree_json) VALUES (?,?,?,?,?,1,1,?,?)''',
                    (transaction, metadata, path_key(metadata), kind, evidence,
                     worktree_proof['metadata_identity'], proof_text))
            connection.execute('UPDATE transactions SET progress_updated_at=? WHERE transaction_id=?', (now(), transaction))
            connection.commit()
            return self.report('register', self._payload(self._row(connection, transaction)))
        finally:
            connection.close()

    def _registrations(self, connection, transaction):
        mapping = {}
        for row in connection.execute('''SELECT * FROM registrations WHERE transaction_id=?
            ORDER BY LENGTH(path) DESC, id ASC''', (transaction,)):
            mapping.setdefault(row['path_key'], dict(row))
        return mapping

    @staticmethod
    def _registration_for(path, registrations):
        for ancestor in (path, *path.parents):
            registration = registrations.get(path_key(ancestor))
            if registration is not None:
                return registration
        return None

    @staticmethod
    def _disposable_registration_for(path, registrations):
        for ancestor in (path, *path.parents):
            registration = registrations.get(path_key(ancestor))
            if registration is not None and (registration['allow_disposable_repository']
                                              or registration.get('retirement_json')):
                return registration
        return None

    def _classify_batch(self, connection, transaction, workspace, roots, registrations, batch, start_ordinal):
        keys = [path_key(item['path']) for item in batch]
        placeholders = ','.join('?' for _ in keys)
        existing = {row[0] for row in connection.execute(
            f'SELECT path_key FROM baseline WHERE transaction_id=? AND path_key IN ({placeholders})',
            (transaction, *keys))} if keys else set()
        records, diagnostics = [], []
        candidate_count = candidate_bytes = excluded_count = 0
        for offset, info in enumerate(batch):
            path = Path(info['path'])
            registration = self._registration_for(path, registrations)
            disposable = self._disposable_registration_for(path, registrations)
            allow_disposable = bool(disposable and fs.within(path, Path(disposable['path'])))
            retirement_proof = (json.loads(disposable['retirement_json'])
                                if disposable and disposable.get('retirement_json') else None)
            worktree_proof = (json.loads(disposable['worktree_json'])
                             if disposable and disposable.get('worktree_json') else None)
            marker_proof = (json.loads(registration['git_marker_json'])
                            if registration and registration.get('git_marker_json')
                            and path_key(path) == registration['path_key'] else None)
            git_status = ('generated_git_marker_authorized' if marker_proof else
                          'disposable_repository_authorized' if allow_disposable else
                          (self.git_reason(path, info['directory']) if not info.get('excluded') else None))
            reason = info.get('excluded') or (None if allow_disposable or marker_proof else git_status)
            if path == workspace or (str(path) in roots and not registration):
                reason = reason or 'scan_root'
            allow_reparse = bool(registration and registration['allow_leaf_reparse'])
            allow_hardlinks = bool(registration and registration['allow_hardlinks'])
            if not reason and info['reparse'] and not allow_reparse:
                reason = 'reparse_point'
            hardlink_root = None
            if not reason and not info['directory'] and info['links'] != 1 and not allow_hardlinks:
                # Every name inside the registration: deleting them all frees the
                # data and no name elsewhere is affected. Rechecked at deletion.
                if (registration and info.get('filesystem') in {'NTFS', 'ReFS'}
                        and fs.links_contained(path, registration['path'])):
                    hardlink_root = registration['path']
                else:
                    reason = 'hardlink'
            if not reason and info.get('filesystem') not in {'NTFS', 'ReFS', 'exFAT'}:
                reason = 'stable_identity_unavailable'
            if not reason and info.get('filesystem') == 'exFAT' and (
                    allow_disposable or marker_proof or allow_hardlinks or allow_reparse
                    or info.get('historyless_git_root')):
                reason = 'exfat_regular_cleanup_only'
            preexisting = path_key(path) in existing
            if not reason and preexisting and not (registration and registration['regenerated']):
                reason = 'preexisting_protected'
            generated = registration or bool({part.casefold() for part in path.parts} & GENERATED)
            if not reason and not generated:
                reason = 'generated_provenance_missing'
            item = {**info, 'allow_hardlinks': allow_hardlinks, 'hardlink_root': hardlink_root,
                    'allow_leaf_reparse': allow_reparse,
                    'allow_disposable_repository': allow_disposable,
                    'disposable_repository_root': disposable['path'] if allow_disposable else None,
                    'disposable_repository_identity': (disposable['repository_identity']
                                                       if allow_disposable else None),
                    'decision': 'excluded' if reason else 'candidate',
                    'reason': reason or 'attributed_generated_output',
                    'kind': registration['kind'] if registration else 'compiler-output',
                    'evidence': registration['evidence'] if registration else 'recognized cache directory',
                    'discovery_source': 'explicit_registration' if registration else 'baseline_inventory',
                    'git_status': git_status or 'not_tracked_or_outside_repository',
                    'preexisting': preexisting}
            if retirement_proof:
                # Recovery proof is stored once on the root, not copied into every row.
                item.update(retired_repository_root=disposable['path'],
                            retired_repository_identity=retirement_proof['root_identity'],
                            retirement_proof_sha256=digest(retirement_proof))
                if path == Path(disposable['path']):
                    item['retirement_proof'] = retirement_proof
                if not reason and not info['directory']:
                    item['content_sha256'] = fs.content_snapshot(item)
            if worktree_proof:
                worktree_root = Path(worktree_proof['root'])
                phase = (2 if fs.within(path, Path(worktree_proof['metadata'])) else
                         1 if path in (worktree_root, worktree_root/'.git') else 0)
                item.update(worktree_root=str(worktree_root), worktree_phase=phase,
                            worktree_proof_sha256=digest(worktree_proof))
                if path == worktree_root:
                    item['worktree_proof'] = worktree_proof
                if not reason and not info['directory']:
                    item['content_sha256'] = fs.content_snapshot(item)
            if marker_proof and not reason:
                item['git_marker_proof'] = marker_proof
                item['content_sha256'] = fs.content_snapshot(item)
            if not reason and info.get('filesystem') == 'exFAT' and not info['directory']:
                try:
                    item['content_sha256'] = fs.content_snapshot(item)
                except (OSError, ValueError) as exc:
                    item.update(decision='excluded', reason='content_snapshot_unavailable',
                                snapshot_error={'type': type(exc).__name__,
                                                'winerror': getattr(exc, 'winerror', None)})
            item_text = encoded(item).decode()
            row_sha = hashlib.sha256(item_text.encode()).hexdigest()
            ordinal = start_ordinal + offset
            row_mac = hmac.new(self.key, encoded([transaction, ordinal, row_sha]), 'sha256').hexdigest()
            size = int(item.get('size', 0)) if not item.get('directory') else 0
            records.append((transaction, ordinal, path_key(path), str(path), item_text, item['decision'],
                            size, int(bool(item.get('directory'))), row_sha, row_mac))
            if item['decision'] == 'candidate':
                candidate_count += 1; candidate_bytes += size
            else:
                excluded_count += 1
            diagnostics.append({key: item.get(key) for key in ('path', 'decision', 'reason', 'size', 'kind')})
        return records, diagnostics, candidate_count, candidate_bytes, excluded_count

    @staticmethod
    def _manifest_header(row):
        return {'host': row['host'], 'policy': row['policy'], 'transaction_id': row['transaction_id'],
                'created_at': row['manifest_created_at'], 'workspace': row['workspace']}

    def _manifest_digest(self, connection, row, validate=True):
        checksum = hashlib.sha256(encoded(self._manifest_header(row)) + b'\n')
        for item in connection.execute('''SELECT ordinal,item_json,row_sha256,row_mac FROM manifest
                                          WHERE transaction_id=? ORDER BY ordinal''', (row['transaction_id'],)):
            actual = hashlib.sha256(item['item_json'].encode()).hexdigest()
            expected_mac = hmac.new(self.key, encoded([row['transaction_id'], item['ordinal'], actual]), 'sha256').hexdigest()
            if validate and (actual != item['row_sha256'] or not hmac.compare_digest(expected_mac, item['row_mac'])):
                raise CleanupError('review_mismatch', 'Reviewed manifest row failed integrity validation')
            checksum.update(actual.encode() + b'\n')
        return checksum.hexdigest()

    def _apply_rows(self, connection, transaction):
        """Exhaust each bounded SELECT before yielding: no WAL snapshot across commits."""
        for phase in range(3):
            yield from self._apply_phase_rows(connection, transaction, phase)

    def _apply_phase_rows(self, connection, transaction, phase):
        position = None
        while True:
            condition = '' if position is None else ' AND (directory,-LENGTH(path),path) > (?,?,?)'
            parameters = ((transaction, phase, BATCH_SIZE) if position is None else
                          (transaction, phase, *position, BATCH_SIZE))
            cursor = connection.execute('''SELECT ordinal,item_json,result,deleted_bytes,
                directory,-LENGTH(path) AS length_key,path,row_sha256,row_mac FROM manifest
                WHERE transaction_id=? AND decision='candidate'
                AND COALESCE(json_extract(item_json,'$.worktree_phase'),0)=? ''' + condition +
                ' ORDER BY directory,-LENGTH(path),path LIMIT ?', parameters)
            try:
                rows = cursor.fetchall()
            finally:
                cursor.close()
            if not rows:
                return
            last = rows[-1]
            position = (last['directory'], last['length_key'], last['path'])
            for row in rows:
                actual = hashlib.sha256(row['item_json'].encode()).hexdigest()
                mac = hmac.new(self.key, encoded([transaction, row['ordinal'], actual]), 'sha256').hexdigest()
                if actual != row['row_sha256'] or not hmac.compare_digest(mac, row['row_mac']):
                    raise CleanupError('review_mismatch', 'Reviewed manifest row failed integrity validation')
                yield row

    def review(self, transaction):
        connection = self.connect()
        try:
            row = self._row(connection, transaction)
            if row['state'] != 'open':
                raise CleanupError('review_frozen', 'This snapshot has already been reviewed')
            roots, workspace = json.loads(row['roots_json']), Path(row['workspace'])
            registrations, created_at = self._registrations(connection, transaction), now()
            disposable_roots = []
            git_marker_paths = []
            verified_worktrees = set()
            self.historyless_roots = sorted(
                {self._historyless_scope(Path(registration['path'])) for registration in registrations.values()
                 if registration.get('allow_historyless_git')}, key=lambda root: len(str(root)))
            for registration in registrations.values():
                if registration.get('worktree_json'):
                    proof = json.loads(registration['worktree_json'])
                    if proof['root'] not in verified_worktrees:
                        worktrees.validate(Path(proof['root']), self._temp_roots(), proof)
                        verified_worktrees.add(proof['root'])
                    disposable_roots.append(registration['path'])
                    continue
                if registration.get('git_marker_json'):
                    proof = json.loads(registration['git_marker_json'])
                    git_markers.validate(Path(registration['path']), proof)
                    git_marker_paths.append(registration['path'])
                    continue
                if registration.get('retirement_json'):
                    proof = json.loads(registration['retirement_json'])
                    retirement.validate(Path(registration['path']), proof['evidence'], proof)
                    disposable_roots.append(registration['path'])
                    continue
                if not registration['allow_disposable_repository']:
                    continue
                root = Path(registration['path'])
                self._validate_disposable_repository(
                    root, registration['repository_identity'], require_git=True)
                disposable_roots.append(str(root))
            connection.execute('DELETE FROM manifest WHERE transaction_id=?', (transaction,))
            connection.execute('UPDATE transactions SET manifest_created_at=? WHERE transaction_id=?',
                               (created_at, transaction))
            self._set_progress(connection, transaction, 'review', 'inventory')
            connection.commit()
            ordinal = candidate_count = candidate_bytes = excluded_count = processed_bytes = 0
            diagnostics, batch = [], []
            self._clear_repo_caches()
            for info in self.scan(roots, disposable_roots, git_marker_paths):
                batch.append(info)
                if len(batch) < BATCH_SIZE:
                    continue
                records, notes, count, size, excluded = self._classify_batch(
                    connection, transaction, workspace, roots, registrations, batch, ordinal)
                connection.executemany('''INSERT INTO manifest
                    (transaction_id,ordinal,path_key,path,item_json,decision,size,directory,row_sha256,row_mac)
                    VALUES (?,?,?,?,?,?,?,?,?,?)''', records)
                ordinal += len(records); candidate_count += count; candidate_bytes += size; excluded_count += excluded
                processed_bytes += sum(int(item.get('size', 0)) for item in batch if not item.get('directory'))
                diagnostics.extend(notes[:max(0, 100 - len(diagnostics))])
                self._set_progress(connection, transaction, 'review', 'inventory', ordinal, None, processed_bytes)
                connection.commit(); batch.clear()
            if batch:
                records, notes, count, size, excluded = self._classify_batch(
                    connection, transaction, workspace, roots, registrations, batch, ordinal)
                connection.executemany('''INSERT INTO manifest
                    (transaction_id,ordinal,path_key,path,item_json,decision,size,directory,row_sha256,row_mac)
                    VALUES (?,?,?,?,?,?,?,?,?,?)''', records)
                ordinal += len(records); candidate_count += count; candidate_bytes += size; excluded_count += excluded
                diagnostics.extend(notes[:max(0, 100 - len(diagnostics))])
            row = self._row(connection, transaction)
            manifest_sha = self._manifest_digest(connection, row)
            connection.execute('''UPDATE transactions SET state='reviewed', manifest_sha256=?,
                candidate_count=?,candidate_bytes=?,excluded_count=? WHERE transaction_id=?''',
                               (manifest_sha, candidate_count, candidate_bytes, excluded_count, transaction))
            connection.execute('DELETE FROM baseline WHERE transaction_id=?', (transaction,))
            self._clear_progress(connection, transaction); connection.commit()
            payload = self._payload(self._row(connection, transaction))
            return self.report('review', payload, manifest_path=str(self.db_path),
                               manifest_ref=f'sqlite:manifest/{transaction}', manifest_sha256=manifest_sha,
                               diagnostics=diagnostics, diagnostics_truncated=ordinal > 100)
        except BaseException:
            try:
                self._clear_progress(connection, transaction, 'interrupted'); connection.commit()
            except sqlite3.Error:
                pass
            raise
        finally:
            connection.close()

    def inspect(self, transaction, offset=0, limit=100, decision=None):
        if offset < 0 or not 1 <= limit <= 1000:
            raise CleanupError('invalid_page', 'Offset must be non-negative and limit must be 1..1000')
        if decision not in {None, 'candidate', 'excluded'}:
            raise CleanupError('invalid_filter', 'Decision must be candidate or excluded')
        connection = self.connect()
        try:
            row = self._row(connection, transaction)
            if not row['detail_retained']:
                raise CleanupError('detail_compacted', 'Detailed manifest was removed after terminal cleanup')
            clause = ' AND decision=?' if decision else ''
            parameters = (transaction, decision, limit, offset) if decision else (transaction, limit, offset)
            rows = connection.execute(f'''SELECT item_json FROM manifest WHERE transaction_id=?{clause}
                                           ORDER BY ordinal LIMIT ? OFFSET ?''', parameters)
            items = [json.loads(value['item_json']) for value in rows]
            total = connection.execute(f'SELECT COUNT(*) FROM manifest WHERE transaction_id=?{clause}',
                                       (transaction, decision) if decision else (transaction,)).fetchone()[0]
            return self.report('inspect', self._payload(row), items=items, page_items=items,
                               offset=offset, limit=limit,
                               total_items=total, next_offset=offset + len(items) if offset + len(items) < total else None)
        finally:
            connection.close()

    def _ticket_mac(self, ticket):
        fields = [ticket[key] for key in ('ticket_id', 'transaction_id', 'host', 'policy',
                                          'manifest_sha256', 'candidate_count', 'issued_at')]
        return hmac.new(self.key, encoded(fields), 'sha256').hexdigest()

    def ticket(self, transaction, manifest_sha256):
        connection = self.connect()
        try:
            row = self._row(connection, transaction)
            if row['state'] != 'reviewed':
                raise CleanupError('review_required', 'A reviewed snapshot is required; ticket already issued or unavailable')
            actual = self._manifest_digest(connection, row)
            if manifest_sha256 != actual or row['manifest_sha256'] != manifest_sha256:
                raise CleanupError('review_mismatch', 'Pass the hash from the reviewed manifest')
            candidate_count = connection.execute(
                "SELECT COUNT(*) FROM manifest WHERE transaction_id=? AND decision='candidate'", (transaction,)).fetchone()[0]
            ticket_id = secrets.token_hex(32)
            ticket = {'ticket_id': ticket_id, 'transaction_id': transaction, 'host': host(), 'policy': POLICY,
                      'manifest_sha256': manifest_sha256, 'candidate_count': candidate_count, 'issued_at': now()}
            connection.execute('''INSERT INTO tickets
                (ticket_id,transaction_id,host,policy,manifest_sha256,candidate_count,state,issued_at,ticket_mac)
                VALUES (?,?,?,?,?,?,'issued',?,?)''',
                               (ticket_id, transaction, ticket['host'], POLICY, manifest_sha256,
                                candidate_count, ticket['issued_at'], self._ticket_mac(ticket)))
            connection.execute("UPDATE transactions SET state='ticketed',ticket_id=?,progress_updated_at=? WHERE transaction_id=?",
                               (ticket_id, now(), transaction)); connection.commit()
            return self.report('ticket', self._payload(self._row(connection, transaction)), ticket_id=ticket_id,
                               manifest_sha256=manifest_sha256, ticket_state='issued')
        finally:
            connection.close()

    def _ticket(self, connection, ticket_id):
        row = connection.execute('SELECT * FROM tickets WHERE ticket_id=?', (ticket_id,)).fetchone()
        if row is None:
            raise CleanupError('ticket_terminal', 'Ticket is unknown, already applied, or revoked')
        ticket = dict(row)
        if (ticket['host'] != host() or ticket['policy'] != POLICY or
                not hmac.compare_digest(self._ticket_mac(ticket), ticket['ticket_mac'])):
            raise CleanupError('invalid_state', 'Ticket host, policy, or integrity validation failed')
        return ticket

    def _verify_ticket_membership(self, connection, ticket, transaction_row):
        compaction = self._compaction(ticket)
        if compaction is None:
            if self._manifest_digest(connection, transaction_row) != ticket['manifest_sha256']:
                raise CleanupError('review_mismatch', 'Reviewed manifest changed')
            resolved = 0
        else:
            remaining_sha256, remaining = self._remaining_digest(connection, ticket['transaction_id'])
            if (remaining_sha256 != compaction['remaining_sha256']
                    or remaining != compaction['remaining']):
                raise CleanupError('review_mismatch', 'Compacted manifest changed')
            resolved = compaction['resolved_candidates']
        count = connection.execute(
            "SELECT COUNT(*) FROM manifest WHERE transaction_id=? AND decision='candidate'",
            (ticket['transaction_id'],)).fetchone()[0]
        if count + resolved != ticket['candidate_count']:
            raise CleanupError('ticket_mismatch', 'Ticket membership differs from review')

    def _remaining_digest(self, connection, transaction):
        """Integrity-check every retained row and hash its (ordinal, row hash) pair."""
        checksum, count = hashlib.sha256(), 0
        for item in connection.execute('''SELECT ordinal,item_json,row_sha256,row_mac FROM manifest
                                          WHERE transaction_id=? ORDER BY ordinal''', (transaction,)):
            actual = hashlib.sha256(item['item_json'].encode()).hexdigest()
            mac = hmac.new(self.key, encoded([transaction, item['ordinal'], actual]), 'sha256').hexdigest()
            if actual != item['row_sha256'] or not hmac.compare_digest(mac, item['row_mac']):
                raise CleanupError('review_mismatch', 'Reviewed manifest row failed integrity validation')
            checksum.update(f"{item['ordinal']}:{actual}\n".encode())
            count += 1
        return checksum.hexdigest(), count

    def _compaction_mac(self, ticket, record):
        fields = [ticket['ticket_id'], ticket['manifest_sha256'], record['remaining_sha256'],
                  record['remaining'], record['resolved_candidates'], record['resolved_counts']]
        return hmac.new(self.key, encoded(fields), 'sha256').hexdigest()

    def _compaction(self, ticket):
        if not ticket.get('compaction_json'):
            return None
        record = json.loads(ticket['compaction_json'])
        if not hmac.compare_digest(self._compaction_mac(ticket, record), record.get('mac', '')):
            raise CleanupError('invalid_state', 'Ticket compaction checkpoint failed integrity validation')
        return record

    def compact_resolved(self, connection, ticket_id):
        """Drop rows a partially applied ticket no longer needs, under a signed checkpoint.

        The first compaction proves the full reviewed digest; retries then verify the
        retained rows against the checkpoint. Returns the number of rows removed."""
        connection.commit()
        connection.execute('BEGIN IMMEDIATE')
        try:
            ticket = self._ticket(connection, ticket_id)
            if ticket['state'] != 'partially_applied':
                connection.rollback()
                return 0
            transaction = ticket['transaction_id']
            self._verify_ticket_membership(connection, ticket, self._row(connection, transaction))
            prior = self._compaction(ticket) or {'resolved_counts': {}}
            counts = dict(prior['resolved_counts'])
            for row in connection.execute(f'''SELECT result,COUNT(*) count FROM manifest WHERE {RESOLVED_ROWS}
                    AND decision='candidate' GROUP BY result''', (transaction,)):
                counts[row['result']] = counts.get(row['result'], 0) + row['count']
            removed = connection.execute(f'DELETE FROM manifest WHERE {RESOLVED_ROWS}', (transaction,)).rowcount
            remaining_sha256, remaining = self._remaining_digest(connection, transaction)
            candidates = connection.execute(
                "SELECT COUNT(*) FROM manifest WHERE transaction_id=? AND decision='candidate'",
                (transaction,)).fetchone()[0]
            record = {'remaining_sha256': remaining_sha256, 'remaining': remaining,
                      'resolved_candidates': ticket['candidate_count'] - candidates, 'resolved_counts': counts}
            record['mac'] = self._compaction_mac(ticket, record)
            connection.execute('UPDATE tickets SET compaction_json=? WHERE ticket_id=?',
                               (encoded(record).decode(), ticket_id))
            connection.commit()
            return removed
        except BaseException:
            connection.rollback()
            raise

    def _flush_results(self, connection, ticket, batch, processed, processed_bytes):
        if not batch:
            return
        connection.executemany('''UPDATE manifest SET result=?,deleted_bytes=?
            WHERE transaction_id=? AND ordinal=? AND decision='candidate' ''',
                               [(result, count, ticket['transaction_id'], ordinal)
                                for ordinal, result, count in batch])
        added = sum(count for _, _, count in batch)
        connection.execute('UPDATE tickets SET deleted_bytes=deleted_bytes+? WHERE ticket_id=?',
                           (added, ticket['ticket_id']))
        connection.execute('UPDATE transactions SET deleted_bytes=deleted_bytes+? WHERE transaction_id=?',
                           (added, ticket['transaction_id']))
        self._set_progress(connection, ticket['transaction_id'], 'apply', 'deleting', processed,
                           ticket['candidate_count'], processed_bytes)
        connection.commit(); batch.clear()

    def apply(self, ticket_id, dry_run=False):
        if os.name != 'nt':
            raise CleanupError('platform_unsupported', 'Application requires Windows identity and handle disposition')
        connection = self.connect()
        worktree_apply_started = False
        try:
            ticket = self._ticket(connection, ticket_id)
            if ticket['state'] == 'expired':
                raise CleanupError('ticket_expired', 'Cleanup authority expired; create and inspect a fresh review. No target files deleted.')
            if ticket['state'] not in {'issued', 'partially_applied'}:
                raise CleanupError('ticket_terminal', 'Ticket is unknown, already applied, or revoked')
            transaction_row = self._row(connection, ticket['transaction_id'])
            self._verify_ticket_membership(connection, ticket, transaction_row)
            disposable_roots = {}
            retired_roots = {}
            linked_roots = {}
            historyless_roots = set()
            recovery = json.loads(ticket['worktree_recovery_json'] or '{}')
            for root, entry in recovery.items():
                value = [ticket_id, ticket['manifest_sha256'], root, entry['identity'], entry['sha256']]
                mac = hmac.new(self.key, encoded(value), 'sha256').hexdigest()
                if not hmac.compare_digest(mac, entry['mac']):
                    raise CleanupError('review_mismatch', 'Invalid worktree marker recovery identity')
            for record in connection.execute("""SELECT item_json FROM manifest
                    WHERE transaction_id=? AND decision='candidate'""", (ticket['transaction_id'],)):
                item = json.loads(record['item_json'])
                if item.get('historyless_git_root'):
                    historyless_roots.add(fs.canonical(item['historyless_git_root']))
                root = item.get('disposable_repository_root')
                identity = item.get('disposable_repository_identity')
                proof = item.get('retirement_proof')
                linked = item.get('worktree_proof')
                if linked:
                    if item['path'] != linked['root'] or digest(linked) != item.get('worktree_proof_sha256'):
                        raise CleanupError('review_mismatch', 'Invalid signed worktree root proof')
                    linked_roots[linked['root']] = linked
                if proof:
                    if (item['path'] != item.get('retired_repository_root')
                            or digest(proof) != item.get('retirement_proof_sha256')):
                        raise CleanupError('review_mismatch', 'Invalid signed retirement root proof')
                    retired_roots[item['path']] = proof
                if item.get('allow_disposable_repository') and root and identity:
                    if root in disposable_roots and disposable_roots[root] != identity:
                        raise CleanupError('review_mismatch', 'Disposable repository identity is inconsistent')
                    disposable_roots[root] = identity
            for root, identity in disposable_roots.items():
                linked = next((proof for proof in linked_roots.values()
                               if root in (proof['root'], proof['metadata'])), None)
                if linked:
                    if root == linked['root']:
                        worktrees.validate(Path(root), self._temp_roots(), linked,
                            require_git=ticket['state'] == 'issued', restored=recovery.get(root))
                    continue
                if root in retired_roots:
                    if os.path.lexists(root):
                        proof = retired_roots[root]
                        retirement.validate(Path(root), proof['evidence'], proof,
                                            require_git=ticket['state'] == 'issued')
                    continue
                if os.path.lexists(root):
                    self._validate_disposable_repository(
                        root, identity, require_git=ticket['state'] == 'issued')
            if not dry_run:
                connection.execute("UPDATE tickets SET state='partially_applied' WHERE ticket_id=?", (ticket_id,))
                connection.execute("UPDATE transactions SET state='partially_applied' WHERE transaction_id=?",
                                   (ticket['transaction_id'],))
                self._set_progress(connection, ticket['transaction_id'], 'apply', 'deleting', 0,
                                   ticket['candidate_count'], ticket['deleted_bytes']); connection.commit()
                worktree_apply_started = True
                if ticket['state'] == 'partially_applied':
                    for proof in linked_roots.values():
                        self._restore_worktree_marker(connection, ticket, proof, recovery)
            self.historyless_roots = sorted(historyless_roots, key=lambda root: len(str(root)))
            self._clear_repo_caches()
            diagnostics, result_counts, batch = [], Counter(), []
            processed, processed_bytes = 0, ticket['deleted_bytes']
            ancestors = fs.AncestorChain()
            rows = self._apply_rows(connection, ticket['transaction_id'])
            for row in rows:
                prior = row['result']
                if not dry_run and prior and prior not in RETRY:
                    result_counts[prior] += 1; processed += 1
                    continue
                item = json.loads(row['item_json'])
                path = fs.canonical(item['path'])
                linked = linked_roots.get(item.get('worktree_root'))
                if item.get('worktree_root'):
                    if not linked or digest(linked) != item.get('worktree_proof_sha256'):
                        raise CleanupError('review_mismatch', 'Worktree member lacks its signed root proof')
                    if path == Path(linked['root'])/'.git' and linked['root'] in recovery:
                        restored = recovery[linked['root']]
                        if restored['sha256'] != item.get('content_sha256'):
                            raise CleanupError('review_mismatch', 'Restored Git binding content differs')
                        item = {**item, 'identity': restored['identity']}
                disposable_root = item.get('disposable_repository_root')
                allow_disposable = bool(
                    item.get('allow_disposable_repository') and disposable_root and
                    item.get('disposable_repository_identity') == disposable_roots.get(disposable_root) and
                    fs.within(path, fs.canonical(disposable_root)))
                retired_root = item.get('retired_repository_root')
                if retired_root:
                    proof = retired_roots.get(retired_root)
                    if (not proof or digest(proof) != item.get('retirement_proof_sha256')
                            or not allow_disposable):
                        raise CleanupError('review_mismatch', 'Retired member is not bound to a signed root proof')
                marker_proof = item.get('git_marker_proof')
                marker_valid = False
                if marker_proof:
                    try:
                        git_markers.validate(path, marker_proof)
                        marker_valid = bool(item.get('content_sha256'))
                    except (ValueError, OSError):
                        pass
                # delete_exact verifies every ancestor through held handles, so
                # the path-based ancestor walk would only repeat that check.
                reason = self.protection(path, allow_git_marker=marker_valid, check_ancestors=False,
                                         directory=bool(item['directory']))
                if allow_disposable and reason in {'repository_root', 'filesystem_or_repository_metadata'}:
                    reason = None
                if (reason in {'repository_root', 'filesystem_or_repository_metadata'}
                        and item.get('historyless_git_marker_member')
                        and self._historyless_override(path) == fs.canonical(item['historyless_git_root'])):
                    reason = None
                if not reason and not allow_disposable and not marker_valid:
                    reason = self.git_reason(path, bool(item['directory']))
                blocked = worktrees.before_member(item, linked) if linked else None
                result, count = (('protected', 0) if reason else (blocked, 0) if blocked else
                                 fs.delete_exact(item, dry_run=dry_run, ancestors=ancestors))
                result_counts[result] += 1; processed += 1
                if len(diagnostics) < 100:
                    diagnostics.append({'path': str(path), 'result': result})
                if not dry_run:
                    batch.append((row['ordinal'], result, count)); processed_bytes += count
                    if len(batch) >= BATCH_SIZE:
                        self._flush_results(connection, ticket, batch, processed, processed_bytes)
                    if linked and path == Path(linked['root']):
                        self._flush_results(connection, ticket, batch, processed, processed_bytes)
                        ancestors.close()
                        self._restore_worktree_marker(connection, ticket, linked, recovery)
            ancestors.close()
            if not dry_run:
                self._flush_results(connection, ticket, batch, processed, processed_bytes)
                self._verify_ticket_membership(connection, ticket, transaction_row)
                unresolved = connection.execute("""SELECT COUNT(*) FROM manifest WHERE transaction_id=?
                    AND decision='candidate' AND (result IS NULL OR result IN ('locked','failed','not_empty'))""",
                                                (ticket['transaction_id'],)).fetchone()[0]
                ticket_state = 'applied' if unresolved == 0 else 'partially_applied'
                connection.execute('UPDATE tickets SET state=? WHERE ticket_id=?', (ticket_state, ticket_id))
                connection.execute('UPDATE transactions SET state=? WHERE transaction_id=?',
                                   (ticket_state, ticket['transaction_id']))
                self._clear_progress(connection, ticket['transaction_id']); connection.commit()
                if ticket_state == 'partially_applied':
                    self.compact_resolved(connection, ticket_id)
            else:
                self._verify_ticket_membership(connection, ticket, transaction_row)
                ticket_state = ticket['state']
            result_counts = self._result_counts(connection, ticket['transaction_id']) if not dry_run else dict(result_counts)
            payload = self._payload(self._row(connection, ticket['transaction_id']))
            current_ticket = self._ticket(connection, ticket_id)
            result = self.report('apply', payload, ticket_id=ticket_id, dry_run=dry_run,
                                 ticket_state=ticket_state, result_counts=result_counts,
                                 deleted_bytes=current_ticket['deleted_bytes'], diagnostics=diagnostics,
                                 diagnostics_truncated=ticket['candidate_count'] > 100,
                                 durability_batch_size=BATCH_SIZE)
            if ticket_state == 'applied' and not dry_run:
                self.finish(connection, payload, current_ticket, result)
            return result
        except BaseException:
            if 'ancestors' in locals():
                ancestors.close()
            if 'ticket' in locals() and not dry_run:
                try:
                    if worktree_apply_started:
                        for proof in locals().get('linked_roots', {}).values():
                            self._restore_worktree_marker(connection, ticket, proof, recovery)
                    self._clear_progress(connection, ticket['transaction_id'], 'interrupted'); connection.commit()
                except sqlite3.Error:
                    pass
            raise
        finally:
            connection.close()

    def _restore_worktree_marker(self, connection, ticket, proof, recovery):
        restored = worktrees.restore_marker_if_needed(proof)
        if restored is None:
            return
        value = [ticket['ticket_id'], ticket['manifest_sha256'], proof['root'],
                 restored['identity'], restored['sha256']]
        restored['mac'] = hmac.new(self.key, encoded(value), 'sha256').hexdigest()
        recovery[proof['root']] = restored
        connection.execute('UPDATE tickets SET worktree_recovery_json=? WHERE ticket_id=?',
                           (encoded(recovery).decode(), ticket['ticket_id']))
        connection.execute("UPDATE manifest SET result='not_empty' WHERE transaction_id=? AND path_key=?",
                           (ticket['transaction_id'], path_key(Path(proof['root'])/'.git')))
        connection.commit()

    @staticmethod
    def _result_counts(connection, transaction):
        counts = {row['result']: row['count'] for row in connection.execute('''SELECT result,COUNT(*) count
            FROM manifest WHERE transaction_id=? AND decision='candidate' AND result IS NOT NULL GROUP BY result''',
                                                                           (transaction,))}
        ticket = connection.execute('SELECT compaction_json FROM tickets WHERE transaction_id=?',
                                    (transaction,)).fetchone()
        if ticket and ticket['compaction_json']:  # report-only; membership checks verify its MAC
            for result, count in json.loads(ticket['compaction_json'])['resolved_counts'].items():
                counts[result] = counts.get(result, 0) + count
        return counts

    def finish(self, connection, payload, ticket, result):
        transaction = payload['transaction_id']
        counts, completed = result.get('result_counts') or self._result_counts(connection, transaction), now()
        connection.execute('''UPDATE transactions SET state=?,completed_at=?,detail_retained=0,
            result_counts_json=?,deleted_bytes=?,active_operation=NULL,progress_phase='complete',owner_pid=NULL
            WHERE transaction_id=?''',
                           (ticket['state'], completed, encoded(counts).decode(), ticket['deleted_bytes'], transaction))
        connection.execute('UPDATE tickets SET completed_at=? WHERE ticket_id=?', (completed, ticket['ticket_id']))
        connection.execute('DELETE FROM baseline WHERE transaction_id=?', (transaction,))
        connection.execute('DELETE FROM registrations WHERE transaction_id=?', (transaction,))
        connection.execute('DELETE FROM manifest WHERE transaction_id=?', (transaction,))
        old = [row['transaction_id'] for row in connection.execute('''SELECT transaction_id FROM transactions
            WHERE completed_at IS NOT NULL ORDER BY completed_at DESC LIMIT -1 OFFSET 100''')]
        if old:
            connection.executemany('DELETE FROM transactions WHERE transaction_id=?', [(value,) for value in old])
        connection.commit(); connection.execute('PRAGMA wal_checkpoint(TRUNCATE)')

    def revoke(self, ticket_id):
        connection = self.connect()
        try:
            ticket = self._ticket(connection, ticket_id)
            if ticket['state'] not in {'issued', 'partially_applied'}:
                raise CleanupError('ticket_terminal', 'Ticket is already terminal')
            connection.execute("UPDATE tickets SET state='revoked' WHERE ticket_id=?", (ticket_id,))
            connection.execute("UPDATE transactions SET state='revoked' WHERE transaction_id=?",
                               (ticket['transaction_id'],)); connection.commit()
            ticket = self._ticket(connection, ticket_id)
            payload = self._payload(self._row(connection, ticket['transaction_id']))
            result = self.report('revoke', payload, ticket_id=ticket_id, ticket_state='revoked',
                                 deleted_bytes=ticket['deleted_bytes'])
            self.finish(connection, payload, ticket, result)
            return result
        finally:
            connection.close()

    def legacy_path(self, transaction):
        if not re.fullmatch(r'[a-f0-9]{32}', transaction):
            raise CleanupError('invalid_id', 'Expected a helper-issued transaction identifier')
        return self.root / (transaction + '.json')

    def discard_legacy(self, transaction, reason):
        if not reason.strip():
            raise CleanupError('discard_reason_required', 'Record why the unissued transaction is abandoned')
        path = self.legacy_path(transaction)
        # Block legacy operations and new launches during the short rewrite, but
        # preserve already running operations on independently claimed roots.
        with self._legacy_lock():
            fs.check_chain(path)
            before = fs.identity(path)
            payload, original_hash = legacy.open_snapshot(path, self.key, host())
            if payload['transaction_id'] != transaction:
                raise CleanupError('invalid_state', 'Legacy transaction identity mismatch')
            roots = [fs.canonical(value) for value in payload['roots']]
            with self._coordination_lock():
                if any(self._roots_overlap(roots, [fs.canonical(value) for value in claim['roots']])
                       for claim in self._live_claims()):
                    raise CleanupError('target_busy', 'A live cleanup operation overlaps the legacy snapshot roots')
            for ticket_path in self.root.glob('*.json'):
                if not re.fullmatch(r'[a-f0-9]{64}', ticket_path.stem):
                    continue
                fs.check_chain(ticket_path)
                with ticket_path.open('rb') as stream:
                    stream.seek(max(0, ticket_path.stat().st_size - 1024 * 1024))
                    tail = stream.read()
                if ('"transaction_id":"' + transaction + '"').encode() in tail:
                    raise CleanupError('discard_ticket_exists', 'Legacy ticket exists; use its revoke procedure')
            summary = {key: payload[key] for key in ('host', 'policy', 'transaction_id', 'workspace',
                                                     'created_at', 'discovery_coverage')}
            summary.update(state='discarded', completed_at=now(), discard_reason=reason,
                           original_sha256=original_hash, original_bytes=before['size'])
            envelope = encoded({'payload': summary,
                                'mac': hmac.new(self.key, encoded(summary), 'sha256').hexdigest()})
            pending = path.with_suffix('.' + secrets.token_hex(8) + '.discard.pending')
            fs.check_chain(pending)
            try:
                with pending.open('xb') as stream:
                    stream.write(envelope); stream.flush(); os.fsync(stream.fileno())
                current = fs.identity(path)
                if any(current[key] != before[key] for key in ('identity', 'size', 'mtime')):
                    raise CleanupError('state_changed', 'Legacy snapshot changed during discard')
                os.replace(pending, path)
            finally:
                pending.unlink(missing_ok=True)
            return {'ok': True, 'operation': 'discard', 'transaction_id': transaction,
                    'state': 'discarded', 'legacy': True, 'target_files_deleted': 0,
                    'state_bytes_removed': before['size'] - len(envelope),
                    'warnings': [], 'errors': [], 'failure_kind': None}

    def discard(self, transaction, reason):
        if not reason.strip():
            raise CleanupError('discard_reason_required', 'Record why the unissued transaction is abandoned')
        connection = self.connect()
        try:
            row = self._row(connection, transaction)
            if (row['state'] not in {'open', 'reviewed'} or row['ticket_id']
                    or connection.execute('SELECT 1 FROM tickets WHERE transaction_id=?', (transaction,)).fetchone()):
                raise CleanupError('discard_ticket_exists', 'Only unissued open/reviewed transactions may be discarded')
            connection.execute('UPDATE transactions SET discard_reason=? WHERE transaction_id=?',
                               (reason, transaction))
            payload = self._payload(self._row(connection, transaction))
            self.finish(connection, payload,
                        {'state': 'discarded', 'ticket_id': None, 'deleted_bytes': 0},
                        {'result_counts': {}})
            return self.report('discard', self.txn(transaction), target_files_deleted=0, discard_reason=reason)
        finally:
            connection.close()

    def state_inventory(self):
        connection = self.connect()
        try:
            transactions = [dict(row) for row in connection.execute('''SELECT transaction_id,workspace,state,
                created_at,detail_retained,ticket_id,active_operation,owner_pid FROM transactions
                WHERE detail_retained=1 ORDER BY created_at''')]
            for table in ('baseline', 'manifest'):
                counts = {row[0]: row[1] for row in connection.execute(
                    f'SELECT transaction_id,COUNT(*) FROM {table} GROUP BY transaction_id')}
                for transaction in transactions:
                    transaction[table + '_rows'] = counts.get(transaction['transaction_id'], 0)
            with self._coordination_lock():
                live = self._live_claims()
            files = [{'name': path.name, 'bytes': path.stat().st_size}
                     for path in self.root.iterdir() if path.is_file()]
            return {'ok': True, 'operation': 'state-inventory', 'state_root': str(self.root),
                    'state_bytes': sum(item['bytes'] for item in files), 'files': files,
                    'unfinished_transactions': transactions, 'live_claims': live,
                    'warnings': ['Seven-day authority expiry trims metadata only; live root claims are preserved. Expired work requires a fresh review.'],
                    'errors': [], 'failure_kind': None}
        finally:
            connection.close()

    def status(self, transaction=None):
        connection = self.connect()
        try:
            if transaction is None:
                row = connection.execute('''SELECT * FROM transactions ORDER BY
                    CASE WHEN active_operation IS NULL THEN 1 ELSE 0 END, progress_updated_at DESC, created_at DESC
                    LIMIT 1''').fetchone()
                if row is None:
                    return {'ok': True, 'operation': 'status', 'transaction_id': None, 'state': 'empty',
                            'progress': None, 'warnings': [], 'errors': [], 'failure_kind': None}
                if row['host'] != host() or row['policy'] != POLICY:
                    raise CleanupError('invalid_state', 'Host or policy mismatch')
            else:
                row = self._row(connection, transaction)
            payload = self._payload(row)
            ticket = connection.execute('SELECT * FROM tickets WHERE transaction_id=?',
                                        (row['transaction_id'],)).fetchone()
            progress = {'operation': row['active_operation'], 'phase': row['progress_phase'],
                        'processed_items': row['progress_processed'], 'total_items': row['progress_total'],
                        'processed_bytes': row['progress_bytes'], 'updated_at': row['progress_updated_at'],
                        'owner_pid': row['owner_pid']}
            return self.report('status', payload, ticket_id=ticket['ticket_id'] if ticket else None,
                               ticket_state=ticket['state'] if ticket else None,
                               result_counts=(self._result_counts(connection, row['transaction_id'])
                                              if row['detail_retained'] else payload['result_counts']),
                               deleted_bytes=ticket['deleted_bytes'] if ticket else payload['deleted_bytes'],
                               detailed_state_retained=bool(row['detail_retained']), progress=progress,
                               state_database=str(self.db_path), residual_helper_files=[])
        finally:
            connection.close()

    @staticmethod
    def report(operation, payload, items=(), **extra):
        from .retention import deadline, TERMINAL
        candidates = [item for item in items if item.get('decision') == 'candidate']
        return {'ok': True, 'operation': operation, 'transaction_id': payload['transaction_id'],
                'workspace': payload['workspace'], 'state': payload['state'],
                'expires_at': None if payload['state'] in TERMINAL else deadline(payload).isoformat(),
                'discovery_coverage': payload['discovery_coverage'],
                'candidate_count': payload.get('candidate_count', len(candidates)),
                'candidate_bytes': payload.get('candidate_bytes', sum(item.get('size', 0) for item in candidates
                                                                      if not item.get('directory'))),
                'excluded_count': payload.get('excluded_count', len(items) - len(candidates)),
                'result_counts': payload.get('result_counts', {}), 'deleted_bytes': payload.get('deleted_bytes', 0),
                'manifest_sha256': payload.get('manifest_sha256'),
                'warnings': [], 'errors': [], 'failure_kind': None, **extra}
