import io
import json
import os
import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from keepwhich.cli import main
from keepwhich.scan import scan
from tests.helpers import TempDir, make, snapshot

ROOT = Path(__file__).resolve().parents[1]


class CliTest(unittest.TestCase):
    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()

    def tree(self, d: Path) -> Path:
        root = d / "data"
        make(root, "a.txt", "same")
        make(root, "sub/a (1).txt", "same")
        make(root, "TEST_FITTIZIO_001 v1.txt", "x\ny\n")
        make(root, "TEST_FITTIZIO_001 v2.txt", "x\ny\nz\n")
        make(root, ".hidden/TEST_FITTIZIO_nascosto.txt", "same")
        make(root, "empty.txt", "")
        os.symlink(root / "a.txt", root / "link.txt")
        os.symlink(d, root / "loop")  # a directory link that would recurse forever if followed
        return root

    def test_scan_is_read_only(self):
        with TempDir() as d:
            root = self.tree(d)
            before = snapshot(root)
            code, out, _ = self.run_main("scan", root, "--html", d / "r.html", "--json", d / "r.json")
            self.assertEqual(code, 0)
            self.assertEqual(snapshot(root), before)
            self.assertIn("Nothing was moved, renamed or deleted.", out)

    def test_skips_links_hidden_and_empty(self):
        with TempDir() as d:
            root = self.tree(d)
            self.run_main("scan", root, "--json", d / "r.json")
            data = json.loads((d / "r.json").read_text())
            self.assertEqual(data["skipped"], {"symlinks": 2, "hidden": 1, "empty": 1})
            self.assertEqual(data["files_scanned"], 4)
            self.assertEqual(data["totals"]["exact_groups"], 1)
            self.assertEqual(data["totals"]["revision_groups"], 1)
            self.run_main("scan", root, "--hidden", "--empty", "--json", d / "r2.json")
            data = json.loads((d / "r2.json").read_text())
            self.assertEqual(data["files_scanned"], 6)
            self.assertEqual(len(data["exact_copies"][0]["files"]), 3)

    def test_refuses_to_overwrite_scanned_file(self):
        with TempDir() as d:
            root = self.tree(d)
            before = (root / "a.txt").read_bytes()
            code, _, err = self.run_main("scan", root, "--html", root / "a.txt")
            self.assertEqual(code, 2)
            self.assertIn("outside the scanned folders", err)
            self.assertEqual((root / "a.txt").read_bytes(), before)

    def test_input_errors(self):
        with TempDir() as d:
            self.assertEqual(self.run_main("scan", d / "missing")[0], 2)
            self.assertEqual(self.run_main("scan", d, "--prefer", d / "missing")[0], 2)

    def test_same_file_through_two_roots_counts_once(self):
        with TempDir() as d:
            make(d, "x/a.txt", "1")
            self.assertEqual(len(scan([str(d), str(d / "x")]).files), 1)

    def test_html_escapes_file_names(self):
        with TempDir() as d:
            make(d / "data", "<img src=x onerror=alert(1)> v1.txt", "a\n")
            make(d / "data", "<img src=x onerror=alert(1)> v2.txt", "a\nb\n")
            self.run_main("scan", d / "data", "--html", d / "r.html")
            page = (d / "r.html").read_text()
            self.assertNotIn("<img src=x", page)
            self.assertIn("&lt;img src=x", page)


class DemoTest(unittest.TestCase):
    def test_demo_reproduces_committed_samples(self):
        with TempDir() as d:
            out = d / "demo"
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main(["demo", "--out", str(out)]), 0)
            produced = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
            committed = sorted(p.relative_to(ROOT / "samples").as_posix() for p in (ROOT / "samples").rglob("*") if p.is_file())
            self.assertEqual(produced, committed)
            for rel in produced:
                with self.subTest(file=rel):
                    self.assertEqual((out / rel).read_bytes(), (ROOT / "samples" / rel).read_bytes())

    def test_demo_findings(self):
        data = json.loads((ROOT / "samples" / "report.json").read_text())
        revs = {g["suggested_current"].split("/")[-1]: g["confidence"] for g in data["probable_revisions"]}
        self.assertEqual(revs, {"TEST_FITTIZIO_nota_2025-11-15.md": "high", "TEST_FITTIZIO_documento_001 v3 final.txt": "high",
                                "TEST_FITTIZIO_documento_002 v2.txt": "medium", "TEST_FITTIZIO_documento_003 final.txt": "low"})
        self.assertEqual(data["totals"]["redundant_copies"], 4)

    def test_demo_refuses_non_empty_folder(self):
        with TempDir() as d:
            (d / "x").write_text("keep")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(["demo", "--out", str(d)]), 2)


if __name__ == "__main__":
    unittest.main()


class ReviewRegressionCliTest(unittest.TestCase):
    """Cases found by the independent code review before v0.1."""

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()

    def test_hard_link_to_scanned_file_is_refused(self):
        with TempDir() as d:
            make(d / "root", "TEST_FITTIZIO_002.txt", "precious")
            (d / "out").mkdir()
            os.link(d / "root" / "TEST_FITTIZIO_002.txt", d / "out" / "report.html")
            code, _, err = self.run_main("scan", d / "root", "--html", d / "out" / "report.html")
            self.assertEqual(code, 2)
            self.assertIn("hard link", err)
            self.assertEqual((d / "root" / "TEST_FITTIZIO_002.txt").read_text(), "precious")

    def test_existing_hard_link_outside_scan_is_replaced_not_written_through(self):
        with TempDir() as d:
            make(d / "root", "a.txt", "x")
            make(d / "elsewhere", "keep.txt", "untouched")
            os.link(d / "elsewhere" / "keep.txt", d / "report.html")
            self.assertEqual(self.run_main("scan", d / "root", "--html", d / "report.html")[0], 0)
            self.assertEqual((d / "elsewhere" / "keep.txt").read_text(), "untouched")
            self.assertIn("<!DOCTYPE html>", (d / "report.html").read_text())

    def test_unsafe_report_paths(self):
        with TempDir() as d:
            make(d / "root", "a.txt", "x")
            os.symlink(d / "target.html", d / "link.html")
            cases = [("--html", d / "root" / "new.html"),            # inside a scanned folder, even if new
                     ("--html", d / "link.html"),                     # through a symlink
                     ("--html", d / "missing" / "r.html")]            # folder does not exist
            for opt, path in cases:
                with self.subTest(path=path):
                    self.assertEqual(self.run_main("scan", d / "root", opt, path)[0], 2)
            self.assertFalse((d / "target.html").exists())
            self.assertEqual(self.run_main("scan", d / "root", "--html", d / "r.out", "--json", d / "r.out")[0], 2)

    def test_non_utf8_file_names(self):
        with TempDir() as d:
            root = d / "root"
            root.mkdir()
            for raw in (b"bad\xff name v1.txt", b"bad\xff name v2.txt"):
                with open(os.path.join(os.fsencode(root), raw), "wb") as fh:
                    fh.write(raw)
            code, out, _ = self.run_main("scan", root, "--html", d / "r.html", "--json", d / "r.json")
            self.assertEqual(code, 0, out)
            self.assertIn("bad\ufffd name", (d / "r.html").read_text(encoding="utf-8"))
            self.assertEqual(json.loads((d / "r.json").read_text())["totals"]["revision_groups"], 1)

    def test_unlistable_root_is_an_input_error(self):
        from unittest import mock
        with TempDir() as d:
            real = os.scandir

            def deny(path):
                if Path(path) == d:
                    raise PermissionError(13, "Permission denied")
                return real(path)

            with mock.patch("keepwhich.cli.os.scandir", deny):
                code, _, err = self.run_main("scan", d)
            self.assertEqual(code, 2)
            self.assertIn("cannot list", err)


class DemoContentPolicyTest(unittest.TestCase):
    """The demo must stay plainly artificial: TEST_FITTIZIO markers only, no document-like or image files."""

    def test_demo_tree_is_artificial(self):
        from keepwhich.demo import TREE

        line = re.compile(r"^TEST_FITTIZIO_[A-Z0-9_]+$")
        for rel, content, _ in TREE:
            with self.subTest(file=rel):
                for part in rel.split("/"):
                    self.assertTrue(part.startswith("TEST_FITTIZIO_"), part)
                self.assertIn(rel.rsplit(".", 1)[-1], {"txt", "md", "bin"})
                text = content if isinstance(content, str) else content.decode("ascii")
                for item in text.splitlines():
                    self.assertRegex(item, line)

    def test_committed_samples_hold_no_other_file_names(self):
        for path in (ROOT / "samples" / "files").rglob("*"):
            self.assertTrue(path.name.startswith("TEST_FITTIZIO_"), path)
