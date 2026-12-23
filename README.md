# DogBot9000

Doggo-spamming bot for the homies.

Every day it:

- posts a dog picture at 10:00 Paris time (all year long, summer time included), with a 1 in 50 chance
  of a **secret dog** from a separate folder;
- announces the next game night at 10:00 Paris time, read from a shared Google spreadsheet.

A picture never comes back before all the others of its folder were posted. If the bot was down at 10:00
(a redeployment, a crash), it makes up the missed posts when it starts again later that day. What it
remembers (pictures already posted, date of the last posts) is kept in `pic/.dogbot-state.json`.

When something goes wrong (empty picture folder, picture that cannot be sent, unreadable or empty
spreadsheet) the bot writes a ⚠️ message in the picture channel. The details are in the logs.

## Launching project

Create the `.env` file and fill in the information:

```bash
cp .env.example .env
nano .env
```

Launch the container:

```bash
docker compose up -d --build
```

Updating after a `git pull`:

```bash
docker compose up -d --build
```

The `--build` flag matters: plain `docker compose up -d` reuses the existing image and keeps
running the old code without any warning.

`docker compose` creates the `pic/` and `logs/` folders next to `docker-compose.yaml`
and mounts them in the container. Nothing else needs to be set up.

## Configuration

All settings are environment variables, read from `.env` by docker compose.

| Variable | Required | Description |
| --- | --- | --- |
| `DISCORD_TOKEN` | yes | Bot token. The bot refuses to start without it. |
| `DISCORD_PIC_CHANNEL` | yes | Numeric id of the channel receiving the daily picture. |
| `DISCORD_GAMENIGHT_CHANNEL` | yes | Numeric id of the channel receiving the game night message. |
| `GAMENIGHT_SHEET_ID` | yes | Google Drive id of the game night spreadsheet (see below). |
| `LOG_LEVEL` | no | `DEBUG`, `INFO` (default), `WARNING`... |
| `LOG_FILE` | no | Also write the logs to this file (rotating). Set to `/app/logs/log.txt` in the docker image. |
| `PICTURES_DIR` | no | Folder holding the pictures the bot posts (default `pic/`, secret ones in `pic/secret/`). |
| `WEB_PORT` | no | Port of the web page published on the host (default `8080`). |
| `WEB_HOST` | no | Address the web page listens on outside docker (default `127.0.0.1`; the image uses `0.0.0.0`). |
| `WEB_MAX_UPLOAD_MB` | no | Largest accepted upload, zip files included (default `2048`). |

A missing channel id or sheet id is logged as an error and disables the matching post; the
other one keeps working.

## Adding pictures

The bot serves a web page on port 8080 (`http://<host>:8080`):

- **Upload** (`/`): two drop zones, one for normal pictures and one for secret ones. Drop (or pick)
  pictures, iPhone live photos, or zip files holding several of them.
- **Gallery** (`/gallery`): browse the pictures the bot has, normal or secret, view them full size
  and delete the ones you don't want. The bot picks from the folder at post time, so changes apply at once.

Every picture is converted to a JPEG (quality 90, EXIF rotation applied) and saved in `pic/` (or
`pic/secret/`). HEIC pictures from iPhones are supported.

- A picture bigger than Discord accepts (10 MB once converted) is downsized to fit.
- A picture the bot already has is skipped, whatever its name, format or size, and in both folders. You can
  drop a whole batch without checking which pictures were already uploaded.
- A picture whose name already exists in the destination is not overwritten: the new one is skipped.
- A short video (up to 5 seconds, i.e. a live photo) keeps a single frame. Longer videos are rejected.
- Zip files are searched recursively; hidden files are ignored and anything that is not a picture is
  reported as rejected. A live photo's `.MOV` next to its picture is skipped as a duplicate.
- The result of every file is shown on the page; failures are also in the logs.

**The page has no authentication**: anyone who can reach the port can add and delete pictures. Keep
it on your local network and do not forward the port to the internet.

`pic/` is the only picture folder: back it up as is.

## Game night

The bot downloads the spreadsheet `GAMENIGHT_SHEET_ID` (shared on Google Drive with "anyone with
the link") and reads the cell `L1`, which holds the next game night as text or as a date
(`dd/mm/yyyy`):

| Cell | Message |
| --- | --- |
| `Aucune pour l'instant` | No game night planned |
| today's date | Ping `@everyone`: it is tonight |
| any other value | Next game night on that date |

An empty cell or an unreachable sheet posts nothing and is logged.

## Project layout

```
dogbot/                 the application (run with `python -m dogbot`)
  settings.py           environment variables, paths and constants (no side effects)
  startup.py            folder creation and configuration checks
  logging_config.py     stdout and optional rotating file logging
  state.py              what the bot remembers between restarts (JSON file)
  version.py            deployed version
  images/               import of the uploaded pictures (size limit, duplicates), choice of the daily picture
  web/                  upload and gallery web page
  gamenight/            spreadsheet reading and the announcement message
  bot/                  Discord bot, scheduled loops and startup event
tests/                  pytest suite
pyproject.toml          dependencies, pytest, ruff and mypy configuration
docker/                 Dockerfile (non-root image with a health check) and its entrypoint script
CHANGELOG.md            what changed in each version
```

## Local development

Requires Python 3.15.

```bash
python3.15 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .
mypy
python -m dogbot
```

Tests never touch the network or the real folders. `python -m dogbot --version` prints the version.
The same three checks run on every pull request. Dependabot proposes updates of the pinned
dependencies, the GitHub actions and the base image every week.

## Version

Versions are `MAJOR.MINOR.PATCH`, stored as `vX.Y.Z` git tags. Every push to `main` makes the
deploy workflow tag the next version and bake it (with the commit sha) into the image. The patch
number is incremented by default; put `[minor]` or `[major]` in the PR title to bump that part
instead (the merge commit message carries it). A manual run of the workflow offers the same choice
in a dropdown. Redeploying a commit that already has a tag keeps its version. The `version` of
`pyproject.toml` is a floor: when it is ahead of what the tags give (it is `2.0.0` for the first v2
release), that version is released as is.

To see what is running:

```bash
docker compose exec dogbot python -m dogbot --version   # e.g. "dogbot 1.2.3 (a1b2c3d)"
docker compose ps                                        # the STATUS column shows the health check
```

A manual `docker compose up -d --build` outside the workflow reports `dev`. The version is also
logged at startup. The tests run on every pull request (`.github/workflows/tests.yml`).
