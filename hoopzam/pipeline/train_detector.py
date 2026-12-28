# this file downloads the roboflow images, fine tunes RF-DETR and scores it on the test image
# training happens once (on kaggles GPU), so it lives apart from detect.py, which runs on every clip
import argparse
import json
import os
from pathlib import Path

from hoopzam.core.clips import data_dir

WORKSPACE = "roboflow-jvuqo"
PROJECTS = {
    "detector": "basketball-player-detection-3-ycjdo",
    "court": "basketball-court-detection-2",
}


def model_class(kind):
    import rfdetr

    return {"detector": rfdetr.RFDETRMedium, "court": rfdetr.RFDETRKeypointPreview}[kind]


def extra_settings(kind, epochs):
    if kind == "court":
        return {"skip_best_epochs": min(10, epochs // 5)}
    return {}


def download_images(kind, version, out_dir):
    from roboflow import Roboflow
    # reads the roboflow api key from the env
    # the key is never written in the code or notebooke, kaggle secrets puts it into the env so it doesnt leak into git
    rf = Roboflow(api_key=os.environ["ROBOFLOW_API_KEY"])
    project = rf.workspace(WORKSPACE).project(PROJECTS[kind])
    dataset = project.version(version).download("coco", location=str(out_dir))
    return Path(dataset.location)


def train(kind, dataset_dir, output_dir, epochs, batch_size, grad_accum_steps):
    # loads RF-DETR only when training acctully runs
    # the tests and githubs test can load the file without installing it 
    model = model_class(kind)()
    model.train(
        dataset_dir=str(dataset_dir),
        output_dir=str(output_dir),
        epochs=epochs,
        batch_size=batch_size,
        grad_accum_steps=grad_accum_steps,
        early_stopping=True, # stops training early if the score stops improving, extra epochs that don't help just burn kaggles 30 weekly GPU hours
        **extra_settings(kind, epochs),
    )
    return Path(output_dir) / "checkpoint_best_total.pth"


def score(kind, checkpoint, dataset_dir):
    model = model_class(kind)(pretrain_weights=str(checkpoint))
    return model.evaluate(dataset_dir=str(dataset_dir), split="test") # scores the model on test images, model never saw these during taining so this scor eis honest


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=PROJECTS, default="detector")
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--grad-accum-steps", type=int, default=4)
    parser.add_argument("--images", default=None)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    images = args.images or root / f"{args.kind}_images"
    output = args.output or root / "models" / args.kind
    dataset_dir = download_images(args.kind, args.version, images)
    checkpoint = train(args.kind, dataset_dir, output, args.epochs, args.batch_size, args.grad_accum_steps)
    metrics = score(args.kind, checkpoint, dataset_dir)
    Path(output, "test_scores.json").write_text(json.dumps(metrics, indent=2, default=str))
    for name, value in metrics.items():
        if "map" in name.lower():
            print(f"{name}: {value}")


if __name__ == "__main__":
    main()
