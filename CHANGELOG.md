# Changelog

## 2.0.0

The first release of the reorganised bot (a `dogbot` package with tests, a web page and an automatic
deployment). Upgrading needs nothing but `docker compose up -d --build`, with the changes below in mind.

### Breaking changes

- **The posts are now at 10:00 Paris time** (it was 09:00 and 08:00 UTC), both at the same time, and they
  stay at 10:00 when the clocks change.
- **Pictures are added through the web page** (`http://<host>:8080`), the input folders are gone.
- Python 3.15 is required.

### New

- A picture is not posted again before all the other pictures of its folder were posted.
- Posts missed while the bot was down are made up when it starts again the same day. The memory
  (posted pictures, last post dates) is the hidden file `pic/.dogbot-state.json`: it can be deleted
  to start from scratch.
- Failures (empty picture folder, picture that cannot be sent, unreadable or empty game night
  spreadsheet) are reported with a ⚠️ message in the picture channel, instead of only in the logs.
- A web page to upload and browse the pictures, with live photos and zip files, and a `/health`
  endpoint used by the Docker health check.
- Uploaded pictures bigger than Discord's 10 MB limit are downsized.
- Pictures the bot already has are skipped on upload, even under another name, format or size.
- Game nights are read from the documented Google Sheets export URL, which is more reliable than the
  Google Drive download link.
- Dev tooling: `ruff` and `mypy` run next to the tests on every pull request; Dependabot keeps the
  dependencies, the GitHub actions and the base image up to date.

### Changes

- The bot only asks Discord for the `guilds` intent: the privileged *Message Content* intent is no
  longer needed (it can be switched off in the Developer Portal).
- `requests` is replaced by `aiohttp`, which was already installed; `tzdata` is added for the time zone.
- The web page is stopped cleanly when the bot shuts down.
- The release workflow takes the `version` of `pyproject.toml` as a floor, so this release is `2.0.0`.
