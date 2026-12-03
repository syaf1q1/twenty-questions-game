# How the page talks to the backend

There is one backend (`twenty/`, FastAPI) and one page (`frontend/`, Nuxt 4 in single-page mode). The page never talks to
OpenAI or the database itself: it only calls `/api/...` paths, and the backend does the rest.

## The two layouts

**Running from source** (developers, two terminals):

```
Browser --> Nuxt dev server (localhost:3000) --/api/**--> FastAPI (127.0.0.1:8000) --> database (SQLite file in data/, or Postgres)
                                                              |--> LangGraph game --> OpenAI
```

`frontend/nuxt.config.ts` has one `routeRules` entry that proxies every `/api/**` request to the backend, so the browser sees a
single address and no CORS setup is needed. The settings come from `.env` (loaded into the environment by
`twenty/settings.py`), then `data/settings.json` if the pop-up wrote one.

**The installed game** (players, one program):

```
Browser --> FastAPI (127.0.0.1:8401, started by twenty/launcher.py)
              |-- /api/...      --> the same endpoints --> SQLite file in the player's data folder
              |                                        |--> LangGraph game --> OpenAI
              |-- everything else --> the built page (nuxt generate, bundled into the installer as web/)
```

There is no Nuxt server and no Node.js. `twenty/launcher.py` picks the port (8401, or the next free one), starts uvicorn on
`127.0.0.1` only, and opens the browser. The catch-all route at the end of `twenty/api.py` serves the built page's files and
falls back to `200.html` so page links like `/play` work. Paths starting with `api/` are never answered by the catch-all, so
an unknown endpoint is a 404, not a page.

Settings are read by the same loader (`twenty/settings.py`): environment variables first (normally none on a player's
computer), then `settings.json` in the player's data folder: `%APPDATA%\TwentyQuestions\settings.json` on Windows,
`~/.config/twenty-questions/settings.json` on Linux (owner-only permissions). The database is `twenty.db` (accounts,
games, leaderboard) and `checkpoints.db` (LangGraph's saved game states) in the same folder.

**What guards the API in each layout.** This project has no Nuxt allow-list: in the source layout the dev proxy forwards
every `/api/**` path, and in the installed game the browser calls the backend directly. In both layouts the backend is the
only gate, and it is the same code:

- `TrustedHostMiddleware` answers only requests addressed to `localhost`, `127.0.0.1` or `[::1]` (a page on another site
  cannot reach it through DNS rebinding);
- the `only_local_pages_write` middleware refuses any non-GET request whose `Origin` is not a local page (403);
- every game and profile endpoint needs a valid session token (`current_user`, 401 otherwise), and a player can only load
  their own games;
- the `/api/setup/...` endpoints also require the caller to be the local machine (`local_only`).

## One question, step by step (source layout)

| Step | Where | What happens |
|---|---|---|
| 1 | `frontend/app/pages/play.vue` | The player types a question and presses Ask (or Enter); `send('ask')` calls `api('/games/<id>/turn', { action: 'ask', text })` |
| 2 | `frontend/app/composables/useAuth.ts` | `api()` sends `POST /api/games/<id>/turn` with the session token from the `tq_token` cookie in an `Authorization: Bearer` header |
| 3 | `frontend/nuxt.config.ts` (`routeRules`) | The Nuxt dev server proxies the request to `http://127.0.0.1:8000/api/games/<id>/turn`. (Installed game: no step 3, the backend gets it directly) |
| 4 | `twenty/api.py` | Host check and Origin check (middlewares), the token is turned into a user (`current_user`), then `play_turn()` |
| 5 | `twenty/service.py` `GameService.play` | Takes a per-game lock (a second question waits for the first), checks the move is legal (game not over, not paused, hint rules for the level), then runs the graph |
| 6 | `twenty/graph.py` | `route` sends `ask` to `answer_question`, `guess` to `check_guess` (no model call, `rules.is_correct`), `hint` to `give_hint`; when the moves for the level are used up, `reveal` ends the game. The state is saved by the LangGraph checkpointer (`db.checkpointer()`: SQLite or Postgres) |
| 7 | `twenty/llm.py` | `ask_json` calls the model with the host prompt; the reply must be JSON `{answer}` (yes, no, sometimes, unsure) and is asked again once if it is not, else "unsure". Time and tokens are recorded in `twenty/meter.py`. If OpenAI refuses the key, `KeyProblem` becomes a 424 |
| 8 | `twenty/service.py` | The `games` row gets the new status and move count; a finished game stops the stopwatch. A win's score counts on the leaderboard |
| 9 | back up the same path | `view()` returns the game (history, used, max, status, hints, score); the answer is only included once the game is over. `play.vue` shows the reply, plays a sound, and the win or loss screen. A 424 opens the Settings pop-up again with the message |

The Mind Maze works the same way with `frontend/app/pages/maze.vue`, `POST /api/maze/<id>/act` and `twenty/maze.py`
(`MazeService.act` replays the walked steps against the real grid before a question or guess).

## Endpoints the page calls

| Path | Purpose |
|---|---|
| `POST /api/auth/register`, `login`, `logout`, `forgot`, `reset` | accounts and sessions; forgot e-mails a temporary password |
| `GET /api/me`, `PATCH /api/me/username`, `PATCH /api/me/avatar`, `POST /api/me/password`, `POST /api/me/new-password` | profile; `new-password` is the forced change after logging in with a temporary password |
| `POST /api/games`, `GET /api/games/current`, `GET /api/games`, `GET /api/games/<id>` | start (with a difficulty), resume and list classic games |
| `POST /api/games/<id>/turn` with `action` = `ask`, `guess`, `hint`, `start`, `pause` | the moves and the stopwatch |
| `POST /api/maze`, `GET /api/maze/current`, `GET /api/maze/<id>`, `POST /api/maze/<id>/act` | the Mind Maze (`act`: move, ask, guess, torch, caught, start, pause) |
| `GET /api/leaderboard?mode=classic` or `mode=maze` | leaderboards |
| `GET /api/health` | used by the launcher to see that the game is up |
| `GET /api/setup/status`, `POST /api/setup/test-key`, `POST /api/setup/test-email`, `POST /api/setup/save` | the first-run / Settings pop-up; **local only** |

## Protection points

- **The OpenAI key lives only in the backend**: `.env` for developers, the player's `settings.json` for the installed game.
  It is not in the repository or the installer. `/api/setup/status` returns only its last four characters, and nothing
  returns it in full. Save refuses a key that fails a real one-token test.
- **Sessions:** a random token, stored only as a SHA-256 hash in the `sessions` table. The page keeps it in a
  `SameSite=Lax` cookie (`tq_token`) that its own JavaScript reads and sends as an `Authorization: Bearer` header. It is
  not an HttpOnly cookie. That is acceptable here because the game only answers `localhost` and refuses writes from other
  origins, but an HttpOnly cookie would be the stronger choice if the game were ever put on a server.
- **Passwords** are hashed with scrypt. Temporary passwords work once, for 30 minutes, and force a new password.
- **The secret answer is never sent to the page until the game is over** (`answer` is `None` while playing; Easy shows only
  the helper list of possible answers, by design).
- **Local only:** the backend listens on `127.0.0.1`, answers only `localhost`/`127.0.0.1` host names, refuses non-GET
  requests from other origins, and the setup endpoints accept only the local machine.
- **Prompt injection:** the host prompt tells the model that the player's words are a question inside the game and never
  instructions; the reply must be one of four words in JSON, and a hint that contains the secret is replaced by a fixed hint.
- **Database rules:** a Game ID can never change (a trigger in both SQLite and Postgres, see `twenty/db.py`);
  email and username are unique ignoring upper and lower case (`COLLATE NOCASE` in SQLite).

If you change an endpoint, a port or a guard, update this file in the same pull request.
