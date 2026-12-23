# DogBot9000

Doggo-spamming bot for the homies.

Every day it:

- posts a random dog picture at 09:00 UTC, with a 1 in 50 chance of a **secret dog** from a separate folder;
- announces the next game night at 08:00 UTC, read from a shared Google spreadsheet.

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

`docker compose` creates the `input/`, `pic/` and `logs/` folders next to `docker-compose.yaml`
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
| `PICTURES_INPUT_FOLDER` | no | Drop folder for new pictures (default `input/`). |
| `SECRET_PICTURES_INPUT_FOLDER` | no | Drop folder for new secret pictures (default `input/secret/`). |

A missing channel id or sheet id is logged as an error and disables the matching post; the
other one keeps working.

## Adding pictures

Put the pictures in `input/` (secret ones in `input/secret/`) and restart the bot:

```bash
docker compose restart dogbot
```

At startup every file of the drop folders is converted to a JPEG (quality 90, EXIF rotation applied)
and moved to `pic/` (or `pic/secret/`), then the source file is removed. HEIC pictures from
iPhones are supported.

- A picture whose name already exists in the destination is not overwritten: the new one is dropped.
- A file that is not an image is rejected and deleted.
- A picture that fails to convert is left in the drop folder, the error is in the logs.

The drop folders must not be the destination folders. They are created if missing.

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
  version.py            deployed version
  images/               import of the dropped pictures, choice of the daily picture
  gamenight/            spreadsheet reading and the announcement message
  bot/                  Discord bot, scheduled loops and startup event
tests/                  pytest suite
pyproject.toml          dependencies and pytest configuration
docker/                 Dockerfile (non-root image) and its entrypoint script
```

## Local development

Requires Python 3.15.

```bash
python3.15 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m dogbot
```

Tests never touch the network or the real folders. `python -m dogbot --version` prints the version.

## Version

Versions are `MAJOR.MINOR.PATCH`, stored as `vX.Y.Z` git tags. Every push to `main` makes the
deploy workflow tag the next version and bake it (with the commit sha) into the image. The patch
number is incremented by default; put `[minor]` or `[major]` in the PR title to bump that part
instead (the merge commit message carries it). A manual run of the workflow offers the same choice
in a dropdown. Redeploying a commit that already has a tag keeps its version.

To see what is running:

```bash
docker compose exec dogbot python -m dogbot --version   # e.g. "dogbot 1.2.3 (a1b2c3d)"
```

A manual `docker compose up -d --build` outside the workflow reports `dev`. The version is also
logged at startup. The tests run on every pull request (`.github/workflows/tests.yml`).
