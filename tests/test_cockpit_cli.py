import os
from pathlib import Path
import subprocess
import sys

import pytest

from skydive_rua.cli import main


@pytest.mark.parametrize("backend,task", [("libero", "drawer-bowl"), ("dexjoco", "microwave")])
@pytest.mark.parametrize("path_kind", ["absolute", "relative", "home", "default"])
def test_optional_launcher_preserves_virtualenv_interpreter_symlink(tmp_path, monkeypatch, path_kind, backend, task):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    binary = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    worker = tmp_path / f".venv-{backend}" / binary
    worker.parent.mkdir(parents=True)
    worker.symlink_to(sys.executable)
    root = tmp_path / (".sim/LIBERO" if backend == "libero" else ".sim/DexJoCo")
    (root / "libero/libero/assets").mkdir(parents=True)
    if backend == "dexjoco":
        (root / ".dexjoco-source.json").write_text("{}")
    argv = ["skydive-rua", "serve", "--backend", backend, "--task", task, "--port", "8092"]
    if path_kind != "default":
        argument = {"absolute": str(worker), "relative": str(worker.relative_to(tmp_path)),
                    "home": "~/" + str(worker.relative_to(tmp_path))}[path_kind]
        argv.extend(["--worker-python", argument, f"--{backend}-root", str(root)])
    monkeypatch.setattr(sys, "argv", argv)
    launched = []

    def capture(command):
        launched.append(command)
        return 0

    monkeypatch.setattr(subprocess, "call", capture)
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 0
    assert len(launched) == 1
    command = launched[0]
    assert command[0] == str(worker)
    assert Path(command[0]).is_symlink()
    assert command[0] != str(worker.resolve())
    assert command[1] == "-I"
    assert Path(command[2]).name == f"{backend}_entry.py"
    assert command[command.index(f"--{backend}-root") + 1] == str(root)
    assert command[command.index("--port") + 1] == "8092"


@pytest.mark.parametrize("backend,installer", [("libero", "setup_skydive.py"), ("dexjoco", "setup_dexjoco.py")])
def test_missing_optional_environment_reports_setup_command(tmp_path, monkeypatch, capsys, backend, installer):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["skydive-rua", "serve", "--backend", backend])
    monkeypatch.setattr(subprocess, "call", lambda command: pytest.fail("Missing environment was launched"))
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    assert f"python scripts/{installer}" in capsys.readouterr().err
