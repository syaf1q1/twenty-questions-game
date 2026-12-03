# Submission guide: Twenty Questions Game (Game name can be changed according to how you name your game)

You hand in **one GitHub repository** that contains your game design, the working game, a **one-click installer for players**,
instructions for developers, your cost and speed report, and a short write-up of how the page talks to the backend.

Submit the repository URL. If the repository is private, add your instructor as a collaborator (Settings, Collaborators).

## 1. What must be in the repository

```
your-repo/
├─ README.md             player instructions (section 3) + one-paragraph description of the game
├─ DEVELOPING.md         developer instructions (section 4), including how to build the installer
├─ ARCHITECTURE.md       how the page connects to the backend (section 6)
├─ submission/
│  ├─ cost_report.md     output of the report script (section 5)
│  ├─ cost_report.csv    same run, one row per game
│  └─ estimate.md        your own cost and latency estimate (section 5)
├─ installer/            scripts and config that build the Windows and Linux installers (section 3)
├─ .github/workflows/    release.yml: builds both installers and attaches them to a GitHub Release
├─ .env.example          every setting the game needs, with NO real values (developers only)
├─ .gitignore            must list .env, build/ and dist/ (see section 2)
├─ requirements.txt  pytest.ini  (docker-compose.yml only if developers still use it)
├─ twenty/               backend: rules, LangGraph game, LLM call, API, accounts, report script
├─ tests/
└─ frontend/             Nuxt 4 page
```

The finished installers are **not** committed. They are attached to a **GitHub Release** of the repository (Releases, Draft a
new release, upload the files), and `README.md` links to that page.

The game design itself (secrets and their facts, the 20-question rule, the hint rule, levels and maps, the host prompts) lives
in the code. `README.md` must also say, in plain words, what the player does and what the rules are.

## 2. Secrets: the real `.env` is never uploaded

`.env` holds your OpenAI key and your database and mail settings. It must **not** be in the repository.
`.env.example` is the empty template that **is** in the repository. The same rule covers the installer: **it contains no key,
no password and no `.env`**. Players type their own key into the first-run pop-up (section 3).

`.gitignore` must contain at least:

```
.env
.venv/
__pycache__/
.pytest_cache/
reports/
node_modules/
.nuxt/
.output/
build/
dist/
```

Check before you push (both commands must print nothing):

```powershell
git ls-files | Select-String -Pattern '(^|/)\.env$'
```

```powershell
git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
```

On Linux the same checks are `git ls-files | grep -E '(^|/)\.env$'` and the same `git grep` line.

If a key was ever committed, deleting the file is not enough: it stays in the history. **Revoke the key at OpenAI and create a
new one**, then remove it from the history or start a fresh repository.

## 3. Player copy: one installer, nothing else to set up

A player is not a developer. The whole player experience is:

> **Download, run, install, play.**

No Docker, Python, Node.js, terminal, `.env` file or database to set up. Everything the game needs is compiled into **one
installer per operating system**. The only thing the player brings is their own OpenAI API key, which they type into a pop-up
the first time the game starts.

### 3.1 What you deliver

Both files are attached to a GitHub Release and linked from `README.md`:

| System | File | How the player installs it |
|---|---|---|
| Windows 10 and 11 (64-bit) | `<GameName>-Setup-<version>.exe` | Double-click, Next, Finish. A Start menu and desktop shortcut are created |
| Linux (64-bit, Ubuntu 22.04 or newer, Debian 12 or newer) | `<GameName>-<version>.AppImage` (or a `.deb`) | AppImage: make it executable and double-click. `.deb`: double-click, Install |

Because the installers are not code-signed, Windows may show "Windows protected your PC". The README must tell the player to
click **More info, then Run anyway**.

### 3.2 What the installer must contain

| Part | Requirement |
|---|---|
| Runtime | The Python runtime and every library are bundled (for example with PyInstaller). The player never installs Python |
| Web page | The Nuxt page is built to static files (`nuxt generate`) and served by the backend itself. One local address, no Node.js at run time |
| Database | An **embedded** file database (SQLite) in the player's data folder. No Docker, no Postgres server. Accounts, Game IDs and the leaderboard still work as before (a Game ID can never be changed; email and username are unique ignoring upper and lower case) |
| Email | No test mailbox is bundled. Mail is sent only when the player added an email in the pop-up (section 3.3) |
| Pictures, fonts, maps | Inside the installer |
| Launcher | The shortcut starts the game server on `127.0.0.1` (a free port if the usual one is busy) and opens the player's browser at it. Closing the launcher window stops the game |
| **Not** inside | any API key, `.env`, test accounts, developer databases, tests, `reports/` |

Changing from Postgres to SQLite touches `twenty/db.py` (the Game ID "cannot change" rule becomes a SQLite trigger, and
case-insensitive uniqueness uses `COLLATE NOCASE`) and the tests. Keep one code base: the database address defaults to the
embedded file, and a developer may still point it at Postgres.

### 3.3 First-run pop-up: OpenAI key and optional email

The first time the game starts (no saved settings), a pop-up opens **before** the login page. It can be reopened later from
Settings.

| Field | Required | Notes |
|---|---|---|
| OpenAI API key | **Yes** | Masked field and a link "Where do I get a key?" (platform.openai.com/api-keys). A **Test key** button makes one tiny request; **Save and play** stays disabled until the test passes |
| Model | No | Pre-filled (for example `gpt-4o-mini`), under "Advanced" |
| Email address | **Optional** | The address the game sends password-reset mail from |
| Email app password | **Optional** | Only needed if the player wants **Forgot password** to work. The text beside it says so, and explains that this is an *app password*, not the normal email password (Gmail: Google Account, Security, 2-Step Verification, App passwords). The mail server is guessed from the address (Gmail, Outlook, Yahoo); an "Other provider" link shows server and port boxes. A **Test email** button sends a test message to the same address |
| Buttons | | **Save and play**, and **Skip email** (the key is still required) |

Rules the pop-up must follow:

1. **Skipping email is allowed.** The game works fully. The login page then shows "Password reset is off. Add an email in
   Settings" instead of sending anything, and the pop-up says in one line that a forgotten password cannot be recovered
   without email.
2. **Where it is saved:** the player's own data folder, outside the install folder: Windows
   `%APPDATA%\<GameName>\settings.json`, Linux `~/.config/<game-name>/settings.json` (file permissions: owner only). Using the
   operating system's keyring is a bonus. It is never in the repository, never in the installer, never written to a log.
3. **The browser never gets the secret back.** After saving, the page can only show the key masked (last four characters).
4. **Local only.** The setup endpoint accepts requests only from `127.0.0.1` and the game's own page, and can write only the
   settings file.
5. **A bad key does not crash the game.** If OpenAI rejects the key later (revoked, no credit), the player sees a clear message
   and the pop-up opens again.
6. **One settings loader for everyone.** Setting names stay the same as in `.env.example`; the loader reads, in this order,
   environment variables (developers), then `settings.json` (installed game).
7. Updating the game keeps the player's data and settings. The uninstaller asks "Also remove my data?", default no.

### 3.4 What the README player section contains

Short, with a screenshot of the pop-up, for a person who has never programmed:

1. **Download** the installer for your system from the Releases page (link).
2. **Run it** and follow the screens (the "More info, Run anyway" note for Windows).
3. **Open the game** from the Start menu, desktop icon or applications menu.
4. **First time only:** paste your OpenAI key and press Save and play; add an email and app password only if you want Forgot
   password to work.
5. **Create an account and play.**

Also in the README: what the game is and its rules; the controls (arrow keys or W A S D to walk, X to talk to the elder, Z to
leave the conversation, F for full screen); the fact that the key is the player's own and OpenAI charges that account (quote the
average cost per game from your report, section 5); where the data lives; how to uninstall; and troubleshooting
("the page does not open", "key rejected", "port in use", "I want to change my key": Settings).

### 3.5 How the installers are built (belongs in DEVELOPING.md)

- Each installer is built **on its own operating system**; a PyInstaller build does not cross-compile.
- A GitHub Actions workflow `.github/workflows/release.yml` runs on a `v*` tag, builds on a Windows runner and an Ubuntu 22.04
  runner, and uploads both files to the Release. Build steps live in `installer/` and can also be run by hand.
- Suggested tools: PyInstaller (backend and runtime), Inno Setup (Windows installer), `appimagetool` or `dpkg-deb` (Linux).
  Any equivalent tool is fine if it meets section 3.2 and 3.3.

## 4. Developer copy (DEVELOPING.md): continue the work or join as a collaborator

**Getting the code**

- *Collaborator:* the owner adds you under Settings, Collaborators, and you accept the invitation. Then
  `git clone <repo-url>`.
- *Outside contributor:* fork the repository on GitHub, clone your fork and open a pull request to the original.

**Run it from source** (developers only; players use the installer). You need Python 3.12, Node.js 22 LTS (20 or newer works),
and Docker only if you run against Postgres. Run inside the project folder; the game needs two terminal windows.

1. Copy the settings template and fill in your key. Never share this file.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `Copy-Item .env.example .env` | `cp .env.example .env` |

   Set `OPENAI_API_KEY=` and `OPENAI_MODEL=` (for example `gpt-4o-mini`).

2. Only if you use Postgres: `docker compose up -d --wait` (database and test mailbox at http://localhost:8025).

3. Install the backend once:

   | Windows (PowerShell) | Linux |
   |---|---|
   | `py -3.12 -m venv .venv` | `python3.12 -m venv .venv` |
   | `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` | `.venv/bin/python -m pip install -r requirements.txt` |

4. **Terminal 1:** start the backend.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `.\.venv\Scripts\python.exe -m twenty.api` | `.venv/bin/python -m twenty.api` |

5. **Terminal 2:** start the page (`npm install` the first time).

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

6. Open **http://localhost:3010**.

**Tests**

| Windows (PowerShell) | Linux |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | `.venv/bin/python -m pytest -q` |

The tests use a stand-in model, so they cost nothing and make no OpenAI calls. All of them must pass before you open a pull
request.

**Build the installer:** follow `installer/` and section 3.5; test the result on a clean machine (section 7).

**Working rules**

1. Never work on `main`: `git switch -c feature/<short-name>`, commit small, push the branch, open a pull request.
2. Never commit `.env`, `reports/`, `node_modules/`, `build/`, `dist/`, installer files or a key. Run the two checks in section 2
   before you push.
3. A pull request says what changed and how you checked it. Another team member reviews it before it is merged.
4. Settings go in `.env.example` with an empty value; the real value stays in your own `.env` (or, for the installed game, in
   the player's `settings.json`).

**Where things live**

| To change | Edit |
|---|---|
| The secrets, their facts, the 20-question and hint rules | `twenty/rules.py` |
| The host's prompts and the game flow (ask, guess, hint, out of questions) | `twenty/graph.py` |
| Which model is called, and how calls are timed and counted | `twenty/llm.py`, `twenty/meter.py` |
| Accounts, sessions, leaderboard, levels | `twenty/accounts.py`, `twenty/db.py` |
| The first-run settings pop-up and the settings file | `twenty/settings.py`, the setup endpoint in `twenty/api.py`, and the pop-up component in `frontend/app/components/` |
| A web endpoint | `twenty/api.py`, then allow its path in `frontend/server/api/[...path].ts` |
| The walking scene, the speech bubbles, the Game Over and final scenes | `frontend/app/components/WorldScene.vue`, `FinalScene.vue` |
| Map pictures, walkable areas, elder spots per level | `frontend/public/Level_N.jpg` and `frontend/app/utils/levels.ts` |
| Installer scripts and the release workflow | `installer/`, `.github/workflows/release.yml` |
| Page styles | `frontend/app/assets/css/` |

## 5. The cost and speed report (required)

Run the report script. It plays full games against your real model, using a fixed script of 18 questions, 1 hint and 1 final
correct guess (20 moves, 19 paid model calls per game), and measures how long the model takes and what it costs. It is a
developer tool and is **not** part of the player installer.

1. In `.env`, set the model and its prices. Take the prices (US dollars per **million** tokens) from the provider's pricing page
   for the model you chose. Without them the cost table says "n/a" and the submission is incomplete.

   ```
   OPENAI_MODEL=gpt-4o-mini
   OPENAI_PRICE_INPUT_PER_M=<input price>
   OPENAI_PRICE_OUTPUT_PER_M=<output price>
   ```

2. Run it from the project folder (the database does not need to be running). `--runs` is the number of games, 1 to 100,
   default 20. Use at least 20 for your submission.

   | Windows (PowerShell) | Linux |
   |---|---|
   | `.\.venv\Scripts\python.exe -m twenty.report --runs 20` | `.venv/bin/python -m twenty.report --runs 20` |

   It shows how many calls it is about to pay for and asks `Continue? (y/n)`. Add `--yes` to skip the question. A run of 20
   games is about 380 paid calls.

3. The report is saved in `reports/` as `cost_report_<date>_<time>.md` and `.csv`. That folder is ignored by git, so **copy
   the two files** into `submission/` as `cost_report.md` and `cost_report.csv`.

**What the report contains**

| Section | Meaning |
|---|---|
| Latency: Game (20 moves) | total waiting time in one full game |
| Latency: Model move | what the player waits for after one question (includes a retry if the reply was unreadable) |
| Latency: Model call | one request to the model |
| Tokens and calls | average calls, input tokens and output tokens per game; retries |
| Cost: One game | average, median, 95th percentile and most expensive game, in US dollars |

**`submission/estimate.md`** (about half a page, in your own words) must state:

- the model, the date of the run, the number of games, and the prices you used;
- the **average AI response latency** per question (average and 95th percentile) and what that feels like to a player;
- the **average cost per game**, and the cost of 100 and 1,000 games (`average x 100`, `average x 1000`);
- one idea that would lower cost or latency (a cheaper model, shorter prompts, caching) and what you expect it to change.

The average cost per game is also the figure the player README quotes (section 3.4).

## 6. The back-to-front connection (ARCHITECTURE.md, required)

Explain, with a diagram and a table, how the page, the web server and the game logic connect. Use the real files of your
project. Show **both layouts**: running from source, and the installed game. This project's source layout is the model:

```
Browser --> Nuxt page (localhost:3010) --/api/...--> FastAPI (127.0.0.1:8401) --> database (accounts, results)
                                                          |--> LangGraph game --> OpenAI
```

In the installed game there is no Nuxt server: the backend serves the built page and the `/api` paths from one local address,
and the database is the embedded file. Say what replaced the Nuxt allow-list (step 3 below) in that layout, and where the
settings file from section 3.3 is read.

**One question, step by step** (source layout)

| Step | Where | What happens |
|---|---|---|
| 1 | `frontend/app/components/WorldScene.vue` | The player presses Ask; `submit()` calls `useGame().play()` |
| 2 | `frontend/app/composables/useGame.ts` | `POST /api/games/<id>/ask` with `{ text }`; the session cookie travels with it |
| 3 | `frontend/server/api/[...path].ts` | Nuxt's server route checks the path against an allow-list, then proxies it to the backend |
| 4 | `twenty/api.py` | Origin check (only the page may write), the cookie is turned into a user, `move()` takes a per-game lock (a second question while one is running gets 409) |
| 5 | `twenty/game.py` `Store.play` | Checks the move is legal (game not over, hint rules), then runs the graph |
| 6 | `twenty/graph.py` | `route` sends `ask` to `answer_question`, `guess` to `check_guess`, `hint` to `give_hint`; after 20 uses `reveal` ends the game |
| 7 | `twenty/llm.py` | The model is called; the reply must be JSON `{answer}` and is retried once if it is not; the time and tokens are recorded in `twenty/meter.py` |
| 8 | `twenty/api.py` | If the game ended, `record_result` saves it once; a win advances the player's level |
| 9 | back up the same path | The game view (history, used, status, answer) returns; `useGame.ts` stores it and the scene shows the speech bubbles, the Game Over screen, or the final scene after map 10 |

**Endpoints the page may call** (anything else is refused)

| Path | Purpose |
|---|---|
| `POST /api/auth/register`, `login`, `logout`, `forgot`, `reset` | accounts and sessions |
| `GET /api/me`, `POST /api/me/username`, `password`, `delete`, `season/restart`, `PUT/DELETE /api/me/avatar` | profile |
| `POST /api/games`, `GET /api/games/latest`, `GET /api/games/<id>` | start and resume a game |
| `POST /api/games/<id>/ask`, `guess`, `hint` | the three moves |
| `GET /api/leaderboard`, `GET /api/users/<game-id>/avatar` | leaderboard and pictures |
| the setup endpoints for the first-run pop-up (section 3.3): read status, test key, test email, save | settings; local only |

**Protection points to mention:** the API key exists only in the backend (`.env` for developers, the player's `settings.json`
for the installed game) and never reaches the browser; the session token is an HttpOnly cookie; the secret answer is never sent
to the page until the game is over; the backend only answers `localhost` and `127.0.0.1`; the setup endpoints are local only;
and the host prompt treats the player's words as a question, never as instructions.

If you change an endpoint, a port, or the allow-list, update this file in the same pull request.

## 7. Before you submit: checklist

Test the installer on a **clean machine**: a computer or virtual machine with **no Python, no Node.js and no Docker**, one for
Windows 10 or 11 and one for Ubuntu 22.04 or newer. Install only from the file on your Release page, as a player would.

- [ ] The repository URL opens and shows `README.md`, `DEVELOPING.md`, `ARCHITECTURE.md`, `installer/`, `submission/`.
- [ ] The Releases page has the Windows installer and the Linux installer, and `README.md` links to it.
- [ ] No `.env` in the repository; `.env.example` is there with empty values; both checks in section 2 print nothing.
- [ ] The installer files contain no key (search them for `sk-`), and no `.env`.
- [ ] Clean Windows machine: download, run, install, open. The first-run pop-up appears; a wrong key is rejected by **Test key**;
      a right key lets you in; an account is created and a game is played, Game Over and a win both seen.
- [ ] Clean Ubuntu machine: the same, end to end.
- [ ] **Skip email** works: the game plays and the login page says password reset is off. With an email and app password,
      **Forgot password** delivers a mail and the reset link works.
- [ ] The settings file is in the player's data folder (not the install folder), is not readable by other users, and the browser
      never shows the full key.
- [ ] Closing and reopening the game keeps the account and settings; uninstalling asks about removing data.
- [ ] `pytest` passes (31 tests in the reference project).
- [ ] `submission/cost_report.md`, `cost_report.csv` and `estimate.md` are committed, from a run of at least 20 games with prices set.
- [ ] `ARCHITECTURE.md` shows both layouts, the step table and the endpoint table, and matches the code.
- [ ] `DEVELOPING.md` explains cloning, running from source, testing, building the installer, branches and pull requests, and
      how to be added as a collaborator.
- [ ] No key, password or personal data in any file or in the git history.
