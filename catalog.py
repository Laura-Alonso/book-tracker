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
        # Open Library is sometimes slow, so it gets some time before giving up.
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except (urllib.error.URLError, socket.timeout, ValueError) as error:
        raise CatalogError(str(error))
    # Wikidata can answer a throttled request with "OK" and an error inside. Treating
    # that as "nothing found" would hide the problem, so it counts as a failure.
    if isinstance(payload, dict) and "error" in payload:
        raise CatalogError(str(payload["error"])[:200])
    return payload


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


# What a Wikidata item is (P31). Book series count as a saga themselves. Films,
# shows and games often share a book's title but belong to their own series.
SERIES_TYPES = frozenset(("Q277759", "Q1667921", "Q7725310", "Q614101"))
NOT_BOOKS = frozenset((
    "Q11424", "Q24862", "Q202866", "Q506240", "Q229390",  # films
    "Q5398426", "Q21191270", "Q581714",  # television
    "Q7889", "Q7058673",  # video games
))


def _claim_ids(claims, prop):
    return [
        claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
        for claim in claims.get(prop, []) if claim.get("rank") != "deprecated"
    ]


def _saga_choice(hits, entities):
    """The saga named by the first written work or series among the search hits.

    Returns (saga item, number or None), or None. Films and games with the same
    title are skipped, because they belong to other series.
    """
    for hit in hits:
        claims = entities.get(hit, {}).get("claims", {})
        kinds = set(_claim_ids(claims, "P31"))
        if kinds & SERIES_TYPES:
            return hit, None
        if kinds & NOT_BOOKS:
            continue
        for claim in claims.get("P179", []):
            saga = claim.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
            if claim.get("rank") == "deprecated" or not saga:
                continue
            numbers = [q.get("datavalue", {}).get("value") for q in claim.get("qualifiers", {}).get("P1545", [])]
            return saga, numbers[0] if numbers else None
    return None


def _saga_number(text):
    """Wikidata's place in a series as a whole number, rounded down (0.5 becomes 0)."""
    try:
        number = float(str(text).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return int(number) if 0 <= number <= 1000 else None


SPARQL_URL = "https://query.wikidata.org/sparql"
SERIES_WORDS = re.compile(r"\b(serie|series|saga|trilog)", re.IGNORECASE)
# Editions repeat a work, so only the works themselves are listed.
NOT_SAGA_BOOKS = NOT_BOOKS | {"Q3331189"}


def _series_choice(hits, entities):
    """The first hit that is a series, by its type, or failing that by its description."""
    for hit in hits:
        if set(_claim_ids(entities.get(hit, {}).get("claims", {}), "P31")) & SERIES_TYPES:
            return hit
    for hit in hits:
        entity = entities.get(hit, {})
        text = " ".join(d.get("value", "") for d in entity.get("descriptions", {}).values())
        kinds = set(_claim_ids(entity.get("claims", {}), "P31"))
        if SERIES_WORDS.search(text) and not kinds & NOT_BOOKS:
            return hit
    return None


def _find_series(name):
    for language in ("es", "en"):
        found = _get_json(WIKIDATA_API, {
            "action": "wbsearchentities", "search": name, "language": language,
            "uselang": language, "type": "item", "limit": 5, "format": "json",
        })
        hits = [hit["id"] for hit in found.get("search", [])]
        if not hits:
            continue
        entities = _get_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(hits), "props": "claims|descriptions",
            "languages": "es|en", "format": "json",
        })["entities"]
        series = _series_choice(hits, entities)
        if series:
            return series
    return None


def _members_query(series):
    if not re.fullmatch(r"Q\d+", series):
        raise CatalogError("Unexpected Wikidata item")
    skip = " ".join("wd:" + kind for kind in sorted(NOT_SAGA_BOOKS))
    # Books that say they are part of the series, and parts the series lists itself.
    return """SELECT ?item ?ordinal ?es ?en ?date WHERE {{
  {{ ?item p:P179 ?statement . ?statement ps:P179 wd:{series} .
     OPTIONAL {{ ?statement pq:P1545 ?ordinal }} }}
  UNION
  {{ wd:{series} p:P527 ?statement . ?statement ps:P527 ?item .
     OPTIONAL {{ ?statement pq:P1545 ?ordinal }} }}
  OPTIONAL {{ ?item rdfs:label ?es . FILTER(LANG(?es) = "es") }}
  OPTIONAL {{ ?item rdfs:label ?en . FILTER(LANG(?en) = "en") }}
  OPTIONAL {{ ?item wdt:P577 ?date }}
  FILTER NOT EXISTS {{ ?item wdt:P31 ?kind . VALUES ?kind {{ {skip} }} }}
}}""".format(series=series, skip=skip)


def _saga_members(bindings):
    """One entry per book, with its Spanish title if Wikidata has one, in saga order."""
    found = {}
    for row in bindings:
        item = row["item"]["value"].rsplit("/", 1)[-1]
        title = (row.get("es") or row.get("en") or {}).get("value")
        if not title:
            continue
        year = row.get("date", {}).get("value", "")[:4]
        year = int(year) if year.isdigit() else None
        number = _saga_number(row.get("ordinal", {}).get("value"))
        known = found.setdefault(item, {"title": title, "number": number, "year": year})
        if known["number"] is None:
            known["number"] = number
        if year and (known["year"] is None or year < known["year"]):
            known["year"] = year
    books = list(found.values())
    books.sort(key=lambda book: (book["number"] is None, book["number"] or 0, book["year"] or 9999, book["title"].lower()))
    return books


def saga_books(name):
    """Every book Wikidata lists for a saga. found is False when the saga isn't there."""
    series = _find_series(name)
    if series is None:
        return {"found": False, "books": []}
    data = _get_json(SPARQL_URL, {"query": _members_query(series), "format": "json"})
    return {"found": True, "books": _saga_members(data.get("results", {}).get("bindings", []))}


@lru_cache(maxsize=256)
def saga_of(title):
    """The saga a book belongs to and its number in it, from Wikidata. Both None if unknown."""
    for language in ("es", "en"):
        found = _get_json(WIKIDATA_API, {
            "action": "wbsearchentities", "search": title, "language": language,
            "uselang": language, "type": "item", "limit": 5, "format": "json",
        })
        hits = [hit["id"] for hit in found.get("search", [])]
        if not hits:
            continue
        entities = _get_json(WIKIDATA_API, {
            "action": "wbgetentities", "ids": "|".join(hits), "props": "claims|labels",
            "languages": "es|en", "format": "json",
        })["entities"]
        choice = _saga_choice(hits, entities)
        if choice is None:
            continue
        saga, number = choice
        labels = entities.get(saga, {}).get("labels")
        if labels is None:
            labels = _get_json(WIKIDATA_API, {
                "action": "wbgetentities", "ids": saga, "props": "labels", "languages": "es|en", "format": "json",
            })["entities"][saga].get("labels", {})
        name = (labels.get("es") or labels.get("en") or {}).get("value")
        if name:
            return {"saga": name, "number": _saga_number(number)}
    return {"saga": None, "number": None}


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
