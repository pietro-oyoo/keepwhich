"""Read-only directory scan and hashing.

Nothing here writes, renames, moves or deletes. Files are opened read-only
(with O_NOATIME where the OS allows it, so access times are not touched
either), symbolic links are never followed.
"""

from __future__ import annotations

import hashlib
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

CHUNK = 1 << 20
HEAD = 64 * 1024


def safe_text(text: str) -> str:
    """File names that are not valid UTF-8 arrive with surrogate escapes; make them printable."""
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


@dataclass
class FileEntry:
    root: str  # the root as given by the user (display, printable)
    rel: str  # path relative to the root, with forward slashes (display, printable)
    abspath: str  # real path used for reading (may contain surrogate escapes)
    size: int
    mtime_ns: int
    name: str  # display, printable
    dev_ino: tuple[int, int] = (0, 0)
    root_name: str = ""  # last component of the root's real path (counts for the backup/download rule)

    @property
    def display(self) -> str:
        return f"{self.root.rstrip('/')}/{self.rel}" if self.root not in ("", ".") else self.rel


@dataclass
class ScanResult:
    files: list[FileEntry] = field(default_factory=list)
    skipped_links: int = 0
    skipped_hidden: int = 0
    skipped_empty: int = 0
    errors: list[str] = field(default_factory=list)
    inodes: set[tuple[int, int]] = field(default_factory=set)  # every regular file seen, empty/hidden included


def _open_readonly(path: str) -> int:
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    noatime = getattr(os, "O_NOATIME", 0)
    if noatime:
        try:
            return os.open(path, flags | noatime)
        except PermissionError:
            pass  # O_NOATIME needs file ownership; fall back to a plain read-only open
    return os.open(path, flags)


def read_head(path: str, limit: int = HEAD) -> bytes:
    fd = _open_readonly(path)
    with os.fdopen(fd, "rb") as fh:
        return fh.read(limit)


def sha256(path: str) -> str:
    h = hashlib.sha256()
    fd = _open_readonly(path)
    with os.fdopen(fd, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(roots: list[str], include_hidden: bool = False, include_empty: bool = False) -> ScanResult:
    result = ScanResult()
    seen: set[tuple[int, int]] = set()  # (device, inode): the same file reached through two roots counts once
    for root in roots:
        base = Path(root)
        stack = [base]
        while stack:
            current = stack.pop()
            try:
                with os.scandir(current) as it:
                    entries = sorted(it, key=lambda e: e.name)
            except OSError as exc:
                result.errors.append(f"{safe_text(str(current))}: {exc.strerror or exc}")
                continue
            for entry in entries:
                if not include_hidden and entry.name.startswith("."):
                    result.skipped_hidden += 1
                    try:  # still remember hidden files, so a report can never be written over one
                        hst = entry.stat(follow_symlinks=False)
                        if stat.S_ISREG(hst.st_mode):
                            result.inodes.add((hst.st_dev, hst.st_ino))
                    except OSError:
                        pass
                    continue
                try:
                    st = entry.stat(follow_symlinks=False)
                except OSError as exc:
                    result.errors.append(f"{safe_text(entry.path)}: {exc.strerror or exc}")
                    continue
                if stat.S_ISLNK(st.st_mode):
                    result.skipped_links += 1
                    continue
                if stat.S_ISDIR(st.st_mode):
                    stack.append(Path(entry.path))
                    continue
                if not stat.S_ISREG(st.st_mode):
                    continue
                key = (st.st_dev, st.st_ino)
                result.inodes.add(key)
                if key in seen:
                    continue
                seen.add(key)
                if st.st_size == 0 and not include_empty:
                    result.skipped_empty += 1
                    continue
                rel = os.path.relpath(entry.path, base).replace(os.sep, "/")
                result.files.append(FileEntry(
                    root=safe_text(str(root).replace(os.sep, "/")), rel=safe_text(rel),
                    abspath=os.path.realpath(entry.path), size=st.st_size, mtime_ns=st.st_mtime_ns,
                    name=safe_text(entry.name), dev_ino=key,
                    root_name=safe_text(os.path.basename(os.path.realpath(root))),
                ))
    result.files.sort(key=lambda f: (f.root, f.rel))
    return result
