"""Create test players and play real games through the API, to fill the leaderboard.

Run with the backend running:   python seed_players.py
Each player signs up (or logs in if they already exist), then plays a few games.
Players guess things from the game's category list, like a real player would; some
players also ask the AI host a yes/no question first, and some give up and lose.
"""

import json
import os
import random
import sys
import urllib.error
import urllib.request

from twenty import rules

API = "http://127.0.0.1:8000/api"

# username, email, how many games, skill (0 = guesses randomly, 1 = smart).
# They all use the password in SEED_PASSWORD (.env), so no password is stored in this file.
PLAYERS = [
    ("NurAisyah", "aisyah@example.test", 4, 0.9),
    ("DanielLim", "daniel@example.test", 3, 0.7),
    ("Mei_Ling", "meiling@example.test", 4, 0.8),
    ("Arjun_K", "arjun@example.test", 2, 0.5),
    ("Farah99", "farah@example.test", 3, 0.6),
    ("KevinTan", "kevin@example.test", 2, 0.3),
    ("Siti_Z", "siti@example.test", 3, 0.75),
    ("RyanOng", "ryan@example.test", 2, 0.2),
]

QUESTIONS = {
    "animal": ["Can it fly?", "Does it live in cold places?", "Is it very big?"],
    "food": ["Is it a fruit?", "Is it round?", "Is it yellow?"],
    "object": ["Does it have wheels?", "Does it make music?", "Do you use it when it rains?"],
    "place": ["Is it in the sky?", "Is it very old?", "Is it in Egypt?"],
}
LLM_QUESTION_CHANCE = 0.35  # keep OpenAI calls low


def call(method, path, body=None, token=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def sign_in(username, email, password):
    status, res = call("POST", "/auth/register", {"email": email, "username": username, "password": password})
    if status == 409:  # already exists: just log in
        status, res = call("POST", "/auth/login", {"login": email, "password": password})
    if status != 200:
        sys.exit(f"Could not sign in {username}: {res}")
    return res["token"], res["user"]


def play(token, skill):
    game = call("POST", "/games", token=token)[1]
    cat = game["category"]
    asked = 0
    if random.random() < LLM_QUESTION_CHANCE:
        q = random.choice(QUESTIONS[cat])
        game = call("POST", f"/games/{game['id']}/turn", {"action": "ask", "text": q}, token)[1]
        asked = 1
    same_cat = [s["name"] for s in rules.SECRETS if s["category"] == cat]
    other = [s["name"] for s in rules.SECRETS if s["category"] != cat]
    random.shuffle(same_cat)
    # weaker players waste some guesses on things outside the category
    while game["status"] == "playing":
        if random.random() > skill and other:
            guess = other.pop()
        elif same_cat:
            guess = same_cat.pop()
        else:
            guess = random.choice(["a car", "a lamp", "a river", "a cloud"])
        status, nxt = call("POST", f"/games/{game['id']}/turn", {"action": "guess", "text": guess}, token)
        if status != 200:
            print("   turn failed:", nxt)
            break
        game = nxt
        if game["status"] == "playing" and game["used"] >= 6 and random.random() > skill + 0.25:
            # give up: burn the remaining moves with silly guesses so the game is lost
            for i in range(game["max"] - game["used"]):
                game = call("POST", f"/games/{game['id']}/turn", {"action": "guess", "text": f"thing {i}"}, token)[1]
                if game["status"] != "playing":
                    break
    return game, asked


def main():
    random.seed(2026)
    llm_calls = 0
    password = os.environ.get("SEED_PASSWORD", "").strip()
    if len(password) < 8:
        sys.exit("Set SEED_PASSWORD in .env (8+ characters, a letter and a number) first.")
    for username, email, n_games, skill in PLAYERS:
        token, user = sign_in(username, email, password)
        print(f"{user['username']:<10} {user['player_id']}")
        for _ in range(n_games):
            game, asked = play(token, skill)
            llm_calls += asked
            print(f"   {game['status']:<5} {str(game['answer']):<10} in {game['used']:>2} moves  +{game['score']}")
    print(f"\nDone. OpenAI calls used: {llm_calls}")
    for row in call("GET", "/leaderboard")[1]["rows"]:
        print(f"#{row['rank']:<2} {row['username']:<10} {row['points']:>4} pts  {row['wins']}/{row['played']} wins")


if __name__ == "__main__":
    main()
