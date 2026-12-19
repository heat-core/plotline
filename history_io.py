"""Portable history interchange; full offline recovery uses a native SQLite snapshot."""
from datetime import datetime, timezone
from database import VERSION

TABLES = ("shows", "seasons", "episodes", "movies", "profiles", "profile_episodes", "profile_movies")

def export(con):
    with con:
        if not con.in_transaction:
            con.execute("BEGIN")
        return {"app": "Plotline", "version": VERSION, "format": 2,
                "exported_at": datetime.now(timezone.utc).isoformat(),
                **{t: [dict(r) for r in con.execute(f"SELECT * FROM {t}")] for t in TABLES}}

def restore(con, obj):
    """Restore into a fresh, empty database only. Do not overlay existing history."""
    if obj.get("app") != "Plotline" or not all(isinstance(obj.get(k), list) for k in ("shows", "episodes", "movies")):
        raise ValueError("Expected a Plotline JSON export with shows, episodes and movies")
    if obj.get("format", 1) not in (1, 2):
        raise ValueError("Unsupported history format")
    with con:
        con.execute("BEGIN IMMEDIATE")
        if any(con.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone() for t in TABLES if t != "profiles"):
            raise ValueError("Restore requires a new empty Plotline library, not an existing catalog")
        profiles = con.execute("SELECT name, avatar FROM profiles").fetchall()
        if len(profiles) != 1 or profiles[0][0] != "My Profile" or profiles[0][1] != "👑":
            raise ValueError("Restore requires a new default profile")
        # Stable v1.1 API exports included profile history; older CLI exports did not.
        if obj.get("profiles"):
            if not all(isinstance(obj.get(t), list) for t in ("profiles","profile_movies","profile_episodes")):
                raise ValueError("Incomplete profile history in export")
            con.execute("DELETE FROM profiles")
        for table in TABLES:
            rows = obj.get(table, [])
            if not isinstance(rows, list):
                raise ValueError(f"Invalid table: {table}")
            allowed = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
            for row in rows:
                if not isinstance(row, dict) or not row or not row.keys() <= allowed:
                    raise ValueError(f"Unrecognized record in {table}")
                columns = list(row)
                con.execute(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
                            [row[c] for c in columns])
        if "seasons" not in obj:
            con.execute("""INSERT INTO seasons(show_id, season_number, title, episode_count)
                        SELECT show_id, season_number, 'Season ' || season_number, COUNT(*)
                        FROM episodes GROUP BY show_id, season_number""")
        if not obj.get("profiles"):
            pid = profiles and con.execute("SELECT id FROM profiles").fetchone()[0]
            con.execute("""INSERT INTO profile_movies(profile_id,movie_id,is_watched,rewatch_count,watched_at,status,reaction,personal_note)
                           SELECT ?,id,is_watched,rewatch_count,watched_at,status,reaction,personal_note FROM movies""", (pid,))
            con.execute("""INSERT INTO profile_episodes(profile_id,episode_id,show_id,is_watched,rewatch_count,watched_at,reaction,personal_note)
                           SELECT ?,id,show_id,is_watched,rewatch_count,watched_at,reaction,personal_note FROM episodes""", (pid,))
        if con.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Export references missing show or season records")
        for hist, catalog, key in (("profile_movies","movies","movie_id"), ("profile_episodes","episodes","episode_id")):
            if con.execute(f"""SELECT 1 FROM {hist} h LEFT JOIN profiles p ON p.id=h.profile_id
                               LEFT JOIN {catalog} c ON c.id=h.{key} WHERE p.id IS NULL OR c.id IS NULL LIMIT 1""").fetchone():
                raise ValueError("Export references missing profile or title")
        if con.execute("SELECT COUNT(*) FROM profiles WHERE is_active=1").fetchone()[0] != 1:
            raise ValueError("Export must contain exactly one active profile")
        return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in TABLES}
