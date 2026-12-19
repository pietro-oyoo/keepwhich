import unittest

from keepwhich.names import read_signals, split_name


class NamesTest(unittest.TestCase):
    def test_split(self):
        self.assertEqual(split_name("TEST_FITTIZIO.BIN"), ("TEST_FITTIZIO", "bin"))
        self.assertEqual(split_name(".bashrc"), (".bashrc", ""))
        self.assertEqual(split_name("README"), ("README", ""))

    def test_versions_and_keys(self):
        cases = {
            "TEST_FITTIZIO_doc_001 v3 final.txt": ("test fittizio doc 001", (3,), None, True),
            "TEST_FITTIZIO_doc_001-V2.txt": ("test fittizio doc 001", (2,), None, False),
            "TEST_FITTIZIO_doc_003 versione 1.2.txt": ("test fittizio doc 003", (1, 2), None, False),
            "TEST_FITTIZIO_doc_004_rev_B.csv": ("test fittizio doc 004", (2,), None, False),
            "TEST_FITTIZIO_doc_004 rev02.csv": ("test fittizio doc 004", (2,), None, False),
            "TEST_FITTIZIO_doc_005_r3.bin": ("test fittizio doc 005", (3,), None, False),
            "TEST_FITTIZIO_nota_2025-11-15.md": ("test fittizio nota", None, "2025-11-15", False),
            "TEST_FITTIZIO_nota 03-11-2025 definitivo.txt": ("test fittizio nota", None, "2025-11-03", True),
            "TEST_FITTIZIO_città.txt": ("test fittizio citta", None, None, False),
        }
        for name, (key, version, date, final) in cases.items():
            with self.subTest(name=name):
                s = read_signals(name)
                self.assertEqual((s.stem_key, s.version, s.date, s.final), (key, version, date, final))

    def test_copy_markers(self):
        for name in ("TEST_FITTIZIO_doc_018 (1).bin", "TEST_FITTIZIO_doc_018 - Copy.bin", "Copy of TEST_FITTIZIO_doc_018.bin",
                     "TEST_FITTIZIO_doc_018 - Copia.bin", "Copia di TEST_FITTIZIO_doc_018.bin"):
            with self.subTest(name=name):
                s = read_signals(name)
                self.assertTrue(s.copy_marker)
                self.assertEqual(s.stem_key, "test fittizio doc 018")

    def test_bare_numbers_are_not_versions(self):
        a, b = read_signals("TEST_FITTIZIO_elemento 01.bin"), read_signals("TEST_FITTIZIO_elemento 02.bin")
        self.assertNotEqual(a.stem_key, b.stem_key)
        self.assertIsNone(a.version)

    def test_words_inside_other_words_are_kept(self):
        s = read_signals("Definition TEST_FITTIZIO_doc_012.txt")  # 'def' only counts as a whole word
        self.assertFalse(s.final)
        self.assertEqual(s.stem_key, "definition test fittizio doc 012")


if __name__ == "__main__":
    unittest.main()


class ReviewRegressionNamesTest(unittest.TestCase):
    """Cases found by the independent code review before v0.1."""

    def test_item_numbers_after_a_version_stay_in_the_key(self):
        a, b = read_signals("TEST_FITTIZIO_doc_017 v1 01.bin"), read_signals("TEST_FITTIZIO_doc_017 v1 02.bin")
        self.assertEqual((a.version, a.stem_key, b.stem_key), ((1,), "test fittizio doc 017 01", "test fittizio doc 017 02"))

    def test_room_codes_and_plural_rev_are_not_versions(self):
        self.assertIsNone(read_signals("TEST_FITTIZIO_doc_014 R101.bin").version)
        self.assertIsNone(read_signals("TEST_FITTIZIO_doc_014 R10.bin").version)
        self.assertIsNone(read_signals("TEST_FITTIZIO_doc_013 revs.bin").version)
        self.assertEqual(read_signals("TEST_FITTIZIO_doc_005-r3.bin").version, (3,))

    def test_marker_words_only_where_they_mean_it(self):
        self.assertFalse(read_signals("Copy TEST_FITTIZIO_doc_011.bin").copy_marker)
        self.assertFalse(read_signals("Old TEST_FITTIZIO_doc_010.bin").draft)
        self.assertTrue(read_signals("TEST_FITTIZIO_doc_010 old.bin").draft)
        s = read_signals("TEST_FITTIZIO_doc_015 copy 2.txt")
        self.assertEqual((s.copy_marker, s.stem_key), (True, "test fittizio doc 015"))

    def test_trailing_zero_versions_are_equal(self):
        self.assertEqual(read_signals("TEST_FITTIZIO_doc_016 v2.0.txt").version, read_signals("TEST_FITTIZIO_doc_016 v2.txt").version)
        self.assertEqual(read_signals("TEST_FITTIZIO_doc_016 version 1.2.3.4.txt").stem_key, "test fittizio doc 016")
