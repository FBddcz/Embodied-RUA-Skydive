import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from skydive_rua.actions import incremental_candidates
from skydive_rua.images import encode_png
from skydive_rua import panda_assets


def test_task_listing_without_original_project_or_simulator_import():
    source = """import json,sys
from skydive_rua.cli import main
sys.argv=['skydive-rua','tasks','--json']
main()
assert not any(n=='embodied_jev' or n.startswith('embodied_jev.') for n in sys.modules)
assert 'mujoco' not in sys.modules
"""
    output = subprocess.check_output([sys.executable, "-I", "-c", source], text=True)
    tasks = json.loads(output)
    assert {k: len(v) for k, v in tasks.items()} == {"mujoco": 3, "libero": 7, "dexjoco": 2}
    assert importlib.util.find_spec("embodied_jev") is None


def test_fixed_motor_vocabulary_without_geometry():
    actions = incremental_candidates({"tcp": [.38, -.08, .22]})
    assert len(actions) == 21
    move = next(a for a in actions if a.id == "x_pos_40")
    assert move.target == pytest.approx([.42, -.08, .22])
    assert move.admitted and move.gripper is None
    actions = incremental_candidates({"tcp": [.65, 0, .22]})
    assert not next(a for a in actions if a.id == "x_pos_2").admitted


def test_png_encoding_is_independent():
    from io import BytesIO
    from PIL import Image
    rgb = np.full((8, 6, 3), 127, dtype=np.uint8)
    image = Image.open(BytesIO(encode_png(rgb)))
    assert image.size == (6, 8)
    np.testing.assert_array_equal(np.asarray(image), rgb)


@pytest.fixture
def panda_fixture(monkeypatch, tmp_path):
    files = {"panda.xml": b"<mujoco/>", "assets/mesh.obj": b"mesh", "LICENSE": b"license"}
    spec = {"revision": "test", "repository": "example/test", "prefix": "franka_emika_panda/",
            "files": [{"path": "franka_emika_panda/" + p, "size": len(data), "sha": panda_assets.blob_hash(data)}
                      for p, data in files.items()]}
    monkeypatch.setattr(panda_assets, "manifest", lambda: spec)
    source = tmp_path / "source"
    source.mkdir()
    for p, data in files.items():
        path = source / p
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return source, spec


def test_panda_local_reuse_validates_and_is_resumable(tmp_path, panda_fixture):
    source, spec = panda_fixture
    root = tmp_path / "Panda"
    panda_assets.prepare_assets(root, source)
    assert json.loads((root / ".panda-source.json").read_text()) == spec
    panda_assets.prepare_assets(root, source)
    (root / "assets/mesh.obj").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="hash mismatch"):
        panda_assets.validate_assets(root)
    panda_assets.prepare_assets(root, source)
    assert (root / "assets/mesh.obj").read_bytes() == b"mesh"


def test_panda_refuses_unknown_and_symlink_destinations(tmp_path, panda_fixture):
    source, _ = panda_fixture
    with pytest.raises(ValueError, match="nonempty"):
        panda_assets.prepare_assets(source)
    link = tmp_path / "link"
    link.symlink_to(source, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        panda_assets.prepare_assets(link)


def test_panda_refuses_path_escape(tmp_path, panda_fixture):
    _, spec = panda_fixture
    with pytest.raises(ValueError, match="Unsafe"):
        panda_assets.asset_path(tmp_path, {"path": "franka_emika_panda/../outside"}, spec)
    with pytest.raises(ValueError, match="outside"):
        panda_assets.asset_path(tmp_path, {"path": "other/panda.xml"}, spec)


def test_installed_code_has_no_provider_or_original_imports():
    import skydive_rua
    root = Path(skydive_rua.__file__).parent
    import ast
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            modules = ([node.module] if isinstance(node, ast.ImportFrom) and node.module else
                       [a.name for a in node.names] if isinstance(node, ast.Import) else [])
            assert not any(m.split('.')[0] in {"embodied_jev", "openai", "anthropic", "keyring"} for m in modules), path
