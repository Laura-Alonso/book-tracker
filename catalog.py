"""Book and author lookups against Open Library and Wikidata."""
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from functools import lru_cache

USER_AGENT = "BookTracker/0.1 (personal local app)"
SEARCH_FIELDS = "key,title,author_name,first_publish_year,number_of_pages_median,cover_i"
WRITER_WORDS = re.compile(
    r"writer|author|novelist|poet|playwright|essayist|journalist|historian|philosopher"
    r"|scientist|physicist|chemist|biologist|physician|mathematician|economist"
    r"|psychologist|anthropologist|sociologist",
    re.IGNORECASE,
)

# Wikidata items for the prizes, in "award received" (P166) claims.
NOBEL_PRIZES = frozenset((
    "Q7191",  # Nobel Prize
    "Q37922",  # Literature
    "Q38104",  # Physics
    "Q44585",  # Chemistry
    "Q80061",  # Physiology or Medicine
    "Q35637",  # Peace
    "Q47170",  # Economic Sciences
))


class CatalogError(RuntimeError):
    pass


def _get_json(url, params):
    request = urllib.request.Request(
        url + "?" + urllib.parse.urlencode(params),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except (urllib.error.URLError, socket.timeout, ValueError) as error:
        raise CatalogError(str(error))


def _isbn_in(query):
    digits = re.sub(r"[\s-]", "", query)
    return digits if re.fullmatch(r"\d{9}[\dXx]|\d{13}", digits) else None


def search_books(query):
    isbn = _isbn_in(query)
    payload = _get_json(
        "https://openlibrary.org/search.json",
        {"q": isbn or query, "limit": 10, "fields": SEARCH_FIELDS},
    )
    results = []
    for doc in payload.get("docs", []):
        authors = doc.get("author_name") or []
        year = doc.get("first_publish_year")
        cover = doc.get("cover_i")
        # Type and genre are never filled in from here: the user always chooses them.
        results.append({
            "title": doc.get("title"),
            # Only the first author, so the by-author chart groups cleanly.
            "author": authors[0] if authors else None,
            "pub_year": year if year and 0 <= year <= date.today().year + 1 else None,
            "pages": doc.get("number_of_pages_median"),
            "cover_url": "https://covers.openlibrary.org/b/id/{}-M.jpg".format(cover) if cover else None,
            "ol_key": doc.get("key"),
            # A work has many editions, so an ISBN is kept only if the user gave one.
            "isbn": isbn,
        })
    return results


def _current_citizenship(claims):
    """Pick the country from P27 claims, skipping ones that have ended."""
    usable = [c for c in claims if c.get("rank") != "deprecated"]
    preferred = [c for c in usable if c.get("rank") == "preferred"]
    current = [c for c in usable if "P582" not in c.get("qualifiers", {})]
    for group in (preferred, current, usable):
        for claim in reversed(group):
            value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            if value.get("id"):
                return value["id"]
    return None


def _has_nobel(claims):
    for claim in claims:
        value = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
        if claim.get("rank") != "deprecated" and value.get("id") in NOBEL_PRIZES:
            return True
    return False


WIKIDATA_API = "https://www.wikidata.org/w/api.php"


@lru_cache(maxsize=512)
def _country_label(entity):
    labels = _get_json(WIKIDATA_API, {
        "action": "wbgetentities", "ids": entity, "props": "labels",
        "languages": "en", "format": "json",
    })
    return labels["entities"][entity].get("labels", {}).get("en", {}).get("value")


@lru_cache(maxsize=512)
def author_details(name):
    """Return the author's country of citizenship and whether they won a Nobel.

    Both are None when the author can't be confidently found.
    """
    api = WIKIDATA_API
    found = _get_json(api, {
        "action": "wbsearchentities", "search": name, "language": "en",
        "type": "item", "limit": 7, "format": "json",
    })
    entity = next(
        (e["id"] for e in found.get("search", []) if WRITER_WORDS.search(e.get("description", ""))),
        None,
    )
    if entity is None:
        return {"country": None, "nobel": None}

    claims = _get_json(api, {
        "action": "wbgetentities", "ids": entity, "props": "claims", "format": "json",
    })["entities"][entity].get("claims", {})
    country = _current_citizenship(claims.get("P27", []))
    return {
        "country": _country_label(country) if country else None,
        "nobel": _has_nobel(claims.get("P166", [])),
    }
