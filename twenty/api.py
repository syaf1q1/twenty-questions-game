"""HTTP API for the Nuxt frontend.

Run:  python -m uvicorn twenty.api:app --reload --port 8000
"""

import logging
import os

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from twenty import auth, mailer, maze, rules
from twenty.service import GameNotFound, GameService, leaderboard

log = logging.getLogger("twenty.api")
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000")
# Development only, off unless you set SHOW_RESET_LINK=1: with no e-mail account in .env, also show the
# temporary password on the page. (Either way the e-mail is saved in data/outbox/, see mailer.py.)
SHOW_RESET_LINK = os.environ.get("SHOW_RESET_LINK", "0") == "1"

app = FastAPI(title="Twenty Questions API")
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_URL], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
games = GameService()
mazes = maze.MazeService()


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
    except (rules.BadMove, GameNotFound):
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
    except (rules.BadMove, maze.MazeNotFound):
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
