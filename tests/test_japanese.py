import unittest

from utaoto.phonemes import split_moras


class JapaneseMoraTests(unittest.TestCase):
    def test_splits_hiragana_and_katakana(self):
        cases = {
            "きょう": ("きょ", "う"),
            "ガッコウ": ("が", "っ", "こ", "う"),
            "しんぶん": ("し", "ん", "ぶ", "ん"),
            "コーヒー": ("こ", "ー", "ひ", "ー"),
            "ｷﾞｬ": ("ぎゃ",),
            "ファイル": ("ふぁ", "い", "る"),
            "ティー": ("てぃ", "ー"),
            "  ぴょ  ": ("ぴょ",),
            "か\u3099": ("が",),
        }

        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(split_moras(text), expected)

    def test_rejects_unsupported_input(self):
        for text in ("", " ", "ka", "漢字", "a か", "- か", "ゃ", "あゃ", "ーか", "んー"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    split_moras(text)
