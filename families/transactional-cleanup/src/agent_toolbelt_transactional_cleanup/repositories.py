"""Read-only questions about a Git directory on disk, shared by every cleanup route:
what it is, whether it stands alone and which work trees elsewhere depend on it."""
from __future__ import annotations

import os
from pathlib import Path
import stat

from . import filesystem as fs

ENTRY_LIMIT = 10000
# Top-level Git directory entries that name history, staged work or another
# repository. Any of them means the directory is not a refless clone.
REFLESS_FORBIDDEN = frozenset({'head', 'orig_head', 'fetch_head', 'merge_head', 'packed-refs',
                               'index', 'logs', 'worktrees', 'modules', 'commondir', 'gitdir'})


def objectless_tree(directory, top_level_links_forbidden=True):
    """Bounded walk that never follows links: False if any object file (or a
    link) exists under an objects directory, or a top-level commondir/gitdir
    delegates this Git directory to another repository."""
    seen, pending = 0, [(directory, False)]
    while pending:
        current, in_objects = pending.pop()
        with os.scandir(current) as entries:
            for entry in entries:
                seen += 1
                if seen > ENTRY_LIMIT:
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


def pointer_within(source, value, scope):
    target = Path(value.strip())
    target = fs.canonical(target if target.is_absolute() else source.parent / target)
    return fs.within(target, scope)


def self_contained(marker, scope):
    """True when a Git directory's object store and every work tree it serves
    lie inside scope: no commondir delegation out of scope, no alternates
    outside scope, and no linked worktree registered outside scope."""
    for name in ('commondir', 'gitdir'):
        pointer = marker / name
        if os.path.lexists(pointer):
            if not pointer.is_file() or not pointer_within(
                    pointer, pointer.read_text(encoding='utf-8'), scope if name == 'gitdir' else marker):
                return False
    alternates = marker / 'objects' / 'info' / 'alternates'
    if os.path.lexists(alternates):
        for line in alternates.read_text(encoding='utf-8').splitlines():
            if line.strip() and not line.startswith('#') and not pointer_within(
                    marker / 'objects' / 'x', line, scope):
                return False
    worktrees_dir = marker / 'worktrees'
    if worktrees_dir.is_dir():
        for entry in os.scandir(worktrees_dir):
            gitdir = Path(entry.path) / 'gitdir'
            if os.path.lexists(gitdir):
                target = gitdir.read_text(encoding='utf-8').strip()
                if target and not pointer_within(gitdir, target, scope):
                    return False
    return True


def external_worktrees(marker, scope):
    """Live linked worktrees this Git directory serves outside scope. A
    registration whose work tree no longer exists is stale (git worktree prune
    would drop it) and does not count, unless it is locked (an unmounted drive);
    an unreadable one fails closed."""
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
            if not target or pointer_within(gitdir, target, scope):
                continue
            pointer = Path(target)
            pointer = pointer if pointer.is_absolute() else gitdir.parent / pointer
            if os.path.lexists(pointer) or os.path.lexists(Path(entry.path) / 'locked'):
                found.append(str(fs.canonical(pointer.parent)))
        except (OSError, ValueError, UnicodeDecodeError):
            found.append(entry.path)
    return found


def is_bare_repository(path):
    """A folder that is itself a Git directory (git init --bare, a mirror):
    its own HEAD, objects and refs, no .git entry and no delegation elsewhere."""
    try:
        return ((path / 'HEAD').is_file() and (path / 'objects').is_dir() and (path / 'refs').is_dir()
                and not any(fs.reparse(path / name) for name in ('HEAD', 'objects', 'refs'))
                and not os.path.lexists(path / '.git') and not os.path.lexists(path / 'commondir'))
    except OSError:
        return False


def refless_clone(marker):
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
                    if seen > ENTRY_LIMIT:
                        return False
                    name = entry.name.casefold()
                    if current == marker and name in REFLESS_FORBIDDEN:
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


def nested_service(directory, scope, known):
    """Whether directory lies in a repository nested below scope that serves a live
    worktree outside scope. The repository at scope itself has its own contract.
    known memoizes the answer per directory for one scan or apply."""
    if directory == scope or not fs.within(directory, scope):
        return False
    key = (directory, scope)
    if key not in known:
        markers = [directory / '.git']
        if directory != scope / '.git' and is_bare_repository(directory):
            markers.append(directory)
        try:
            serves = any(external_worktrees(marker, scope) for marker in markers)
        except OSError:
            serves = True
        known[key] = serves or nested_service(directory.parent, scope, known)
    return known[key]
