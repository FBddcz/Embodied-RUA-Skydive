"""Run the cockpit inside an optional simulator environment, never changing the original one."""
from pathlib import Path
import argparse
import sys

# -I ignores the working directory; this explicitly loads only this project's package.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--libero-root", required=True)
    parser.add_argument("--task", default="drawer-bowl")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--port", type=int, default=8091)
    args = parser.parse_args()
    import uvicorn
    from skydive_rua.cockpit.libero import LiberoBackend
    from skydive_rua.cockpit.server import create_cockpit_app
    from skydive_rua.cockpit.session import CockpitSession

    LiberoBackend.prepare(args.libero_root)

    def factory(**kwargs):
        return CockpitSession(**kwargs, backend_factory=lambda task, seed: LiberoBackend(task, seed, args.libero_root))
    uvicorn.run(create_cockpit_app(args.task, args.seed, session_factory=factory), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
