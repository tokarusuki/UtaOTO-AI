    def test_refinement_moves_boundary_to_nearby_rms_minimum(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            write_test_wav(path, [12000, 12000, 12000, 100, 12000, 12000, 12000, 12000])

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
            write_test_wav(path, [12000, 100, 12000, 12000, 12000, 12000, 12000, 12000])

            baseline = align_moras(path, "かな")
            refined = align_moras(path, "かな", refine_boundaries=True)

        self.assertEqual(refined, baseline)
