"""Accounts: sign-up, log-in, sessions, password reset, username and password changes.

Forgot password: we e-mail a temporary password. It does not replace the real one (so nobody can
lock you out just by knowing your e-mail). It works for TEMP_SECONDS, only once, and logging in with it
makes you choose a new password before you can play."""

import hashlib
import hmac
import logging
import re
import secrets

from psycopg import errors

from twenty import db

log = logging.getLogger("twenty.auth")

SESSION_SECONDS = 7 * 24 * 3600
RESET_SECONDS = 30 * 60
TEMP_SECONDS = 30 * 60   # a temporary password works for 30 minutes
TEMP_RESEND = 60         # at most one temporary password e-mail per minute per account
PLAYER_ID_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I mix-ups

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
# Pixel-art avatars players can choose (drawings live in frontend/app/utils/avatars.ts)
AVATARS = ("runner", "boo", "cyclops", "robo", "kitty", "wizard", "knight", "slime", "astro", "explorer")


class AuthError(Exception):
    """A problem the player can fix (bad input, wrong password, name taken...)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# ---------- helpers ----------

def _sha(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, digest_hex = stored.split("$")
    except ValueError:
        return False
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(digest.hex(), digest_hex)


def check_email(email: str) -> str:
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email) or len(email) > 120:
        raise AuthError("Enter a valid email address.")
    return email


def check_username(username: str) -> str:
    username = (username or "").strip()
    if not USERNAME_RE.match(username):
        raise AuthError("Username must be 3-20 letters, numbers or underscores.")
    return username


def check_password(password: str) -> str:
    if not password or len(password) < 8:
        raise AuthError("Password must be at least 8 characters.")
    if len(password) > 128:
        raise AuthError("Password is too long (max 128 characters).")
    if not (re.search(r"[A-Za-z]", password) and re.search(r"\d", password)):
        raise AuthError("Password needs at least one letter and one number.")
    return password


def new_player_id() -> str:
    return "TQ-" + "".join(secrets.choice(PLAYER_ID_ALPHABET) for _ in range(6))


def public_user(row: dict) -> dict:
    return {"id": row["id"], "email": row["email"], "username": row["username"],
            "player_id": row["player_id"], "avatar": row.get("avatar") or "runner", "created_at": row["created_at"],
            "must_change_password": bool(row.get("must_change"))}


def _new_session(conn, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
                 (_sha(token), user_id, db.now() + SESSION_SECONDS))
    return token


# ---------- account actions ----------

def register(email: str, username: str, password: str) -> tuple[str, dict]:
    email, username, password = check_email(email), check_username(username), check_password(password)
    with db.connect() as conn:
        if conn.execute("SELECT 1 FROM users WHERE email = %s", (email,)).fetchone():
            raise AuthError("An account with this email already exists.", 409)
        if conn.execute("SELECT 1 FROM users WHERE lower(username) = lower(%s)", (username,)).fetchone():
            raise AuthError("That username is taken.", 409)
        pw_hash = hash_password(password)
        # The UNIQUE constraint on player_id guarantees no duplicates; retry on the rare clash.
        for _ in range(20):
            try:
                with conn.transaction():  # savepoint, so a clash doesn't abort the whole transaction
                    row = conn.execute(
                        "INSERT INTO users (email, username, player_id, pw_hash, created_at, avatar) "
                        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING *",
                        (email, username, new_player_id(), pw_hash, db.now(), secrets.choice(AVATARS))).fetchone()
                break
            except errors.UniqueViolation as exc:
                if exc.diag.constraint_name != "users_player_id_key":
                    raise AuthError("That email or username is already in use.", 409) from None
        else:
            raise AuthError("Could not create a unique player id, try again.", 500)
        return _new_session(conn, row["id"]), public_user(row)


def login(identifier: str, password: str) -> tuple[str, dict]:
    identifier = (identifier or "").strip()
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = %s OR lower(username) = lower(%s) OR player_id = %s",
                           (identifier.lower(), identifier, identifier.upper())).fetchone()
        if not row:
            raise AuthError("Wrong email/username or password.", 401)
        if verify_password(password or "", row["pw_hash"]):
            if row.get("temp_pw_hash"):  # remembered the real one after all: the temporary one is no longer needed
                row = conn.execute("UPDATE users SET temp_pw_hash = NULL, temp_expires = NULL WHERE id = %s RETURNING *",
                                   (row["id"],)).fetchone()
        elif (row.get("temp_pw_hash") and (row.get("temp_expires") or 0) > db.now()
              and verify_password((password or "").strip().upper(), row["temp_pw_hash"])):
            # the e-mailed temporary password: single use, and a new password must be chosen next
            row = conn.execute("UPDATE users SET temp_pw_hash = NULL, temp_expires = NULL, must_change = TRUE "
                               "WHERE id = %s RETURNING *", (row["id"],)).fetchone()
        else:
            raise AuthError("Wrong email/username or password.", 401)
        return _new_session(conn, row["id"]), public_user(row)


def logout(token: str) -> None:
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (_sha(token),))


def user_for_token(token: str) -> dict | None:
    if not token:
        return None
    with db.connect() as conn:
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = %s AND s.expires_at > %s", (_sha(token), db.now())).fetchone()
        return public_user(row) if row else None


def temp_password() -> str:
    """Easy to read and type, e.g. K7PM-Q2XD-9HTA (about 60 bits of randomness)."""
    return "-".join("".join(secrets.choice(PLAYER_ID_ALPHABET) for _ in range(4)) for _ in range(3))


def issue_temp_password(email: str) -> dict | None:
    """Make a temporary password for this e-mail's account. Returns who to send it to, or None if there is
    no such account (or one was sent less than a minute ago)."""
    email = (email or "").strip().lower()
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = %s", (email,)).fetchone()
        if not row:
            return None
        if row.get("temp_expires") and row["temp_expires"] - TEMP_SECONDS > db.now() - TEMP_RESEND:
            return None
        temp = temp_password()
        conn.execute("UPDATE users SET temp_pw_hash = %s, temp_expires = %s WHERE id = %s",
                     (hash_password(temp), db.now() + TEMP_SECONDS, row["id"]))
        return {"email": row["email"], "username": row["username"], "password": temp, "minutes": TEMP_SECONDS // 60}


def set_new_password(user_id: int, new_password: str, keep_token: str) -> dict:
    """After logging in with a temporary password: choose a new one (no current password needed)."""
    new_password = check_password(new_password)
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
        if not row["must_change"]:
            raise AuthError("Use Change password on your profile instead.", 403)
        row = conn.execute("UPDATE users SET pw_hash = %s, must_change = FALSE WHERE id = %s RETURNING *",
                           (hash_password(new_password), user_id)).fetchone()
        conn.execute("DELETE FROM sessions WHERE user_id = %s AND token_hash != %s", (user_id, _sha(keep_token)))
        return public_user(row)


def forgot_password(email: str) -> str | None:
    """Create a reset token. Returns it (so it can be 'emailed'), or None if no such account."""
    email = (email or "").strip().lower()
    with db.connect() as conn:
        row = conn.execute("SELECT id FROM users WHERE email = %s", (email,)).fetchone()
        if not row:
            return None
        token = secrets.token_urlsafe(24)
        conn.execute("INSERT INTO password_resets (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
                     (_sha(token), row["id"], db.now() + RESET_SECONDS))
        return token


def reset_password(token: str, new_password: str) -> None:
    new_password = check_password(new_password)
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM password_resets WHERE token_hash = %s", (_sha(token or ""),)).fetchone()
        if not row or row["used"] or row["expires_at"] < db.now():
            raise AuthError("This reset link is invalid or has expired. Ask for a new one.")
        conn.execute("UPDATE users SET pw_hash = %s WHERE id = %s", (hash_password(new_password), row["user_id"]))
        conn.execute("UPDATE password_resets SET used = TRUE WHERE user_id = %s", (row["user_id"],))
        conn.execute("DELETE FROM sessions WHERE user_id = %s", (row["user_id"],))  # log out everywhere


def change_password(user_id: int, current: str, new_password: str, keep_token: str) -> None:
    new_password = check_password(new_password)
    with db.connect() as conn:
        row = conn.execute("SELECT pw_hash FROM users WHERE id = %s", (user_id,)).fetchone()
        if not verify_password(current or "", row["pw_hash"]):
            raise AuthError("Your current password is wrong.", 401)
        if verify_password(new_password, row["pw_hash"]):
            raise AuthError("The new password must be different from the current one.")
        conn.execute("UPDATE users SET pw_hash = %s, must_change = FALSE WHERE id = %s", (hash_password(new_password), user_id))
        # Sign out other devices, keep this one.
        conn.execute("DELETE FROM sessions WHERE user_id = %s AND token_hash != %s", (user_id, _sha(keep_token)))


def change_username(user_id: int, username: str) -> dict:
    username = check_username(username)
    with db.connect() as conn:
        taken = conn.execute("SELECT id FROM users WHERE lower(username) = lower(%s) AND id != %s", (username, user_id)).fetchone()
        if taken:
            raise AuthError("That username is taken.", 409)
        conn.execute("UPDATE users SET username = %s WHERE id = %s", (username, user_id))
        return public_user(conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone())


def change_avatar(user_id: int, avatar: str) -> dict:
    if avatar not in AVATARS:
        raise AuthError("Unknown avatar.")
    with db.connect() as conn:
        conn.execute("UPDATE users SET avatar = %s WHERE id = %s", (avatar, user_id))
        return public_user(conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone())
