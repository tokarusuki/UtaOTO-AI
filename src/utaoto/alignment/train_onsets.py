"""Train and validate a CPU classifier for mora onsets."""

import argparse
import json
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def build_model(feature_count: int, hidden_size: int) -> nn.Sequential:
    return nn.Sequential(
        nn.Linear(feature_count, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, 1),
    )


def load_split(recordings, split, feature_count):
    frames = [
        frame
        for recording in recordings
        if recording["split"] == split
        for frame in recording["frames"]
        if frame["onset_target"] is not None
    ]
    labels = [frame["onset_target"] for frame in frames]
    if set(labels) != {0, 1}:
        raise ValueError(f"{split} must contain labeled onsets and continuations.")

    features = torch.tensor([frame["features"] for frame in frames], dtype=torch.float32)
    if features.ndim != 2 or features.shape[1] != feature_count:
        raise ValueError(f"{split}: frame features do not match feature_names.")
    if not torch.isfinite(features).all():
        raise ValueError(f"{split}: frame features must be finite.")

    return TensorDataset(features, torch.tensor(labels, dtype=torch.float32))


@torch.no_grad()
def evaluate(model, dataset, loss_fn):
    model.eval()
    features, targets = dataset.tensors
    logits = model(features).squeeze(-1)
    predicted = logits >= 0
    actual = targets == 1

    tp = int((predicted & actual).sum().item())
    fp = int((predicted & ~actual).sum().item())
    fn = int((~predicted & actual).sum().item())
    return {
        "loss": loss_fn(logits, targets).item(),
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
    }


def main():
    parser = argparse.ArgumentParser(description="Train a mora onset detector on CPU.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1:
        parser.error("Epochs and batch size must be positive.")
    if args.output.exists():
        parser.error(f"Output file already exists: {args.output}")

    try:
        with args.dataset.open(encoding="utf-8-sig") as source:
            dataset = json.load(source)

        if dataset["schema_version"] != 1:
            raise ValueError("Expected dataset schema version 1.")

        feature_names = dataset["feature_names"]
        normalization = dataset["normalization"]
        recordings = dataset["recordings"]
        train = load_split(recordings, "train", len(feature_names))
        validation = load_split(recordings, "validation", len(feature_names))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(f"Could not load the dataset: {error}")

    torch.manual_seed(args.seed)
    batches = DataLoader(
        train,
        batch_size=args.batch_size,
        shuffle=True,
        generator=torch.Generator().manual_seed(args.seed),
    )

    hidden_size = 32
    model = build_model(len(feature_names), hidden_size)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    targets = train.tensors[1]
    positives = targets.sum()
    loss_fn = nn.BCEWithLogitsLoss(
        pos_weight=(targets.numel() - positives) / positives
    )

    best_score = (-1.0, float("-inf"))
    checkpoint = {}

    for epoch in range(1, args.epochs + 1):
        model.train()
        for features, labels in batches:
            optimizer.zero_grad()
            loss = loss_fn(model(features).squeeze(-1), labels)
            loss.backward()
            optimizer.step()

        metrics = evaluate(model, validation, loss_fn)
        print(
            f"Epoch {epoch:02d}  val_loss={metrics['loss']:.4f}  "
            f"precision={metrics['precision']:.3f}  "
            f"recall={metrics['recall']:.3f}  f1={metrics['f1']:.3f}"
        )

        score = metrics["f1"], -metrics["loss"]
        if score > best_score:
            best_score = score
            checkpoint = {
                "schema_version": 1,
                "model_type": "mora_onset_mlp",
                "model_state_dict": {
                    name: tensor.detach().clone()
                    for name, tensor in model.state_dict().items()
                },
                "hidden_size": hidden_size,
                "feature_names": feature_names,
                "normalization": normalization,
                "threshold": 0.5,
                "best_epoch": epoch,
                "validation_metrics": metrics,
            }

    try:
        with args.output.open("xb") as output:
            torch.save(checkpoint, output)
    except OSError as error:
        parser.error(f"Could not save the checkpoint: {error}")

    print(f"Saved best checkpoint from epoch {checkpoint['best_epoch']} to {args.output}")


if __name__ == "__main__":
    main()