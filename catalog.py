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
SEARCH_FIELDS = "key,title,author_name,first_publish_year,number_of_pages_median,subject,cover_i"
WRITER_WORDS = re.compile(
    r"writer|author|novelist|poet|playwright|essayist|journalist|historian|philosopher",
    re.IGNORECASE,
)

FICTION_GENRES = (
    ("Science fiction", ("science fiction", "dystopia")),
    ("Fantasy", ("fantasy",)),
    ("Horror", ("horror",)),
    ("Mystery & crime", ("detective", "mystery", "crime fiction", "murder")),
    ("Thriller", ("thriller", "suspense")),
    ("Romance", ("romance", "love stories")),
    ("Historical fiction", ("historical fiction", "fiction, historical")),
    ("Children & YA", ("juvenile", "children", "young adult")),
)
NONFICTION_GENRES = (
    ("Biography & memoir", ("biography", "autobiography", "memoir")),
    ("Poetry", ("poetry",)),
    ("Drama", ("drama", "plays")),
    ("Philosophy", ("philosophy",)),
    ("Psychology", ("psychology",)),
    ("Business", ("business", "economics", "management")),
    ("Self-help", ("self-help", "self help", "personal development")),
    ("Science", ("science", "physics", "biology", "astronomy", "mathematics")),
    ("History", ("history",)),
    ("Essays", ("essays",)),
)
COMMON_GENRES = sorted(
    {name for name, _ in FICTION_GENRES + NONFICTION_GENRES} | {"Fiction", "Non-fiction"}
)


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


def guess_genre(subjects):
    """Map Open Library's free-form subjects to one broad genre."""
    lowered = [s.lower() for s in subjects or []]

    def matches(words):
        return any(word in subject for subject in lowered for word in words)

    for name, words in FICTION_GENRES:
        if matches(words):
            return name
    if matches(("fiction", "novel")):
        return "Fiction"
    for name, words in NONFICTION_GENRES:
        if matches(words):
            return name
    return None


def guess_category(genre):
    """Poetry and drama don't fit either side, so they are left for the user."""
    if genre is None or genre in ("Poetry", "Drama"):
        return None
    fiction = {name for name, _ in FICTION_GENRES} | {"Fiction"}
    return "Fiction" if genre in fiction else "Non-fiction"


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
        genre = guess_genre(doc.get("subject"))
        results.append({
            "title": doc.get("title"),
            # Only the first author, so the by-author chart groups cleanly.
            "author": authors[0] if authors else None,
            "pub_year": year if year and 0 <= year <= date.today().year + 1 else None,
            "pages": doc.get("number_of_pages_median"),
            "genre": genre,
            "category": guess_category(genre),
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


WIKIDATA_API = "https://www.wikidata.org/w/api.php"


@lru_cache(maxsize=512)
def _country_label(entity):
    labels = _get_json(WIKIDATA_API, {
        "action": "wbgetentities", "ids": entity, "props": "labels",
        "languages": "en", "format": "json",
    })
    return labels["entities"][entity].get("labels", {}).get("en", {}).get("value")


@lru_cache(maxsize=512)
def author_country(name):
    """Return the author's country of citizenship, or None if not confidently found."""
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
        return None

    claims = _get_json(api, {
        "action": "wbgetentities", "ids": entity, "props": "claims", "format": "json",
    })["entities"][entity].get("claims", {}).get("P27", [])
    country = _current_citizenship(claims)
    return _country_label(country) if country else None
