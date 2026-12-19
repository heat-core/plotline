# Upgrade without losing watch history / ارتقای امن

**Keep the original until the candidate shows the same profiles, watched counts and notes.** Migrating the only copy is not a test. Never copy just the main database out of a running SQLite instance. Its committed changes may be in a sibling `-wal` file.

## Old v1.1.0 Docker containers

1. Identify the existing container and the bind mounts, and choose a private destination with enough disk space. Schedule downtime. Stop the old container (do not run `down`, remove it, or recreate it). Keep its persistent data folder and its container.
2. Copy the entire old `/app` directory to a **new, private** directory. Example: `docker cp OLD_CONTAINER:/app/. ./old-plotline-private`. This includes any SQLite companions still present; separately back up the old host bind mount including media. Never publish these directories.
3. Identify the copy containing your watch history: v1.1.0 server.py used `/app/plotline.db`; other starts may have used `/app/data/plotline.db`. Do not merge or overwrite either if both exist. Working from the candidate source, create a verified native snapshot from the chosen copy, e.g. `python plotline.py snapshot --source ./old-plotline-private/plotline.db --out ./new-plotline-data/plotline.db`. This uses SQLite's backup API and checks integrity; it does not modify the original history. Use a filesystem that supports hard links for the destination (e.g., NTFS or ext4).
4. Copy old cached media into `new-plotline-data/media` if needed. In a separate candidate install use this directory as the **new** host mount at `/app/data` (or point DATA_DIR to it for a local first check). Start the candidate, then compare selected profiles, a title, notes and stats. Keep the old backup. If an old container is already deleted its unmounted writable layer may no longer be recoverable.
5. Rollback: stop the candidate and restart the original container with its **original unmodified** dataset. Do not point v1.1.0 at a database subsequently changed by the candidate. If reverting after making new entries, back those up separately first.

## Source or portable upgrades

Stop the old app. Back up its whole directory and any externally configured DATA_DIR. Keep DB/WAL/SHM together, or take a native SQLite snapshot. An existing source-root database remains supported; if both the root and data-folder databases exist the candidate refuses to guess. Set DATA_DIR to the chosen folder explicitly. For legacy one-file executables, if data was only in an already-deleted temporary extraction directory, recovery is not guaranteed.

## خلاصهٔ فارسی

کانتینر قدیمی را متوقف کن اما پاکش نکن. از کل پوشهٔ `/app` آن و از پوشهٔ دیتای میزبان کپی خصوصی جدا بگیر؛ دیتابیس و فایل‌های همراهش باید کنار هم بمانند. با دستور snapshot بالا از دیتابیس درست، در پوشه‌ای **جدید** نسخهٔ قابل‌آزمون بساز. تصاویر را هم جدا کپی کن. نسخهٔ کاندید را فقط روی کپی اجرا کن و پروفایل‌ها، یادداشت و آمار را مقایسه کن. تا قبل از تأیید، نسخهٔ اصلی دست‌نخورده بماند. بازگشت یعنی اجرای نسخهٔ قبلی با **دادهٔ اصلی قبلی**، نه فایل تغییرکردهٔ جدید.
