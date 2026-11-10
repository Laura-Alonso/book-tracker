"""Countries and continents, from the same file the dashboard map draws."""
import json
import unicodedata
from functools import lru_cache
from pathlib import Path

WORLD_FILE = Path(__file__).resolve().parent / "static" / "world.json"


def name_key(name):
    """Must match nameKey in static/app.js and the map build script."""
    decomposed = unicodedata.normalize("NFKD", name)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


@lru_cache(maxsize=1)
def _continents():
    world = json.loads(WORLD_FILE.read_text(encoding="utf-8"))
    by_code = {feature["id"]: feature["continent"] for feature in world["features"]}
    found = {key: by_code[code] for key, code in world["aliases"].items()}
    found.update(world["off_map"])
    return found


def continent_of(country):
    """The continent for a country name in English or Spanish, or None if unknown."""
    if not isinstance(country, str) or not country.strip():
        return None
    return _continents().get(name_key(country))
