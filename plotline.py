#!/usr/bin/env python3
"""Local Plotline CLI. No network dependency for startup, snapshots, or JSON imports."""
import argparse
import json
import os
import sqlite3
from pathlib import Path
from contextlib import closing
import database


def main():
    p = argparse.ArgumentParser(description="Plotline: a local-first watch history tracker")
    p.add_argument("--version", action="version", version=database.VERSION)
    subs = p.add_subparsers(dest="command")
    start = subs.add_parser("start", help="Run the local web interface")
    start.add_argument("--port", type=int)
    start.add_argument("--no-browser", action="store_true")
    backup = subs.add_parser("backup", help="Export portable JSON watch history (no credentials or media)")
    backup.add_argument("--out", default="plotline_backup.json")
    snap = subs.add_parser("snapshot", help="Copy a complete SQLite database to a NEW file")
    snap.add_argument("--source", help="Existing database (defaults to current Plotline database)")
    snap.add_argument("--out", required=True, help="Unused destination SQLite path")
    rescue = subs.add_parser("rescue", help="Import supported TV Time / Plotline JSON, not binary phone archives")
    rescue.add_argument("archive")
    args = p.parse_args()
    try:
        if args.command == "snapshot":
            result = database.snapshot_db(args.source or database.get_db_path(), args.out)
            print(f"SQLite snapshot saved: {result}")
        elif args.command == "backup":
            import history_io
            db = Path(database.get_db_path()).resolve(strict=True)
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as con:
                con.row_factory = sqlite3.Row
                payload = history_io.export(con)
            with open(args.out, "x", encoding="utf-8") as out:
                json.dump(payload, out, ensure_ascii=False, indent=2)
            print(f"JSON watch history saved: {args.out}")
        elif args.command == "rescue":
            import importers
            with open(args.archive, encoding="utf-8-sig") as fp:
                payload = json.load(fp)
            with closing(database.init_db()) as con:
                print(importers.import_tvtime_json(payload, con))
        else:
            import server
            server.main(port=getattr(args, "port", None), open_browser=not getattr(args, "no_browser", False))
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        p.exit(1, f"Plotline: {exc}\n")


if __name__ == "__main__":
    main()
