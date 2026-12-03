"""Mind Maze: find the secret in a foggy maze.

The server owns the maze, the items, the player's position, the move count and the clock.
The clock only runs while the game is unpaused: a new maze waits for Start, and Pause
freezes it (the deadline is pushed back by however long the pause lasted).
The browser sends the steps it walked; we replay them here and refuse to walk through walls,
so the vault can't be reached by cheating. Ghosts are animated in the browser from the
start cells we hand out; being caught only ever costs the player, so it is reported by the client.
"""

import random
import secrets
import threading
import time
import uuid
from collections import deque

from psycopg.types.json import Jsonb

from twenty import db, rules
from twenty.graph import host_prompt
from twenty.llm import BadReply, ask_json
from twenty.models import Reply

SIZE = 15                # medium maze: 15 x 15 cells, odd so the carved maze has a wall border
TIME_LIMIT = 180         # seconds (medium)
MAX_MOVES = rules.MAX_QUESTIONS
TORCH_AFTER = rules.HINT_AFTER
STONES, SCROLLS, GHOSTS = 6, 3, 3
KEYS = 3                 # keys to find before the vault opens
HEARTS = 3               # a phantom hit costs a heart; none left and the case is lost
SIGHT = 2                # cells you can see around you
START = (1, 1)

# Difficulty. Medium is the original maze.
#   size: cells per side   time: seconds   moves: questions + guesses + torch
#   torch_after: moves before the torch lights   sight: how far you see
#   ghost_ms: how often a phantom steps (bigger = slower)
#   show_exit: the vault is on your map from the start
#   helpers: first letter, length and the possible answers shown from the start
#   points: score multiplier
LEVELS = {
    "easy": {"size": 11, "time": 300, "moves": 30, "torch_after": 3, "stones": 6, "scrolls": 4, "ghosts": 1,
             "keys": 1, "hearts": 5, "sight": 3, "ghost_ms": 1000, "show_exit": True, "helpers": True, "points": 0.5},
    "medium": {"size": SIZE, "time": TIME_LIMIT, "moves": MAX_MOVES, "torch_after": TORCH_AFTER, "stones": STONES,
               "scrolls": SCROLLS, "ghosts": GHOSTS, "keys": KEYS, "hearts": HEARTS, "sight": SIGHT, "ghost_ms": 600,
               "show_exit": False, "helpers": False, "points": 1.0},
    "hard": {"size": 19, "time": 240, "moves": 15, "torch_after": 10, "stones": 6, "scrolls": 2, "ghosts": 5,
             "keys": 4, "hearts": 2, "sight": 2, "ghost_ms": 450, "show_exit": False, "helpers": False, "points": 1.5},
}


def level_of(row: dict) -> dict:
    return LEVELS[rules.level(row.get("difficulty"))]
STEP = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}


class MazeNotFound(Exception):
    pass


# ---------- maze generation ----------

def carve(rng: random.Random, size: int = SIZE) -> list[list[str]]:
    """Recursive backtracker, then knock out a few extra walls so there are loops to dodge ghosts."""
    g = [["#"] * size for _ in range(size)]
    g[1][1] = "."
    stack = [START]
    while stack:
        x, y = stack[-1]
        options = [(x + dx, y + dy, x + dx // 2, y + dy // 2) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
                   if 0 < x + dx < size - 1 and 0 < y + dy < size - 1 and g[y + dy][x + dx] == "#"]
        if not options:
            stack.pop()
            continue
        nx, ny, wx, wy = rng.choice(options)
        g[wy][wx] = g[ny][nx] = "."
        stack.append((nx, ny))
    for _ in range(size * 2):
        x, y = rng.randrange(1, size - 1), rng.randrange(1, size - 1)
        if g[y][x] == "#" and ((g[y][x - 1] == g[y][x + 1] == ".") or (g[y - 1][x] == g[y + 1][x] == ".")):
            g[y][x] = "."
    return g


def distances(g: list[list[str]], start=START) -> dict[tuple[int, int], int]:
    dist = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in STEP.values():
            n = (x + dx, y + dy)
            if g[n[1]][n[0]] != "#" and n not in dist:
                dist[n] = dist[(x, y)] + 1
                queue.append(n)
    return dist


def new_layout(lv: dict = LEVELS["medium"]) -> dict:
    rng = random.Random(secrets.randbits(64))
    size = lv["size"]
    g = carve(rng, size)
    dist = distances(g)
    far = sorted(dist, key=dist.get)
    # the vault: farthest walk from the start, and also far away on the map (no peeking through a wall)
    vault = max(dist, key=lambda c: (abs(c[0] - START[0]) + abs(c[1] - START[1]) >= size, dist[c]))
    free = [c for c in far if dist[c] >= 4 and c != vault]
    rng.shuffle(free)
    stones, scrolls, keys = lv["stones"], lv["scrolls"], lv["keys"]
    items = {f"{x},{y}": "V" for x, y in [vault]}
    for x, y in free[:stones]:
        items[f"{x},{y}"] = "?"
    for x, y in free[stones:stones + scrolls]:
        items[f"{x},{y}"] = "C"
    for x, y in free[stones + scrolls:stones + scrolls + keys]:
        items[f"{x},{y}"] = "K"
    rest = free[stones + scrolls + keys:]
    ghosts = [list(c) for c in [c for c in rest if dist[c] >= size // 2 + 1][:lv["ghosts"]]]
    return {"grid": "\n".join("".join(r) for r in g), "items": items, "ghosts": ghosts}


def look(seen: str, x: int, y: int, sight: int = SIGHT) -> str:
    size = int(len(seen) ** 0.5)
    cells = list(seen)
    for yy in range(max(0, y - sight), min(size, y + sight + 1)):
        for xx in range(max(0, x - sight), min(size, x + sight + 1)):
            if abs(xx - x) + abs(yy - y) <= sight:
                cells[yy * size + xx] = "1"
    return "".join(cells)


def score(used: int, seconds_left: float, difficulty: str = "medium") -> int:
    """Same as classic (fewer moves = more points) plus up to 30 points for speed, times the level multiplier."""
    base = max(10, 100 - (used - 1) * 5) + min(30, int(seconds_left) // 6)
    return round(base * LEVELS[rules.level(difficulty)]["points"])


def pick_clues(secret_id: str, count: int = SCROLLS) -> list[str]:
    facts = [f for f in rules.BY_ID[secret_id]["facts"][1:] if not rules.mentions_secret(secret_id, f)]
    random.shuffle(facts)
    return [f[0].upper() + f[1:] + "." for f in facts[:count]]


# ---------- service ----------

class MazeService:
    def __init__(self):
        self._locks: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def _lock(self, game_id: str) -> threading.Lock:
        with self._guard:
            return self._locks.setdefault(game_id, threading.Lock())

    @staticmethod
    def _row(conn, user_id: int, game_id: str) -> dict:
        row = conn.execute("SELECT * FROM maze_games WHERE id = %s AND user_id = %s", (game_id, user_id)).fetchone()
        if not row:
            raise MazeNotFound(game_id)
        return row

    @staticmethod
    def _expire(conn, row: dict) -> dict:
        """Lose the game if the clock ran out while nobody was looking."""
        if row["status"] == "playing" and row["paused_at"] is None and time.time() >= row["deadline"]:
            name = rules.BY_ID[row["secret_id"]]["name"]
            history = row["history"] + [{"who": "host", "text": f"Time is up! It was {name}."}]
            row = conn.execute("UPDATE maze_games SET status = 'lost', finished_at = deadline, history = %s, "
                               "updated_at = %s WHERE id = %s RETURNING *",
                               (Jsonb(history), db.now(), row["id"])).fetchone()
        return row

    def create(self, user_id: int, difficulty: str = "medium") -> dict:
        difficulty = rules.level(difficulty)
        lv = LEVELS[difficulty]
        layout = new_layout(lv)
        secret_id = rules.pick_secret()
        start = db.now()
        game_id = uuid.uuid4().hex
        with db.connect() as conn:
            # a maze that was never started is just dropped (so changing the level is not counted as a loss)
            conn.execute("DELETE FROM maze_games WHERE user_id = %s AND status = 'playing' AND NOT started", (user_id,))
            conn.execute("UPDATE maze_games SET status = 'lost', finished_at = %s, updated_at = %s "
                         "WHERE user_id = %s AND status = 'playing'", (start, start, user_id))
            conn.execute("""INSERT INTO maze_games (id, user_id, secret_id, grid, items, ghosts, clues, seen,
                            created_at, deadline, updated_at, paused_at, started, hearts, keys_total,
                            difficulty, time_limit)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,FALSE,%s,%s,%s,%s)""",
                         (game_id, user_id, secret_id, layout["grid"], Jsonb(layout["items"]),
                          Jsonb(layout["ghosts"]), Jsonb(pick_clues(secret_id, lv["scrolls"])),
                          look("0" * lv["size"] ** 2, *START, lv["sight"]), start, start + lv["time"], start, start,
                          lv["hearts"], lv["keys"], difficulty, lv["time"]))
        return self.view(user_id, game_id)

    def current(self, user_id: int) -> dict | None:
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM maze_games WHERE user_id = %s AND status = 'playing' "
                               "ORDER BY created_at DESC LIMIT 1", (user_id,)).fetchone()
        game = self.view(user_id, row["id"]) if row else None
        return game if game and game["status"] == "playing" else None

    def view(self, user_id: int, game_id: str, torch: bool = False) -> dict:
        with db.connect() as conn:
            row = self._expire(conn, self._row(conn, user_id, game_id))
        return self._public(row, torch)

    @staticmethod
    def _public(row: dict, torch: bool = False) -> dict:
        over = row["status"] != "playing"
        seen = row["seen"]
        lv = level_of(row)
        size = len(row["grid"].split("\n"))
        # Items are only sent for cells you have seen (all of them while the torch burns or after the game).
        # On easy the vault is always on the map.
        items = {k: v for k, v in row["items"].items()
                 if torch or over or (v == "V" and lv["show_exit"])
                 or seen[int(k.split(",")[1]) * size + int(k.split(",")[0])] == "1"}
        end = row["finished_at"] or row["paused_at"] or time.time()
        left = max(0.0, row["deadline"] - end)
        secret = rules.BY_ID[row["secret_id"]]
        return {
            "id": row["id"], "category": secret["category"], "status": row["status"],
            "difficulty": rules.level(row["difficulty"]), "sight": lv["sight"], "ghost_ms": lv["ghost_ms"],
            "helpers": rules.helpers(secret["id"]) if lv["helpers"] else None,
            "size": size, "grid": row["grid"].split("\n"), "items": items, "seen": seen,
            "ghosts": row["ghosts"], "pos": [row["pos_x"], row["pos_y"]], "start": list(START),
            "used": row["used"], "max": lv["moves"], "steps": row["steps"],
            "seconds_left": round(left, 1), "time_limit": row["time_limit"],
            "torch_after": lv["torch_after"], "torch_used": row["torch_used"],
            "torch_ready": not over and not row["torch_used"] and row["used"] >= lv["torch_after"],
            "torch": torch, "history": row["history"],
            "paused": not over and row["paused_at"] is not None, "started": row["started"],
            "hearts": row["hearts"], "max_hearts": lv["hearts"], "keys": row["keys"], "keys_total": row["keys_total"],
            "answer": secret["name"] if over else None,
            "score": score(row["used"], left, row["difficulty"]) if row["status"] == "won" else 0,
        }

    def act(self, user_id: int, game_id: str, action: str, steps: str = "", text: str | None = None) -> dict:
        if action in ("start", "pause"):
            return self._clock(user_id, game_id, action)
        if action not in ("move", "ask", "guess", "torch", "caught"):
            raise rules.BadMove("Unknown action.")
        if len(steps) > 400 or any(s not in STEP for s in steps):
            raise rules.BadMove("Bad steps.")
        if action in ("ask", "guess"):
            text = rules.clean_line(text or "")
        with self._lock(game_id), db.connect() as conn:
            row = self._expire(conn, self._row(conn, user_id, game_id))
            if row["status"] != "playing":
                return self._public(row)
            if row["paused_at"] is not None:
                raise rules.BadMove("The game is paused. Press Start to play.")
            grid = row["grid"].split("\n")
            items = dict(row["items"])
            clues = list(row["clues"])
            history = list(row["history"])
            x, y, seen, walked = row["pos_x"], row["pos_y"], row["seen"], 0
            used, status, torch_used, torch = row["used"], "playing", row["torch_used"], False
            hearts, keys, keys_total = row["hearts"], row["keys"], row["keys_total"]
            secret = rules.BY_ID[row["secret_id"]]
            lv = level_of(row)

            # 1. replay the walk, stopping at the first wall
            for s in steps:
                nx, ny = x + STEP[s][0], y + STEP[s][1]
                if grid[ny][nx] == "#":
                    break
                x, y, walked = nx, ny, walked + 1
                seen = look(seen, x, y, lv["sight"])
                if items.get(f"{x},{y}") == "C":          # scrolls are picked up just by walking over them
                    del items[f"{x},{y}"]
                    clue = clues.pop(0) if clues else rules.fallback_hint(secret["id"])
                    history.append({"who": "scroll", "text": clue})
                elif items.get(f"{x},{y}") == "K":        # so are keys
                    del items[f"{x},{y}"]
                    keys += 1
                    history.append({"who": "key", "text": "You found a key." if keys < keys_total
                                    else "That's every key. The vault will open now."})

            here = items.get(f"{x},{y}")
            # 2. the action itself
            if action == "ask":
                if here != "?":
                    raise rules.BadMove("Stand on a question stone to ask.")
                try:
                    answer = ask_json(host_prompt(secret), text, Reply).answer
                except BadReply:
                    answer = "unsure"
                del items[f"{x},{y}"]
                used += 1
                history += [{"who": "you", "text": text}, {"who": "host", "text": answer}]
            elif action == "guess":
                if here != "V":
                    raise rules.BadMove("Guesses are made at the vault.")
                if keys < keys_total:
                    raise rules.BadMove(f"The vault is sealed. Find all {keys_total} keys first ({keys}/{keys_total}).")
                used += 1
                history.append({"who": "you", "text": f"Is it {text}?"})
                if rules.is_correct(secret["id"], text):
                    status = "won"
                    history.append({"who": "host", "text": "The vault opens. You got it!"})
                else:
                    history.append({"who": "host", "text": "Wrong! The maze spins you back to the start."})
                    x, y = START
            elif action == "torch":
                if torch_used:
                    raise rules.BadMove("You have already used your torch.")
                if used < lv["torch_after"]:
                    raise rules.BadMove(f"The torch lights after {lv['torch_after']} moves.")
                used += 1
                torch_used = torch = True
                history.append({"who": "host", "text": "The torch flares and lights up the whole maze!"})
            elif action == "caught":                       # costs a heart, not a move
                hearts = max(0, hearts - 1)
                x, y = START
                if hearts:
                    history.append({"who": "ghost", "text": f"A phantom struck you! {hearts} "
                                    f"{'heart' if hearts == 1 else 'hearts'} left. Back to the start."})
                else:
                    status = "lost"
                    history.append({"who": "ghost", "text": f"The phantoms took your last heart. It was {secret['name']}."})

            if status == "playing" and used >= lv["moves"]:
                status = "lost"
                history.append({"who": "host", "text": f"Out of moves. It was {secret['name']}."})
            finished = db.now() if status != "playing" else None
            row = conn.execute("""UPDATE maze_games SET pos_x=%s, pos_y=%s, seen=%s, items=%s, clues=%s,
                                  history=%s, used=%s, steps=steps+%s, torch_used=%s, status=%s, finished_at=%s,
                                  updated_at=%s, hearts=%s, keys=%s WHERE id=%s RETURNING *""",
                               (x, y, seen, Jsonb(items), Jsonb(clues), Jsonb(history[-60:]), used, walked,
                                torch_used, status, finished, db.now(), hearts, keys, game_id)).fetchone()
        return self._public(row, torch)


    def _clock(self, user_id: int, game_id: str, action: str) -> dict:
        """Start/resume shifts the deadline by the paused time; pause freezes the clock."""
        with self._lock(game_id), db.connect() as conn:
            row = self._expire(conn, self._row(conn, user_id, game_id))
            t = db.now()
            if row["status"] == "playing":
                if action == "start" and row["paused_at"] is not None:
                    row = conn.execute("UPDATE maze_games SET deadline = deadline + (%s - paused_at), paused_at = NULL, "
                                       "started = TRUE, updated_at = %s WHERE id = %s RETURNING *",
                                       (t, t, game_id)).fetchone()
                elif action == "pause" and row["paused_at"] is None:
                    row = conn.execute("UPDATE maze_games SET paused_at = %s, updated_at = %s WHERE id = %s RETURNING *",
                                       (t, t, game_id)).fetchone()
        return self._public(row)


def leaderboard(limit: int = 50) -> list[dict]:
    with db.connect() as conn:
        rows = conn.execute("""
            SELECT u.username, u.player_id, u.avatar,
                   COUNT(g.id) AS played,
                   SUM(CASE WHEN g.status = 'won' THEN 1 ELSE 0 END) AS wins,
                   MIN(CASE WHEN g.status = 'won' THEN g.used END) AS best,
                   MIN(CASE WHEN g.status = 'won' THEN g.time_limit - (g.deadline - g.finished_at) END) AS fastest,
                   SUM(CASE WHEN g.status = 'won' THEN ROUND((GREATEST(10, 100 - (g.used - 1) * 5)
                            + LEAST(30, FLOOR(GREATEST(0, g.deadline - g.finished_at) / 6)))
                            * (CASE g.difficulty WHEN 'easy' THEN 0.5 WHEN 'hard' THEN 1.5 ELSE 1 END)) ELSE 0 END) AS points
            FROM users u JOIN maze_games g ON g.user_id = u.id AND g.status != 'playing'
            GROUP BY u.id, u.username, u.player_id, u.avatar
            ORDER BY points DESC, wins DESC, fastest ASC NULLS LAST, u.username
            LIMIT %s""", (limit,)).fetchall()
    return [{"rank": i + 1, "username": r["username"], "player_id": r["player_id"], "avatar": r["avatar"],
             "played": r["played"], "wins": r["wins"], "best": r["best"],
             "fastest": round(r["fastest"]) if r["fastest"] is not None else None,
             "points": int(r["points"] or 0),
             "win_rate": round(100 * r["wins"] / r["played"]) if r["played"] else 0}
            for i, r in enumerate(rows)]
