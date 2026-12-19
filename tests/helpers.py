import os
import stat
import tempfile
from pathlib import Path


class TempDir:
    def __enter__(self):
        # A fixed sub-folder name: random temp names (e.g. "tmpx_bak1") could contain a word such as
        # "bak" or "old", which KeepWhich's backup-folder rule reads in the root's own name.
        self._td = tempfile.TemporaryDirectory()
        work = Path(self._td.name) / "work"
        work.mkdir()
        return work

    def __exit__(self, *exc):
        self._td.cleanup()


def make(root: Path, rel: str, content, mtime: int = 1_760_000_000) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content.encode() if isinstance(content, str) else content)
    os.utime(p, (mtime, mtime))
    return p


def snapshot(root: Path) -> dict:
    """Everything that a write, rename, move, chmod or delete would change."""
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in sorted(dirnames + filenames):
            p = Path(dirpath) / name
            st = p.lstat()
            data = p.read_bytes() if stat.S_ISREG(st.st_mode) else (os.readlink(p) if stat.S_ISLNK(st.st_mode) else None)
            snap[str(p.relative_to(root))] = (st.st_mode, st.st_size, st.st_mtime_ns, st.st_ino, data)
    return snap
