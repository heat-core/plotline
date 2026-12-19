"""Bundle the Plotline CLI and its local web app using PyInstaller."""

from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory
import sys


def build():
    source = Path(__file__).resolve().parent
    web = source / "web"
    exe_name = "Plotline.exe" if sys.platform == "win32" else "Plotline"
    with TemporaryDirectory(prefix="plotline-build-") as workspace:
        args = [
            sys.executable, "-m", "PyInstaller",
            "--name", "Plotline",
            "--onefile", "--noconfirm",
            "--add-data", f"{web}:web",
        ]
        if sys.platform == "win32":
            # A Windows ICO containing our existing 192px PNG; no Pillow conversion required.
            png = (web / "icon.png").read_bytes()
            ico = Path(workspace) / "plotline.ico"
            ico.write_bytes(pack("<HHHBBBBHHII", 0, 1, 1, 192, 192, 0, 0, 1, 24, len(png), 22) + png)
            args += ["--icon", str(ico)]
        run([*args, str(source / "plotline.py")], cwd=source, check=True)
    result = source / "dist" / exe_name
    if not result.is_file():
        raise FileNotFoundError(f"Expected PyInstaller output: {result}")
    print(f"Standalone executable built: {result}")


if __name__ == "__main__":
    build()
