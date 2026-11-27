import unittest

from utaoto.formats.aliases import parse_alias


class AliasTests(unittest.TestCase):
    def test_parses_alias_without_context(self):
        result = parse_alias("か")
        self.assertEqual(result.target_kana, "か")
        self.assertEqual(result.target_phones, ("k", "a"))
        self.assertIsNone(result.context_prefix)
        self.assertIsNone(result.previous_phone)
        self.assertFalse(result.phrase_initial)

    def test_parses_phrase_initial_alias(self):
        result = parse_alias("- か")
        self.assertTrue(result.phrase_initial)
        self.assertEqual(result.context_prefix, "-")
        self.assertIsNone(result.previous_phone)
        self.assertEqual(result.target_kana, "か")

    def test_parses_vowel_context_and_normalizes_kana(self):
        result = parse_alias("u キョ")
        self.assertEqual(result.alias, "u キョ")
        self.assertEqual(result.context_prefix, "u")
        self.assertEqual(result.previous_phone, "ɯ")
        self.assertEqual(result.target_kana, "きょ")
        self.assertEqual(result.target_phones, ("kʲ", "o"))
        self.assertFalse(result.phrase_initial)

    def test_rejects_unsupported_aliases(self):
        for alias in ("", "ka", "k か", "a かな", "a か な", "a\nか"):
            with self.subTest(alias=alias):
                with self.assertRaises(ValueError):
                    parse_alias(alias)