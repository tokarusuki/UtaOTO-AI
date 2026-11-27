"""Score mora onsets in PCM WAV recordings using a trained checkpoint."""

import argparse
import json
import wave
from dataclasses import asdict
from pathlib import Path

import torch

from ..audio.features import iter_acoustic_frames
from .train_onsets import build_model

_FEATURES = {"peak", "rms", "spectral_centroid_hz", "spectral_flux"}


def main() -> None:
    parser = argparse.ArgumentParser(description="Score mora onsets in a PCM WAV.")
    parser.add_argument("checkpoint", type=Path, help="Trained PyTorch checkpoint")
    parser.add_argument("wav", type=Path, help="PCM WAV recording")
    args = parser.parse_args()

    try:
        checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
        if (
            checkpoint["schema_version"] != 1
            or checkpoint["model_type"] != "mora_onset_mlp"
        ):
            raise ValueError("Unsupported checkpoint format.")

        names = checkpoint["feature_names"]
        if len(names) != len(_FEATURES) or set(names) != _FEATURES:
            raise ValueError("Checkpoint features do not match the WAV extractor.")

        normalization = checkpoint["normalization"]
        mean = torch.tensor(normalization["mean"], dtype=torch.float64)
        scale = torch.tensor(normalization["scale"], dtype=torch.float64)
        if mean.shape != (len(names),) or scale.shape != mean.shape:
            raise ValueError("Invalid normalization dimensions.")
        if not torch.isfinite(mean).all() or not torch.isfinite(scale).all():
            raise ValueError("Normalization values must be finite.")
        if (scale <= 0).any():
            raise ValueError("Normalization scales must be positive.")

        threshold = float(checkpoint["threshold"])
        if not 0 <= threshold <= 1:
            raise ValueError("Checkpoint threshold must be between 0 and 1.")

        model = build_model(len(names), checkpoint["hidden_size"])
        model.load_state_dict(checkpoint["model_state_dict"], strict=True)
        model.eval()

        frames = [asdict(frame) for frame in iter_acoustic_frames(args.wav)]
        values = torch.tensor(
            [[frame[name] for name in names] for frame in frames],
            dtype=torch.float64,
        )
        normalized = ((values - mean) / scale).to(torch.float32)

        with torch.inference_mode():
            scores = model(normalized).squeeze(-1).sigmoid()

        if not torch.isfinite(scores).all():
            raise ValueError("The model produced a non-finite score.")

    except (OSError, EOFError, KeyError, TypeError, ValueError, RuntimeError, wave.Error) as error:
        parser.error(f"Could not score the recording: {error or 'incomplete input'}")

    for index, (frame, score) in enumerate(zip(frames, scores.tolist(), strict=True)):
        print(
            json.dumps(
                {
                    "frame_index": index,
                    "start_ms": frame["start_ms"],
                    "end_ms": frame["end_ms"],
                    "onset_score": score,
                    "above_threshold": score >= threshold,
                },
                allow_nan=False,
            )
        )


if __name__ == "__main__":
    main()