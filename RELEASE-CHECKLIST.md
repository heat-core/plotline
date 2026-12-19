# Candidate acceptance record

**Target:** 1.1.1rc1, based on source commit `cbe8cd57f8ef343b4a96bd7b9cb8c6896b2434c0` (main and peeled v1.1.0 tag). This table records the initial local evidence, not an assertion that the current PR passed hosted CI. Check the latest draft PR head and Actions run for native platform results. No real watch history, keys, login, registry publication, or public deployment used.

| Check | Result |
| --- | --- |
| Python 3.12/Linux: fresh server, CLI, distinct replacement app directory using original DATA_DIR | Passed. 2 app directories, no copying of writable app state. Movie 95→190 min, 1 episode ×25, total 215; notes/profiles persisted. **Not** a real container test. |
| 7 stdlib integration tests | Passed: legacy root selection/ambiguity, older schema order/backfill, WAL snapshot/no overwrite, safe init and CLI export, active-profile idempotent imports, JSON happy path/atomic failure, cold start and replacement. |
| Wheel | Built without package-index access and installed in a fresh virtualenv. Console script started outside source; five packaged assets returned 200; fresh stats 0 → one synthetic watched film, 95 min. |
| Browser | Real Chrome for Testing 159.0.8154.112 on Linux, desktop 1280×800 and simulated mobile viewport 390×844. Added a 95-minute film using the manual form, clicked Rewatch to 190, switched profiles to 0, toggled Persian, reloaded. External browser requests blocked; none attempted in this flow. No JS page errors; no horizontal overflow at 390px. Service workers blocked in this check – not PWA-install certification. |
| Real Docker Compose v2 build + recreated container | **Open.** No Docker/Podman engine in the available test computer. `python tools/check_docker.py` is provided; uses a unique local test image/project/data, checks container ID changes and watched history survives, cleans up only that project. Run before calling Docker support stable. Needs a working Docker engine, Compose and access to build inputs. |
| Native Windows / packaged EXE, actual phone/PWA | **Open.** Source ZIP needs Python. Do not describe it as a tested native installer; build/launch an EXE on Windows, exit, relaunch and verify durable data. Physical iOS/Android not tested. |
| Optional provider metadata, network time, local scanner, third-party webhooks and poster downloads | Present; **not integration-certified here**. JSON-only receiver; do not promise every provider event/content type works. No remote credentials, accounts, personal media or live webhook traffic used. |
| Publication | Not performed. No push, PR, release, tag, CI spend, container registry or deployment. |

## Hosted platform checks

The [test-only PR workflow](.github/workflows/candidate-acceptance.yml) checks out the exact PR head. It runs the official Compose engine and a native Windows source ZIP/standalone executable smoke in disposable directories. It does not push images, deploy, publish a release, or upload artifacts/caches. Analyze the run logs before checking off platform support. This still does not test installation as a PWA on a physical phone.

The **separate** delivery workflow currently publishes the `latest` container image when pushing to the default branch, so treat a merge to `main` as a publication decision. The review workflow does not alter that behavior.

## Reproduce

```sh
python -m unittest discover -s tests -v
# Optional local browser integration; install Python Playwright + Chromium first:
python tools/check_browser.py --browser /absolute/path/to/chromium --screens ./candidate-screens
# Run only on a Docker-capable machine; build uses Docker image dependencies:
python tools/check_docker.py
# Windows only; requires PyInstaller as pinned by the CI workflow:
python tools/check_windows.py
```

## Synthetic demo from the browser run

The stills show generated titles, not a private library. First watch 95 minutes → one rewatch 190 minutes → shared catalog, blank history under Demo B → Persian mobile layout. The optional browser program reproduces the flow.

![One 95-minute film](docs/demo/01-first-watch.png)
![One rewatch: three hours, ten minutes](docs/demo/02-rewatch.png)
![Demo B: zero watch time](docs/demo/03-second-profile.png)
![Persian mobile viewport](docs/demo/04-mobile-fa.png)

**Migration semantics:** no personal dataset is automatically relocated, merged or deleted. The legacy destructive database-seed helper was replaced by a non-destructive init entry point. The old direct-rescue CLI description mentioned a phone container, but the command read JSON text; the current CLI and instructions identify JSON explicitly. Retain old backups for any rollback.
