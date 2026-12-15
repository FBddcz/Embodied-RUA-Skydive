"""Prepare the optional pinned Panda model without installing another project."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from skydive_rua.panda_assets import prepare_assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1] / ".sim/Panda")
    parser.add_argument("--from-directory", type=Path, help="Copy an existing pinned model after hash validation")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    try:
        root = prepare_assets(args.root, args.from_directory, args.workers)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Panda setup failed: {exc}\n")
    print(f"Panda ready: {root}")
    print("Run from the repository root: skydive-rua serve --backend mujoco --task transfer")


if __name__ == "__main__":
    main()
