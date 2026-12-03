"""Games saved in PostgreSQL. The full LangGraph state lives in the checkpoint tables
(PostgresSaver); a summary row per game lives in `games` so we can list games and build the leaderboard.

Each game has a stopwatch: a new game waits for Start, Pause freezes it, and it stops when the game ends.
While a game is paused the host won't take questions."""

import threading
import uuid

from langgraph.checkpoint.postgres import PostgresSaver

from twenty import db, rules
from twenty.graph import build_graph


class GameNotFound(Exception):
    pass


class GameService:
    def __init__(self):
        db.init_db()
        saver = PostgresSaver(db.pool())
        saver.setup()  # creates LangGraph's checkpoint tables the first time
        self.graph = build_graph(saver)
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def _lock(self, game_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(game_id, threading.Lock())

    @staticmethod
    def _config(game_id: str) -> dict:
        return {"configurable": {"thread_id": game_id}}

    def _row(self, user_id: int, game_id: str) -> dict:
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM games WHERE id = %s AND user_id = %s", (game_id, user_id)).fetchone()
        if not row:
            raise GameNotFound(game_id)
        return row

    # ---------- public ----------

    def create(self, user_id: int, difficulty: str = "medium") -> dict:
        difficulty = rules.level(difficulty)
        game_id = uuid.uuid4().hex
        secret_id = rules.pick_secret()
        with db.connect() as conn:
            # a game that was never started is just dropped (so changing the level is not counted as a loss)
            conn.execute("DELETE FROM games WHERE user_id = %s AND status = 'playing' AND NOT started", (user_id,))
            conn.execute("UPDATE games SET status = 'lost', updated_at = %s, running_since = NULL, "
                         "play_time = play_time + COALESCE(%s - running_since, 0) WHERE user_id = %s AND status = 'playing'",
                         (db.now(), db.now(), user_id))  # starting a new game forfeits the unfinished one
            conn.execute("INSERT INTO games (id, user_id, secret_id, created_at, updated_at, started, difficulty) "
                         "VALUES (%s, %s, %s, %s, %s, FALSE, %s)",
                         (game_id, user_id, secret_id, db.now(), db.now(), difficulty))
        return self.view(user_id, game_id)

    def current(self, user_id: int) -> dict | None:
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM games WHERE user_id = %s AND status = 'playing' "
                               "ORDER BY created_at DESC LIMIT 1", (user_id,)).fetchone()
        return self.view(user_id, row["id"]) if row else None

    def view(self, user_id: int, game_id: str) -> dict:
        row = self._row(user_id, game_id)
        values = self.graph.get_state(self._config(game_id)).values
        secret = rules.BY_ID[row["secret_id"]]
        status = row["status"]
        used = values.get("used", 0)
        level = rules.LEVELS[rules.level(row["difficulty"])]
        hints = hints_used(values)
        return {"id": game_id, "category": secret["category"], "history": values.get("history", []),
                "difficulty": rules.level(row["difficulty"]),
                "used": used, "max": level["max"], "hint_after": level["hint_after"], "status": status,
                "hinted": hints > 0, "hints_used": hints, "hints_total": level["hints"],
                "hint_ready": status == "playing" and used >= level["hint_after"] and hints < level["hints"],
                "helpers": rules.helpers(secret["id"]) if level["helpers"] else None,
                "answer": secret["name"] if status != "playing" else None,
                "score": score(used, row["difficulty"]) if status == "won" else 0,
                "paused": status == "playing" and row["running_since"] is None, "started": row["started"],
                "seconds": round(elapsed(row), 1)}

    def play(self, user_id: int, game_id: str, action: str, text: str | None) -> dict:
        if action in ("start", "pause"):
            return self._clock(user_id, game_id, action)
        if action not in ("ask", "guess", "hint"):
            raise rules.BadMove("Unknown action.")
        turn = {"action": action}
        if action != "hint":
            turn["text"] = rules.clean_line(text or "")
        with self._lock(game_id):
            row = self._row(user_id, game_id)
            if row["status"] != "playing":
                raise rules.BadMove("Game over. Start a new one.")
            if row["running_since"] is None:
                raise rules.BadMove("The game is paused. Press Start to play.")
            values = self.graph.get_state(self._config(game_id)).values
            level = rules.LEVELS[rules.level(row["difficulty"])]
            if action == "hint":
                if not level["hints"]:
                    raise rules.BadMove("No hints on hard. You are on your own!")
                if hints_used(values) >= level["hints"]:
                    raise rules.BadMove("You have used all your hints.")
                if values.get("used", 0) < level["hint_after"]:
                    raise rules.BadMove(f"Hints unlock after {level['hint_after']} questions.")
            self.graph.invoke({"turn": turn, "secret_id": row["secret_id"], "max_q": level["max"]},
                              self._config(game_id))
            values = self.graph.get_state(self._config(game_id)).values
            with db.connect() as conn:
                status = values.get("status", "playing")
                conn.execute("UPDATE games SET status = %s, used = %s, hinted = %s, updated_at = %s WHERE id = %s",
                             (status, values.get("used", 0), bool(values.get("hinted")), db.now(), game_id))
                if status != "playing":  # the case is closed: stop the stopwatch
                    conn.execute("UPDATE games SET play_time = play_time + (%s - running_since), running_since = NULL "
                                 "WHERE id = %s AND running_since IS NOT NULL", (db.now(), game_id))
        return self.view(user_id, game_id)

    def _clock(self, user_id: int, game_id: str, action: str) -> dict:
        """Start/resume sets the stopwatch running; pause banks the time so far."""
        with self._lock(game_id):
            row = self._row(user_id, game_id)
            t = db.now()
            with db.connect() as conn:
                if row["status"] == "playing" and action == "start" and row["running_since"] is None:
                    conn.execute("UPDATE games SET running_since = %s, started = TRUE, updated_at = %s WHERE id = %s",
                                 (t, t, game_id))
                elif row["status"] == "playing" and action == "pause" and row["running_since"] is not None:
                    conn.execute("UPDATE games SET play_time = play_time + (%s - running_since), running_since = NULL, "
                                 "updated_at = %s WHERE id = %s", (t, t, game_id))
        return self.view(user_id, game_id)

    def recent(self, user_id: int, limit: int = 10) -> list[dict]:
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM games WHERE user_id = %s ORDER BY created_at DESC LIMIT %s",
                                (user_id, limit)).fetchall()
        return [{"id": r["id"], "status": r["status"], "used": r["used"],
                 "category": rules.BY_ID[r["secret_id"]]["category"],
                 "answer": rules.BY_ID[r["secret_id"]]["name"] if r["status"] != "playing" else None,
                 "score": score(r["used"], r["difficulty"]) if r["status"] == "won" else 0,
                 "difficulty": rules.level(r["difficulty"]),
                 "created_at": r["created_at"]} for r in rows]


def elapsed(row: dict) -> float:
    """Seconds on the stopwatch: banked time plus the current run, if any."""
    running = db.now() - row["running_since"] if row["running_since"] is not None else 0
    return row["play_time"] + running


def hints_used(values: dict) -> int:
    """Hints taken so far (games from before easy mode only have the hinted flag)."""
    return values.get("hints", 1 if values.get("hinted") else 0)


def score(used: int, difficulty: str = "medium") -> int:
    """Fewer questions = more points (100 for the first question), times the difficulty multiplier."""
    return round(max(10, 100 - (used - 1) * 5) * rules.LEVELS[rules.level(difficulty)]["points"])


# the same multiplier in SQL, for the leaderboard
POINTS_SQL = "(CASE g.difficulty WHEN 'easy' THEN 0.5 WHEN 'hard' THEN 1.5 ELSE 1 END)"


def leaderboard(limit: int = 50) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("""
            SELECT u.username, u.player_id, u.avatar,
                   COUNT(g.id)                                   AS played,
                   SUM(CASE WHEN g.status = 'won' THEN 1 ELSE 0 END) AS wins,
                   MIN(CASE WHEN g.status = 'won' THEN g.used END)    AS best,
                   -- stopwatch time; wins from before the stopwatch existed have 0 and are left out
                   MIN(CASE WHEN g.status = 'won' AND g.play_time > 0 THEN g.play_time END) AS fastest,
                   SUM(CASE WHEN g.status = 'won' THEN ROUND(GREATEST(10, 100 - (g.used - 1) * 5) * """ + POINTS_SQL + """) ELSE 0 END) AS points
            FROM users u JOIN games g ON g.user_id = u.id AND g.status != 'playing'
            GROUP BY u.id, u.username, u.player_id, u.avatar
            ORDER BY points DESC, wins DESC, best ASC, fastest ASC NULLS LAST, u.username
            LIMIT %s""", (limit,)).fetchall()
    return [{"rank": i + 1, "username": r["username"], "player_id": r["player_id"], "avatar": r["avatar"], "played": r["played"],
             "wins": r["wins"], "best": r["best"], "points": int(r["points"] or 0),
             "fastest": round(r["fastest"]) if r["fastest"] is not None else None,
             "win_rate": round(100 * r["wins"] / r["played"]) if r["played"] else 0}
            for i, r in enumerate(rows)]
