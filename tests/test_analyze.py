import unittest

from keepwhich.analyze import analyze
from keepwhich.scan import scan
from tests.helpers import TempDir, make

DAY = 86400
T0 = 1_760_000_000


def run(root, prefer=None):
    res = scan([str(root)])
    return analyze(res.files, prefer)


def names(group):
    return [m.entry.rel for m in group.members]


class ExactTest(unittest.TestCase):
    def test_keep_prefers_clean_name_normal_folder_and_oldest(self):
        with TempDir() as d:
            make(d, "Cartella_01/TEST_FITTIZIO_020.bin", b"X" * 100, T0)
            make(d, "Downloads/TEST_FITTIZIO_020 (1).bin", b"X" * 100, T0 - DAY)  # older, but a copy in Downloads
            make(d, "Cartella_01/TEST_FITTIZIO_021.bin", b"Y" * 100, T0)               # same size, different bytes
            an = run(d)
        self.assertEqual(len(an.exact), 1)
        g = an.exact[0]
        self.assertEqual(g.keep.entry.rel, "Cartella_01/TEST_FITTIZIO_020.bin")
        self.assertEqual(g.reclaimable, 100)
        self.assertTrue(any("copy marker" in r for r in g.reasons))
        self.assertTrue(any("backup, download" in r for r in g.reasons))

    def test_prefer_wins(self):
        with TempDir() as d:
            make(d, "A/x.txt", "same", T0)
            make(d, "B/x.txt", "same", T0 + DAY)
            an = run(d, prefer=[str((d / "B").resolve())])
        self.assertEqual(an.exact[0].keep.entry.rel, "B/x.txt")
        self.assertIn("preferred", an.exact[0].reasons[0])

    def test_same_head_different_tail(self):
        with TempDir() as d:
            make(d, "a.bin", b"H" * 70000 + b"1")
            make(d, "b.bin", b"H" * 70000 + b"2")
            self.assertEqual(run(d).exact, [])


class RevisionTest(unittest.TestCase):
    def test_version_agrees_with_mtime_is_high(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_030.txt", "a\nb\nc\n", T0)
            make(d, "TEST_FITTIZIO_030 v2.txt", "a\nb\nc\nd\n", T0 + DAY)
            g = run(d).revisions[0]
        self.assertEqual((g.keep.entry.rel, g.confidence), ("TEST_FITTIZIO_030 v2.txt", "high"))
        self.assertEqual(names(g), ["TEST_FITTIZIO_030 v2.txt", "TEST_FITTIZIO_030.txt"])

    def test_name_vs_mtime_conflict_is_medium(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_040 v1.txt", "a\nb\nc\n", T0 + 5 * DAY)
            make(d, "TEST_FITTIZIO_040 v2.txt", "a\nb\nX\n", T0)
            g = run(d).revisions[0]
        self.assertEqual((g.keep.entry.rel, g.confidence), ("TEST_FITTIZIO_040 v2.txt", "medium"))
        self.assertTrue(any("modified more recently" in r for r in g.reasons))

    def test_unrelated_content_is_low(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_050.txt", "TEST_FITTIZIO_001\nTEST_FITTIZIO_002\nTEST_FITTIZIO_003\n", T0)
            make(d, "TEST_FITTIZIO_050 final.txt", "TEST_FITTIZIO_901\nTEST_FITTIZIO_902\nTEST_FITTIZIO_903\n", T0 + DAY)
            g = run(d).revisions[0]
        self.assertEqual(g.confidence, "low")

    def test_only_mtime_is_medium(self):
        with TempDir() as d:
            make(d, "A/TEST_FITTIZIO_060.bin", b"1" * 10, T0)
            make(d, "B/TEST_FITTIZIO_060_.bin", b"2" * 10, T0 + DAY)
            g = run(d).revisions[0]
        self.assertEqual((g.keep.entry.rel, g.basis, g.confidence), ("B/TEST_FITTIZIO_060_.bin", "modification time", "medium"))

    def test_draft_marker_outranks_newer_mtime(self):
        with TempDir() as d:
            make(d, "A/TEST_FITTIZIO_060.bin", b"1" * 10, T0)
            make(d, "B/TEST_FITTIZIO_060 draft.bin", b"2" * 10, T0 + DAY)
            g = run(d).revisions[0]
        # the draft marker outranks a newer modification time
        self.assertEqual(g.keep.entry.rel, "A/TEST_FITTIZIO_060.bin")
        self.assertEqual(g.basis, "no draft/old/copy marker in the name")

    def test_same_name_different_folders_without_markers_is_not_a_revision(self):
        with TempDir() as d:
            make(d, "2024/TEST_FITTIZIO_070.bin", b"1" * 10)
            make(d, "2025/TEST_FITTIZIO_070.bin", b"2" * 10)
            self.assertEqual(run(d).revisions, [])

    def test_numbered_items_and_other_extensions_not_grouped(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_elemento 01.bin", b"1" * 10)
            make(d, "TEST_FITTIZIO_elemento 02.bin", b"2" * 10)
            make(d, "TEST_FITTIZIO_080 v1.txt", "x")
            make(d, "TEST_FITTIZIO_080 v2.dat", "y")
            self.assertEqual(run(d).revisions, [])

    def test_exact_copies_are_collapsed_before_revisions(self):
        with TempDir() as d:
            make(d, "r v1.txt", "a\n", T0)
            make(d, "backup/r v1.txt", "a\n", T0 + DAY)
            make(d, "r v2.txt", "a\nb\n", T0 + 2 * DAY)
            an = run(d)
        self.assertEqual(len(an.exact), 1)
        self.assertEqual(names(an.revisions[0]), ["r v2.txt", "r v1.txt"])


if __name__ == "__main__":
    unittest.main()


class ReviewRegressionAnalyzeTest(unittest.TestCase):
    """Cases found by the independent code review before v0.1."""

    def test_equal_mtimes_do_not_create_a_false_conflict(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_090 v1.txt", "a\nb\n", T0)
            make(d, "TEST_FITTIZIO_090 v2.txt", "a\nb\nc\n", T0)
            g = run(d).revisions[0]
        self.assertEqual((g.keep.entry.rel, g.confidence), ("TEST_FITTIZIO_090 v2.txt", "high"))
        self.assertFalse(any("more recently" in r for r in g.reasons))

    def test_full_tie_is_low_confidence(self):
        with TempDir() as d:
            make(d, "TEST_FITTIZIO_100 final.bin", b"1" * 10, T0)
            make(d, "TEST_FITTIZIO_100 def.bin", b"2" * 10, T0)
            g = run(d).revisions[0]
        self.assertEqual((g.confidence, g.basis), ("low", "nothing (tie)"))

    def test_similarity_is_fast_on_repetitive_text(self):
        import random
        import time
        rng = random.Random(7)
        with TempDir() as d:
            make(d, "data v1.csv", "\n".join(rng.choice(["x", "y", "", "-"]) for _ in range(200_000)), T0)
            make(d, "data v2.csv", "\n".join(rng.choice(["x", "y", "", "-"]) for _ in range(200_000)), T0 + DAY)
            start = time.monotonic()
            run(d)
            self.assertLess(time.monotonic() - start, 10)

    def test_root_name_counts_for_the_backup_rule(self):
        with TempDir() as d:
            make(d, "Cartella_01/TEST_FITTIZIO_110.bin", b"same", T0 + DAY)
            make(d, "Backup/TEST_FITTIZIO_110.bin", b"same", T0)
            by_roots = analyze(scan([str(d / "Cartella_01"), str(d / "Backup")]).files).exact[0].keep.entry.rel
            by_parent = analyze(scan([str(d)]).files).exact[0].keep.entry.rel
        self.assertEqual((by_roots, by_parent), ("TEST_FITTIZIO_110.bin", "Cartella_01/TEST_FITTIZIO_110.bin"))
