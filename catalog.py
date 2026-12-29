"""Book and author lookups against Open Library, Google Books, Spain's ISBN agency and Wikidata."""
import html
import http.cookiejar
import json
import re
import socket
import threading
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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


def _year(value):
    year = int(value) if isinstance(value, int) or (isinstance(value, str) and value.isdigit()) else None
    return year if year and 0 <= year <= date.today().year else None


# Two-letter codes for the search language set in Settings.
LANGUAGE_CODES = {"Spanish": "es", "Portuguese": "pt", "English": "en"}
RESULTS_PER_SOURCE = 10


def _open_library(query, isbn, language):
    params = {"q": isbn or query, "limit": RESULTS_PER_SOURCE, "fields": SEARCH_FIELDS}
    if language in LANGUAGE_CODES:
        # Prefers the titles of editions in that language.
        params["lang"] = LANGUAGE_CODES[language]
    payload = _get_json("https://openlibrary.org/search.json", params)
    results = []
    for doc in payload.get("docs", []):
        authors = doc.get("author_name") or []
        cover = doc.get("cover_i")
        # Type and genre are never filled in from here: the user always chooses them.
        results.append({
            "title": doc.get("title"),
            # Only the first author, so the by-author chart groups cleanly.
            "author": authors[0] if authors else None,
            "pub_year": _year(doc.get("first_publish_year")),
            "pages": doc.get("number_of_pages_median"),
            "cover_url": "https://covers.openlibrary.org/b/id/{}-M.jpg".format(cover) if cover else None,
            "ol_key": doc.get("key"),
            # A work has many editions, so an ISBN is kept only if the user gave one.
            "isbn": isbn,
            "source": "Open Library",
        })
    return results


# --- Google Books, with the reader's own key ------------------------------------

GOOGLE_BOOKS_URL = "https://www.googleapis.com/books/v1/volumes"
GOOGLE_FIELDS = "items(volumeInfo(title,subtitle,authors,publisher,publishedDate,pageCount,imageLinks/thumbnail,industryIdentifiers,language))"
LANGUAGE_NAMES = {code: name for name, code in LANGUAGE_CODES.items()}


class KeyRejected(CatalogError):
    """Google refused the key: wrong, restricted to another API, or out of quota."""


def _google_books(query, isbn, language, key):
    params = {"q": "isbn:" + isbn if isbn else query, "maxResults": RESULTS_PER_SOURCE,
              "printType": "books", "fields": GOOGLE_FIELDS, "key": key}
    if language in LANGUAGE_CODES and not isbn:
        params["langRestrict"] = LANGUAGE_CODES[language]
    try:
        payload = _get_json(GOOGLE_BOOKS_URL, params)
    except CatalogError as error:
        # The message never includes the request, so the key can't leak into it.
        if re.search(r"HTTP Error (400|403|429)", str(error)):
            raise KeyRejected("Google Books refused the key")
        raise
    results = []
    for item in payload.get("items", []):
        info = item.get("volumeInfo", {})
        codes = {code.get("type"): code.get("identifier") for code in info.get("industryIdentifiers", [])}
        cover = info.get("imageLinks", {}).get("thumbnail")
        authors = info.get("authors") or []
        results.append({
            "title": info.get("title"),
            "author": authors[0] if authors else None,
            "pub_year": _year((info.get("publishedDate") or "")[:4]),
            "pages": info.get("pageCount") or None,
            "cover_url": cover.replace("http://", "https://", 1) if cover else None,
            "ol_key": None,
            "isbn": codes.get("ISBN_13") or codes.get("ISBN_10") or isbn,
            "publisher": info.get("publisher"),
            "language": LANGUAGE_NAMES.get(info.get("language")),
            "source": "Google Books",
        })
    return results


# --- Spain's ISBN agency ---------------------------------------------------------
#
# The official list of books published in Spain. It has no API, so this reads the
# public search page. Searches need a session cookie, kept here and renewed when
# the site lets it expire. If the page changes, these lookups stop finding
# anything, but the other catalogs keep working.

SPAIN_BASE = "https://www.cultura.gob.es/webISBN/"
SPAIN_START = SPAIN_BASE + "tituloSimpleFilter.do?cache=init&prev_layout=busquedaisbn&layout=busquedaisbn&language=es"
SPAIN_SEARCH = SPAIN_BASE + "tituloSimpleDispatch.do"
SPAIN_DETAIL = SPAIN_BASE + "tituloDetalle.do"
SPAIN_LANGUAGES = {"castellano": "Spanish", "espanol": "Spanish", "portugues": "Portuguese", "ingles": "English"}
_spain_lock = threading.Lock()
_spain_opener = None


def _plain(text):
    """Visible text from a bit of the page: no tags, entities decoded, spaces collapsed."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def _folded(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def _spain_fetch(opener, url, data=None):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(request, timeout=20) as response:
            return response.geturl(), response.read().decode("latin-1")
    except (urllib.error.URLError, socket.timeout) as error:
        raise CatalogError(str(error))


def _spain_page(url, data=None):
    """A page that needs the session, starting a new session once if it has expired."""
    global _spain_opener
    with _spain_lock:
        for attempt in range(2):
            if _spain_opener is None:
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                _spain_fetch(opener, SPAIN_START)
                _spain_opener = opener
            final_url, text = _spain_fetch(_spain_opener, url, data)
            # Without a valid session the site redirects to its error page.
            if "/errores/" not in final_url:
                return text
            _spain_opener = None
    raise CatalogError("Spain's ISBN agency didn't accept the search")


def _spain_author(text):
    """'Surname, Name (1917- )' becomes 'Name Surname'."""
    name = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()
    if name.count(",") == 1:
        surname, given = (part.strip() for part in name.split(","))
        name = "{} {}".format(given, surname) if given else surname
    return name or None


# Libraries file "La ventana" as "Ventana, la". The article goes back in front.
TRAILING_ARTICLE = re.compile(r"^(.+), (el|la|los|las|lo|un|una|unos|unas|the|o|os|as)$", re.IGNORECASE)


def _spain_title(text):
    found = TRAILING_ARTICLE.match(text)
    if found:
        text = "{} {}{}".format(found.group(2).capitalize(), found.group(1)[:1].lower(), found.group(1)[1:])
    return text or None


def parse_spain_results(page):
    results = []
    for block in page.split('class="isbnResultado"')[1:]:
        sid = re.search(r"sidTitul=(\d+)", block)
        isbn = re.search(r"ISBN 13:\s*<a[^>]*>([\d-]+)</a>", block)
        title = re.search(r"T\xedtulo:.*?<a[^>]*>(.*?)</a>(.*?)</strong>", block, re.S)
        if not (sid and title):
            continue
        year = re.search(r"\((\d{4})\)", title.group(2))
        author = re.search(r"Autor/es:.*?<strong>(.*?)</strong>", block, re.S)
        publisher = re.search(r"Editorial/es:.*?<a[^>]*>(.*?)</a>", block, re.S)
        results.append({
            "title": _spain_title(_plain(title.group(1))),
            "publisher": _plain(publisher.group(1)) or None if publisher else None,
            "author": _spain_author(_plain(author.group(1))) if author else None,
            "pub_year": _year(year.group(1)) if year else None,
            "pages": None,
            "cover_url": None,
            "ol_key": None,
            "isbn": isbn.group(1).replace("-", "") if isbn else None,
            "source": "ISBN Spain",
            # Pages and language are only on each book's own page, read when it's picked.
            "spain_id": sid.group(1),
        })
    return results


def parse_spain_details(page):
    text = _plain(page)
    pages = re.search(r"Descripci\xf3n:\s*(\d+)\s*p\b", text)
    language = re.search(r"Lengua de publicaci\xf3n:\s*(\w+)", text)
    return {
        "pages": int(pages.group(1)) if pages and 0 < int(pages.group(1)) < 100000 else None,
        "language": SPAIN_LANGUAGES.get(_folded(language.group(1))) if language else None,
    }


def _spain_isbn(query, isbn):
    form = {
        "params.forzaQuery": "N", "params.cdispo": "A", "params.cisbnExt": isbn or "",
        "params.liConceptosExt[0].texto": "" if isbn else query, "params.orderByFormId": "1",
        "action": "Buscar", "language": "es", "prev_layout": "busquedaisbn", "layout": "busquedaisbn",
    }
    page = _spain_page(SPAIN_SEARCH, urllib.parse.urlencode(form, encoding="latin-1", errors="ignore").encode("ascii"))
    return best_matches(parse_spain_results(page), query)[:RESULTS_PER_SOURCE]


def _words(text):
    return re.findall(r"\w+", _folded(text or ""))


def best_matches(results, query):
    """The agency lists matches by title, A to Z, so the best ones come first here instead.

    A result ranks higher the more of the searched words its title has, then
    its author, with whole-title matches first. Ties keep the agency's order.
    """
    wanted = set(_words(query))
    if not wanted:
        return results

    def score(result):
        title = _words(result["title"])
        author = set(_words(result["author"]))
        in_title = len(wanted & set(title))
        in_author = len(wanted & author)
        exact = set(title) <= wanted
        return (-(in_title + in_author), -exact, -in_title, len(title))

    return sorted(results, key=score)


def spain_details(spain_id):
    if not re.fullmatch(r"\d{1,12}", spain_id or ""):
        raise CatalogError("Unexpected book id")
    query = urllib.parse.urlencode({
        "sidTitul": spain_id, "action": "busquedaInicial", "noValidating": "true",
        "POS": "0", "MAX": "50", "TOTAL": "0", "layout": "busquedaisbn", "language": "es", "prev_layout": "busquedaisbn",
    })
    return parse_spain_details(_spain_page(SPAIN_DETAIL + "?" + query))


# --- Synopses ---------------------------------------------------------------------

SYNOPSIS_LIMIT = 2000


def plain_synopsis(text):
    """A catalog's description as plain text: no HTML, no Markdown marks, no trailing notes."""
    text = re.sub(r"(?i)<br\s*/?>|</p>", "\n", text or "")
    # Tags go before entities are decoded, so an escaped "&lt;" in the text stays.
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    # Open Library adds notes after a line of dashes, and Markdown links and marks.
    text = re.split(r"\n\s*-{4,}", text)[0]
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[\d+\]:\s*\S+", "", text)
    # Only paired emphasis marks go, so a lone asterisk in the text stays.
    text = re.sub(r"(\*\*|__)(\S.*?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(\S[^*\n]*?)\*(?![\w*])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > SYNOPSIS_LIMIT:
        text = text[:SYNOPSIS_LIMIT].rsplit(" ", 1)[0] + "…"
    return text or None


def _main_title(title):
    """A title without its subtitle: what comes before a colon, bracket or dash."""
    return re.split(r"\s*[:(\[–—]|\s-\s|\.\s", title or "", maxsplit=1)[0]


def same_title(wanted, found):
    """Whether a catalog's title is the book's, allowing a subtitle on either side.

    Only the words of the title, so "It" doesn't match "It Ends with Us".
    """
    wanted_words, found_words = _words(wanted), _words(found)
    if not wanted_words or not found_words:
        return False
    return (wanted_words == found_words
            or _words(_main_title(found)) == wanted_words
            or _words(_main_title(wanted)) == found_words)


def same_author(wanted, authors):
    """Whether one of a catalog's authors shares a name with the book's. Unknown counts as yes."""
    wanted_words = set(_words(wanted))
    if not wanted_words or not authors:
        return True
    return any(wanted_words & set(_words(name)) for name in authors)


def _open_library_synopsis(title, author, ol_key):
    if not (ol_key and re.fullmatch(r"/works/OL\d+W", ol_key)):
        found = _get_json("https://openlibrary.org/search.json",
                          {"q": " ".join(filter(None, [title, author])), "limit": 5, "fields": "key,title,author_name"})
        # Only a result with the same title and author counts, so another book's synopsis never slips in.
        docs = [doc for doc in found.get("docs", [])
                if same_title(title, doc.get("title")) and same_author(author, doc.get("author_name"))]
        ol_key = docs[0].get("key") if docs else None
        if not (ol_key and re.fullmatch(r"/works/OL\d+W", ol_key)):
            return None
    work = _get_json("https://openlibrary.org" + ol_key + ".json", {})
    description = work.get("description")
    if isinstance(description, dict):
        description = description.get("value")
    return plain_synopsis(description)


def _google_synopsis(title, author, language, key):
    query = 'intitle:"{}"'.format(title.replace('"', ""))
    if author:
        query += ' inauthor:"{}"'.format(author.replace('"', ""))
    params = {"q": query, "maxResults": 5, "printType": "books",
              "fields": "items(volumeInfo(title,authors,description))", "key": key}
    if language in LANGUAGE_CODES:
        params["langRestrict"] = LANGUAGE_CODES[language]
    try:
        payload = _get_json(GOOGLE_BOOKS_URL, params)
    except CatalogError as error:
        if re.search(r"HTTP Error (400|403|429)", str(error)):
            raise KeyRejected("Google Books refused the key")
        raise
    for item in payload.get("items", []):
        info = item.get("volumeInfo", {})
        if not (same_title(title, info.get("title")) and same_author(author, info.get("authors"))):
            continue
        text = plain_synopsis(info.get("description"))
        if text:
            return text
    return None


def book_synopsis(title, author=None, ol_key=None, settings=None):
    """A short description of a book, from Google Books when there is a key, else Open Library.

    Returns the text, where it came from and a note for the reader (a refused
    key, say), with None for the first two when nobody has one.
    """
    settings = settings or {}
    tries = []
    if settings.get("google_books_key"):
        tries.append(("Google Books", lambda: _google_synopsis(title, author, settings.get("search_language") or "", settings["google_books_key"])))
    tries.append(("Open Library", lambda: _open_library_synopsis(title, author, ol_key)))
    failures, note = 0, None
    for source, fetch in tries:
        try:
            text = fetch()
        except KeyRejected:
            failures += 1
            note = "Google Books refused your key. Check it in Settings."
            continue
        except CatalogError:
            failures += 1
            continue
        if text:
            return {"synopsis": text, "source": source, "note": note}
    if failures == len(tries):
        raise CatalogError("No catalog could be reached")
    return {"synopsis": None, "source": None, "note": note}


# --- Free copies --------------------------------------------------------------------

FREE_FIELDS = "key,title,author_name,ebook_access,id_project_gutenberg,id_standard_ebooks"


def free_copies(titles, author, ol_key=None):
    """Links to this very book where it can be read free and legally. Often none.

    Open Library knows its own copies and those of two libraries of classics.
    """
    queries = [{"q": "key:" + ol_key}] if ol_key and re.fullmatch(r"/works/OL\d+W", ol_key) else []
    queries += [{"title": title, "author": author} if author else {"title": title}
                for title in dict.fromkeys(filter(None, titles))]
    for query in queries:
        found = _get_json("https://openlibrary.org/search.json", dict(query, limit=5, fields=FREE_FIELDS))
        links = {}
        for doc in found.get("docs", []):
            if "q" not in query and not (any(same_title(title, doc.get("title")) for title in titles if title)
                                         and same_author(author, doc.get("author_name"))):
                continue
            for number in doc.get("id_project_gutenberg") or []:
                if re.fullmatch(r"\d+", str(number)):
                    links.setdefault("Project Gutenberg", "https://www.gutenberg.org/ebooks/{}".format(number))
            for path in doc.get("id_standard_ebooks") or []:
                if re.fullmatch(r"[a-z0-9_-]+(/[a-z0-9_-]+)+", str(path)):
                    links.setdefault("Standard Ebooks", "https://standardebooks.org/ebooks/{}".format(path))
            if doc.get("ebook_access") in ("public", "borrowable") and re.fullmatch(r"/works/OL\d+W", doc.get("key") or ""):
                links.setdefault("Open Library", "https://openlibrary.org" + doc["key"])
        if links:
            return [{"name": name, "url": url} for name, url in links.items()]
    return []


# --- Searching every catalog at once ------------------------------------------------

def _result_key(result):
    return (_folded(result.get("title") or ""), _folded(result.get("author") or ""))


def _same_edition(known, result):
    """Editions from one catalog stay apart. Across catalogs, a match unless ISBN or year differ."""
    if known["source"] == result["source"]:
        return False
    for field in ("isbn", "pub_year"):
        if known.get(field) and result.get(field) and known[field] != result[field]:
            return False
    return True


def sources_for(settings):
    """The catalogs a search asks, in the order their results are shown.

    The search language narrows them: Spain's ISBN agency only lists books
    published in Spain, so it is asked only for Spanish or any language.
    """
    language = settings.get("search_language") or ""
    sources = ["open_library"]
    if settings.get("google_books_key"):
        sources.append("google_books")
    if settings.get("spain_isbn") and language in ("", "Spanish"):
        sources.append("spain_isbn")
    if language == "Spanish":
        sources.reverse()
    return sources


SOURCE_NAMES = {"open_library": "Open Library", "google_books": "Google Books", "spain_isbn": "Spain's ISBN agency"}


def search_books(query, settings=None):
    """Results from every catalog in use, with a note for each one that failed.

    Only fails as a whole when no catalog could be reached.
    """
    settings = settings or {}
    isbn = _isbn_in(query)
    language = settings.get("search_language") or ""
    calls = {
        "open_library": lambda: _open_library(query, isbn, language),
        "google_books": lambda: _google_books(query, isbn, language, settings.get("google_books_key")),
        "spain_isbn": lambda: _spain_isbn(query, isbn),
    }
    sources = sources_for(settings)
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        futures = {source: pool.submit(calls[source]) for source in sources}
    results, seen, notes, failed = [], {}, [], 0
    for source in sources:
        try:
            found = futures[source].result()
        except KeyRejected:
            failed += 1
            notes.append("Google Books refused your key. Check it in Settings.")
            continue
        except CatalogError:
            failed += 1
            notes.append("{} couldn't be reached.".format(SOURCE_NAMES[source]))
            continue
        for result in found:
            if not result.get("title"):
                continue
            twin = next((known for known in seen.get(_result_key(result), []) if _same_edition(known, result)), None)
            if twin is None:
                seen.setdefault(_result_key(result), []).append(result)
                results.append(result)
                continue
            # The same book from another catalog fills in what the first one lacked.
            for field, value in result.items():
                if twin.get(field) is None and value is not None:
                    twin[field] = value
    if failed == len(sources):
        raise CatalogError("No catalog could be reached")
    return {"results": results, "notes": notes}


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


NOBEL_PRIZES_URL = "https://api.nobelprize.org/2.1/nobelPrizes"


def nobel_literature():
    """Every Nobel laureate in Literature, oldest first, from the Nobel Prize's own API.

    Years without a prize are left out. A shared prize gives one entry per laureate.
    """
    payload = _get_json(NOBEL_PRIZES_URL, {"nobelPrizeCategory": "lit", "limit": 300, "sort": "asc"})
    laureates = []
    for prize in payload.get("nobelPrizes", []):
        year = _year(prize.get("awardYear"))
        if year is None:
            continue
        for person in sorted(prize.get("laureates", []), key=lambda item: str(item.get("sortOrder", ""))):
            name = (person.get("knownName") or {}).get("en")
            if not name:
                continue
            laureates.append({
                "id": str(person.get("id", "")),
                "year": year,
                "name": name,
                "full_name": (person.get("fullName") or {}).get("en") or name,
            })
    if not laureates:
        raise CatalogError("The Nobel Prize list came back empty")
    return laureates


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
