from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tempfile
from urllib.request import Request, urlopen

MANIFEST = Path(__file__).with_name("panda-manifest.json")
_verified = {}


def asset_root():
    return Path(os.environ.get("SKYDIVE_RUA_PANDA_ROOT", ".sim/Panda")).expanduser().resolve()


def manifest():
    return json.loads(MANIFEST.read_text())


def blob_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def asset_path(root, item, spec):
    name = item["path"]
    if not name.startswith(spec["prefix"]):
        raise ValueError("Asset outside pinned Panda directory")
    relative = PurePosixPath(name[len(spec["prefix"]):])
    if not relative.parts or relative.is_absolute() or ".." in relative.parts or "\\" in str(relative):
        raise ValueError("Unsafe Panda asset path")
    path = Path(root)
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("Panda assets cannot contain symlinks")
    path.resolve().relative_to(Path(root).resolve())
    return path


def validate_assets(root):
    root = Path(root).resolve()
    spec = manifest()
    paths = [asset_path(root, item, spec) for item in spec["files"]]
    try:
        signature = tuple((p.stat().st_size, p.stat().st_mtime_ns) for p in paths)
    except FileNotFoundError as exc:
        raise ValueError("Panda assets are missing; run python -I scripts/setup_panda.py") from exc
    if _verified.get(str(root)) == signature:
        return root
    for item, path in zip(spec["files"], paths):
        data = path.read_bytes()
        if len(data) != item["size"] or blob_hash(data) != item["sha"]:
            raise ValueError("Panda asset hash mismatch: " + item["path"])
    _verified[str(root)] = signature
    return root


def prepare_assets(root, source=None, workers=6):
    if workers < 1:
        raise ValueError("workers must be positive")
    root = Path(root).expanduser().absolute()
    if root.is_symlink():
        raise ValueError("Refusing symlink destination")
    spec = manifest()
    marker = root / ".panda-source.json"
    if root.exists():
        if not root.is_dir() or marker.is_symlink():
            raise ValueError("Invalid Panda destination")
        if any(root.iterdir()) and not marker.is_file():
            raise ValueError("Refusing unknown nonempty destination")
        if marker.exists() and json.loads(marker.read_text()) != spec:
            raise ValueError("Destination contains another Panda version")
    if source is not None:
        source = validate_assets(source)
    root.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps(spec, indent=2) + "\n")
    base = f"https://raw.githubusercontent.com/{spec['repository']}/{spec['revision']}/"

    def fetch(item):
        path = asset_path(root, item, spec)
        if path.is_file() and blob_hash(path.read_bytes()) == item["sha"]:
            return
        if source is not None:
            data = asset_path(source, item, spec).read_bytes()
        else:
            request = Request(base + item["path"], headers={"User-Agent": "optional-sim-installer/1"})
            with urlopen(request, timeout=90) as response:
                data = response.read()
        if len(data) != item["size"] or blob_hash(data) != item["sha"]:
            raise ValueError("Panda asset hash mismatch: " + item["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        asset_path(root, item, spec)
        fd, temporary = tempfile.mkstemp(prefix=".panda-download-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(data)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(fetch, spec["files"]))
    return validate_assets(root)
