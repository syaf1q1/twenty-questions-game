"""Storage for players, sessions, password resets and saved games.

Two databases, one code base:
  - SQLite (default): a file in the data folder (see settings.data_dir()). Used by the installed game.
    Nothing to set up.
  - PostgreSQL: set DATABASE_URL, e.g.
        DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/twenty_questions
    The database is created automatically on first run if it does not exist.

The rest of the game only uses connect(), Json(), UNIQUE_ERRORS / constraint_name(), checkpointer() and now().
Queries are written with %s placeholders; for SQLite they are rewritten to ? and the few Postgres
functions they use (GREATEST, LEAST, FLOOR) are added as SQLite functions.
"""

import json
import math
import sqlite3
import threading
import time
from contextlib import contextmanager

from twenty.settings import data_dir, get

# ---------- which database ----------


def database_url() -> str:
    return get("DATABASE_URL")


def is_postgres() -> bool:
    return database_url().startswith(("postgres://", "postgresql://"))


def sqlite_path():
    return data_dir() / "twenty.db"


def now() -> float:
    return time.time()


def Json(value):
    """Wrap a value for a JSON column."""
    if is_postgres():
        from psycopg.types.json import Jsonb
        return Jsonb(value)
    return json.dumps(value)


def _unique_errors() -> tuple:
    errs: list[type] = [sqlite3.IntegrityError]
    try:
        from psycopg import errors
        errs.append(errors.UniqueViolation)
    except ImportError:
        pass
    return tuple(errs)


UNIQUE_ERRORS = _unique_errors()


def constraint_name(exc: Exception) -> str:
    """Which unique rule was broken, with the Postgres constraint names for both databases."""
    diag = getattr(exc, "diag", None)
    if diag is not None:
        return diag.constraint_name or ""
    text = str(exc)  # e.g. "UNIQUE constraint failed: users.player_id"
    for column, name in (("users.player_id", "users_player_id_key"), ("users.email", "users_email_key"),
                         ("users.username", "users_username_lower_key")):
        if column in text:
            return name
    return ""


def init_db() -> None:
    if is_postgres():
        _pg_init()
    else:
        _lite_init()


@contextmanager
def connect():
    """A connection inside one transaction (commits on success, rolls back on error)."""
    if is_postgres():
        with _pg_pool().connection() as conn:
            with conn.transaction():
                yield conn
    else:
        conn = _lite_open()
        try:
            conn.raw.execute("BEGIN IMMEDIATE")
            yield conn
            conn.raw.execute("COMMIT")
        except BaseException:
            if conn.raw.in_transaction:
                conn.raw.execute("ROLLBACK")
            raise
        finally:
            conn.raw.close()


def checkpointer():
    """Where LangGraph keeps each classic game's full state."""
    if is_postgres():
        from langgraph.checkpoint.postgres import PostgresSaver
        saver = PostgresSaver(_pg_pool())
    else:
        from langgraph.checkpoint.sqlite import SqliteSaver
        conn = sqlite3.connect(data_dir() / "checkpoints.db", check_same_thread=False, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        saver = SqliteSaver(conn)
    saver.setup()
    return saver


# ---------- SQLite ----------

# Columns stored as JSON text in SQLite (JSONB in Postgres), and true/false columns (0/1 in SQLite).
JSON_COLUMNS = {"items", "ghosts", "clues", "history"}
BOOL_COLUMNS = {"started", "hinted", "torch_used", "must_change"}

LITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    email        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    username     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    player_id    TEXT NOT NULL UNIQUE,
    pw_hash      TEXT NOT NULL,
    created_at   REAL NOT NULL,
    avatar       TEXT NOT NULL DEFAULT 'runner',
    temp_pw_hash TEXT,
    temp_expires REAL,
    must_change  INTEGER NOT NULL DEFAULT 0
);
-- a player's Game ID can never change
CREATE TRIGGER IF NOT EXISTS users_player_id_fixed BEFORE UPDATE OF player_id ON users
WHEN NEW.player_id IS NOT OLD.player_id
BEGIN
    SELECT RAISE(ABORT, 'A Game ID cannot be changed');
END;
CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS password_resets (
    token_hash  TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  REAL NOT NULL,
    used        INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS games (
    id            TEXT PRIMARY KEY,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    secret_id     TEXT NOT NULL,
    status        TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing', 'won', 'lost')),
    used          INTEGER NOT NULL DEFAULT 0,
    hinted        INTEGER NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL,
    updated_at    REAL NOT NULL,
    play_time     REAL NOT NULL DEFAULT 0,
    running_since REAL,
    started       INTEGER NOT NULL DEFAULT 1,
    difficulty    TEXT NOT NULL DEFAULT 'medium'
);
CREATE INDEX IF NOT EXISTS games_by_user ON games (user_id, created_at);
CREATE TABLE IF NOT EXISTS maze_games (
    id          TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    secret_id   TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing', 'won', 'lost')),
    grid        TEXT NOT NULL,
    items       TEXT NOT NULL,
    ghosts      TEXT NOT NULL,
    clues       TEXT NOT NULL,
    seen        TEXT NOT NULL,
    pos_x       INTEGER NOT NULL DEFAULT 1,
    pos_y       INTEGER NOT NULL DEFAULT 1,
    used        INTEGER NOT NULL DEFAULT 0,
    steps       INTEGER NOT NULL DEFAULT 0,
    torch_used  INTEGER NOT NULL DEFAULT 0,
    history     TEXT NOT NULL DEFAULT '[]',
    created_at  REAL NOT NULL,
    deadline    REAL NOT NULL,
    finished_at REAL,
    updated_at  REAL NOT NULL,
    paused_at   REAL,
    started     INTEGER NOT NULL DEFAULT 1,
    hearts      INTEGER NOT NULL DEFAULT 3,
    keys        INTEGER NOT NULL DEFAULT 0,
    keys_total  INTEGER NOT NULL DEFAULT 0,
    difficulty  TEXT NOT NULL DEFAULT 'medium',
    time_limit  REAL NOT NULL DEFAULT 180
);
CREATE INDEX IF NOT EXISTS maze_by_user ON maze_games (user_id, created_at);
"""


def _greatest(*values):
    values = [v for v in values if v is not None]
    return max(values) if values else None


def _least(*values):
    values = [v for v in values if v is not None]
    return min(values) if values else None


def _floor(value):
    return None if value is None else math.floor(value)


class _LiteCursor:
    def __init__(self, cursor: sqlite3.Cursor):
        self._cursor = cursor

    @staticmethod
    def _row(row) -> dict | None:
        if row is None:
            return None
        out = dict(row)
        for key, value in out.items():
            if key in JSON_COLUMNS and isinstance(value, str):
                out[key] = json.loads(value)
            elif key in BOOL_COLUMNS and value is not None:
                out[key] = bool(value)
        return out

    def fetchone(self):
        return self._row(self._cursor.fetchone())

    def fetchall(self):
        return [self._row(r) for r in self._cursor.fetchall()]


class _LiteConnection:
    """Looks enough like a psycopg connection for this game: execute(sql, params) with %s placeholders."""

    def __init__(self, raw: sqlite3.Connection):
        self.raw = raw

    def execute(self, query: str, params=()):
        return _LiteCursor(self.raw.execute(query.replace("%s", "?"), tuple(params)))

    @contextmanager
    def transaction(self):
        """A savepoint inside the open transaction (like psycopg's nested transaction())."""
        self.raw.execute("SAVEPOINT sp")
        try:
            yield self
            self.raw.execute("RELEASE sp")
        except BaseException:
            self.raw.execute("ROLLBACK TO sp")
            self.raw.execute("RELEASE sp")
            raise


_lite_ready = threading.Lock()


def _lite_open() -> _LiteConnection:
    raw = sqlite3.connect(sqlite_path(), timeout=30, isolation_level=None, check_same_thread=False)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    raw.execute("PRAGMA busy_timeout = 30000")
    raw.create_function("GREATEST", -1, _greatest, deterministic=True)
    raw.create_function("LEAST", -1, _least, deterministic=True)
    raw.create_function("FLOOR", 1, _floor, deterministic=True)
    return _LiteConnection(raw)


def _lite_init() -> None:
    with _lite_ready:
        conn = _lite_open()
        try:
            conn.raw.execute("PRAGMA journal_mode = WAL")
            conn.raw.executescript(LITE_SCHEMA)
        finally:
            conn.raw.close()


# ---------- PostgreSQL ----------

_pool = None

PG_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email       TEXT NOT NULL,                      -- stored lower-case
    username    TEXT NOT NULL,
    player_id   TEXT NOT NULL,                      -- in-game id, never duplicated
    pw_hash     TEXT NOT NULL,
    created_at  DOUBLE PRECISION NOT NULL,
    CONSTRAINT users_email_key UNIQUE (email),
    CONSTRAINT users_player_id_key UNIQUE (player_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_key ON users (lower(username));

CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS password_resets (
    token_hash  TEXT PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at  DOUBLE PRECISION NOT NULL,
    used        BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS games (
    id          TEXT PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    secret_id   TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing', 'won', 'lost')),
    used        INTEGER NOT NULL DEFAULT 0,
    hinted      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  DOUBLE PRECISION NOT NULL,
    updated_at  DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS games_by_user ON games (user_id, created_at);
-- pixel-art avatar id (added later, existing players get 'runner')
ALTER TABLE users ADD COLUMN IF NOT EXISTS avatar TEXT NOT NULL DEFAULT 'runner';
-- classic start and pause: a stopwatch that only runs between Start and Pause.
-- play_time holds the seconds banked so far, running_since is set while the clock runs
-- forgot password: a temporary password is e-mailed. It works alongside the real one until it expires,
-- and logging in with it sets must_change so the player picks a new password straight away
ALTER TABLE users ADD COLUMN IF NOT EXISTS temp_pw_hash TEXT;
ALTER TABLE users ADD COLUMN IF NOT EXISTS temp_expires DOUBLE PRECISION;
ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE games ADD COLUMN IF NOT EXISTS play_time DOUBLE PRECISION NOT NULL DEFAULT 0;
ALTER TABLE games ADD COLUMN IF NOT EXISTS running_since DOUBLE PRECISION;
ALTER TABLE games ADD COLUMN IF NOT EXISTS started BOOLEAN NOT NULL DEFAULT TRUE;
-- difficulty (easy, medium or hard), older games were all medium
ALTER TABLE games ADD COLUMN IF NOT EXISTS difficulty TEXT NOT NULL DEFAULT 'medium';

-- Mind Maze mode: one row holds the whole maze game
CREATE TABLE IF NOT EXISTS maze_games (
    id          TEXT PRIMARY KEY,
    user_id     BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    secret_id   TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'playing' CHECK (status IN ('playing', 'won', 'lost')),
    grid        TEXT NOT NULL,
    items       JSONB NOT NULL,
    ghosts      JSONB NOT NULL,
    clues       JSONB NOT NULL,
    seen        TEXT NOT NULL,
    pos_x       INTEGER NOT NULL DEFAULT 1,
    pos_y       INTEGER NOT NULL DEFAULT 1,
    used        INTEGER NOT NULL DEFAULT 0,
    steps       INTEGER NOT NULL DEFAULT 0,
    torch_used  BOOLEAN NOT NULL DEFAULT FALSE,
    history     JSONB NOT NULL DEFAULT '[]',
    created_at  DOUBLE PRECISION NOT NULL,
    deadline    DOUBLE PRECISION NOT NULL,
    finished_at DOUBLE PRECISION,
    updated_at  DOUBLE PRECISION NOT NULL
);
CREATE INDEX IF NOT EXISTS maze_by_user ON maze_games (user_id, created_at);
-- start and pause: the clock only runs between Start and Pause.
-- paused_at is set while the game is paused (new games start paused until the player presses Start)
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS paused_at DOUBLE PRECISION;
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS started BOOLEAN NOT NULL DEFAULT TRUE;
-- hearts (a phantom hit costs one) and keys (all of them open the vault).
-- keys_total is 0 for mazes made before keys existed, so their vault needs none
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS hearts INTEGER NOT NULL DEFAULT 3;
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS keys INTEGER NOT NULL DEFAULT 0;
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS keys_total INTEGER NOT NULL DEFAULT 0;
-- difficulty (easy, medium or hard) and the time limit it gave, older mazes were all medium
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS difficulty TEXT NOT NULL DEFAULT 'medium';
ALTER TABLE maze_games ADD COLUMN IF NOT EXISTS time_limit DOUBLE PRECISION NOT NULL DEFAULT 180;
"""


def _create_database_if_missing(url: str) -> None:
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    params = conninfo_to_dict(url)
    name = params.get("dbname") or "postgres"
    admin = make_conninfo(url, dbname="postgres")
    with psycopg.connect(admin, autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def _pg_pool():
    """One shared pool for the app and the LangGraph checkpointer."""
    global _pool
    if _pool is None:
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool
        url = database_url()
        _create_database_if_missing(url)
        _pool = ConnectionPool(url, min_size=1, max_size=10, open=True,
                               kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
    return _pool


def _pg_init() -> None:
    # One statement at a time: the pool uses prepared statements, which allow only one command each.
    with _pg_pool().connection() as conn, conn.transaction():
        for statement in PG_SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)
        # A Game ID can never change (the same rule as the SQLite trigger)
        conn.execute("CREATE OR REPLACE FUNCTION users_player_id_fixed() RETURNS trigger LANGUAGE plpgsql AS $$ "
                     "BEGIN IF NEW.player_id IS DISTINCT FROM OLD.player_id THEN "
                     "RAISE EXCEPTION 'A Game ID cannot be changed'; END IF; RETURN NEW; END $$")
        conn.execute("DROP TRIGGER IF EXISTS users_player_id_fixed ON users")
        conn.execute("CREATE TRIGGER users_player_id_fixed BEFORE UPDATE OF player_id ON users "
                     "FOR EACH ROW EXECUTE FUNCTION users_player_id_fixed()")
