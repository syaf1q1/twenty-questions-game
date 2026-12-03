"""HTTP API for the page.

From source:  python -m twenty.api          (or: python -m uvicorn twenty.api:app --reload --port 8000)
Installed:    twenty/launcher.py starts this app and it also serves the built page (see the end of this file).

Only this computer can use it: requests must be addressed to localhost / 127.0.0.1, page writes must come
from a local page, and the /api/setup endpoints (OpenAI key and e-mail) only answer the local machine.
"""

import logging
from urllib.parse import urlparse

import openai
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from twenty import auth, llm, mailer, maze, rules, settings
from twenty.service import GameNotFound, GameService, leaderboard

log = logging.getLogger("twenty.api")
FRONTEND_URL = settings.get("FRONTEND_URL", "http://localhost:3000")
# Development only, off unless you set SHOW_RESET_LINK=1: with no e-mail account in .env, also show the
# temporary password on the page. (Either way the e-mail is saved in data/outbox/, see mailer.py.)
SHOW_RESET_LINK = settings.get("SHOW_RESET_LINK", "0") == "1"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}

app = FastAPI(title="Twenty Questions API")
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_URL], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
# Refuse requests addressed to any other host name (stops DNS-rebinding pages from reaching the game).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])
games = GameService()
mazes = maze.MazeService()


def _local_origin(origin: str) -> bool:
    return (urlparse(origin).hostname or "") in LOCAL_HOSTS


@app.middleware("http")
async def only_local_pages_write(request: Request, call_next):
    """A page on another website must not be able to post to the game, even though it runs on this machine."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and not _local_origin(origin):
        return JSONResponse({"detail": "Requests must come from the game's own page."}, status_code=403)
    return await call_next(request)


@app.exception_handler(llm.KeyProblem)
async def key_problem(_: Request, exc: llm.KeyProblem):
    # 424 (not 401, which would log the player out): the page shows the message and opens Settings.
    return JSONResponse({"detail": str(exc), "setup": True}, status_code=424)


@app.exception_handler(auth.AuthError)
async def auth_error(_: Request, exc: auth.AuthError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(rules.BadMove)
async def bad_move(_: Request, exc: rules.BadMove):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(GameNotFound)
@app.exception_handler(maze.MazeNotFound)
async def not_found(_: Request, exc: Exception):
    return JSONResponse({"detail": "Game not found."}, status_code=404)


# ---------- request bodies ----------

class RegisterIn(BaseModel):
    email: str
    username: str
    password: str

class LoginIn(BaseModel):
    login: str
    password: str

class ForgotIn(BaseModel):
    email: str

class NewPasswordIn(BaseModel):
    new_password: str

class ResetIn(BaseModel):
    token: str
    password: str

class UsernameIn(BaseModel):
    username: str

class AvatarIn(BaseModel):
    avatar: str

class PasswordIn(BaseModel):
    current_password: str
    new_password: str

class NewGameIn(BaseModel):
    difficulty: str = "medium"

class TurnIn(BaseModel):
    action: str
    text: str | None = None

class MazeIn(BaseModel):
    action: str
    steps: str = ""
    text: str | None = None


# ---------- auth ----------

def bearer(authorization: str = Header(default="")) -> str:
    return authorization.removeprefix("Bearer ").strip()


def current_user(token: str = Depends(bearer)) -> dict:
    user = auth.user_for_token(token)
    if not user:
        raise HTTPException(401, "Please log in.")
    return user


@app.post("/api/auth/register")
def register(body: RegisterIn):
    token, user = auth.register(body.email, body.username, body.password)
    return {"token": token, "user": user}


@app.post("/api/auth/login")
def login(body: LoginIn):
    token, user = auth.login(body.login, body.password)
    return {"token": token, "user": user}


@app.post("/api/auth/logout")
def logout(token: str = Depends(bearer)):
    auth.logout(token)
    return {"ok": True}


@app.post("/api/auth/forgot")
def forgot(body: ForgotIn, background: BackgroundTasks):
    auth.check_email(body.email)
    if mailer.mode() == "off":
        raise HTTPException(400, "Password reset is off. Add an email in Settings.")
    temp = auth.issue_temp_password(body.email)
    # The same answer whether or not the account exists, so this can't be used to find out who plays.
    out = {"message": "If that email has an account, we have sent it a temporary password. "
                      "It works once, for 30 minutes."}
    if temp:
        background.add_task(send_temp_password, temp)  # after the reply, so it is just as fast either way
        if SHOW_RESET_LINK and mailer.mode() == "outbox":
            out["dev_temp_password"] = temp["password"]
    return out


def send_temp_password(temp: dict) -> None:
    name, pw, minutes = temp["username"], temp["password"], temp["minutes"]
    login = f"{FRONTEND_URL}/login"
    text = (f"Hi {name},\n\nSomeone (hopefully you) asked to reset your Twenty Questions password.\n\n"
            f"Your temporary password: {pw}\n\n"
            f"Log in at {login} with your email, username or player ID and this password. "
            f"It works once, for {minutes} minutes, and then you will choose a new password.\n\n"
            "If you did not ask for this, ignore this email. Your current password still works.\n")
    html = f"""<div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;color:#1d1a24">
  <h2 style="margin:0 0 12px">Twenty Questions</h2>
  <p>Hi {name},</p>
  <p>Someone (hopefully you) asked to reset your password. Here is your temporary password:</p>
  <p style="font-family:Consolas,monospace;font-size:24px;letter-spacing:3px;background:#f3ead8;border:1px solid #d9b56e;
            border-radius:8px;padding:12px 16px;text-align:center;font-weight:bold">{pw}</p>
  <p>It works <b>once</b>, for <b>{minutes} minutes</b>. <a href="{login}">Log in</a> with your email, username or player ID
     and this password, then choose a new password.</p>
  <p style="color:#6a6373;font-size:13px">If you did not ask for this, ignore this email. Your current password still works.</p>
</div>"""
    try:
        where = mailer.send(temp["email"], "Your Twenty Questions temporary password", text, html)
        log.info("Temporary password e-mail %s", where)
    except mailer.MailError as error:
        log.error("Temporary password e-mail failed: %s", error)


@app.post("/api/me/new-password")
def new_password(body: NewPasswordIn, user: dict = Depends(current_user), token: str = Depends(bearer)):
    return auth.set_new_password(user["id"], body.new_password, token)


@app.post("/api/auth/reset")
def reset(body: ResetIn):
    auth.reset_password(body.token, body.password)
    return {"message": "Password changed. You can log in now."}


# ---------- profile ----------

@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    return user


@app.patch("/api/me/username")
def set_username(body: UsernameIn, user: dict = Depends(current_user)):
    return auth.change_username(user["id"], body.username)


@app.patch("/api/me/avatar")
def set_avatar(body: AvatarIn, user: dict = Depends(current_user)):
    return auth.change_avatar(user["id"], body.avatar)


@app.post("/api/me/password")
def set_password(body: PasswordIn, user: dict = Depends(current_user), token: str = Depends(bearer)):
    auth.change_password(user["id"], body.current_password, body.new_password, token)
    return {"message": "Password changed."}


# ---------- game ----------

@app.post("/api/games")
def new_game(body: NewGameIn | None = None, user: dict = Depends(current_user)):
    return games.create(user["id"], body.difficulty if body else "medium")


@app.get("/api/games/current")
def current_game(user: dict = Depends(current_user)):
    return {"game": games.current(user["id"])}


@app.get("/api/games")
def my_games(user: dict = Depends(current_user)):
    return {"games": games.recent(user["id"])}


@app.get("/api/games/{game_id}")
def get_game(game_id: str, user: dict = Depends(current_user)):
    return games.view(user["id"], game_id)


@app.post("/api/games/{game_id}/turn")
def play_turn(game_id: str, body: TurnIn, user: dict = Depends(current_user)):
    try:
        return games.play(user["id"], game_id, body.action, body.text)
    except (rules.BadMove, GameNotFound, llm.KeyProblem):
        raise
    except Exception:
        log.exception("Turn failed")
        raise HTTPException(502, "The host could not answer right now. Please try again.")


# ---------- mind maze ----------

@app.post("/api/maze")
def new_maze(body: NewGameIn | None = None, user: dict = Depends(current_user)):
    return mazes.create(user["id"], body.difficulty if body else "medium")


@app.get("/api/maze/current")
def current_maze(user: dict = Depends(current_user)):
    return {"game": mazes.current(user["id"])}


@app.get("/api/maze/{game_id}")
def get_maze(game_id: str, user: dict = Depends(current_user)):
    return mazes.view(user["id"], game_id)


@app.post("/api/maze/{game_id}/act")
def maze_act(game_id: str, body: MazeIn, user: dict = Depends(current_user)):
    try:
        return mazes.act(user["id"], game_id, body.action, body.steps, body.text)
    except (rules.BadMove, maze.MazeNotFound, llm.KeyProblem):
        raise
    except Exception:
        log.exception("Maze action failed")
        raise HTTPException(502, "The host could not answer right now. Please try again.")


@app.get("/api/leaderboard")
def get_leaderboard(mode: str = "classic"):
    return {"rows": maze.leaderboard() if mode == "maze" else leaderboard()}


@app.get("/api/health")
def health():
    return {"ok": True}


# ---------- first-run settings pop-up (this computer only) ----------

def local_only(request: Request) -> None:
    """The setup endpoints handle the OpenAI key: only the local machine and the game's own page may use them."""
    host = request.client.host if request.client else ""
    origin = request.headers.get("origin")
    if host not in LOCAL_HOSTS or (origin and not _local_origin(origin)):
        raise HTTPException(403, "Settings can only be changed on this computer.")


class KeyIn(BaseModel):
    key: str = ""
    model: str = ""


class MailIn(BaseModel):
    address: str
    password: str
    host: str = ""
    port: int = 0


class SetupIn(BaseModel):
    key: str = ""          # empty = keep the saved key
    model: str = ""
    skip_email: bool = False
    email: str = ""
    password: str = ""     # empty = keep the saved app password
    host: str = ""
    port: int = 0


def setup_status() -> dict:
    key = settings.get("OPENAI_API_KEY")
    email = settings.get("SMTP_USER") or settings.get("GMAIL_ADDRESS")
    return {"configured": bool(key), "key_hint": settings.mask(key), "model": settings.get("OPENAI_MODEL", "gpt-4o-mini"),
            "email": email, "mail_host": (mailer.smtp_settings() or {}).get("host", ""),
            "password_reset": mailer.mode() != "off", "installed": settings.installed()}


def test_key(key: str, model: str) -> None:
    """One tiny request (a single output token) to check the key and model."""
    try:
        openai.OpenAI(api_key=key, timeout=20, max_retries=0).chat.completions.create(
            model=model, messages=[{"role": "user", "content": "Say ok"}], max_completion_tokens=5)
    except openai.OpenAIError as error:
        problem = llm.key_problem(error)
        if problem:
            raise HTTPException(400, str(problem).replace(" Check it in Settings.", "")) from None
        if isinstance(error, openai.APIConnectionError):
            raise HTTPException(400, "Could not reach OpenAI. Check your internet connection.") from None
        raise HTTPException(400, f"OpenAI did not accept the test ({type(error).__name__}).") from None


def saved_mail_password() -> str:
    """The saved e-mail app password, so Test email and Save work without typing it again."""
    saved = mailer.smtp_settings()
    return saved["password"] if saved else ""


def mail_config(body: MailIn | SetupIn, address: str, password: str) -> dict:
    host, port = body.host.strip(), body.port
    if not host:
        guessed = mailer.guess_server(address)
        if not guessed:
            raise HTTPException(400, "We can't guess the mail server for this address. Use Other provider.")
        host, port = guessed
    return {"host": host, "port": port or 587, "user": address, "password": password.replace(" ", ""), "sender": address}


@app.get("/api/setup/status", dependencies=[Depends(local_only)])
def get_setup_status():
    return setup_status()


@app.post("/api/setup/test-key", dependencies=[Depends(local_only)])
def post_test_key(body: KeyIn):
    key = body.key.strip() or settings.get("OPENAI_API_KEY")
    if not key:
        raise HTTPException(400, "Paste your OpenAI API key first.")
    test_key(key, body.model.strip() or settings.get("OPENAI_MODEL", "gpt-4o-mini"))
    return {"ok": True, "message": "The key works."}


@app.post("/api/setup/test-email", dependencies=[Depends(local_only)])
def post_test_email(body: MailIn):
    address = auth.check_email(body.address)
    cfg = mail_config(body, address, body.password or saved_mail_password())
    try:
        mailer.send(address, "Twenty Questions: test email",
                    "If you can read this, Forgot password will be able to send e-mail.", cfg=cfg)
    except mailer.MailError as error:
        raise HTTPException(400, str(error)) from None
    return {"ok": True, "message": f"Test email sent to {address}. Check your inbox."}


@app.post("/api/setup/save", dependencies=[Depends(local_only)])
def post_setup_save(body: SetupIn):
    model = body.model.strip() or settings.get("OPENAI_MODEL", "gpt-4o-mini")
    key = body.key.strip()
    if key:
        test_key(key, model)  # never save a key that does not work
    elif not settings.get("OPENAI_API_KEY"):
        raise HTTPException(400, "Your OpenAI API key is required.")
    values = {"OPENAI_MODEL": model}
    if key:
        values["OPENAI_API_KEY"] = key
    if body.skip_email:
        values.update({"SMTP_HOST": "", "SMTP_PORT": "", "SMTP_USER": "", "SMTP_PASSWORD": "", "MAIL_FROM": ""})
    elif body.email.strip():
        address = auth.check_email(body.email)
        password = body.password or saved_mail_password()
        if not password:
            raise HTTPException(400, "Add the email app password, or press Skip email.")
        cfg = mail_config(body, address, password)
        values.update({"SMTP_HOST": cfg["host"], "SMTP_PORT": cfg["port"], "SMTP_USER": address,
                       "SMTP_PASSWORD": cfg["password"], "MAIL_FROM": address})
    settings.save(values)
    llm.reset()
    return setup_status()


# ---------- the built page (installed game) ----------
# From source the Nuxt dev server shows the page. When the page has been built (nuxt generate), the backend
# serves it itself, so the installed game is one local address with no Node.js.

WEB = settings.web_dir()


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    if path.startswith("api/") or not (WEB / "index.html").exists():
        raise HTTPException(404, "Not found.")
    target = (WEB / path).resolve()
    if path and target.is_file() and WEB.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(WEB / "200.html" if (WEB / "200.html").exists() else WEB / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("twenty.api:app", host="127.0.0.1", port=8000, reload=True)
