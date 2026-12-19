# Plotline

[فارسی](README.fa.md) · [Upgrade & recovery](docs/UPGRADE.md) · [Release checks](RELEASE-CHECKLIST.md) · [Changes](CHANGELOG.md)

A local-first watch diary for films, TV and anime. Log an episode, count a rewatch, and see watched minutes for the selected profile. Your watch history stays in a SQLite database you control.

**1.1.1rc1 is a candidate, not a published stable release.** The previous public release is [v1.1.0](https://github.com/heat-core/plotline/releases/tag/v1.1.0). Upgrading an old Docker install? **Do not recreate or delete its container until you have made an independent copy of its database.** See [the recovery procedure](docs/UPGRADE.md).

## Start

Requires Python 3.10 or later. The source application has no third-party runtime packages.

```sh
python plotline.py start
# Or run without opening a browser:
python plotline.py start --no-browser --port 8765
```

Open <http://localhost:8765>. On Windows, from the extracted source folder, double-click `run_app.bat` (Python required). On Linux/macOS run `./run_app.sh`. Do not open `web/index.html` directly: the UI needs the local API. To install the supplied wheel into an activated virtual environment, use `python -m pip install --no-index --no-deps ./plotline-1.1.1rc1-py3-none-any.whl` and then `plotline start`.

**Local Docker build:** from the source directory, run `docker compose up --build -d` on a machine with Docker and Compose v2, then visit the same address. The host mapping is loopback-only. The database lives at `./data/plotline.db`, media at `./data/media`. Set `PLOTLINE_PORT` to choose another host port. This command builds the candidate locally, not the public stable image. The optional [real-engine check](tools/check_docker.py) creates a disposable project.

## What works without internet?

- Add and track local catalog entries, rewatch, switch profiles, view statistics, export history. The Python server must remain running. The optional PWA shell is experimental; native phone installability is not claimed for this candidate. It is not a standalone offline database.
- Metadata discovery, online time lookup, and remote poster retrieval can contact external providers. Local tracking needs none of them. Nothing needs a Plotline account.
- Profiles separate watch progress and notes in one **shared catalog**. The active profile is global to this server, not a browser login or an authorization boundary. Use on the same trusted machine; do not expose this unauthenticated application to the internet. A remote phone, NAS or media-server integration needs a separately protected trusted setup.
- English and Persian layouts are available. Some secondary labels remain English. Dates and online episode availability depend on provider metadata.

## Find and protect your data

| Launch method | Database when new | Existing data |
| --- | --- | --- |
| Source or portable executable | `data/plotline.db` next to the app | An existing root `plotline.db` is used in place. If both exist, startup stops and asks you to choose. |
| Installed wheel | OS user data folder (Plotline) | Override with `DATA_DIR` to select an existing directory explicitly. |
| Candidate Docker image | `/app/data/plotline.db` | Mount a persistent directory. See the upgrade warning above for old containers. |

`DATA_DIR` explicitly selects the folder for SQLite and `media/`. The startup message shows the actual database path. For a **complete database backup** use `python plotline.py snapshot --out /path/to/new-file.db` (or installed `plotline snapshot`); it captures committed changes including SQLite's write-ahead log. Keep a separate copy of your media folder. The destination must be new; never share a real backup publicly.

The **JSON watch-history export** in Settings (or `plotline backup --out new-file.json`) is portable: titles, seasons, progress, notes and profiles, not credentials, all settings, or images. Restore Plotline JSON into a new, empty library only. Import supports Letterboxd watched CSV, Trakt history JSON and supported TV Time tracked-show JSON. Raw iOS phone containers and binary DioCache files are **not** direct JSON inputs. Online profiles are not required. Test compatibility with a copy first.

## More features and evidence

The UI also contains a future-release calendar, badges, Wrapped graphics, optional artwork caching, local media-folder scanning and Jellyfin/Plex-style webhook endpoints. They remain available for evaluation; an install check is **not** end-to-end verification of these integrations. Test external providers with an explicitly disposable library before enabling them. [Feature notes, availability and verification](RELEASE-CHECKLIST.md). The [original v1.1.0 README](docs/HISTORICAL-v1.1.0-README.en.md) is retained as a historical reference, not current upgrade instructions.

## Development

```sh
python -m unittest discover -s tests -v
```

The canonical UI is `web/index.html`; the root HTML is a small launch guide. See [release checks](RELEASE-CHECKLIST.md) for platform gates, browser QA and demo instructions. Code is [MIT licensed](LICENSE). Deployment, tags, store uploads and releases are not automatic parts of this candidate.
