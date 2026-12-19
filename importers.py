import csv
import json
import io
import re
from datetime import datetime
from database import get_active_profile
import history_io

def _mark_movie(cur, pid, mid, watched):
    cur.execute("""INSERT INTO profile_movies(profile_id,movie_id,is_watched,status,watched_at)
                   VALUES(?,?,1,'Watched',?) ON CONFLICT(profile_id,movie_id) DO UPDATE
                   SET is_watched=1,status='Watched',watched_at=excluded.watched_at""", (pid,mid,watched))

def import_letterboxd_csv(csv_content, con):
    """
    Parses Letterboxd watched.csv and inserts/updates movies in Plotline.
    Format: Date, Name, Year, Letterboxd URI, Rating
    """
    cur = con.cursor()
    pid = get_active_profile(con)['id']
    reader = csv.DictReader(io.StringIO(csv_content.lstrip('\ufeff')))
    if not ({'Name', 'Title'} & set(reader.fieldnames or [])):
        raise ValueError('Expected a Letterboxd watched.csv Name column')
    imported_count = 0

    for row in reader:
        name = row.get("Name") or row.get("Title")
        if not name:
            continue
        year_str = row.get("Year", "2024")
        try:
            year = int(year_str)
        except:
            year = 2024

        watched_date = row.get("Date") or datetime.now().isoformat()
        rating_val = 0.0
        try:
            rating_str = row.get("Rating")
            if rating_str:
                rating_val = float(rating_str) * 2 # Letterboxd is 1-5, Plotline is 1-10
        except:
            pass

        # Check if movie already exists
        existing = cur.execute('SELECT id FROM movies WHERE LOWER(title) = LOWER(?)', (name.strip(),)).fetchone()
        if existing:
            cur.execute('''
            UPDATE movies SET is_watched = 1, watched_at = ?, rating = ?, status = 'Watched'
            WHERE id = ?
            ''', (watched_date, rating_val, existing[0]))
        else:
            cur.execute('''
            INSERT INTO movies (title, release_year, runtime, is_watched, watched_at, rating, status, created_at)
            VALUES (?, ?, 120, 1, ?, ?, 'Watched', ?)
            ''', (name.strip(), year, watched_date, rating_val, datetime.now().isoformat()))
        _mark_movie(cur, pid, existing[0] if existing else cur.lastrowid, watched_date)
        imported_count += 1

    con.commit()
    return imported_count

def import_trakt_history_json(json_content, con):
    """
    Parses Trakt.tv watch history export (JSON) and imports movies and episodes.
    """
    cur = con.cursor()
    data = json.loads(json_content) if isinstance(json_content, str) else json_content
    pid = get_active_profile(con)['id']
    imported_movies = 0
    imported_episodes = 0

    items = data if isinstance(data, list) else data.get("history", [])

    for item in items:
        item_type = item.get("type") or ("movie" if "movie" in item else "episode")
        watched_at = item.get("watched_at") or datetime.now().isoformat()

        if item_type == "movie":
            m_info = item.get("movie", item)
            title = m_info.get("title")
            year = m_info.get("year", 2024)
            if title:
                existing = cur.execute('SELECT id FROM movies WHERE LOWER(title) = LOWER(?)', (title.strip(),)).fetchone()
                if existing:
                    cur.execute("UPDATE movies SET is_watched = 1, watched_at = ?, status = 'Watched' WHERE id = ?", (watched_at, existing[0]))
                else:
                    cur.execute('''
                    INSERT INTO movies (title, release_year, runtime, is_watched, watched_at, status, created_at)
                    VALUES (?, ?, 120, 1, ?, 'Watched', ?)
                    ''', (title.strip(), year, watched_at, datetime.now().isoformat()))
                _mark_movie(cur, pid, existing[0] if existing else cur.lastrowid, watched_at)
                imported_movies += 1

        elif item_type == "episode":
            show_info = item.get("show", {})
            show_title = show_info.get("title")
            ep_info = item.get("episode", {})
            s_num = ep_info.get("season", 1)
            e_num = ep_info.get("number", 1)
            ep_title = ep_info.get("title", f"Episode {e_num}")

            if show_title:
                # Find or create show
                show = cur.execute('SELECT id FROM shows WHERE LOWER(title) = LOWER(?)', (show_title.strip(),)).fetchone()
                if not show:
                    cur.execute('''
                    INSERT INTO shows (title, status, total_seasons, total_episodes, created_at)
                    VALUES (?, 'Watching', ?, ?, ?)
                    ''', (show_title.strip(), s_num, s_num * 10, datetime.now().isoformat()))
                    show_id = cur.lastrowid
                else:
                    show_id = show[0]

                # Ensure season
                cur.execute('INSERT OR IGNORE INTO seasons (show_id, season_number, title) VALUES (?, ?, ?)', (show_id, s_num, f"Season {s_num}"))

                # Insert or mark episode
                cur.execute('''
                INSERT INTO episodes (show_id, season_number, episode_number, title, is_watched, watched_at)
                VALUES (?, ?, ?, ?, 1, ?) ON CONFLICT(show_id, season_number, episode_number)
                DO UPDATE SET is_watched=1, watched_at=excluded.watched_at
                ''', (show_id, s_num, e_num, ep_title, watched_at))
                eid = cur.execute("SELECT id FROM episodes WHERE show_id=? AND season_number=? AND episode_number=?", (show_id,s_num,e_num)).fetchone()[0]
                cur.execute("""INSERT INTO profile_episodes(profile_id,episode_id,show_id,is_watched,watched_at)
                               VALUES(?,?,?,1,?) ON CONFLICT(profile_id,episode_id) DO UPDATE
                               SET is_watched=1,watched_at=excluded.watched_at""", (pid,eid,show_id,watched_at))
                imported_episodes += 1

    con.commit()
    return {"movies": imported_movies, "episodes": imported_episodes}

def import_tvtime_json(json_content, con):
    """
    Parses TV Time JSON export or Plotline JSON backup and imports all records.
    """
    cur = con.cursor()
    data = json.loads(json_content) if isinstance(json_content, str) else json_content

    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    if data.get("app") == "Plotline" or ("shows" in data and "episodes" in data):
        return history_io.restore(con, data)
    if not isinstance(data.get("tracked_shows"), list):
        raise ValueError("Unrecognized TV Time JSON format")

    # If it is raw TV Time tracked shows format
    tracked_shows = data.get("tracked_shows", [])
    count = 0
    for s in tracked_shows:
        title = s.get("name") or s.get("title")
        if not title: continue
        cur.execute('''
        INSERT OR IGNORE INTO shows (tvdb_id, title, poster_url, network, status, total_seasons, total_episodes, created_at)
        VALUES (?, ?, ?, ?, 'Watching', ?, ?, ?)
        ''', (s.get("tvdb_id"), title, s.get("poster_url"), s.get("network", "TV"), 1, s.get("aired_episode_count", 10), datetime.now().isoformat()))
        count += 1
    con.commit()
    return {"shows": count}
