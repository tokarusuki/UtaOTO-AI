import unittest

from utaoto.alignment import MoraTiming
from utaoto.alignment.alias_target import locate_alias_target


class AliasTargetTests(unittest.TestCase):
    def setUp(self):
        self.timings = (
            MoraTiming("か", ("k", "a"), 20.0, 130.0),
            MoraTiming("か", ("k", "a"), 130.0, 240.0),
        )

    def test_uses_index_for_repeated_mora(self):
        result = locate_alias_target(self.timings, "a か", 2)

        self.assertEqual(result.mora_index, 2)
        self.assertEqual(result.target.start_ms, 130.0)
        self.assertEqual(result.previous, self.timings[0])

    def test_accepts_phrase_initial_and_plain_aliases(self):
        initial = locate_alias_target(self.timings, "- か", 1)
        plain = locate_alias_target(self.timings, "カ", 2)

        self.assertEqual(initial.target, self.timings[0])
        self.assertIsNone(initial.previous)
        self.assertEqual(plain.target, self.timings[1])
        self.assertIsNone(plain.previous)

    def test_rejects_wrong_target_or_index(self):
        for alias, index in (("な", 2), ("か", 0), ("か", 3)):
            with self.subTest(alias=alias, index=index):
                with self.assertRaises(ValueError):
                    locate_alias_target(self.timings, alias, index)

    def test_rejects_wrong_context(self):
        for alias, index in (("- か", 2), ("a か", 1), ("i か", 2)):
            with self.subTest(alias=alias, index=index):
                with self.assertRaises(ValueError):
                    locate_alias_target(self.timings, alias, index)