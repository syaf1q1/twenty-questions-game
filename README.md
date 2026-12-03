# Twenty Questions: FastAPI + LangGraph backend, Nuxt 4 frontend

## Project layout
```
twenty_questions_game/
├─ .env                  OPENAI_MODEL, OPENAI_API_KEY, DATABASE_URL, optional SMTP_* e-mail settings (never share this file)
├─ twenty/
│  ├─ rules.py           secrets + game rules (no AI)
│  ├─ graph.py           LangGraph game flow (ask / guess / hint / reveal)
│  ├─ llm.py, models.py  OpenAI calls + JSON shapes
│  ├─ db.py              PostgreSQL connection pool + schema
│  ├─ auth.py            sign-up, log-in, sessions, temporary password, change username/password
│  ├─ mailer.py          sends e-mail through any SMTP provider, or saves it to data/outbox/
│  ├─ service.py         saved games (PostgresSaver) + leaderboard
│  └─ api.py             FastAPI routes used by the frontend
└─ frontend/             Nuxt 4 app
   └─ app/pages/         index, login, register, forgot-password, set-password, reset-password, play, leaderboard, profile
```

## Database: PostgreSQL
Add this line to `.env` with your own postgres password:
```
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/twenty_questions
```
On first start the backend creates the `twenty_questions` database and all tables
(`users`, `sessions`, `password_resets`, `games`, plus LangGraph's `checkpoint*` tables).
You can browse them in pgAdmin 4.

## Install (once)
In the `game` conda env:
```
conda activate game
uv pip install --python "%CONDA_PREFIX%\python.exe" fastapi "uvicorn[standard]" "psycopg[binary]" psycopg-pool langgraph-checkpoint-postgres
cd frontend
npm install
```

## Run (two terminals)
Terminal 1: backend, from `twenty_questions_game`
```
conda activate game
python -m uvicorn twenty.api:app --reload --port 8000
```
Terminal 2: frontend, from `twenty_questions_game\frontend`
```
npm run dev
```
Open http://localhost:3000. Nuxt forwards every `/api/...` call to the backend on port 8000.

## Features
| Requirement | Where |
|---|---|
| Nuxt 4 frontend connected to the game | `frontend/`, proxy in `nuxt.config.ts` |
| Log-in, account creation, forgot password (temporary password by e-mail) | `/login`, `/register`, `/forgot-password`, `/set-password` |
| Unique in-game ID (e.g. `TQ-3ZBT34`) | `auth.new_player_id()` + `users_player_id_key` UNIQUE constraint |
| Game state saved in a database | PostgreSQL: LangGraph `checkpoint*` tables (full state) + `games` table |
| Leaderboard | `/leaderboard`, `service.leaderboard()` |
| Set username, change password | `/profile` |
| Win effect | `components/Confetti.vue` + glow/zoom animation; wrong guesses shake |
| Pixel-art avatars | `utils/avatars.ts`, `components/PixelAvatar.vue`, picked on `/profile` |
| Mind Maze mode | `/maze`, `twenty/maze.py`, `maze_games` table, Maze tab on the leaderboard |

Notes:
- Passwords are hashed with scrypt; sessions are random tokens (stored hashed).
- **Forgot password** e-mails a temporary password (like `K7PM-Q2XD-9HTA`). It works once, for
  30 minutes, and does not replace the real password, so nobody can lock you out just by knowing your e-mail.
  Logging in with it takes you to `/set-password` to choose a new password before you can play.
  The page says the same thing whether or not the e-mail has an account, and only one e-mail per minute is sent.
  - **No e-mail account needed:** with nothing set in `.env`, each e-mail is saved as an `.html` file in
    `data/outbox/` (open it in a browser). Nothing leaves your computer. `data/` is git-ignored.
  - **Real e-mail:** any provider with SMTP works (Outlook, Brevo, Mailtrap, Gmail...). Add to `.env`:
    ```
    SMTP_HOST=smtp.office365.com
    SMTP_PORT=587
    SMTP_USER=you@outlook.com
    SMTP_PASSWORD=your-password
    MAIL_FROM=you@outlook.com
    ```
    (`GMAIL_ADDRESS` + `GMAIL_APP_PASSWORD` also work as a Gmail shortcut.)
  - `SHOW_RESET_LINK=1` additionally shows the temporary password on the page while using the outbox (dev only).
- Scoring: each win gives 100 points minus 5 for every extra move (minimum 10).
- You can log in with your email, username or player ID.

## Difficulty levels
Pick **Easy**, **Medium** or **Hard** on the Start cover of either game (the choice is remembered).
Changing the level before pressing Start swaps the waiting game for a new one, and it does not count as a loss.

| | Easy (beginners) | Medium (original) | Hard |
|---|---|---|---|
| Classic moves | 30 | 20 | 15 |
| Classic hints | 3, after 3 moves | 1, after 10 moves | none |
| Maze size | 11 × 11 | 15 × 15 | 19 × 19 |
| Maze time / moves | 5 min / 30 | 3 min / 20 | 4 min / 15 |
| Keys / hearts / phantoms | 1 / 5 / 1 (slow) | 3 / 3 / 3 | 4 / 2 / 5 (fast) |
| Maze extras | wider sight, exit on the map, torch after 3 moves | | |
| Beginner help | first letter, length and the list of possible answers (click one to guess) | | |
| Points | × 0.5 | × 1 | × 1.5 |

Settings live in `rules.LEVELS` (classic) and `maze.LEVELS` (maze).

## Mind Maze

Find the secret in a 15 x 15 maze, a new one every game, against a 3-minute clock.
The maze is real-time 3D with Three.js (`components/MazeScene.vue`). Every model and texture is built in code
(no model or image files), and there are two views of the same game:

| View | Look | Controls |
|---|---|---|
| **Adventure** | Low mossy ruins in a sunny meadow with trees, rocks, bushes and flowers; camera above and behind | Arrows / WASD move up, down, left, right on the map |
| **Hedge maze** | Tall green hedges, grass, sky and trees; camera right behind the hero's back | W / ↑ forward, S / ↓ back, A D / ← → turn 90° |

- Switch views with the HUD button, the side panel or **V**. All game state lives in `pages/maze.vue`,
  so switching only rebuilds the scenery: position, time, score, keys, hearts and items are kept.
- **Radar** (`components/MiniMap.vue` with `radar`): a round map centred on you with a view cone, drawn from the
  server's real maze grid with fog of war. It shows only the ⭐ exit (pinned to the rim when off the radar) and
  phantoms, which it senses through the fog. Click it or press **M** for the large map, which shows every item.
- **Phantom warning**: when a phantom is 4 steps or fewer away (walking distance), the radar rim pulses red, an
  alert under it says how far and which way (north/east… or ahead/behind/left/right in the hedge view), and a ping sounds.
- **Full screen** button (Esc exits). Phones without element full screen get a window-sized stage instead.
- On-screen **joystick** (touch or mouse), plus **Punch** and **Torch** buttons. Swipes still work.
- HUD: hearts, live score, timer, keys, mini-map, view switch, full screen and pause.
- Walls are solid: the browser checks every step and the server replays it again.

- **Start / Pause** (or Space / P): the clock only runs between them. Leaving the tab pauses the game.
- **?** question crystals: ask the AI host one yes/no question (1 move). Phantoms can't touch you there or at the vault.
- Clue scrolls: a free fact about the secret, picked up just by walking over them.
- **3 keys**: walk over them to pick them up. The exit (vault) stays sealed until you have all of them.
- The exit: marked by a light beam (and a gate in the hedge view); the only place to guess (1 move). A wrong guess sends you back to the start.
- The start is marked by a flag.
- 3 phantoms wander (and sometimes chase). A hit costs 1 of your **3 hearts** and sends you back to the start; no hearts left loses the case.
- **Punch** (Space, F or the round button): stuns phantoms within 2 cells for 3 seconds. 6-second cooldown.
- After 10 moves the torch lights the whole maze for 5 seconds (1 move).
- Score = 100 − 5 per extra move (min 10) + 1 point per 6 seconds left (max 30).

The server keeps the maze, items, position, moves, keys, hearts and clock in Postgres and replays every step,
so walls can't be walked through and the vault can't be opened without the keys. Phantoms are animated in the browser.

## Test players (local only)
`seed_players.py` signs up eight test players (`@example.test` addresses) and plays real games through the API to fill
the leaderboard. Set `SEED_PASSWORD` in `.env` first (they all use it), then run `python seed_players.py` with the
backend running. To wipe all players and games: `DROP DATABASE twenty_questions;` in pgAdmin/psql.
