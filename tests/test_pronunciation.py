import unittest

from utaoto.phonemes import (
    MoraPronunciation,
    kana_to_phones,
    pronounce_moras,
)


class JapanesePronunciationTests(unittest.TestCase):
    def test_keeps_mora_boundaries(self):
        self.assertEqual(
            pronounce_moras("きゃん"),
            (
                MoraPronunciation("きゃ", ("kʲ", "a")),
                MoraPronunciation("ん", ("N",)),
            ),
        )

    def test_maps_pronunciation_labels(self):
        cases = {
            "シチツフ": ("ɕ", "i", "tɕ", "i", "ts", "ɯ", "ɸ", "ɯ"),
            "ガッコウ": ("g", "a", "Q", "k", "o", "ɯ"),
            "コーヒー": ("k", "o", "o", "ç", "i", "i"),
            "ティー": ("t", "i", "i"),
            "うぃ": ("w", "i"),
            "でゅ": ("dʲ", "ɯ"),
            "ｷﾞｬ": ("gʲ", "a"),
        }

        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(kana_to_phones(text), expected)

    def test_rejects_invalid_kana_sequences(self):
        for text in ("", "ー", "んー", "a か", "- か", "ka"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    kana_to_phones(text)
