"""Find exact copies and probable revisions, and explain which file to keep."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .names import NameSignals, read_signals, split_name
from .scan import FileEntry, read_head, sha256

TEMP_DIR_WORDS = {"backup", "backups", "bak", "old", "vecchi", "vecchio", "tmp", "temp", "trash", "cestino",
                  "downloads", "download", "scaricati", "copia", "copie", "copy", "copies"}
TEXT_EXTENSIONS = {"txt", "md", "csv", "tsv", "json", "xml", "html", "htm", "yaml", "yml", "ini", "cfg", "toml",
                   "py", "js", "ts", "css", "sql", "tex", "rtf", "log", "svg", "dxf"}
MAX_TEXT_BYTES = 2 * 1024 * 1024


def iso(mtime_ns: int) -> str:
    return datetime.fromtimestamp(mtime_ns / 1e9, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


@dataclass
class Member:
    entry: FileEntry
    signals: NameSignals
    digest: str | None = None


@dataclass
class ExactGroup:
    digest: str
    size: int
    members: list[Member]
    keep: Member
    reasons: list[str]

    @property
    def reclaimable(self) -> int:
        return self.size * (len(self.members) - 1)


@dataclass
class RevisionGroup:
    key: str
    extension: str
    members: list[Member]  # ordered newest first (as suggested)
    keep: Member
    basis: str  # what decided the suggestion
    confidence: str  # high / medium / low
    reasons: list[str]
    similarity: float | None = None


@dataclass
class Analysis:
    files_scanned: int
    exact: list[ExactGroup] = field(default_factory=list)
    revisions: list[RevisionGroup] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- exact copies

def _dir_words(entry: FileEntry) -> set[str]:
    """Words of the root's own name and of the sub-folders, so `scan Docs Backup` and `scan .` agree.
    Folders above the root (e.g. /tmp, a user's home) are deliberately ignored."""
    parts = (entry.root_name + "/" + entry.rel).lower().split("/")[:-1]
    words = set()
    for p in parts:
        words.update(w for w in p.replace("_", " ").replace("-", " ").split())
    return words


def _keep_exact(members: list[Member], prefer: list[str]) -> tuple[Member, list[str]]:
    def in_prefer(m: Member) -> bool:
        return any(m.entry.abspath.startswith(p.rstrip("/") + "/") for p in prefer)

    def temp_dir(m: Member) -> bool:
        return bool(_dir_words(m.entry) & TEMP_DIR_WORDS)

    def key(m: Member):
        return (
            0 if in_prefer(m) else 1,
            1 if m.signals.copy_marker else 0,
            1 if temp_dir(m) else 0,
            m.entry.mtime_ns,
            m.entry.display.count("/"),
            len(m.entry.display),
            m.entry.display,
        )

    ordered = sorted(members, key=key)
    keep, others = ordered[0], ordered[1:]
    reasons = []
    if prefer and in_prefer(keep) and any(not in_prefer(o) for o in others):
        reasons.append("it is inside a folder you marked as preferred (--prefer)")
    if not keep.signals.copy_marker and any(o.signals.copy_marker for o in others):
        reasons.append("its name has no copy marker such as '(1)' or 'copy'/'copia'")
    if not temp_dir(keep) and any(temp_dir(o) for o in others):
        reasons.append("it is not in a backup, download or temporary folder")
    if all(keep.entry.mtime_ns < o.entry.mtime_ns for o in others):
        reasons.append("it has the oldest modification time, so it is most likely the original")
    if not reasons:
        reasons.append("all copies look equivalent: chosen by shortest path, then alphabetical order (tie-break only)")
    return keep, reasons


def find_exact(files: list[FileEntry], prefer: list[str], errors: list[str]) -> list[ExactGroup]:
    by_size: dict[int, list[FileEntry]] = defaultdict(list)
    for f in files:
        by_size[f.size].append(f)
    groups: list[ExactGroup] = []
    for size, same_size in by_size.items():
        if len(same_size) < 2:
            continue
        by_head: dict[bytes, list[FileEntry]] = defaultdict(list)
        for f in same_size:
            try:
                by_head[read_head(f.abspath)].append(f)
            except OSError as exc:
                errors.append(f"{f.display}: {exc.strerror or exc}")
        for candidates in by_head.values():
            if len(candidates) < 2:
                continue
            by_digest: dict[str, list[FileEntry]] = defaultdict(list)
            for f in candidates:
                try:
                    by_digest[sha256(f.abspath)].append(f)
                except OSError as exc:
                    errors.append(f"{f.display}: {exc.strerror or exc}")
            for digest, entries in by_digest.items():
                if len(entries) < 2:
                    continue
                members = [Member(e, read_signals(e.name), digest) for e in entries]
                keep, reasons = _keep_exact(members, prefer)
                members.sort(key=lambda m: (m is not keep, m.entry.display))
                groups.append(ExactGroup(digest, size, members, keep, reasons))
    groups.sort(key=lambda g: (-g.reclaimable, g.keep.entry.display))
    return groups


# ---------------------------------------------------------------- revisions

def _text(entry: FileEntry) -> str | None:
    _, ext = split_name(entry.name)
    if ext not in TEXT_EXTENSIONS or entry.size > MAX_TEXT_BYTES:
        return None
    try:
        return read_head(entry.abspath, MAX_TEXT_BYTES).decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _similarity(a: str, b: str) -> float:
    """Share of lines in common (multiset overlap, order ignored). Linear time on any input."""
    la, lb = Counter(a.splitlines()), Counter(b.splitlines())
    total = sum(la.values()) + sum(lb.values())
    if total == 0:
        return 1.0
    return 2 * sum((la & lb).values()) / total


def _rank_key(m: Member):
    s = m.signals
    return (
        s.version or (0,),
        s.date or "",
        1 if s.final else 0,
        0 if s.draft or s.copy_marker else 1,
        m.entry.mtime_ns,
    )


SIGNAL_NAMES = ["version in the name", "date in the name", "'final' marker in the name",
                "no draft/old/copy marker in the name", "modification time"]


def _deciding_signal(first: Member, second: Member) -> int:
    a, b = _rank_key(first), _rank_key(second)
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return len(SIGNAL_NAMES) - 1


def find_revisions(files: list[FileEntry], exact: list[ExactGroup]) -> list[RevisionGroup]:
    redundant = {id(m.entry) for g in exact for m in g.members if m is not g.keep}
    buckets: dict[tuple[str, str], list[Member]] = defaultdict(list)
    for f in files:
        if id(f) in redundant:
            continue
        signals = read_signals(f.name)
        if not signals.stem_key:
            continue
        _, ext = split_name(f.name)
        buckets[(signals.stem_key, ext)].append(Member(f, signals))

    groups: list[RevisionGroup] = []
    for (key, ext), members in sorted(buckets.items()):
        if len(members) < 2:
            continue
        # files whose names carry no revision signal at all and differ only by folder are not revisions
        if not any(m.signals.tokens for m in members) and len({m.entry.name.lower() for m in members}) == 1:
            continue
        ordered = sorted(members, key=lambda m: (_rank_key(m), m.entry.display), reverse=True)
        keep, runner = ordered[0], ordered[1]
        newer = [m for m in members if m.entry.mtime_ns > keep.entry.mtime_ns]
        if _rank_key(keep) == _rank_key(runner):
            basis = "nothing (tie)"
            reasons = [f"{_describe(keep)} and {_describe(runner)} cannot be told apart by name or date; "
                       "the order shown is arbitrary"]
            confidence = "low"
            groups.append(RevisionGroup(key, ext, ordered, keep, basis, confidence, reasons, None))
            continue
        signal = _deciding_signal(keep, runner)
        basis = SIGNAL_NAMES[signal]
        reasons = [f"decided by {basis}: {_describe(keep)} vs {_describe(runner)}"]
        if signal < 4 and newer:
            newest = max(newer, key=lambda m: m.entry.mtime_ns)
            reasons.append(f"note: {newest.entry.display} was modified more recently ({iso(newest.entry.mtime_ns)}); "
                           "the name says otherwise, check which one is really current")
            confidence = "medium"
        elif signal < 4:
            reasons.append("the modification times agree with the name")
            confidence = "high"
        else:
            reasons.append("the names carry no usable revision marker; only the modification time decides")
            confidence = "medium"

        similarity = None
        texts = [_text(m.entry) for m in (keep, runner)]
        if all(t is not None for t in texts):
            similarity = _similarity(texts[0], texts[1])
            if similarity < 0.3:
                reasons.append(f"contents share only {similarity:.0%} of their lines: they may be different documents "
                               "with similar names, not revisions")
                confidence = "low"
            else:
                reasons.append(f"contents share {similarity:.0%} of their lines with the runner-up")
        groups.append(RevisionGroup(key, ext, ordered, keep, basis, confidence, reasons, similarity))
    groups.sort(key=lambda g: ({"high": 0, "medium": 1, "low": 2}[g.confidence], g.key))
    return groups


def _describe(m: Member) -> str:
    bits = ", ".join(m.signals.tokens) or "no marker"
    return f"'{m.entry.name}' ({bits}; modified {iso(m.entry.mtime_ns)})"


def analyze(files: list[FileEntry], prefer: list[str] | None = None) -> Analysis:
    errors: list[str] = []
    exact = find_exact(files, prefer or [], errors)
    revisions = find_revisions(files, exact)
    return Analysis(files_scanned=len(files), exact=exact, revisions=revisions, errors=errors)
