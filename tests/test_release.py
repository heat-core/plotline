"""Run in isolated scratch directories with fake records only."""
import os, sys, json, sqlite3, subprocess, tempfile, shutil, unittest, urllib.request, urllib.error
from contextlib import contextmanager, closing
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import database, history_io, importers

def request(url, route, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url + route, data=body, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=8) as response:
        return json.load(response)

@contextmanager
def running(app, data, cli=False, executable=None):
    exe = list(executable) if executable else ([sys.executable, str(app / "plotline.py"), "start", "--port", "0", "--no-browser"] if cli else [sys.executable, str(app / "server.py")])
    env={**os.environ,"PORT":"0","PLOTLINE_HOST":"127.0.0.1","PYTHONDONTWRITEBYTECODE":"1"}
    if data is None: env.pop("DATA_DIR", None)
    else: env["DATA_DIR"]=str(data)
    p=subprocess.Popen(exe,cwd=app,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        line=p.stdout.readline()
        if not line.startswith("Plotline ready at "):
            raise RuntimeError(line + (p.stderr.read() if p.poll() is not None else "no readiness message"))
        yield line.split()[3]
    finally:
        p.terminate()
        try: p.wait(timeout=5)
        except subprocess.TimeoutExpired: p.kill(); p.wait()
        p.stdout.close(); p.stderr.close()

def appcopy(dst):
    dst.mkdir()
    for f in ROOT.glob("*.py"):
        shutil.copy2(f, dst/f.name)
    shutil.copytree(ROOT/"web", dst/"web", ignore=shutil.ignore_patterns("__pycache__"))
    return dst

class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def test_cold_server_then_new_app_same_volume_with_full_profile_state(self):
        volume=self.base/"volume"; first=appcopy(self.base/"app1")
        with running(first,volume) as u:
            self.assertEqual(request(u,"/api/stats")["total_minutes"],0)
            movie=request(u,"/api/movies/add",{"title":"A Fictional Light","runtime":95,"status":"Watched"})["id"]
            self.assertEqual(request(u,"/api/stats")["total_minutes"],95)
            request(u,f"/api/movies/{movie}/rewatch",{"delta":1})
            request(u,f"/api/movies/{movie}/note",{"note":"demo note"})
            self.assertEqual(request(u,"/api/stats")["total_minutes"],190)
            show=request(u,"/api/shows/add",{"title":"Test Series","seasons_count":1,"episodes_per_season":2,"runtime":25})["id"]
            ep=request(u,f"/api/shows/{show}")["seasons"][0]["episodes"][0]["id"]
            request(u,f"/api/episodes/{ep}/toggle",{})
            request(u,f"/api/episodes/{ep}/note",{"note":"synthetic"})
            self.assertEqual(request(u,"/api/stats")["total_minutes"],215)
            pid=request(u,"/api/profiles/add",{"name":"Demo B"})["id"]
            request(u,"/api/profiles/switch",{"profile_id":pid})
            self.assertEqual(request(u,"/api/stats")["total_minutes"],0)
            self.assertEqual(request(u,"/api/movies")[0]["is_watched"],0)
            self.assertEqual(request(u,"/api/movies")[0]["personal_note"],"")
            self.assertEqual(request(u,f"/api/shows/{show}")["seasons"][0]["episodes"][0]["is_watched"],0)
            request(u,"/api/profiles/switch",{"profile_id":1})
            export=request(u,"/api/backup")
            self.assertEqual(len(export["seasons"]),1)
        other=appcopy(self.base/"app2")
        self.assertFalse((first/"plotline.db").exists())
        self.assertTrue((volume/"plotline.db").is_file())
        with running(other,volume,cli=True) as u:
            self.assertEqual(request(u,"/api/stats")["total_minutes"],215)
            self.assertEqual(request(u,"/api/movies")[0]["rewatch_count"],1)
            self.assertEqual(request(u,"/api/movies")[0]["personal_note"],"demo note")
            self.assertEqual(request(u,"/api/shows")[0]["watched_eps"],1)
        with running(other,self.base/"blank") as u:
            request(u,"/api/import/tvtime",{"json_content":json.dumps(export)})
            self.assertEqual(request(u,"/api/stats")["total_minutes"],215)
            with self.assertRaises(urllib.error.HTTPError) as err: request(u,"/api/import/tvtime",{"json_content":json.dumps(export)})
            self.assertEqual(err.exception.code,400)
            self.assertEqual(request(u,"/api/stats")["total_minutes"],215)
    def test_legacy_root_db_kept_and_ambiguous_db_refused(self):
        app=appcopy(self.base/"app"); legacy=app/"plotline.db"
        with closing(database.init_db(legacy)) as con:
            con.execute("UPDATE profiles SET name='Existing profile'"); con.commit()
        with running(app,None) as u:
            self.assertEqual(request(u,"/api/stats")["active_profile"]["name"],"Existing profile")
        other=app/"data/plotline.db"; database.snapshot_db(legacy,other)
        with mock.patch('database._portable_base',return_value=app), mock.patch.dict(os.environ,{},clear=True):
            with self.assertRaisesRegex(RuntimeError,"Two Plotline"): database.get_db_path()
            with mock.patch.dict(os.environ,{"DATA_DIR":str(other.parent)}):
                self.assertEqual(database.get_db_path(),str(other))
    def test_legacy_preprofile_schema_migrates_before_data_copy(self):
        dest=self.base/"old.db"
        with closing(database.init_db(dest)) as con:
            con.execute("INSERT INTO shows(id,title) VALUES(11,'Test')")
            con.execute("INSERT INTO episodes(id,show_id,season_number,episode_number,runtime,is_watched) VALUES(4,11,1,1,25,1)")
            for col in ("reaction","personal_note"):
                for table in ("episodes","movies"): con.execute(f"ALTER TABLE {table} DROP COLUMN {col}")
            for table in ("profile_movies","profile_episodes","profiles"): con.execute(f"DROP TABLE {table}")
            con.commit()
        for _ in range(2):
            with closing(database.init_db(dest)) as con:
                self.assertEqual(tuple(con.execute("SELECT episode_id,show_id,is_watched FROM profile_episodes").fetchone()),(4,11,1))
    def test_snapshot_captures_wal_and_refuses_existing_output(self):
        src=self.base/"src.db"; out=self.base/"new.db"
        with closing(database.init_db(src)) as c:
            c.execute("UPDATE profiles SET name='WAL record'"); c.commit()
            database.snapshot_db(src,out)
            with self.assertRaises(FileExistsError): database.snapshot_db(src,out)
        with closing(sqlite3.connect(out)) as c:
            self.assertEqual(c.execute("SELECT name FROM profiles").fetchone()[0],"WAL record")
    def test_cli_backup_and_safe_legacy_init(self):
        app=appcopy(self.base/"app"); data=self.base/"data"; env={**os.environ,"DATA_DIR":str(data)}
        cmd=lambda *args: subprocess.run([sys.executable,*args],cwd=app,env=env,text=True,capture_output=True)
        self.assertEqual(cmd("init_database.py").returncode,0)
        with closing(sqlite3.connect(data/"plotline.db")) as con:
            con.execute("UPDATE profiles SET name='Retained'"); con.commit()
        self.assertEqual(cmd("init_database.py").returncode,0)
        out=self.base/"export.json"
        self.assertEqual(cmd("plotline.py","backup","--out",str(out)).returncode,0)
        self.assertEqual(json.loads(out.read_text())["profiles"][0]["name"],"Retained")
        self.assertNotEqual(cmd("plotline.py","backup","--out",str(out)).returncode,0)
    def test_importers_idempotent_and_active_profile_counts(self):
        with running(appcopy(self.base/"app"),self.base/"data") as u:
            for _ in range(2):
                request(u,"/api/import/letterboxd",{"csv_content":"Date,Name,Year\n2025-01-01,Fixture One,2024\n"})
                data=[{"type":"episode","show":{"title":"Only Fixture"},"episode":{"season":1,"number":1,"title":"First"}}]
                request(u,"/api/import/trakt",{"json_content":json.dumps(data)})
            stats=request(u,"/api/stats")
            self.assertEqual((stats["watched_movies"],stats["watched_episodes"],stats["total_minutes"]),(1,1,165))
            pid=request(u,"/api/profiles/add",{"name":"Other"})["id"]
            request(u,"/api/profiles/switch",{"profile_id":pid})
            self.assertEqual(request(u,"/api/stats")["total_minutes"],0)
    def test_json_restore_rollback_on_invalid_foreign_record(self):
        with closing(database.init_db(self.base/"x.db")) as con:
            obj=history_io.export(con)
            obj["profile_movies"]=[{"profile_id":1,"movie_id":123,"is_watched":1}]
            with self.assertRaises(ValueError): history_io.restore(con,obj)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM profile_movies").fetchone()[0],0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM profiles").fetchone()[0],1)

if __name__=="__main__": unittest.main()
