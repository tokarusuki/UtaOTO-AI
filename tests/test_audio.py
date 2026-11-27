import tempfile
import unittest
import wave
from pathlib import Path

from utaoto.audio import analyze_wav


class AudioTests(unittest.TestCase):
    def test_pcm_depths_and_partial_window(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            for width in (1, 2, 3, 4):
                with self.subTest(bit_depth=width * 8):
                    bias = 128 if width == 1 else 0
                    amplitude = 2 ** (8 * width - 2)
                    samples = [bias] * 4 + [bias + amplitude, bias - amplitude]
                    raw = b"".join(
                        sample.to_bytes(width, "little", signed=width > 1)
                        for sample in samples
                    )

                    with wave.open(str(path), "wb") as recording:
                        recording.setnchannels(2)
                        recording.setsampwidth(width)
                        recording.setframerate(1000)
                        recording.writeframes(raw)

                    result = analyze_wav(path, window_ms=2)

                    self.assertEqual(result.bit_depth, width * 8)
                    self.assertEqual(result.duration_ms, 3)
                    self.assertEqual(len(result.windows), 2)
                    self.assertTrue(result.windows[0].below_threshold)

                    final_window = result.windows[1]
                    self.assertEqual((final_window.start_ms, final_window.end_ms), (2, 3))
                    self.assertEqual((final_window.peak, final_window.rms), (0.5, 0.5))
                    self.assertFalse(final_window.below_threshold)

    def test_invalid_threshold(self):
        with self.assertRaisesRegex(ValueError, "threshold"):
            analyze_wav("unused.wav", threshold_dbfs=float("nan"))
