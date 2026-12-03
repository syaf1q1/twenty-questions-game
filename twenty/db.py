"""PostgreSQL storage for players, sessions, password resets and saved games.

Set DATABASE_URL in .env, e.g.
    DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/twenty_questions
The database itself is created automatically on first run if it does not exist.
"""

import time
from contextlib import contextmanager

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from twenty.settings import setting

SCHEMA = """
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

_pool: ConnectionPool | None = None


def database_url() -> str:
    return setting("DATABASE_URL")


def _create_database_if_missing(url: str) -> None:
    params = conninfo_to_dict(url)
    name = params.get("dbname") or "postgres"
    admin = make_conninfo(url, dbname="postgres")
    with psycopg.connect(admin, autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def pool() -> ConnectionPool:
    """One shared pool for the app and the LangGraph checkpointer."""
    global _pool
    if _pool is None:
        url = database_url()
        _create_database_if_missing(url)
        _pool = ConnectionPool(url, min_size=1, max_size=10, open=True,
                               kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
    return _pool


def init_db() -> None:
    # One statement at a time: the pool uses prepared statements, which allow only one command each.
    with pool().connection() as conn, conn.transaction():
        for statement in SCHEMA.split(";"):
            if statement.strip():
                conn.execute(statement)


@contextmanager
def connect():
    """A connection inside one transaction (commits on success, rolls back on error)."""
    with pool().connection() as conn:
        with conn.transaction():
            yield conn


def now() -> float:
    return time.time()
