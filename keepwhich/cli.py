"""Command line interface: `keepwhich scan` and `keepwhich demo`."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from . import __version__
from .analyze import analyze
from .report import to_dict, to_html, to_json, to_text
from .scan import safe_text, scan

EXIT_OK, EXIT_INPUT = 0, 2


class InputError(Exception):
    pass


def _inside(path: Path, roots: list[str]) -> bool:
    p = os.path.realpath(path)
    for r in roots:
        real = os.path.realpath(r)
        if p == real or p.startswith(real.rstrip(os.sep) + os.sep):
            return True
    return False


def _check_outputs(outputs: list[str | None], roots: list[str], scanned_inodes: set | None = None) -> None:
    """Reports never go inside a scanned folder, never through a symlink, never onto a scanned file."""
    given = [o for o in outputs if o]
    if len({os.path.realpath(o) for o in given}) != len(given):
        raise InputError("--html and --json must be different files")
    for out in given:
        path = Path(out)
        if path.is_symlink():
            raise InputError(f"{out}: refusing to write a report through a symbolic link")
        if _inside(path, roots):
            raise InputError(f"{out}: reports must be written outside the scanned folders")
        if not path.parent.is_dir():
            raise InputError(f"{out}: folder {path.parent} does not exist")
        if scanned_inodes and path.exists():
            st = path.stat()
            if (st.st_dev, st.st_ino) in scanned_inodes:
                raise InputError(f"{out}: this path is a hard link to a scanned file; refusing to write")


def _write(path: str, text: str) -> None:
    """Write via a temporary file and an atomic rename: a failure leaves any existing file intact,
    and an existing hard link is replaced, never written through."""
    target = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=".keepwhich-", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def run_scan(roots: list[str], html_out=None, json_out=None, prefer=None, include_hidden=False,
             include_empty=False, stream=None) -> int:
    stream = stream or sys.stdout
    for r in roots:
        if not Path(r).is_dir():
            raise InputError(f"{r}: not a directory")
        try:
            with os.scandir(r):
                pass
        except OSError as exc:
            raise InputError(f"{r}: cannot list this folder ({exc.strerror or exc})") from exc
    for p in prefer or []:
        if not Path(p).is_dir():
            raise InputError(f"--prefer {p}: not a directory")
    _check_outputs([html_out, json_out], roots)
    result = scan(roots, include_hidden=include_hidden, include_empty=include_empty)
    an = analyze(result.files, [os.path.realpath(p) for p in prefer or []])
    an.errors = result.errors + an.errors
    data = to_dict(an, [safe_text(r) for r in roots], {"symlinks": result.skipped_links,
                                                     "hidden": result.skipped_hidden, "empty": result.skipped_empty})
    # render everything first, check the outputs again (the folder may have changed during the scan), then write
    rendered = [(html_out, to_html(data)), (json_out, to_json(data))]
    _check_outputs([html_out, json_out], roots, result.inodes)
    for path, text in rendered:
        if path:
            _write(path, text)
    stream.write(to_text(data))
    for label, path in (("HTML", html_out), ("JSON", json_out)):
        if path:
            stream.write(f"{label} report: {path}\n")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keepwhich",
        description="Find exact copies and probable revisions of files and explain which one to keep. "
                    "Read-only: never moves, renames or deletes anything.",
    )
    parser.add_argument("--version", action="version", version=f"keepwhich {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    sc = sub.add_parser("scan", help="scan one or more folders")
    sc.add_argument("roots", nargs="+", help="folders to scan (recursively)")
    sc.add_argument("--html", help="write the HTML report here")
    sc.add_argument("--json", help="write a JSON report here")
    sc.add_argument("--prefer", action="append", default=[], metavar="DIR",
                    help="among exact copies, prefer the one inside this folder (repeatable)")
    sc.add_argument("--hidden", action="store_true", help="include hidden files and folders (names starting with '.')")
    sc.add_argument("--empty", action="store_true", help="include empty files (by default they are skipped)")
    demo = sub.add_parser("demo", help="build a fictitious folder tree and scan it")
    demo.add_argument("--out", required=True, help="output folder (created if missing; must be empty if it exists)")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "scan":
            return run_scan(args.roots, args.html, args.json, args.prefer, args.hidden, args.empty)
        from .demo import run_demo
        return run_demo(Path(args.out))
    except (InputError, OSError) as exc:
        print(f"keepwhich: error: {exc}", file=sys.stderr)
        return EXIT_INPUT
