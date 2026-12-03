"""Every test runs offline: a temporary data folder, SQLite, and a stand-in for the OpenAI model.

The settings are set before `twenty` is imported, so a developer's .env (Postgres, real key, Gmail) is
never used here: python-dotenv does not override variables that are already set.
"""

import json
import os
import tempfile

DATA = tempfile.mkdtemp(prefix="twenty-tests-")
os.environ.update({
    "TWENTY_DATA_DIR": DATA, "DATABASE_URL": "", "OPENAI_API_KEY": "sk-test-not-real", "OPENAI_MODEL": "test-model",
    "GMAIL_ADDRESS": "", "GMAIL_APP_PASSWORD": "", "SMTP_HOST": "", "SMTP_USER": "", "SMTP_PASSWORD": "",
    "SHOW_RESET_LINK": "1", "FRONTEND_URL": "http://localhost:3000",
})

import itertools  # noqa: E402

import pytest  # noqa: E402

from twenty import llm  # noqa: E402


class FakeModel:
    """Answers like the real host: a JSON object with the fields asked for. Records every call."""

    def __init__(self):
        self.calls = []
        self.answer = "yes"

    def __call__(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        return json.dumps({"answer": self.answer, "hint": "It is something you have probably seen."})


@pytest.fixture(autouse=True)
def fake_model(monkeypatch):
    model = FakeModel()
    monkeypatch.setattr(llm, "ask", model)
    return model


_names = itertools.count()


@pytest.fixture
def new_player():
    """Register a fresh player; returns (token, user)."""
    from twenty import auth

    def make(password: str = "Secret#123"):
        n = next(_names)
        return auth.register(f"player{n}@example.com", f"player_{n}", password)
    return make
