"""Artificial folder tree for the KeepWhich demo: TEST_FITTIZIO markers only, deterministic contents and times."""

from __future__ import annotations

import io
import os
from pathlib import Path

DEMO_EPOCH = "1765843200"
DAY = 86400
BASE = 1759276800  # 2025-10-01T00:00:00Z

# Every name and every line is an artificial TEST_FITTIZIO marker: the demo contains no real documents,
# people, places, images or contact details. Only the structure (versions, copies, dates) matters.


def lines(*numbers: int | str) -> str:
    return "".join(f"TEST_FITTIZIO_{n:03d}\n" if isinstance(n, int) else f"TEST_FITTIZIO_{n}\n" for n in numbers)


def block(number: int, count: int) -> bytes:
    return "".join(f"TEST_FITTIZIO_BLOCCO_{number:03d}_{i:04d}\n" for i in range(count)).encode("ascii")


DOC_001_V1 = lines(1, 2, 3, 4, 5)
DOC_001_V2 = lines(1, 2, 3, 4, 5, 6, 7)
DOC_001_V3 = lines(1, 2, "003_MODIFICATO", 4, 5, 6, 7, 8, 9)
DOC_002_V1 = lines(11, 12, 13, 14)
DOC_002_V2 = lines(11, 12, "013_MODIFICATO", 14)
DOC_003 = lines(21, 22, 23)
DOC_003_UNRELATED = lines(901, 902, 903)  # same name stem, nothing in common
NOTA_1 = lines(31)
NOTA_2 = lines(31, 32)
BLOCCO_004 = block(4, 600)
BLOCCO_005 = block(5, 300)
ELEMENTO_01 = block(101, 20)
ELEMENTO_02 = block(102, 20)

MAIN = "TEST_FITTIZIO_cartella_01"
BACKUP = "TEST_FITTIZIO_cartella_02_backup"
DOWNLOAD = "TEST_FITTIZIO_cartella_03_download"

# (relative path, content, days after BASE for the modification time)
TREE: list[tuple[str, bytes | str, int]] = [
    (f"{MAIN}/TEST_FITTIZIO_documento_001.txt", DOC_001_V1, 0),
    (f"{MAIN}/TEST_FITTIZIO_documento_001 v2.txt", DOC_001_V2, 10),
    (f"{MAIN}/TEST_FITTIZIO_documento_001 v3 final.txt", DOC_001_V3, 20),
    (f"{MAIN}/TEST_FITTIZIO_documento_002 v1.txt", DOC_002_V1, 30),   # touched later than v2: name and date disagree
    (f"{MAIN}/TEST_FITTIZIO_documento_002 v2.txt", DOC_002_V2, 25),
    (f"{MAIN}/TEST_FITTIZIO_documento_003.txt", DOC_003, 12),
    (f"{MAIN}/TEST_FITTIZIO_documento_003 final.txt", DOC_003_UNRELATED, 14),
    (f"{MAIN}/TEST_FITTIZIO_nota_2025-10-03.md", NOTA_1, 2),
    (f"{MAIN}/TEST_FITTIZIO_nota_2025-11-15.md", NOTA_2, 45),
    (f"{MAIN}/TEST_FITTIZIO_blocco_004.bin", BLOCCO_004, 5),
    (f"{MAIN}/TEST_FITTIZIO_blocco_005.bin", BLOCCO_005, 33),
    (f"{MAIN}/TEST_FITTIZIO_blocco_005 - Copia.bin", BLOCCO_005, 34),
    (f"{MAIN}/TEST_FITTIZIO_elemento 01.bin", ELEMENTO_01, 6),        # numbered items, not revisions
    (f"{MAIN}/TEST_FITTIZIO_elemento 02.bin", ELEMENTO_02, 6),
    (f"{BACKUP}/TEST_FITTIZIO_documento_001 v2.txt", DOC_001_V2, 11),
    (f"{DOWNLOAD}/TEST_FITTIZIO_blocco_004.bin", BLOCCO_004, 40),
    (f"{DOWNLOAD}/TEST_FITTIZIO_blocco_004 (1).bin", BLOCCO_004, 41),
]


def build_tree(root: Path) -> None:
    for rel, content, days in TREE:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8") if isinstance(content, str) else content
        path.write_bytes(data)
        t = BASE + days * DAY
        os.utime(path, (t, t))


def run_demo(out: Path) -> int:
    from .cli import InputError, run_scan

    if out.exists() and any(out.iterdir()):
        raise InputError(f"{out}: folder is not empty; choose a new or empty folder")
    out.mkdir(parents=True, exist_ok=True)
    build_tree(out / "files")
    previous_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    previous_cwd = os.getcwd()
    os.environ["SOURCE_DATE_EPOCH"] = DEMO_EPOCH
    try:
        os.chdir(out)  # so the report shows the relative root "files"
        buf = io.StringIO()
        code = run_scan(["files"], html_out="report.html", json_out="report.json", stream=buf)
        Path("summary.txt").write_text(buf.getvalue(), encoding="utf-8", newline="\n")
    finally:
        os.chdir(previous_cwd)
        if previous_epoch is None:
            os.environ.pop("SOURCE_DATE_EPOCH", None)
        else:
            os.environ["SOURCE_DATE_EPOCH"] = previous_epoch
    print(buf.getvalue(), end="")
    print(f"Demo written to {out} (report.html, report.json, summary.txt; scanned tree in files/)")
    return code
