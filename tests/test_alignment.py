import struct
import tempfile
import unittest
import wave
from pathlib import Path

from utaoto.alignment import MoraTiming, align_moras


class MoraAlignmentTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.wav_path = Path(directory.name) / "sample.wav"

    def write_wav(self, window_levels):
        """Write 20 ms of mono PCM audio per supplied amplitude."""
        samples = [level for level in window_levels for _ in range(20)]
        with wave.open(str(self.wav_path), "wb") as recording:
            recording.setnchannels(1)
            recording.setsampwidth(2)
            recording.setframerate(1000)
            recording.writeframes(struct.pack(f"<{len(samples)}h", *samples))

    def test_trims_outer_silence_and_keeps_internal_pause(self):
        self.write_wav([0, 12000, 0, 12000, 0])

        self.assertEqual(
            align_moras(self.wav_path, "きょう"),
            (
                MoraTiming("きょ", ("kʲ", "o"), 20.0, 50.0),
                MoraTiming("う", ("ɯ",), 50.0, 80.0),
            ),
        )

    def test_single_mora_spans_the_active_region(self):
        self.write_wav([0, 12000, 12000, 0])

        self.assertEqual(
            align_moras(self.wav_path, "か"),
            (MoraTiming("か", ("k", "a"), 20.0, 60.0),),
        )

    def test_reports_when_no_window_exceeds_the_threshold(self):
        self.write_wav([0, 0])

        with self.assertRaisesRegex(ValueError, "No audio windows"):
            align_moras(self.wav_path, "か")

    def test_refinement_moves_boundary_to_nearby_rms_minimum(self):
        self.write_wav([12000, 12000, 12000, 100, 12000, 12000, 12000, 12000])

        baseline = align_moras(self.wav_path, "かな")
        refined = align_moras(self.wav_path, "かな", refine_boundaries=True)

        self.assertEqual(baseline[0].end_ms, 80.0)
        self.assertEqual(
            refined,
            (
                MoraTiming("か", ("k", "a"), 0.0, 70.0),
                MoraTiming("な", ("n", "a"), 70.0, 160.0),
            ),
        )

    def test_refinement_keeps_boundary_when_minimum_is_too_far(self):
        self.write_wav([12000, 100, 12000, 12000, 12000, 12000, 12000, 12000])

        baseline = align_moras(self.wav_path, "かな")
        refined = align_moras(self.wav_path, "かな", refine_boundaries=True)

        self.assertEqual(refined, baseline)
