import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT /".env")


logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s : %(message)s")

def setting(name:str):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to {ROOT / '.env'}")
    return value
    
def openai_setting():
    return {"api_key": setting("OPENAI_API_KEY"), "model": setting("OPENAI_MODEL")}

def prices():
    try:
        return {"input": float(setting("OPENAI_PRICE_INPUT_PER_M")),
                "output": float(setting("OPENAI_PRICE_OUTPUT_PER_M"))}
    except (RuntimeError, ValueError):
        return None
    
def clean_text(text:str):
    return re.sub(r"\s+"," ", re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)).strip()