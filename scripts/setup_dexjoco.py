"""Install optional, pinned DexJoCo sources and a separate Python 3.12 runtime.

Run this trusted script with ``python -I scripts/setup_dexjoco.py``. Upstream
packaging, demos, training code and setup hooks are never executed. Individual
Git blobs are verified and resumable; the workbench and LIBERO are untouched.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

REVISION = "1f877edf4ff00e5ae6ab2afc1083e0e8db01ad6a"
# The Git tree referenced by the pinned commit (not the API response's `sha`,
# which GitHub sometimes reports as the commit SHA for recursive requests).
TREE_SHA = "3e5c71ebdec51190c118b72b6a8c99f612e67485"
REPOSITORY = "brave-eai/dexjoco"
BASE = f"https://raw.githubusercontent.com/{REPOSITORY}/{REVISION}/"
TREE_URL = f"https://api.github.com/repos/{REPOSITORY}/git/trees/{REVISION}?recursive=1"
PACKAGE = "dexjoco1/src/dexjoco/"
SOURCE_MARKER = ".dexjoco-source.json"
RUNTIME_MARKER = ".dexjoco-runtime.json"
USER_AGENT = "optional-sim-installer/1"
DISTRIBUTIONS = (
    "mujoco", "numpy", "gymnasium", "scipy", "dm-robotics-transformations",
    "fastapi", "uvicorn",
)
_SHA = re.compile(r"[0-9a-f]{40}\Z")


def git_hash(kind: str, data: bytes) -> str:
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def blob_hash(data: bytes) -> str:
    return git_hash("blob", data)


def safe_relative(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value or "\0" in value:
        raise ValueError(f"Unsafe source path: {value!r}")
    path = PurePosixPath(value)
    if not path.parts or path.is_absolute() or path.as_posix() != value or any(p in {".", ".."} for p in path.parts):
        raise ValueError(f"Unsafe source path: {value!r}")
    if any(":" in p for p in path.parts):
        raise ValueError(f"Unsafe source path: {value!r}")
    return path


def select_files(tree: dict) -> list[dict]:
    """Authenticate the full recursive Git tree before trusting any blob hashes."""
    if not isinstance(tree, dict) or not isinstance(tree.get("tree"), list):
        raise ValueError("Invalid upstream source tree")
    if tree.get("truncated") is not False:
        raise ValueError("Incomplete upstream source tree")
    if tree.get("sha") not in {REVISION, TREE_SHA}:
        raise ValueError("Source tree is not the pinned revision")
    entries: dict[str, dict] = {}
    names: set[str] = set()
    children: dict[str, list[dict]] = {"": []}
    for item in tree["tree"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid source tree entry")
        path = safe_relative(item.get("path"))
        name = path.as_posix()
        if name.casefold() in names:
            raise ValueError(f"Duplicate source path: {name}")
        names.add(name.casefold())
        kind, mode = item.get("type"), item.get("mode")
        if (kind, mode) not in {("tree", "040000"), ("blob", "100644"), ("blob", "100755")}:
            raise ValueError(f"Unsupported source entry (symlinks/submodules are not allowed): {name}")
        if not isinstance(item.get("sha"), str) or not _SHA.fullmatch(item["sha"]):
            raise ValueError(f"Invalid Git hash: {name}")
        if kind == "blob" and (type(item.get("size")) is not int or item["size"] < 0):
            raise ValueError(f"Invalid blob size: {name}")
        entries[name] = item
        parent = path.parent.as_posix()
        children.setdefault("" if parent == "." else parent, []).append(item)
        if kind == "tree":
            children.setdefault(name, [])
    for directory, items in children.items():
        if directory and (directory not in entries or entries[directory]["type"] != "tree"):
            raise ValueError(f"Missing parent in recursive tree: {directory}")
        items.sort(key=lambda i: (PurePosixPath(i["path"]).name + ("/" if i["type"] == "tree" else "")).encode())
        payload = b"".join(
            ("40000" if i["type"] == "tree" else i["mode"]).encode() + b" "
            + PurePosixPath(i["path"]).name.encode() + b"\0" + bytes.fromhex(i["sha"])
            for i in items
        )
        expected = TREE_SHA if not directory else entries[directory]["sha"]
        if git_hash("tree", payload) != expected:
            raise ValueError(f"Pinned Git tree hash mismatch: {directory or '/'}")
    files = [
        {key: item[key] for key in ("path", "type", "mode", "sha", "size")}
        for item in entries.values()
        if item["type"] == "blob" and (
            item["path"].startswith(PACKAGE)
            or any(token in PurePosixPath(item["path"]).name.lower() for token in ("license", "copying", "notice"))
        )
    ]
    if not any(i["path"] == PACKAGE + "__init__.py" for i in files):
        raise ValueError("Pinned tree contains no DexJoCo package")
    return sorted(files, key=lambda i: i["path"])


def download(url: str) -> bytes:
    """Use HTTPS and a generic agent; curl covers hosts that reject urllib."""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=90) as response:
            return response.read()
    except (HTTPError, URLError, TimeoutError):
        curl = shutil.which("curl")
        if not curl:
            raise
        return subprocess.check_output([
            curl, "--fail", "--silent", "--show-error", "--location",
            "--proto", "=https", "--proto-redir", "=https",
            "--connect-timeout", "20", "--max-time", "180",
            "--user-agent", USER_AGENT, url,
        ])


def destination(path: Path) -> Path:
    """Resolve parents, but never silently follow the destination itself."""
    path = Path(os.path.abspath(path.expanduser()))
    if path.is_symlink():
        raise ValueError(f"Refusing symlink destination: {path}")
    return path.parent.resolve() / path.name


def checked_path(root: Path, relative: str) -> Path:
    current = root
    for component in safe_relative(relative).parts:
        current = current / component
        if current.is_symlink():
            raise ValueError(f"Refusing symlink in managed destination: {current}")
    current.resolve().relative_to(root)
    return current


def write_json(path: Path, value: dict) -> None:
    atomic_write(path, (json.dumps(value, indent=2) + "\n").encode())


def atomic_write(path: Path, data: bytes) -> None:
    if path.is_symlink():
        raise ValueError(f"Refusing symlink: {path}")
    fd, temporary = tempfile.mkstemp(prefix=".dexjoco-download-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def owned_directory(root: Path, marker: str, expected: dict) -> dict | None:
    """Only empty or previously managed destinations may be written to."""
    if root.exists() and not root.is_dir():
        raise ValueError(f"Destination is not a directory: {root}")
    marker_path = checked_path(root, marker)
    previous = None
    if marker_path.is_file():
        try:
            previous = json.loads(marker_path.read_text())
        except (ValueError, OSError) as exc:
            raise ValueError(f"Invalid ownership marker: {marker_path}") from exc
        if not isinstance(previous, dict) or any(previous.get(k) != v for k, v in expected.items()):
            raise ValueError(f"Destination belongs to a different installation: {root}")
        if previous.get("status") not in {"downloading", "installing", "ready"}:
            raise ValueError(f"Invalid installation status: {root}")
    elif root.exists() and any(root.iterdir()):
        raise ValueError(f"Refusing unknown nonempty destination: {root}")
    root.mkdir(parents=True, exist_ok=True)
    return previous


def setup_source(root: Path, tree_file: Path | None = None, workers: int = 8) -> dict:
    if workers < 1:
        raise ValueError("workers must be positive")
    tree = json.loads(Path(tree_file).read_text() if tree_file else download(TREE_URL))
    files = select_files(tree)
    root = destination(root)
    expected = {"schema_version": 1, "repository": REPOSITORY, "revision": REVISION,
                "tree_sha": TREE_SHA, "source": BASE, "files": files}
    owned_directory(root, SOURCE_MARKER, expected)
    # Reject planted links anywhere in an owned tree, not only at blob leaves.
    # Python cache files produced by later direct env imports are harmless and
    # deliberately left alone. No downloaded setup/build entry is ever run.
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in dirs + names:
            if (Path(directory) / name).is_symlink():
                raise ValueError(f"Refusing symlink in source destination: {Path(directory) / name}")
    marker = {**expected, "status": "downloading"}
    write_json(root / SOURCE_MARKER, marker)

    def fetch(item: dict) -> None:
        path = checked_path(root, item["path"])
        if path.is_file() and path.stat().st_size == item["size"] and blob_hash(path.read_bytes()) == item["sha"]:
            return
        last = None
        for _ in range(3):
            try:
                data = download(BASE + quote(item["path"], safe="/"))
                if len(data) != item["size"] or blob_hash(data) != item["sha"]:
                    raise ValueError("Source file hash mismatch: " + item["path"])
                path.parent.mkdir(parents=True, exist_ok=True)
                checked_path(root, item["path"])
                atomic_write(path, data)
                return
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                last = exc
        raise RuntimeError(f"{item['path']}: {last}") from last

    failures = []
    completed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fetch, item) for item in files]
        for future in as_completed(futures):
            try:
                future.result()
                completed += 1
            except Exception as exc:
                failures.append(str(exc))
            if (completed + len(failures)) % 50 == 0:
                print(f"{completed}/{len(files)} verified files; {len(failures)} failed", flush=True)
    if failures:
        raise RuntimeError("Re-run to resume these files: " + "; ".join(failures[:10]))
    marker["status"] = "ready"
    write_json(root / SOURCE_MARKER, marker)
    print(f"DexJoCo source ready: {root} ({len(files)} verified files, {REVISION})", flush=True)
    return marker


def python_path(env: Path) -> Path:
    return env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def check_python(python: Path, env: Path, cwd: Path) -> None:
    result = json.loads(subprocess.check_output([
        str(python), "-I", "-c",
        "import json,sys; print(json.dumps({'version':list(sys.version_info[:2]),"
        "'prefix':sys.prefix,'base_prefix':sys.base_prefix}))",
    ], text=True, cwd=cwd))
    if result["version"] != [3, 12] or Path(result["prefix"]).resolve() != env or result["prefix"] == result["base_prefix"]:
        raise ValueError("Existing .venv-dexjoco must be an isolated Python 3.12 environment; it was not modified")


def setup_runtime(root: Path, source: Path) -> tuple[Path, dict]:
    requirements = root / "benchmarks/requirements-dexjoco.txt"
    if not requirements.is_file():
        raise ValueError("Run from a source checkout with benchmarks/requirements-dexjoco.txt")
    env = destination(root / ".venv-dexjoco")
    expected = {"schema_version": 1, "repository": REPOSITORY, "revision": REVISION, "python": "3.12"}
    owned_directory(env, RUNTIME_MARKER, expected)
    python = python_path(env)
    uv = shutil.which("uv")
    if python.exists():
        check_python(python, env, root)
    else:
        write_json(env / RUNTIME_MARKER, {**expected, "status": "installing"})
        if uv:
            subprocess.run([uv, "venv", "--python", "3.12", "--allow-existing", str(env)], check=True, cwd=root)
        else:
            base = sys.executable if sys.version_info[:2] == (3, 12) else shutil.which("python3.12")
            if not base:
                raise ValueError("Python 3.12 or uv is required to create .venv-dexjoco")
            subprocess.run([base, "-I", "-m", "venv", str(env)], check=True, cwd=root)
        check_python(python, env, root)
    write_json(env / RUNTIME_MARKER, {**expected, "status": "installing"})
    installer = [uv, "pip", "install", "--python", str(python)] if uv else [str(python), "-I", "-m", "pip", "install"]
    # Wheels only: no downloaded build hooks, and never install upstream's
    # pyproject (which includes the unrelated LeRobot training/data stack).
    subprocess.run([*installer, "--only-binary", ":all:", "-r", str(requirements)], check=True, cwd=root)
    checker = [uv, "pip", "check", "--python", str(python)] if uv else [str(python), "-I", "-m", "pip", "check"]
    subprocess.run(checker, check=True, cwd=root)
    versions = json.loads(subprocess.check_output([
        str(python), "-I", "-c",
        "import importlib.metadata as m,json; print(json.dumps({n:m.version(n) for n in " + repr(DISTRIBUTIONS) + "}))",
    ], text=True, cwd=root))
    write_json(env / RUNTIME_MARKER, {**expected, "status": "ready", "source_root": str(source), "versions": versions})
    print(f"DexJoCo Python: {python}", flush=True)
    print("Runtime versions: " + json.dumps(versions, sort_keys=True), flush=True)
    return python, versions


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Trusted workbench source checkout")
    parser.add_argument("--source-root", type=Path, help="Empty or installer-managed source destination (default: ROOT/.sim/DexJoCo)")
    parser.add_argument("--tree-file", type=Path, help="Previously fetched official recursive Git tree (hash verified)")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--source-only", action="store_true", help="Download verified source/assets without creating a runtime")
    args = parser.parse_args(argv)
    root = args.root.expanduser().resolve()
    if not (root / "benchmarks/requirements-dexjoco.txt").is_file():
        parser.error("Run from a source checkout with benchmarks/requirements-dexjoco.txt")
    source = destination(args.source_root or root / ".sim/DexJoCo")
    if args.workers < 1:
        parser.error("--workers must be positive")
    try:
        setup_source(source, args.tree_file, args.workers)
        if not args.source_only:
            setup_runtime(root, source)
            print("Ready. From the repository root: skydive-rua serve --backend dexjoco --task microwave")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"DexJoCo setup failed: {exc}\n")


if __name__ == "__main__":
    main()
