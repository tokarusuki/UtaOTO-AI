"""Train a CPU baseline for detecting mora onsets."""

import argparse
import json
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def build_model(feature_count: int, hidden_size: int) -> nn.Sequential:
    """Build a frame-level classifier that outputs one logit per frame."""
    return nn.Sequential(
        nn.Linear(feature_count, hidden_size),
        nn.ReLU(),
        nn.Linear(hidden_size, 1),
    )


def load_split(recordings: list[dict], split: str) -> TensorDataset:
    """Return the labeled frames in one dataset partition."""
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

    features = torch.tensor(
        [frame["features"] for frame in frames],
        dtype=torch.float32,
    )
    targets = torch.tensor(labels, dtype=torch.float32)
    return TensorDataset(features, targets)


@torch.no_grad()
def evaluate(
    model: nn.Module,
    batches: DataLoader,
    loss_fn: nn.Module,
) -> dict[str, float]:
    """Evaluate all labeled validation frames at probability threshold 0.5."""
    model.eval()
    total_loss = 0.0
    frame_count = 0
    true_positives = false_positives = false_negatives = 0

    for features, targets in batches:
        logits = model(features).squeeze(-1)
        total_loss += loss_fn(logits, targets).item() * targets.numel()
        frame_count += targets.numel()

        predicted = logits >= 0
        actual = targets == 1
        true_positives += int((predicted & actual).sum())
        false_positives += int((predicted & ~actual).sum())
        false_negatives += int((~predicted & actual).sum())

    precision = true_positives / max(1, true_positives + false_positives)
    recall = true_positives / max(1, true_positives + false_negatives)
    denominator = 2 * true_positives + false_positives + false_negatives

    return {
        "loss": total_loss / frame_count,
        "precision": precision,
        "recall": recall,
        "f1": 2 * true_positives / max(1, denominator),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a mora onset detector on CPU.")
    parser.add_argument("dataset", type=Path, help="Prepared alignment dataset JSON")
    parser.add_argument("output", type=Path, help="Path to a new PyTorch checkpoint")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1:
        parser.error("Epochs and batch size must be positive.")

    try:
        with args.dataset.open(encoding="utf-8-sig") as source:
            dataset = json.load(source)

        if dataset["schema_version"] != 1:
            raise ValueError("Expected dataset schema version 1.")

        train = load_split(dataset["recordings"], "train")
        validation = load_split(dataset["recordings"], "validation")
        feature_names = dataset["feature_names"]
        feature_count = len(feature_names)
        for features, _ in (train.tensors, validation.tensors):
            if features.shape[1] != feature_count:
                raise ValueError("Frame feature count does not match feature_names.")
            if not torch.isfinite(features).all():
                raise ValueError("Frame features must be finite.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(f"Could not load the dataset: {error}")

    if args.output.exists():
        parser.error(f"Output file already exists: {args.output}")

    torch.manual_seed(args.seed)
    generator = torch.Generator().manual_seed(args.seed)
    train_batches = DataLoader(
        train,
        batch_size=args.batch_size,
        shuffle=True,
        generator=generator,
    )
    validation_batches = DataLoader(validation, batch_size=args.batch_size)

    hidden_size = 32
    model = build_model(feature_count, hidden_size)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)

    train_targets = train.tensors[1]
    positives = train_targets.sum()
    negatives = train_targets.numel() - positives
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=negatives / positives)

    best_metrics: dict[str, float] | None = None
    best_state = {}
    best_epoch = 0

    for epoch in range(1, args.epochs + 1):
        model.train()

        for features, targets in train_batches:
            optimizer.zero_grad()
            logits = model(features).squeeze(-1)
            loss = loss_fn(logits, targets)
            loss.backward()
            optimizer.step()

        metrics = evaluate(model, validation_batches, loss_fn)
        print(
            f"Epoch {epoch:02d}  val_loss={metrics['loss']:.4f}  "
            f"precision={metrics['precision']:.3f}  "
            f"recall={metrics['recall']:.3f}  f1={metrics['f1']:.3f}"
        )

        if best_metrics is None or (
            metrics["f1"], -metrics["loss"]
        ) > (best_metrics["f1"], -best_metrics["loss"]):
            best_metrics = metrics
            best_epoch = epoch
            best_state = {
                name: value.detach().clone()
                for name, value in model.state_dict().items()
            }

    checkpoint = {
        "schema_version": 1,
        "model_type": "mora_onset_mlp",
        "model_state_dict": best_state,
        "hidden_size": hidden_size,
        "feature_names": feature_names,
        "normalization": dataset["normalization"],
        "threshold": 0.5,
        "best_epoch": best_epoch,
        "validation_metrics": best_metrics,
    }

    try:
        with args.output.open("xb") as output:
            torch.save(checkpoint, output)
    except OSError as error:
        parser.error(f"Could not save the checkpoint: {error}")

    print(f"Saved best checkpoint from epoch {best_epoch} to {args.output}")


if __name__ == "__main__":
    main()
