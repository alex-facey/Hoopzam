import argparse
import json
import os
from pathlib import Path

from hoopzam.core.clips import data_dir

WORKSPACE = "roboflow-jvuqo"
PROJECT = "basketball-player-detection-3-ycjdo"


def download_images(version, out_dir):
    from roboflow import Roboflow

    rf = Roboflow(api_key=os.environ["ROBOFLOW_API_KEY"])
    project = rf.workspace(WORKSPACE).project(PROJECT)
    dataset = project.version(version).download("coco", location=str(out_dir))
    return Path(dataset.location)


def train(dataset_dir, output_dir, epochs, batch_size, grad_accum_steps):
    from rfdetr import RFDETRMedium

    model = RFDETRMedium()
    model.train(
        dataset_dir=str(dataset_dir),
        output_dir=str(output_dir),
        epochs=epochs,
        batch_size=batch_size,
        grad_accum_steps=grad_accum_steps,
        early_stopping=True,
    )
    return Path(output_dir) / "checkpoint_best_total.pth"


def score(checkpoint, dataset_dir):
    from rfdetr import RFDETRMedium

    model = RFDETRMedium(pretrain_weights=str(checkpoint))
    return model.evaluate(dataset_dir=str(dataset_dir), split="test")


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum-steps", type=int, default=4)
    parser.add_argument("--images", default=root / "detector_images")
    parser.add_argument("--output", default=root / "models" / "detector")
    args = parser.parse_args()

    dataset_dir = download_images(args.version, args.images)
    checkpoint = train(dataset_dir, args.output, args.epochs, args.batch_size, args.grad_accum_steps)
    metrics = score(checkpoint, dataset_dir)
    Path(args.output, "test_scores.json").write_text(json.dumps(metrics, indent=2, default=str))
    for name, value in metrics.items():
        if "mAP" in name:
            print(f"{name}: {value}")


if __name__ == "__main__":
    main()
