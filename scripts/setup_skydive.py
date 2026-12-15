"""Install optional Skydive/LIBERO support without changing the workbench environment."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    requirements = root / "benchmarks/requirements-libero.txt"
    if not requirements.is_file():
        parser.error("Run from a source checkout with benchmarks/requirements-libero.txt")
    env = root / ".venv-libero"
    python = env / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    uv = shutil.which("uv")
    if not python.exists():
        if uv:
            subprocess.run([uv, "venv", "--python", "3.11", str(env)], check=True)
        else:
            if sys.version_info[:2] != (3, 11):
                parser.error("Without uv, run this installer with Python 3.11")
            subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
    else:
        version = subprocess.check_output([str(python), "-I", "-c", "import sys; print('%s.%s' % sys.version_info[:2])"], text=True).strip()
        if version != "3.11":
            parser.error("Existing .venv-libero must use Python 3.11; create a separate compatible environment instead of modifying it")
    installer = [uv, "pip", "install", "--python", str(python)] if uv else [str(python), "-m", "pip", "install"]
    subprocess.run([*installer, "-r", str(requirements), "fastapi>=0.115,<1", "uvicorn>=0.30,<1"], check=True)
    subprocess.run([sys.executable, "-I", str(root / "scripts/setup_libero.py"), "--root", str(root / ".sim/LIBERO")], check=True)
    print("Ready. From the repository root: skydive-rua serve --backend libero --task drawer-bowl --open")


if __name__ == "__main__":
    main()
