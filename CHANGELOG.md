# Changelog

## 1.1.1rc1 — local release candidate; not published

- Initialize the schema at every supported entry point before first request. Use one explicit data directory for the database and cached media. Existing source-root databases are retained, never overwritten.
- Repair the pre-profile schema in the correct order. Preserve episode-to-show links, history and notes through migration. Retire the destructive demo initializer; the legacy command now only initializes safely.
- Add non-overwriting native SQLite snapshots, consistent portable history export, blank-target-only JSON restore, and active-profile-aware Letterboxd/Trakt imports.
- Correct profile-specific movie and episode displays, note saves, and add a movie rewatch control. Replace remote fallback artwork with local artwork.
- Bundle web assets into an installable wheel. Restore the command entry point and scope the server and Compose port to local access by default.
- Add offline integration tests, a real-engine acceptance script and bilingual recovery instructions. No production registry or release publication.
