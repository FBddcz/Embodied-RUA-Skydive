"""Launch only the optional DexJoCo runtime and this project's cockpit server."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dexjoco-root", required=True)
    parser.add_argument("--task", default="microwave")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    from skydive_rua.cockpit.dexjoco import DexjocoBackend
    DexjocoBackend.prepare(args.dexjoco_root)
    import uvicorn
    from skydive_rua.cockpit.server import create_cockpit_app
    from skydive_rua.cockpit.session import CockpitSession

    def factory(**kwargs):
        return CockpitSession(**kwargs, backend_factory=lambda task, seed: DexjocoBackend(task, seed, args.dexjoco_root))

    uvicorn.run(create_cockpit_app(args.task, args.seed, session_factory=factory),
                host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
