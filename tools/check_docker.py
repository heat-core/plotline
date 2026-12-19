"""Optional real Docker Compose v2 smoke: synthetic, uniquely named, no publication."""
import json, os, shutil, subprocess, tempfile, time, uuid
from pathlib import Path
from urllib.request import urlopen, Request
ROOT=Path(__file__).resolve().parents[1]
def main():
    if not shutil.which("docker"):
        raise SystemExit("Docker missing: engine recreation NOT tested.")
    subprocess.run(["docker","compose","version"],check=True)
    nonce="plotlineqa"+uuid.uuid4().hex[:10]
    with tempfile.TemporaryDirectory(prefix=nonce) as tmp:
        dir=Path(tmp)
        # Copy only the image's public app inputs. No local datasets, secrets, or real mounts.
        for f in ("docker-compose.yml",".dockerignore","Dockerfile","database.py","gamification.py","history_io.py","importers.py","metadata.py","plotline.py","server.py"):
            shutil.copy2(ROOT/f,dir/f)
        shutil.copytree(ROOT/"web",dir/"web",ignore=shutil.ignore_patterns("__pycache__"))
        env={**os.environ,"PLOTLINE_IMAGE":f"{nonce}:test","PLOTLINE_PORT":"0"}
        def compose(*args,**kwargs):
            return subprocess.run(["docker","compose","-p",nonce,*args],cwd=dir,env=env,check=True,text=True,**kwargs)
        def ready():
            addr=compose("port","plotline","8765",capture_output=True).stdout.strip()
            url="http://"+addr
            for _ in range(60):
                try:
                    with urlopen(url+"/api/stats",timeout=2) as resp: return url,json.load(resp)
                except OSError: time.sleep(.3)
            raise AssertionError("Timed out waiting for ready /api/stats")
        try:
            compose("up","-d","--build","--pull","never")
            u,stats=ready(); assert stats["total_minutes"]==0
            data={"title":"Fixture Docker 25","runtime":25,"status":"Watched"}
            with urlopen(Request(u+"/api/movies/add",data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})) as r:
                assert json.load(r)["success"]
            prior=compose("ps","-q","plotline",capture_output=True).stdout.strip()
            assert (dir/"data"/"plotline.db").is_file()
            compose("up","-d","--force-recreate","--no-build","--pull","never")
            _,stats=ready()
            after=compose("ps","-q","plotline",capture_output=True).stdout.strip()
            assert prior and after and prior!=after
            assert stats["watched_movies"]==1 and stats["total_minutes"]==25
            print("PASS: changed container ID, same volume, one watched film/25 minutes retained.")
        finally:
            compose("down","--rmi","all")
if __name__=="__main__": main()
