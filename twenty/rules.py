import re
import secrets

from twenty.settings import clean_text

MAX_QUESTIONS = 20
HINT_AFTER = 10
MAX_LINE = 200

# Difficulty for the classic game. Medium is the original game.
#   max:        questions, guesses and hints you may use
#   hint_after: moves before hints unlock
#   hints:      how many hints you get
#   helpers:    beginner help shown from the start (first letter, length, list of possible answers)
#   points:     score multiplier, so easy wins count less on the leaderboard
LEVELS = {
    "easy": {"max": 30, "hint_after": 3, "hints": 3, "helpers": True, "points": 0.5},
    "medium": {"max": MAX_QUESTIONS, "hint_after": HINT_AFTER, "hints": 1, "helpers": False, "points": 1.0},
    "hard": {"max": 15, "hint_after": 0, "hints": 0, "helpers": False, "points": 1.5},
}


def level(name):
    """A valid difficulty name (medium if missing or unknown)."""
    return name if name in LEVELS else "medium"

SECRETS = [
    {"id": "elephant", "name": "elephant", "aliases": ["elephants"], "category": "animal",
     "facts": ["it is an animal", "it is very big", "it has a trunk", "it has four legs",
               "it has large ears", "it lives in africa or asia", "it eats plants"]},
    {"id": "penguin", "name": "penguin", "aliases": ["penguins"], "category": "animal",
     "facts": ["it is an animal", "it is a bird", "it cannot fly", "it can swim",
               "it lives in cold places", "it is black and white", "it eats fish"]},
    {"id": "banana", "name": "banana", "aliases": ["bananas"], "category": "food",
     "facts": ["it is a food", "it is a fruit", "it is yellow when ripe", "it has a peel",
               "it is long and curved", "it grows on trees", "monkeys like to eat it"]},
    {"id": "pizza", "name": "pizza", "aliases": ["pizzas"], "category": "food",
     "facts": ["it is a food", "it is round", "it has cheese", "it is baked in an oven",
               "it comes from italy", "it is cut into slices", "it can have many toppings"]},
    {"id": "bicycle", "name": "bicycle", "aliases": ["bike", "bicycles", "bikes", "cycle"],
     "category": "object",
     "facts": ["it is an object", "it has two wheels", "it has pedals", "it has no engine",
               "you ride it", "it has a chain", "it has handlebars"]},
    {"id": "guitar", "name": "guitar", "aliases": ["guitars"], "category": "object",
     "facts": ["it is a musical instrument", "it has strings", "it is made of wood",
               "you play it with your fingers", "it has a neck", "it makes music",
               "it can be electric or acoustic"]},
    {"id": "umbrella", "name": "umbrella", "aliases": ["umbrellas", "brolly"], "category": "object",
     "facts": ["it is an object", "it keeps you dry", "you use it when it rains", "it can fold",
               "it has a handle", "you hold it above your head"]},
    {"id": "telescope", "name": "telescope", "aliases": ["telescopes"], "category": "object",
     "facts": ["it is an object", "it has lenses or mirrors", "it makes far things look closer",
               "you look through it", "it is used to see stars", "it is shaped like a tube"]},
    {"id": "pyramid", "name": "pyramid", "aliases": ["pyramids"], "category": "place",
     "facts": ["it is a place", "it is very old", "it is made of stone", "it has a pointed top",
               "it has triangle sides", "it is in egypt", "it was built for kings"]},
    {"id": "moon", "name": "moon", "aliases": ["the moon"], "category": "place",
     "facts": ["it is a place", "it is in the sky", "it goes around the earth",
               "you see it at night", "it has craters", "people have walked on it",
               "it changes shape each month"]},
]

BY_ID = {item["id"]: item for item in SECRETS}

class BadMove(Exception):
    pass

def pick_secret():
    return secrets.choice(SECRETS)["id"]


def clean_line(text:str):
    text = clean_text(text)
    if not 2 <= len(text) <= MAX_LINE:
        raise BadMove(f"Type between 2 and {MAX_LINE} characters.")
    return text

def normal(text:str):
    text = " ".join(re.findall(r"[a-z]+", text.lower()))
    return re.sub(r"^(a|an|the) ", "", text)

def is_correct(secret_id:str, guess:str):
    secret = BY_ID[secret_id]
    return normal(guess) in {normal(name) for name in [secret["name"], *secret["aliases"]]}

def mentions_secret(secret_id:str, text:str):
    secret = BY_ID[secret_id]
    lowered = text.lower()
    return any(re.search(rf"\b{re.escape(name.lower())}\b", lowered) for name in [secret["name"], *secret["aliases"]])

def fallback_hint(secret_id:str, n: int = 0):
    facts = BY_ID[secret_id]["facts"]
    return facts[3 + n % (len(facts) - 3)].capitalize() + "."


def helpers(secret_id: str) -> dict:
    """Beginner help for easy mode: the first letter, the length and every possible answer in the category."""
    secret = BY_ID[secret_id]
    name = secret["name"]
    return {"first_letter": name[0].upper(), "length": len(name.replace(" ", "")),
            "words": len(name.split()),
            "choices": sorted(s["name"] for s in SECRETS if s["category"] == secret["category"])}

