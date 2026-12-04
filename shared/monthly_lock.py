"""Local transactions for cooperating writers of a person's monthly CSVs.

Locks live in a private per-user temporary directory, outside synced data.
They are advisory and do not coordinate different machines or old clients.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
from functools import wraps
import hashlib
import os
from pathlib import Path
import stat
import threading
import unicodedata

from .person_paths import monthly_dir

_guard = threading.Lock()
_thread_locks: dict[str, threading.RLock] = {}
_active_fds: set[int] = set()
_local = threading.local()


def _before_fork():
    _guard.acquire()


def _after_fork_parent():
    _guard.release()


def _after_fork_child():
    # Never unlock an inherited open file description: it is shared with the
    # parent. Close the duplicate and rebuild process-local thread state.
    global _guard, _thread_locks, _active_fds, _local
    for fd in _active_fds:
        try:
            os.close(fd)
        except OSError:
            pass
    _guard = threading.Lock()
    _thread_locks = {}
    _active_fds = set()
    _local = threading.local()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(before=_before_fork, after_in_parent=_after_fork_parent,
                        after_in_child=_after_fork_child)


def _open_lock(directory: str) -> int:
    # /tmp is local to this host, even if TMPDIR differs between clients.
    # Do not delete lockfiles: unlinking a locked inode can let a second
    # process lock a different inode for the same tracker.
    base = Path("/tmp") / f"workout-tracker-locks-{os.getuid()}"
    base.mkdir(mode=0o700, exist_ok=True)
    directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    dir_fd = os.open(base, directory_flags)
    try:
        info = os.fstat(dir_fd)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError(f"unsafe monthly lock directory: {base}")
        name = hashlib.sha256(os.fsencode(directory)).hexdigest() + ".lock"
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(name, flags, 0o600, dir_fd=dir_fd)
        try:
            file_info = os.fstat(fd)
            if not stat.S_ISREG(file_info.st_mode) or file_info.st_uid != os.getuid() or stat.S_IMODE(file_info.st_mode) != 0o600 or file_info.st_nlink != 1:
                raise PermissionError(f"unsafe monthly lock file: {base / name}")
        except BaseException:
            os.close(fd)
            raise
        return fd
    finally:
        os.close(dir_fd)


@contextmanager
def monthly_directory_lock(directory: Path, *, create: bool = False):
    """Lock complete monthly read/modify/write operations on this host.

    ``create`` is retained for callers but never creates a tracker directory.
    Reentrancy is per thread. Local lockfiles remain in place between calls.
    """
    del create
    # macOS APFS paths may be case- and Unicode-normalization-insensitive.
    # Extra serialization on case-sensitive filesystems is safer than letting
    # aliases of the same tracker acquire different locks.
    directory = unicodedata.normalize("NFD", str(Path(directory).resolve())).casefold()
    with _guard:
        thread_lock = _thread_locks.setdefault(directory, threading.RLock())
    with thread_lock:
        held = getattr(_local, "held", None)
        if held is None:
            held = _local.held = set()
        if directory in held:
            yield
            return
        with _guard:
            fd = _open_lock(directory)
            _active_fds.add(fd)
        owner_pid = os.getpid()
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            held.add(directory)
            try:
                yield
            finally:
                if os.getpid() == owner_pid:
                    held.remove(directory)
                    fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            if os.getpid() == owner_pid:
                with _guard:
                    _active_fds.discard(fd)
                    os.close(fd)


def monthly_writer(*, create: bool = False):
    """Wrap an operation whose first argument is the tracker person."""
    def decorate(func):
        @wraps(func)
        def wrapped(person, *args, **kwargs):
            with monthly_directory_lock(monthly_dir(person), create=create):
                return func(person, *args, **kwargs)
        return wrapped
    return decorate


def monthly_path_writer(func):
    """Wrap a monthly file rewrite whose first argument is its path."""
    @wraps(func)
    def wrapped(path, *args, **kwargs):
        with monthly_directory_lock(Path(path).parent):
            return func(path, *args, **kwargs)
    return wrapped
