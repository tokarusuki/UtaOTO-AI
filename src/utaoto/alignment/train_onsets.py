import struct
import tempfile
import unittest
import wave
from pathlib import Path

from utaoto.alignment import MoraTiming, align_moras


def write_test_wav(path: Path, window_levels: list[int]) -> None:
    """Write a PCM WAV with 20 ms of audio per supplied amplitude."""
    samples = [level for level in window_levels for _ in range(20)]

    with wave.open(str(path), "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(1000)
        recording.writeframes(struct.pack(f"<{len(samples)}h", *samples))


class MoraAlignmentTests(unittest.TestCase):
    def test_trims_outer_silence_and_keeps_internal_pause(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            write_test_wav(path, [0, 12000, 0, 12000, 0])

            result = align_moras(path, "きょう")

        self.assertEqual(
            result,
            (
                MoraTiming("きょ", ("kʲ", "o"), 20.0, 50.0),
                MoraTiming("う", ("ɯ",), 50.0, 80.0),
            ),
        )

    def test_single_mora_spans_the_active_region(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            write_test_wav(path, [0, 12000, 12000, 0])

            result = align_moras(path, "か")

        self.assertEqual(result, (MoraTiming("か", ("k", "a"), 20.0, 60.0),))

    def test_reports_when_no_window_exceeds_the_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "silence.wav"
            write_test_wav(path, [0, 0])

            with self.assertRaisesRegex(ValueError, "No audio windows"):
                align_moras(path, "か")

    def test_refinement_moves_boundary_to_nearby_rms_minimum(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            write_test_wav(
                path, [12000, 12000, 12000, 100, 12000, 12000, 12000, 12000]
            )

            baseline = align_moras(path, "かな")
            refined = align_moras(path, "かな", refine_boundaries=True)

        self.assertEqual(baseline[0].end_ms, 80.0)
        self.assertEqual(
            refined,
            (
                MoraTiming("か", ("k", "a"), 0.0, 70.0),
                MoraTiming("な", ("n", "a"), 70.0, 160.0),
            ),
        )

    def test_refinement_keeps_boundary_when_minimum_is_too_far(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            write_test_wav(
                path, [12000, 100, 12000, 12000, 12000, 12000, 12000, 12000]
            )

            baseline = align_moras(path, "かな")
            refined = align_moras(path, "かな", refine_boundaries=True)

        self.assertEqual(refined, baseline)
