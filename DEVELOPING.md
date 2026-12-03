# Developing Twenty Questions

Players use the installer (see [README.md](README.md)). This page is for developers who want to run the game from source,
change it, or build the installers.

## Getting the code

- **Collaborator:** the owner adds you under the repository's **Settings, Collaborators**, and you accept the e-mail
  invitation. Then clone it:

  ```powershell
  git clone https://github.com/syaf1q1/twenty-questions-game.git
  ```

- **Outside contributor:** fork the repository on GitHub, clone your fork, and open a pull request to the original.

## Run it from source

You need **Python 3.12** and **Node.js 22 LTS** (20 or newer works). PostgreSQL is optional: by default the game uses an
SQLite file in `data/`. Run everything inside the project folder; the game needs two terminal windows.

1. Copy the settings template and fill in your key. Never share or commit `.env`.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `Copy-Item .env.example .env` | `cp .env.example .env` |

   Set `OPENAI_API_KEY=` and `OPENAI_MODEL=` (for example `gpt-4o-mini`). Leave `DATABASE_URL` empty for SQLite.
   (You can also leave the key empty and type it into the first-run pop-up: it is then saved in `data/settings.json`.)

2. Install the backend once:

   | Windows (PowerShell) | Linux |
   |---|---|
   | `py -3.12 -m venv .venv` | `python3.12 -m venv .venv` |
   | `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` | `.venv/bin/python -m pip install -r requirements-dev.txt` |

3. **Terminal 1:** start the backend on http://127.0.0.1:8000 (it reloads when you save a Python file).

   | Windows (PowerShell) | Linux |
   |---|---|
   | `.\.venv\Scripts\python.exe -m twenty.api` | `.venv/bin/python -m twenty.api` |

4. **Terminal 2:** start the page (`npm install` the first time).

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

5. Open **http://localhost:3000**. Nuxt forwards every `/api/...` call to the backend on port 8000.

### Settings

Every setting is listed, empty, in `.env.example`. One loader (`twenty/settings.py`) reads them in this order:
environment variables (your `.env` is loaded into them), then `settings.json` in the data folder (written by the
first-run pop-up). The data folder is `data/` from source, `%APPDATA%\TwentyQuestions` or `~/.config/twenty-questions`
in the installed game, or whatever `TWENTY_DATA_DIR` says.

| Setting | Meaning |
|---|---|
| `OPENAI_API_KEY`, `OPENAI_MODEL` | the model the host uses |
| `OPENAI_PRICE_INPUT_PER_M`, `OPENAI_PRICE_OUTPUT_PER_M` | US dollars per million tokens, for the cost report |
| `DATABASE_URL` | empty = SQLite in the data folder; `postgresql://user:password@localhost:5432/twenty_questions` = Postgres (the database and tables are created on first start) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | e-mail for Forgot password, any SMTP provider (port 465 = SSL, 587 = STARTTLS) |
| `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | a shortcut for Gmail instead of the `SMTP_*` lines |
| `SHOW_RESET_LINK=1` | development only: also show the temporary password on the page when no e-mail account is set |
| `SEED_PASSWORD` | the password used by `seed_players.py` |

Without an e-mail account, from source each e-mail is saved as an `.html` file in `data/outbox/` (open it in a
browser); nothing leaves your computer. In the installed game, Forgot password is off until the player adds an email.

### Test players

`seed_players.py` signs up eight test players (`@example.test` addresses) and plays real games through the API to fill
the leaderboard. Set `SEED_PASSWORD` in `.env` first, then run `python seed_players.py` with the backend running.
To start over with SQLite, stop the backend and delete the `data/` folder.

## Tests

| Windows (PowerShell) | Linux |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | `.venv/bin/python -m pytest -q` |

The tests (`tests/`) use a stand-in model and a temporary SQLite database, so they cost nothing, make no OpenAI calls and
never touch your `.env` or `data/`. They cover the rules, the LangGraph flow, accounts (unique email and username ignoring
case, the Game ID that cannot change, temporary passwords), both game modes, the API's protections and the settings loader.
All of them must pass before you open a pull request.

## The cost and speed report

`python -m twenty.report --runs 20` plays 20 scripted games (18 questions, 1 hint, 1 correct guess) against your real model
and saves `reports/cost_report_<date>_<time>.md` and `.csv`. Set the two `OPENAI_PRICE_*` settings first. It asks before
spending money (`--yes` skips the question). Copy the newest two files to `submission/cost_report.md` and `.csv`.

## Build the installers

Each installer is built **on its own operating system**: PyInstaller does not cross-compile. The scripts are in `installer/`.

| File | What it does |
|---|---|
| `installer/twenty.spec` | PyInstaller recipe: Python, the libraries, the backend and the built page in `dist/TwentyQuestions/` |
| `installer/run_game.py` | the program the shortcut starts (`twenty/launcher.py`: free port from 8401, opens the browser, "running" window) |
| `installer/windows.iss` | Inno Setup script: per-user install, Start menu and desktop shortcuts, uninstall asks "Also remove my data?" (default No) |
| `installer/build-appimage.sh` | wraps `dist/TwentyQuestions/` into an AppImage |
| `installer/icon.ico`, `icon.png` | the game icon |

**Automatic (recommended):** push a version tag. `.github/workflows/release.yml` builds on a Windows runner and an
Ubuntu 22.04 runner, runs the tests and the secret checks, and attaches both installers to a GitHub Release.

```powershell
git tag v1.0.1
```

```powershell
git push origin v1.0.1
```

**By hand on Windows** (needs [Inno Setup 6](https://jrsoftware.org/isdl.php)). Use a python.org Python in a fresh venv,
not conda: conda's OpenSSL DLLs break the bundled `ssl` module.

```powershell
cd frontend; npm ci; npm run generate; cd ..
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r installer/requirements-build.txt
.\.venv\Scripts\python.exe -m PyInstaller installer/twenty.spec --noconfirm
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.1 installer\windows.iss
```

The installer is `dist\TwentyQuestions-Setup-1.0.1.exe`.

**By hand on Linux** (Ubuntu 22.04; needs `python3-tk` and `libfuse2`):

```bash
(cd frontend && npm ci && npm run generate)
.venv/bin/python -m pip install -r requirements.txt -r installer/requirements-build.txt
.venv/bin/python -m PyInstaller installer/twenty.spec --noconfirm
bash installer/build-appimage.sh 1.0.1
```

To try the installed layout without installing: `python -m twenty.launcher` (after `npm run generate`) serves the built
page from the backend on http://localhost:8401, like the installed game.

Test every new installer on a clean machine (no Python, Node.js or Docker): the first-run pop-up appears, a wrong key is
refused by Test key, a right key lets you in, an account is created and a game is played; Skip email works and the login
page says password reset is off.

## Working rules

1. Never work on `main`: `git switch -c feature/<short-name>`, commit small, push the branch, open a pull request.
2. Never commit `.env`, `data/`, `reports/`, `node_modules/`, `build/`, `dist/`, installer files or a key. Before you push,
   both of these must print nothing:

   ```powershell
   git ls-files | Select-String -Pattern '(^|/)\.env$'
   ```

   ```powershell
   git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
   ```

   If a key was ever committed, deleting the file is not enough: revoke the key at OpenAI and create a new one.
3. A pull request says what changed and how you checked it. Another team member reviews it before it is merged.
4. New settings go in `.env.example` with an empty value; the real value stays in your own `.env` (or, for the installed
   game, in the player's `settings.json`).
5. If you change an endpoint or a port, update [ARCHITECTURE.md](ARCHITECTURE.md) in the same pull request.

## Where things live

| To change | Edit |
|---|---|
| The secrets, their facts, the 20-question and hint rules, the levels | `twenty/rules.py` |
| The host's prompts and the game flow (ask, guess, hint, out of questions) | `twenty/graph.py` |
| Saving classic games, the stopwatch, scores, the leaderboard | `twenty/service.py` |
| The Mind Maze (maze, items, keys, hearts, clock, its levels and leaderboard) | `twenty/maze.py` |
| Which model is called, how calls are timed and counted, key errors | `twenty/llm.py`, `twenty/meter.py`, `twenty/models.py` |
| Accounts, sessions, Game IDs, temporary passwords | `twenty/auth.py` |
| The database (SQLite and Postgres schemas, the Game ID trigger) | `twenty/db.py` |
| E-mail | `twenty/mailer.py` |
| The settings file and the data folder | `twenty/settings.py` |
| The first-run pop-up | the `/api/setup/...` endpoints in `twenty/api.py`, `frontend/app/components/SetupDialog.vue`, `frontend/app/composables/useSetup.ts` |
| A web endpoint | `twenty/api.py` (the page calls it through `useAuth().api()` in `frontend/app/composables/useAuth.ts`) |
| The classic game page | `frontend/app/pages/play.vue`, `components/HelperCard.vue`, `components/LevelPicker.vue` |
| The 3D maze, radar and phantoms | `frontend/app/pages/maze.vue`, `components/MazeScene.vue`, `components/MiniMap.vue` |
| Sounds, theme, avatars | `composables/useSound.ts`, `composables/useTheme.ts`, `utils/avatars.ts`, `components/PixelAvatar.vue` |
| Page styles and fonts | `frontend/app/assets/main.css`, fonts in `frontend/nuxt.config.ts` |
| The launcher, installer scripts and the release workflow | `twenty/launcher.py`, `installer/`, `.github/workflows/release.yml` |
