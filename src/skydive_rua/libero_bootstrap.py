import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

LIBERO_REVISION = "8f1084e3132a39270c3a13ebe37270a43ece2a01"


def bootstrap(root, config_dir):
    """Avoid LIBERO's interactive first-import prompt and global ~/.libero writes."""
    root, config_dir = Path(root).resolve(), Path(config_dir).resolve()
    base = root / "libero/libero"
    for name in ("assets", "bddl_files", "init_files"):
        if not (base / name).is_dir():
            raise ValueError(f"LIBERO root is missing {name}")
    source_manifest = root / ".libero-source.json"
    if source_manifest.is_file():
        provenance = json.loads(source_manifest.read_text())
        revision = provenance["revision"]
        for item in provenance["files"]:
            path = (root / item["path"]).resolve()
            path.relative_to(root)
            data = path.read_bytes()
            digest = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
            if digest != item["sha"]:
                raise ValueError("LIBERO source/asset hash mismatch: " + item["path"])
    else:
        revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if revision != LIBERO_REVISION:
        raise ValueError(f"Expected LIBERO {LIBERO_REVISION}; found {revision}")
    import yaml
    config_dir.mkdir(parents=True, exist_ok=True)
    config = {"benchmark_root": str(base), "bddl_files": str(base / "bddl_files"),
              "init_states": str(base / "init_files"), "assets": str(base / "assets"),
              "datasets": str(root / "datasets")}
    path = config_dir / "config.yaml"
    if path.exists() and yaml.safe_load(path.read_text()) != config:
        raise ValueError("Conflicting LIBERO config; use a new --config-dir")
    if not path.exists():
        path.write_text(yaml.safe_dump(config))
    os.environ["LIBERO_CONFIG_PATH"] = str(config_dir)
    os.environ.setdefault("MUJOCO_GL", "cgl" if sys.platform == "darwin" else "egl")
    sys.path.insert(0, str(root))
    return revision
