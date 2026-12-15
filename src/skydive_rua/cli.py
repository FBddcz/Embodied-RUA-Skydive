from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description="Embodied RUA · Skydive — multi-task screen-operated robotics")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="Open a local robotics cockpit")
    serve.add_argument("--backend", choices=["mujoco", "libero", "dexjoco"], default="mujoco")
    serve.add_argument("--task")
    serve.add_argument("--seed", type=int, default=0)
    serve.add_argument("--port", type=int, default=8091)
    serve.add_argument("--worker-python")
    serve.add_argument("--panda-root", help="Verified Panda assets (default: .sim/Panda)")
    serve.add_argument("--libero-root")
    serve.add_argument("--dexjoco-root")
    serve.add_argument("--open", action="store_true")
    tasks = sub.add_parser("tasks", help="List available tasks without loading any simulator")
    tasks.add_argument("--backend", choices=["mujoco", "libero", "dexjoco"])
    tasks.add_argument("--json", action="store_true")
    args = parser.parse_args()
    from .catalog import catalogue
    catalog = catalogue()
    if args.command == "tasks":
        selected = {args.backend: catalog[args.backend]} if args.backend else catalog
        if args.json:
            print(json.dumps(selected, ensure_ascii=False, indent=2))
        else:
            for backend, entries in selected.items():
                print(f"{backend} ({len(entries)} tasks)")
                for key, value in entries.items():
                    print(f"  {key}: {value['name']} — {value['goal']}")
        return
    if not 0 <= args.seed <= 99999 or not 1 <= args.port <= 65535:
        parser.error("seed must be 0–99999 and port must be 1–65535")
    defaults = {"mujoco": "transfer", "libero": "drawer-bowl", "dexjoco": "microwave"}
    task = args.task or defaults[args.backend]
    if task not in catalog[args.backend]:
        parser.error("Unknown task; choose: " + ", ".join(catalog[args.backend]))
    command = None
    if args.backend != "mujoco":
        binary = "Scripts/python.exe" if os.name == "nt" else "bin/python"
        worker = Path(args.worker_python or f".venv-{args.backend}/{binary}").expanduser().absolute()
        directory = "LIBERO" if args.backend == "libero" else "DexJoCo"
        root = Path(getattr(args, f"{args.backend}_root") or f".sim/{directory}").expanduser().resolve()
        marker = root / ("libero/libero/assets" if args.backend == "libero" else ".dexjoco-source.json")
        if not worker.is_file() or not marker.exists():
            installer = "setup_skydive.py" if args.backend == "libero" else "setup_dexjoco.py"
            parser.error(f"{directory} is not installed. Run: python scripts/{installer}")
        entry = Path(__file__).with_name("cockpit") / f"{args.backend}_entry.py"
        command = [str(worker), "-I", str(entry), f"--{args.backend}-root", str(root),
                   "--task", task, "--seed", str(args.seed), "--port", str(args.port)]
    else:
        from .panda_assets import asset_root, validate_assets
        if args.panda_root:
            os.environ["SKYDIVE_RUA_PANDA_ROOT"] = str(Path(args.panda_root).expanduser().resolve())
        try:
            validate_assets(asset_root())
        except (OSError, ValueError) as exc:
            parser.error(f"{exc}. Run: python -I scripts/setup_panda.py")
    if args.open:
        import threading
        import webbrowser
        timer = threading.Timer(2, webbrowser.open, args=(f"http://127.0.0.1:{args.port}",))
        timer.daemon = True
        timer.start()
    if command:
        raise SystemExit(subprocess.call(command))
    import uvicorn
    from .cockpit.server import create_cockpit_app
    uvicorn.run(create_cockpit_app(task, args.seed), host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
