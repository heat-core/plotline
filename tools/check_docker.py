"""Actual Docker Compose v2 smoke on a disposable local project. No registry writes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen
import uuid

ROOT = Path(__file__).resolve().parents[1]


def main():
    if not shutil.which("docker"):
        raise SystemExit("Docker missing: engine recreation NOT tested.")
    subprocess.run(["docker", "version", "--format", "Docker Engine {{.Server.Version}}"], check=True)
    subprocess.run(["docker", "compose", "version"], check=True)
    nonce = "plotlineqa" + uuid.uuid4().hex[:10]
    with tempfile.TemporaryDirectory(prefix=nonce) as tmp:
        sandbox = Path(tmp)
        # Copy public app inputs only. This project cannot see a user's own data directory.
        for name in ("docker-compose.yml", ".dockerignore", "Dockerfile", "database.py",
                     "gamification.py", "history_io.py", "importers.py", "metadata.py",
                     "plotline.py", "server.py"):
            shutil.copy2(ROOT / name, sandbox / name)
        shutil.copytree(ROOT / "web", sandbox / "web", ignore=shutil.ignore_patterns("__pycache__"))
        # The parent has private permissions. Keep the owned bind directories removable
        # by the test runner even if root in the container writes SQLite files.
        data_dir = sandbox / "data"
        (data_dir / "media").mkdir(parents=True)
        data_dir.chmod(0o777)
        (data_dir / "media").chmod(0o777)
        env = {**os.environ, "PLOTLINE_IMAGE": f"{nonce}:test", "PLOTLINE_PORT": "0"}

        def compose(*args, **kwargs):
            return subprocess.run(
                ["docker", "compose", "-p", nonce, *args],
                cwd=sandbox, env=env, check=True, text=True, **kwargs,
            )

        def ready():
            for _ in range(90):
                try:
                    addr = compose("port", "plotline", "8765", capture_output=True).stdout.strip()
                    url = "http://" + addr
                    with urlopen(url + "/api/stats", timeout=2) as resp:
                        return url, json.load(resp)
                except (OSError, subprocess.CalledProcessError, ValueError):
                    time.sleep(0.25)
            compose("logs", "--no-color", "plotline")
            raise AssertionError("Timed out waiting for fresh /api/stats")

        try:
            compose("build", "plotline")
            compose("up", "-d", "--no-build", "--pull", "never", "plotline")
            url, stats = ready()
            assert stats["watched_movies"] == stats["total_minutes"] == 0
            payload = {"title": "Fixture Docker 25", "runtime": 25, "status": "Watched"}
            headers = {"Content-Type": "application/json"}
            with urlopen(Request(url + "/api/movies/add", data=json.dumps(payload).encode(),
                                 headers=headers), timeout=5) as response:
                assert json.load(response)["success"]
            first = compose("ps", "-q", "plotline", capture_output=True).stdout.strip()
            assert (data_dir / "plotline.db").is_file()
            _, stats = ready()
            assert stats["watched_movies"] == 1 and stats["total_minutes"] == 25
            compose("up", "-d", "--force-recreate", "--no-build", "--pull", "never", "plotline")
            _, stats = ready()
            second = compose("ps", "-q", "plotline", capture_output=True).stdout.strip()
            assert first and second and first != second
            assert stats["watched_movies"] == 1 and stats["total_minutes"] == 25
            print("PASS: Compose gave a new container ID; same mounted SQLite retained one film / 25 minutes.")
        finally:
            # Only the unique project and files created by this test are stopped.
            compose("down")


if __name__ == "__main__":
    main()
