import json
import re
from functools import lru_cache

import time

import openai
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, ValidationError

from twenty.meter import meter
from twenty.settings import openai_setting

class BadReply(RuntimeError):
    pass


class KeyProblem(RuntimeError):
    """OpenAI refused the key (missing, wrong, revoked, no credit, or no access to the model).
    The page shows the message and opens the Settings pop-up again."""


@lru_cache
def get_llm():
    try:
        options = openai_setting()
    except RuntimeError:
        raise KeyProblem("No OpenAI key yet. Add your key in Settings.") from None
    return ChatOpenAI(model=options["model"], api_key=options["api_key"], temperature=1, max_retries=1)


def reset() -> None:
    """Forget the cached client, so a key or model saved in Settings is used from the next question."""
    get_llm.cache_clear()


def key_problem(error: Exception) -> KeyProblem | None:
    """Turn an OpenAI error that the player must fix in Settings into a clear message (None for other errors)."""
    if isinstance(error, openai.AuthenticationError):
        return KeyProblem("OpenAI rejected your API key. Check it in Settings.")
    if isinstance(error, openai.PermissionDeniedError):
        return KeyProblem("Your OpenAI key has no access to this model. Check the key or model in Settings.")
    if isinstance(error, openai.NotFoundError):
        return KeyProblem("OpenAI does not know this model. Check the model name in Settings.")
    if isinstance(error, openai.RateLimitError) and "insufficient_quota" in str(error):
        return KeyProblem("Your OpenAI account has no credit left. Add credit or use another key in Settings.")
    return None


def ask(system: str, user: str) -> str:
    started = time.perf_counter()
    try:
        reply = get_llm().invoke([SystemMessage(system), HumanMessage(user)])
    except openai.OpenAIError as error:
        problem = key_problem(error)
        if problem:
            raise problem from None
        raise
    usage = getattr(reply, "usage_metadata", None) or {}
    meter.record(time.perf_counter() - started, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
    return str(reply.content).strip()

def ask_json(system: str, user: str, shape: type[BaseModel], tries: int = 2):
    rule = "\nReply with only a JSON object with the fields: " + ", ".join(shape.model_fields) + "."
    for _ in range(tries):
        found = re.search(r"\{.*\}", ask(system + rule, user), re.DOTALL)
        try:
            return shape.model_validate(json.loads(found.group(0)))
        except (AttributeError, json.JSONDecodeError, ValidationError):
            continue
    raise BadReply(f"No valid {shape.__name__} in the model's answer")
