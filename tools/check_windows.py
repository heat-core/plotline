"""Native Windows acceptance of a fresh checkout ZIP and loose, standalone EXE."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def api(url, route, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = Request(url + route, data=data, headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


@contextmanager
def running(command, folder, log, env):
    with log.open("wb") as output:
        process = subprocess.Popen(
            command, cwd=folder, env=env, stdin=subprocess.DEVNULL,
            stdout=output, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        try:
            for _ in range(240):
                lines = log.read_bytes().decode("utf-8", errors="replace")
                match = re.search(r"Plotline ready at (http://127\.0\.0\.1:\d+)", lines)
                if match:
                    yield match[1]
                    break
                if process.poll() is not None:
                    raise RuntimeError(f"Fixture exited with {process.returncode}: {lines}")
                time.sleep(0.25)
            else:
                raise TimeoutError(f"No loopback listener after 60 seconds: {lines}")
        finally:
            if process.poll() is None:
                try:
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                    process.wait(timeout=5)
                except (subprocess.TimeoutExpired, OSError):
                    # Cleanup only the isolated fixture process tree we just started.
                    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                   check=False, capture_output=True)
                    process.wait(timeout=15)


def check_relaunch(command, folder, scratch, env, name):
    with running(command, folder, scratch / f"{name}-first.txt", env) as url:
        assert api(url, "/api/stats")["total_minutes"] == 0
        movie = api(url, "/api/movies/add", {"title": "Windows QA Fixture", "runtime": 95, "status": "Watched"})
        assert movie.get("success")
        assert api(url, f"/api/movies/{movie['id']}/rewatch", {"delta": 1})["success"]
        assert api(url, "/api/stats")["total_minutes"] == 190
    assert (folder / "data" / "plotline.db").is_file()
    with running(command, folder, scratch / f"{name}-second.txt", env) as url:
        stats = api(url, "/api/stats")
        assert stats["watched_movies"] == 1 and stats["movie_rewatches"] == 1
        assert stats["total_minutes"] == 190
        with urlopen(url + "/", timeout=5) as response:
            assert response.status == 200 and b"Plotline" in response.read()
    print(f"PASS: {name}: clean launch, synthetic watch 95 to 190, fresh process retained SQLite and served UI.")


def main():
    if sys.platform != "win32":
        raise SystemExit("Native Windows runner required")
    print(f"Native Windows {platform.release()} {platform.version()}, {platform.machine()}, Python {sys.version.split()[0]}")
    with tempfile.TemporaryDirectory(prefix="plotline-win-") as tmp:
        scratch = Path(tmp)
        archive, source, portable = scratch / "source.zip", scratch / "source", scratch / "portable"
        subprocess.run(["git", "archive", "--format=zip", f"--output={archive}", "HEAD"],
                       cwd=ROOT, check=True)
        with ZipFile(archive) as source_zip:
            source_zip.extractall(source)
        env = {"PLOTLINE_HOST": "127.0.0.1", "PYTHONUTF8": "1", **{
            key: value for key, value in os.environ.items()
            if key.upper() not in {"PYTHONPATH", "PYTHONHOME", "DATA_DIR", "PLOTLINE_HOST", "PYTHONUTF8"}
        }}
        args = ["start", "--port", "0", "--no-browser"]
        check_relaunch([env["COMSPEC"], "/d", "/c", "run_app.bat", *args],
                       source, scratch, env, "Windows ZIP launcher")
        subprocess.run([sys.executable, "build_desktop.py"], cwd=source, check=True, env=env)
        portable.mkdir()
        exe = portable / "Plotline.exe"
        shutil.copy2(source / "dist" / "Plotline.exe", exe)
        # No adjacent Python files and no Python installation in PATH for the EXE run.
        win = Path(env["WINDIR"])
        limited = {key: value for key, value in env.items() if key.upper() != "PATH"}
        limited["PATH"] = os.pathsep.join((str(win / "System32"), str(win)))
        check_relaunch([str(exe), *args], portable, scratch, limited, "PyInstaller EXE")


if __name__ == "__main__":
    main()
