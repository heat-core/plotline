import sqlite3
import os
from datetime import datetime

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent
DB_NAME = "plotline.db"
VERSION = "1.1.1rc1"

def _portable_base():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return BASE_DIR if (BASE_DIR / "web" / "index.html").is_file() else None

def get_data_dir():
    """User-writable directory for new databases, media and explicit volumes."""
    override = os.environ.get("DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    portable = _portable_base()
    if portable is not None:
        return portable / "data"
    if sys.platform == "win32":
        home = Path(os.getenv("LOCALAPPDATA") or Path.home())
    elif sys.platform == "darwin":
        home = Path.home() / "Library" / "Application Support"
    else:
        home = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return home / "Plotline"

def get_db_path():
    target = get_data_dir() / DB_NAME
    base = _portable_base()
    legacy = base / DB_NAME if base is not None else None
    if not os.environ.get("DATA_DIR") and legacy is not None and legacy.is_file():
        if target.exists() and legacy.resolve() != target.resolve():
            raise RuntimeError("Two Plotline databases exist. Set DATA_DIR to the folder of the database you intend to open; nothing has been modified.")
        return str(legacy)
    return str(target)

def connect():
    con = sqlite3.connect(get_db_path(), timeout=10)
    con.row_factory = sqlite3.Row
    return con

def snapshot_db(source, output):
    """Copy consistent committed SQLite state (including WAL), never overwrite."""
    import tempfile
    source = Path(source).expanduser().resolve(strict=True)
    output = Path(output).expanduser().absolute()
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging = Path(tmp) / DB_NAME
        src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
        dst = sqlite3.connect(staging)
        try:
            if not src.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='shows'").fetchone():
                raise ValueError("Not a recognized Plotline database")
            src.backup(dst)
            if dst.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("SQLite consistency check failed")
        finally:
            src.close()
            dst.close()
        # Create a new directory entry atomically: cannot replace existing output.
        # Same-filesystem staging makes this safe on NTFS, ext4 and APFS.
        os.link(staging, output)
    return output

def init_db(db_path=None):
    if not db_path:
        db_path = get_db_path()
        
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    # Enable WAL mode
    con.execute('PRAGMA journal_mode = WAL;')
    cur = con.cursor()
    cur.execute('BEGIN IMMEDIATE')
    
    # 1. Shows
    cur.execute('''
    CREATE TABLE IF NOT EXISTS shows (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tvdb_id INTEGER UNIQUE,
        tmdb_id INTEGER,
        title TEXT NOT NULL,
        overview TEXT,
        poster_url TEXT,
        fanart_url TEXT,
        network TEXT,
        status TEXT DEFAULT 'Watching',
        total_seasons INTEGER DEFAULT 1,
        total_episodes INTEGER DEFAULT 0,
        runtime_per_episode INTEGER DEFAULT 45,
        created_at TEXT
    )
    ''')
    
    # 2. Seasons
    cur.execute('''
    CREATE TABLE IF NOT EXISTS seasons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        show_id INTEGER NOT NULL,
        season_number INTEGER NOT NULL,
        title TEXT,
        episode_count INTEGER DEFAULT 0,
        FOREIGN KEY (show_id) REFERENCES shows (id) ON DELETE CASCADE,
        UNIQUE (show_id, season_number)
    )
    ''')
    
    # 3. Episodes
    cur.execute('''
    CREATE TABLE IF NOT EXISTS episodes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        show_id INTEGER NOT NULL,
        season_number INTEGER NOT NULL,
        episode_number INTEGER NOT NULL,
        title TEXT,
        overview TEXT,
        air_date TEXT,
        runtime INTEGER DEFAULT 45,
        is_watched INTEGER DEFAULT 0,
        rewatch_count INTEGER DEFAULT 0,
        watched_at TEXT,
        rating REAL DEFAULT 0.0,
        reaction TEXT DEFAULT '',
        personal_note TEXT DEFAULT '',
        FOREIGN KEY (show_id) REFERENCES shows (id) ON DELETE CASCADE,
        UNIQUE (show_id, season_number, episode_number)
    )
    ''')
    
    # 4. Movies
    cur.execute('''
    CREATE TABLE IF NOT EXISTS movies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tmdb_id INTEGER,
        tvdb_id INTEGER,
        title TEXT NOT NULL,
        overview TEXT,
        poster_url TEXT,
        fanart_url TEXT,
        release_year INTEGER,
        runtime INTEGER DEFAULT 120,
        is_watched INTEGER DEFAULT 0,
        rewatch_count INTEGER DEFAULT 0,
        watched_at TEXT,
        rating REAL DEFAULT 0.0,
        reaction TEXT DEFAULT '',
        personal_note TEXT DEFAULT '',
        status TEXT DEFAULT 'Plan to Watch',
        created_at TEXT
    )
    ''')
    
    # 5. User Profile
    cur.execute('''
    CREATE TABLE IF NOT EXISTS user_profile (
        id INTEGER PRIMARY KEY,
        user_id TEXT,
        name TEXT,
        email TEXT,
        timezone TEXT,
        created_at TEXT
    )
    ''')

    # 6. App Settings
    cur.execute('''
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT,
        updated_at TEXT
    )
    ''')

    # 7. Multi-Profile Tables
    cur.execute('''
    CREATE TABLE IF NOT EXISTS profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        avatar TEXT DEFAULT '👤',
        is_active INTEGER DEFAULT 0,
        created_at TEXT
    )
    ''')

    cur.execute('''
    CREATE TABLE IF NOT EXISTS profile_episodes (
        profile_id INTEGER NOT NULL,
        episode_id INTEGER NOT NULL,
        show_id INTEGER DEFAULT 0,
        is_watched INTEGER DEFAULT 0,
        rewatch_count INTEGER DEFAULT 0,
        watched_at TEXT,
        reaction TEXT DEFAULT '',
        personal_note TEXT DEFAULT '',
        PRIMARY KEY (profile_id, episode_id)
    )
    ''')

    cur.execute('''
    CREATE TABLE IF NOT EXISTS profile_movies (
        profile_id INTEGER NOT NULL,
        movie_id INTEGER NOT NULL,
        is_watched INTEGER DEFAULT 0,
        rewatch_count INTEGER DEFAULT 0,
        watched_at TEXT,
        status TEXT DEFAULT 'Plan to Watch',
        reaction TEXT DEFAULT '',
        personal_note TEXT DEFAULT '',
        PRIMARY KEY (profile_id, movie_id)
    )
    ''')

    # Apply legacy v1/seed schema changes before selecting any new columns.
    for table, column, definition in (
        ("profile_episodes", "show_id", "INTEGER DEFAULT 0"),
        ("episodes", "reaction", "TEXT DEFAULT ''"),
        ("episodes", "personal_note", "TEXT DEFAULT ''"),
        ("movies", "reaction", "TEXT DEFAULT ''"),
        ("movies", "personal_note", "TEXT DEFAULT ''"),
    ):
        columns = {row[1] for row in cur.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    cur.execute("""UPDATE profile_episodes SET show_id = (
                   SELECT e.show_id FROM episodes e WHERE e.id = profile_episodes.episode_id)
                   WHERE (show_id IS NULL OR show_id = 0)
                   AND EXISTS (SELECT 1 FROM episodes e WHERE e.id = profile_episodes.episode_id)""")

    # Ensure at least one active default profile exists
    p_count = cur.execute('SELECT COUNT(*) FROM profiles').fetchone()[0]
    if p_count == 0:
        existing_user = cur.execute('SELECT name FROM user_profile LIMIT 1').fetchone()
        name = existing_user[0] if (existing_user and existing_user[0]) else 'My Profile'
        now_str = datetime.now().isoformat()
        cur.execute('INSERT INTO profiles (name, avatar, is_active, created_at) VALUES (?, ?, 1, ?)', (name, '👑', now_str))
        default_pid = cur.lastrowid

        # Migrate existing watched episodes to profile 1
        cur.execute('''
        INSERT OR IGNORE INTO profile_episodes (profile_id, episode_id, show_id, is_watched, rewatch_count, watched_at, reaction, personal_note)
        SELECT ?, id, show_id, is_watched, rewatch_count, watched_at, reaction, personal_note FROM episodes
        WHERE is_watched = 1 OR rewatch_count > 0 OR reaction != '' OR personal_note != ''
        ''', (default_pid,))

        # Migrate existing movies to profile 1
        cur.execute('''
        INSERT OR IGNORE INTO profile_movies (profile_id, movie_id, is_watched, rewatch_count, watched_at, status, reaction, personal_note)
        SELECT ?, id, is_watched, rewatch_count, watched_at, status, reaction, personal_note FROM movies
        ''', (default_pid,))

    con.commit()
    cur.close()
    return con

def get_active_profile(con):
    cur = con.cursor()
    row = cur.execute('SELECT * FROM profiles WHERE is_active = 1 LIMIT 1').fetchone()
    if not row:
        row = cur.execute('SELECT * FROM profiles ORDER BY id ASC LIMIT 1').fetchone()
        if row:
            cur.execute('UPDATE profiles SET is_active = 1 WHERE id = ?', (row['id'],))
            con.commit()
    return dict(row) if row else {"id": 1, "name": "My Profile", "avatar": "👑"}

def set_active_profile(con, profile_id):
    cur = con.cursor()
    cur.execute('UPDATE profiles SET is_active = 0')
    cur.execute('UPDATE profiles SET is_active = 1 WHERE id = ?', (profile_id,))
    con.commit()
    return get_active_profile(con)
