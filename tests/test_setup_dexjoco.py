"""Offline tests for the optional, isolated DexJoCo installer."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path, PurePosixPath
import subprocess
from urllib.error import HTTPError

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/setup_dexjoco.py"
SPEC = importlib.util.spec_from_file_location("setup_dexjoco", SCRIPT)
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


def recursive_tree(blobs: dict[str, bytes]) -> tuple[dict, str]:
    """Construct a genuine Git tree fixture rather than bypass hash checks."""
    entries = {
        path: {"path": path, "mode": "100644", "type": "blob", "sha": setup.blob_hash(data), "size": len(data)}
        for path, data in blobs.items()
    }
    directories = {""}
    for path in blobs:
        directories.update(p.as_posix() for p in PurePosixPath(path).parents if p.as_posix() != ".")
    for directory in sorted(directories, key=lambda p: len(PurePosixPath(p).parts), reverse=True):
        children = [i for p, i in entries.items() if (str(PurePosixPath(p).parent) if str(PurePosixPath(p).parent) != "." else "") == directory]
        children.sort(key=lambda i: (PurePosixPath(i["path"]).name + ("/" if i["type"] == "tree" else "")).encode())
        payload = b"".join(
            ("40000" if i["type"] == "tree" else i["mode"]).encode() + b" "
            + PurePosixPath(i["path"]).name.encode() + b"\0" + bytes.fromhex(i["sha"])
            for i in children
        )
        digest = setup.git_hash("tree", payload)
        if directory:
            entries[directory] = {"path": directory, "mode": "040000", "type": "tree", "sha": digest}
    return {"sha": setup.REVISION, "truncated": False, "tree": list(entries.values())}, digest


@pytest.fixture
def source_tree(tmp_path, monkeypatch):
    blobs = {
        "LICENSE": b"repository license\n",
        "dexjoco1/LICENSE": b"package license\n",
        setup.PACKAGE + "__init__.py": b"# no package setup\n",
        setup.PACKAGE + "envs/bimanual_microwave_cook.py": b"# environment\n",
        setup.PACKAGE + "assets/robots/panda/LICENSE": b"robot license\n",
        setup.PACKAGE + "assets/tasks/microwave.xml": b"<mujoco/>\n",
        "external/NOTICE.txt": b"attribution outside package\n",
        "dexjoco1/pyproject.toml": b"# never executed or installed\n",
        "dexjoco1/setup.py": b"raise RuntimeError('must not execute')\n",
        "dexjoco1/src/lerobot_env_dexjoco/__init__.py": b"# not needed\n",
    }
    tree, digest = recursive_tree(blobs)
    monkeypatch.setattr(setup, "TREE_SHA", digest)
    tree_file = tmp_path / "tree.json"
    tree_file.write_text(json.dumps(tree))
    calls = []

    def download(url):
        calls.append(url)
        if url == setup.TREE_URL:
            return json.dumps(tree).encode()
        assert url.startswith(setup.BASE)
        return blobs[url.removeprefix(setup.BASE)]

    monkeypatch.setattr(setup, "download", download)
    return tree, tree_file, blobs, calls


def test_pin_and_minimal_requirements():
    assert setup.REVISION == "1f877edf4ff00e5ae6ab2afc1083e0e8db01ad6a"
    assert setup.TREE_SHA == "3e5c71ebdec51190c118b72b6a8c99f612e67485"
    requirements = (SCRIPT.parents[1] / "benchmarks/requirements-dexjoco.txt").read_text()
    packages = [line for line in requirements.splitlines() if line and not line.startswith("#")]
    assert "mujoco==3.4.0" in packages
    assert "numpy>=2.0,<2.3" in packages
    assert len(packages) == 7
    assert not any(name in "\n".join(packages) for name in ("torch", "lerobot", "huggingface", "tyro", "zarr"))


def test_git_blob_hash():
    assert setup.blob_hash(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"
    assert setup.blob_hash(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"


def test_selection_retains_all_licenses_without_packaging(source_tree):
    tree, _, _, _ = source_tree
    paths = {i["path"] for i in setup.select_files(tree)}
    assert {"LICENSE", "dexjoco1/LICENSE", "external/NOTICE.txt", setup.PACKAGE + "assets/robots/panda/LICENSE"} <= paths
    assert setup.PACKAGE + "assets/tasks/microwave.xml" in paths
    assert "dexjoco1/setup.py" not in paths
    assert "dexjoco1/pyproject.toml" not in paths
    assert "dexjoco1/src/lerobot_env_dexjoco/__init__.py" not in paths


@pytest.mark.parametrize("path", ["../escape", "/absolute", "a/../b", "a//b", "a/./b", "a\\b", "C:/evil", "", ".", "a\0b", "a/"])
def test_rejects_unsafe_paths(path):
    with pytest.raises(ValueError, match="Unsafe source path"):
        setup.safe_relative(path)


@pytest.mark.parametrize("change,match", [
    (lambda t: t.update(truncated=True), "Incomplete"),
    (lambda t: t.pop("truncated"), "Incomplete"),
    (lambda t: t.update(sha="0" * 40), "not the pinned"),
    (lambda t: t["tree"].append(copy.deepcopy(t["tree"][0])), "Duplicate"),
    (lambda t: t["tree"][0].update(mode="120000"), "Unsupported"),
    (lambda t: t["tree"][0].update(sha="bad"), "Invalid Git hash"),
    (lambda t: t["tree"][0].update(size=-1), "Invalid blob size"),
    (lambda t: t["tree"][0].update(path="../LICENSE"), "Unsafe"),
    (lambda t: t["tree"][0].update(sha="0" * 40), "hash mismatch"),
    (lambda t: t["tree"].pop(0), "hash mismatch"),
])
def test_invalid_tree_rejected_before_writing(tmp_path, source_tree, change, match):
    tree, tree_file, _, calls = source_tree
    changed = copy.deepcopy(tree)
    change(changed)
    tree_file.write_text(json.dumps(changed))
    target = tmp_path / "download"
    with pytest.raises(ValueError, match=match):
        setup.setup_source(target, tree_file)
    assert not target.exists()
    assert calls == []


@pytest.mark.parametrize("tree", [None, [], {}, {"tree": None}, {"tree": [None], "sha": setup.REVISION, "truncated": False}])
def test_malformed_tree_rejected(tree):
    with pytest.raises(ValueError, match="Invalid"):
        setup.select_files(tree)


def test_tree_root_sha_is_accepted(source_tree):
    tree = copy.deepcopy(source_tree[0])
    tree["sha"] = setup.TREE_SHA
    assert setup.select_files(tree) == setup.select_files(source_tree[0])


def test_missing_nested_tree_is_rejected(source_tree):
    tree = copy.deepcopy(source_tree[0])
    tree["tree"] = [i for i in tree["tree"] if i["path"] != "dexjoco1/src"]
    with pytest.raises(ValueError, match="hash mismatch|Missing parent"):
        setup.select_files(tree)


def test_download_and_resume_verify_every_blob(tmp_path, source_tree):
    _, tree_file, blobs, calls = source_tree
    target = tmp_path / "source"
    marker = setup.setup_source(target, tree_file, workers=2)
    assert marker["status"] == "ready"
    assert marker["revision"] == setup.REVISION
    assert json.loads((target / setup.SOURCE_MARKER).read_text()) == marker
    assert len(calls) == len(marker["files"]) == 7
    for item in marker["files"]:
        assert (target / item["path"]).read_bytes() == blobs[item["path"]]
    assert not (target / "dexjoco1/pyproject.toml").exists()
    assert not (target / "dexjoco1/setup.py").exists()
    calls.clear()
    assert setup.setup_source(target, tree_file) == marker
    assert calls == []
    damaged = target / setup.PACKAGE / "__init__.py"
    damaged.write_bytes(b"broken")
    setup.setup_source(target, tree_file)
    assert calls == [setup.BASE + setup.PACKAGE + "__init__.py"]
    assert damaged.read_bytes() == blobs[setup.PACKAGE + "__init__.py"]


def test_partial_failure_preserves_resume_marker(tmp_path, source_tree, monkeypatch):
    _, tree_file, _, calls = source_tree
    original = setup.download
    bad = setup.BASE + setup.PACKAGE + "__init__.py"

    def corrupted(url):
        return b"corrupt" if url == bad else original(url)

    monkeypatch.setattr(setup, "download", corrupted)
    target = tmp_path / "source"
    with pytest.raises(RuntimeError, match="Re-run to resume"):
        setup.setup_source(target, tree_file)
    marker = json.loads((target / setup.SOURCE_MARKER).read_text())
    assert marker["status"] == "downloading"
    assert not (target / setup.PACKAGE / "__init__.py").exists()
    assert (target / "LICENSE").exists()
    monkeypatch.setattr(setup, "download", original)
    calls.clear()
    setup.setup_source(target, tree_file)
    assert calls == [bad]
    assert json.loads((target / setup.SOURCE_MARKER).read_text())["status"] == "ready"


def test_fetches_tree_when_not_provided(tmp_path, source_tree):
    _, _, _, calls = source_tree
    setup.setup_source(tmp_path / "source")
    assert calls[0] == setup.TREE_URL


@pytest.mark.parametrize("kind", ["unknown", "bad_marker", "wrong_revision", "wrong_files", "file", "symlink"])
def test_refuses_unknown_source_destinations(tmp_path, source_tree, kind):
    _, tree_file, _, calls = source_tree
    target = tmp_path / "source"
    if kind == "file":
        target.write_text("untouched")
    elif kind == "symlink":
        outside = tmp_path / "outside"
        outside.mkdir()
        target.symlink_to(outside, target_is_directory=True)
    else:
        target.mkdir()
        (target / "keep").write_text("untouched")
        if kind == "bad_marker":
            (target / setup.SOURCE_MARKER).write_text("not JSON")
        elif kind in {"wrong_revision", "wrong_files"}:
            marker = {"schema_version": 1, "repository": setup.REPOSITORY, "revision": setup.REVISION,
                      "tree_sha": setup.TREE_SHA, "source": setup.BASE,
                      "files": setup.select_files(source_tree[0]), "status": "ready"}
            marker["revision" if kind == "wrong_revision" else "files"] = "wrong"
            (target / setup.SOURCE_MARKER).write_text(json.dumps(marker))
    with pytest.raises(ValueError):
        setup.setup_source(target, tree_file)
    assert calls == []
    if kind not in {"file", "symlink"}:
        assert (target / "keep").read_text() == "untouched"


def test_owned_source_rejects_planted_symlink(tmp_path, source_tree):
    _, tree_file, _, calls = source_tree
    target = tmp_path / "source"
    setup.setup_source(target, tree_file)
    leaf = target / setup.PACKAGE / "__init__.py"
    leaf.unlink()
    outside = tmp_path / "outside.py"
    outside.write_text("untouched")
    leaf.symlink_to(outside)
    calls.clear()
    with pytest.raises(ValueError, match="symlink"):
        setup.setup_source(target, tree_file)
    assert outside.read_text() == "untouched"
    assert calls == []


@pytest.mark.parametrize("kind", ["parent", "marker"])
def test_owned_source_rejects_symlink_ancestors_and_marker(tmp_path, source_tree, kind):
    _, tree_file, _, calls = source_tree
    target = tmp_path / "source"
    setup.setup_source(target, tree_file)
    if kind == "parent":
        path = target / "dexjoco1/src"
        outside = tmp_path / "moved"
        path.rename(outside)
        path.symlink_to(outside, target_is_directory=True)
    else:
        path = target / setup.SOURCE_MARKER
        outside = tmp_path / "marker.json"
        path.rename(outside)
        path.symlink_to(outside)
    calls.clear()
    with pytest.raises(ValueError, match="symlink"):
        setup.setup_source(target, tree_file)
    assert calls == []


def test_workers_must_be_positive(tmp_path):
    with pytest.raises(ValueError, match="workers must be positive"):
        setup.setup_source(tmp_path / "source", workers=0)
    assert not (tmp_path / "source").exists()


@pytest.fixture
def runtime_root(tmp_path):
    root = tmp_path / "trusted"
    (root / "benchmarks").mkdir(parents=True)
    (root / "benchmarks/requirements-dexjoco.txt").write_text("mujoco==3.4.0\n")
    return root


def fake_runtime_subprocess(monkeypatch, root, *, uv=True, version=(3, 12), fail_install=False):
    env = root / ".venv-dexjoco"
    calls = []
    monkeypatch.setattr(setup.shutil, "which", lambda name: "/trusted/uv" if name == "uv" and uv else "/trusted/python3.12" if name == "python3.12" else None)

    def run(command, **kwargs):
        calls.append(command)
        assert kwargs["cwd"] == root
        if "venv" in command:
            python = setup.python_path(env)
            python.parent.mkdir(parents=True, exist_ok=True)
            python.touch()
        if fail_install and "install" in command:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0)

    def output(command, **kwargs):
        calls.append(command)
        assert kwargs["cwd"] == root
        assert command[1:3] == ["-I", "-c"]
        if "base_prefix" in command[-1]:
            return json.dumps({"version": list(version), "prefix": str(env), "base_prefix": "/base"})
        return json.dumps({name: "test" for name in setup.DISTRIBUTIONS})

    monkeypatch.setattr(setup.subprocess, "run", run)
    monkeypatch.setattr(setup.subprocess, "check_output", output)
    return calls


@pytest.mark.parametrize("uv", [True, False])
def test_runtime_is_separate_and_never_builds_upstream(runtime_root, monkeypatch, uv):
    root = runtime_root
    for old in (".venv", ".venv-libero", ".sim/LIBERO"):
        (root / old).mkdir(parents=True)
        (root / old / "keep").write_text("original")
    calls = fake_runtime_subprocess(monkeypatch, root, uv=uv)
    source = root / ".sim/DexJoCo"
    python, versions = setup.setup_runtime(root, source)
    assert python == setup.python_path(root / ".venv-dexjoco")
    assert set(versions) == set(setup.DISTRIBUTIONS)
    installs = [c for c in calls if "install" in c]
    assert len(installs) == 1
    assert installs[0][-4:] == ["--only-binary", ":all:", "-r", str(root / "benchmarks/requirements-dexjoco.txt")]
    assert all(str(source) not in c for c in calls)
    assert not any("--system" in c or "-e" in c for c in calls)
    if not uv:
        assert installs[0][1:4] == ["-I", "-m", "pip"]
    marker = json.loads((root / ".venv-dexjoco" / setup.RUNTIME_MARKER).read_text())
    assert marker["status"] == "ready"
    assert marker["source_root"] == str(source)
    assert marker["python"] == "3.12"
    for old in (".venv", ".venv-libero", ".sim/LIBERO"):
        assert (root / old / "keep").read_text() == "original"
    calls.clear()
    setup.setup_runtime(root, source)
    assert not any("venv" in c for c in calls)


def test_unknown_existing_runtime_is_not_executed(runtime_root, monkeypatch):
    env = runtime_root / ".venv-dexjoco"
    env.mkdir()
    (env / "keep").write_text("original")
    calls = fake_runtime_subprocess(monkeypatch, runtime_root)
    with pytest.raises(ValueError, match="unknown nonempty"):
        setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    assert calls == []
    assert (env / "keep").read_text() == "original"


def test_incompatible_owned_runtime_is_not_modified(runtime_root, monkeypatch):
    calls = fake_runtime_subprocess(monkeypatch, runtime_root)
    setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    marker = runtime_root / ".venv-dexjoco" / setup.RUNTIME_MARKER
    before = marker.read_bytes()
    calls = fake_runtime_subprocess(monkeypatch, runtime_root, version=(3, 11))
    with pytest.raises(ValueError, match="isolated Python 3.12"):
        setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    assert len(calls) == 1
    assert marker.read_bytes() == before


@pytest.mark.parametrize("prefix,base_prefix", [("/different-env", "/base"), ("SAME", "SAME")])
def test_runtime_prefix_isolation_checked(tmp_path, monkeypatch, prefix, base_prefix):
    env = (tmp_path / ".venv-dexjoco").resolve()
    actual_prefix = str(env) if prefix == "SAME" else prefix
    actual_base = str(env) if base_prefix == "SAME" else base_prefix
    monkeypatch.setattr(setup.subprocess, "check_output", lambda *args, **kwargs: json.dumps({
        "version": [3, 12], "prefix": actual_prefix, "base_prefix": actual_base,
    }))
    with pytest.raises(ValueError, match="isolated Python 3.12"):
        setup.check_python(setup.python_path(env), env, tmp_path)


def test_runtime_symlink_destination_is_not_executed(runtime_root, monkeypatch):
    outside = runtime_root / "outside-env"
    outside.mkdir()
    (runtime_root / ".venv-dexjoco").symlink_to(outside, target_is_directory=True)
    calls = fake_runtime_subprocess(monkeypatch, runtime_root)
    with pytest.raises(ValueError, match="symlink"):
        setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    assert calls == []
    assert list(outside.iterdir()) == []


def test_failed_runtime_install_is_resumable(runtime_root, monkeypatch):
    fake_runtime_subprocess(monkeypatch, runtime_root, fail_install=True)
    with pytest.raises(subprocess.CalledProcessError):
        setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    marker = runtime_root / ".venv-dexjoco" / setup.RUNTIME_MARKER
    assert json.loads(marker.read_text())["status"] == "installing"
    calls = fake_runtime_subprocess(monkeypatch, runtime_root)
    setup.setup_runtime(runtime_root, runtime_root / ".sim/DexJoCo")
    assert not any("venv" in c for c in calls)
    assert json.loads(marker.read_text())["status"] == "ready"


def test_main_source_only_defaults_to_optional_destination(runtime_root, source_tree, monkeypatch):
    _, tree_file, _, _ = source_tree
    monkeypatch.setattr(setup, "setup_runtime", lambda *args: pytest.fail("source-only must not install runtime"))
    setup.main(["--root", str(runtime_root), "--tree-file", str(tree_file), "--source-only"])
    assert (runtime_root / ".sim/DexJoCo" / setup.SOURCE_MARKER).is_file()
    assert not (runtime_root / ".venv-dexjoco").exists()


def test_main_custom_source_destination(runtime_root, source_tree):
    _, tree_file, _, _ = source_tree
    custom = runtime_root / "optional" / "DexJoCo"
    setup.main(["--root", str(runtime_root), "--tree-file", str(tree_file),
                "--source-root", str(custom), "--source-only", "--workers", "2"])
    assert (custom / setup.SOURCE_MARKER).is_file()
    assert not (runtime_root / ".sim").exists()


def test_main_rejects_invalid_checkout(tmp_path):
    with pytest.raises(SystemExit) as exc:
        setup.main(["--root", str(tmp_path)])
    assert exc.value.code == 2
    assert not (tmp_path / ".sim").exists()


def test_download_fallback_is_https_and_generic(monkeypatch):
    def blocked(request, **kwargs):
        assert request.get_header("User-agent") == setup.USER_AGENT
        raise HTTPError(request.full_url, 403, "blocked", {}, None)

    calls = []
    monkeypatch.setattr(setup, "urlopen", blocked)
    monkeypatch.setattr(setup.shutil, "which", lambda name: "/trusted/curl")
    monkeypatch.setattr(setup.subprocess, "check_output", lambda command: calls.append(command) or b"license")
    url = setup.BASE + "LICENSE"
    assert setup.download(url) == b"license"
    assert calls[0][-1] == url
    assert "=https" in calls[0]
    assert setup.USER_AGENT in calls[0]
