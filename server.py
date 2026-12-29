#!/usr/bin/env python3
"""Book Tracker local server. Run with: python3 server.py [--port 8000]"""
import argparse
import json
import os
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import catalog
import kobo
import recommend
import store

ROOT = Path(__file__).resolve().parent
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/i18n.js": ("i18n.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/world.json": ("world.json", "application/json; charset=utf-8"),
}
MAX_BODY = 1024 * 1024
FILTERS = ("status", "year", "category", "genre", "country")


class BadRequest(ValueError):
    pass


def _filters(query):
    return {name: query[name] for name in FILTERS if query.get(name)}


def _search(conn, query):
    text = query.get("q", "").strip()
    if not text:
        raise BadRequest("Type a title, author or ISBN to search")
    # The key is read here and used only for the request to Google.
    return catalog.search_books(text, store.catalog_settings(conn))


def _synopsis(conn, query):
    title = query.get("title", "").strip()
    if not title:
        raise BadRequest("A title is required")
    return catalog.book_synopsis(title, query.get("author", "").strip() or None,
                                 query.get("ol_key", "").strip() or None, store.catalog_settings(conn))


def _free_copies(conn, query):
    """Kept for 30 days, so opening a page again doesn't ask Open Library again."""
    titles = [query.get(name, "").strip() for name in ("title", "original_title")]
    author = query.get("author", "").strip()
    if not titles[0]:
        raise BadRequest("A title is required")
    key = "free:" + store.title_key("|".join(titles + [author]))
    saved = store.reference_list(conn, key)
    if saved and not saved["stale"]:
        return saved["items"]
    links = catalog.free_copies(titles, author, query.get("ol_key", "").strip() or None)
    return store.save_reference_list(conn, key, links)["items"]


def _spain_details(conn, query):
    return catalog.spain_details(query.get("id", "").strip())


def _author(conn, query):
    name = query.get("author", "").strip()
    if not name:
        raise BadRequest("An author name is required")
    # Wikidata rate-limits quickly, so authors already in the library skip it.
    known = store.known_author(conn, name)
    if None not in known.values():
        return known
    found = catalog.author_details(name)
    return {key: found[key] if known[key] is None else known[key] for key in known}


def _saga(conn, query):
    title = query.get("title", "").strip()
    if not title:
        raise BadRequest("A title is required")
    return catalog.saga_of(title)


def _saga_catalog(conn, query):
    name = query.get("name", "").strip()
    if not name:
        raise BadRequest("A saga name is required")
    saved = store.saga_catalog(conn, name)
    if saved and not saved["stale"] and query.get("refresh") != "1":
        return dict(saved, cached=True)
    try:
        found = catalog.saga_books(name)
    except catalog.CatalogError:
        # An old list is better than none when Wikidata can't be reached.
        if saved:
            return dict(saved, cached=True)
        raise
    return dict(store.save_saga_catalog(conn, name, found), cached=False)


def _nobel_challenge(conn, query):
    """The laureates for the Nobel challenge, kept for 30 days. A saved list beats none."""
    saved = store.reference_list(conn, "nobel_literature")
    if saved and not saved["stale"] and query.get("refresh") != "1":
        return dict(saved, cached=True)
    try:
        laureates = catalog.nobel_literature()
    except catalog.CatalogError:
        if saved:
            return dict(saved, cached=True)
        raise
    return dict(store.save_reference_list(conn, "nobel_literature", laureates), cached=False)


# One request to Claude at a time, so a second tab or click doesn't spend the plan twice.
_recommending = threading.Lock()


def _recommendations(conn, query=None):
    return {
        "suggestions": store.suggestions(conn, "new"),
        "dismissed": store.suggestions(conn, "dismissed"),
        "taste": store.taste(conn),
        "available": recommend.claude_path() is not None,
    }


def _settings(settings):
    return dict(settings, claude_installed=recommend.claude_path() is not None)


def _recommend(conn, body):
    if not store.suggestions_on(conn):
        raise BadRequest("Suggestions are turned off. You can turn them on in Settings.")
    request = recommend.clean_request(body)
    if not _recommending.acquire(blocking=False):
        raise BadRequest("Already looking for books. Wait for that answer.")
    try:
        found = recommend.recommend(store.list_books(conn), store.suggestions(conn, "dismissed"),
                                    store.taste(conn), store.catalog_settings(conn), request)
        store.save_suggestions(conn, found)
    finally:
        _recommending.release()
    return _recommendations(conn)


def _kobo_preview(conn, query):
    try:
        return store.kobo_preview(conn, kobo.read_books())
    except kobo.KoboError as error:
        raise BadRequest(str(error))


def _compare_years(conn, query):
    years = [query.get("a", ""), query.get("b", "")]
    return store.compare_years(conn, query.get("dimension"), query.get("metric"), years, _filters(query))


def _compare_values(conn, query):
    values = [query.get("a", ""), query.get("b", "")]
    return store.compare_values(conn, query.get("dimension"), values, _filters(query))


def _stats(conn, query):
    return store.stats(conn, query.get("dimension"), query.get("metric"), _filters(query))


def _delete_book(conn, match):
    store.delete_book(conn, int(match.group(1)))
    return {"ok": True}


def _delete_widget(conn, match):
    store.delete_widget(conn, int(match.group(1)))
    return {"ok": True}


def _reorder(conn, body):
    store.reorder_widgets(conn, body.get("ids") if isinstance(body, dict) else None)
    return {"ok": True}


GET_ROUTES = {
    "/api/books": lambda conn, query: store.list_books(conn),
    "/api/widgets": lambda conn, query: store.list_widgets(conn),
    "/api/meta": lambda conn, query: store.meta(conn),
    "/api/stats": _stats,
    "/api/compare/years": _compare_years,
    "/api/compare/values": _compare_values,
    "/api/calendar": lambda conn, query: store.reading_calendar(conn, query.get("year", ""), _filters(query)),
    "/api/summary": lambda conn, query: store.summary(conn, _filters(query)),
    "/api/groups": lambda conn, query: store.book_groups(conn, query.get("dimension"), _filters(query)),
    "/api/people": lambda conn, query: store.people(conn, _filters(query)),
    "/api/lookup/search": _search,
    "/api/lookup/spain": _spain_details,
    "/api/lookup/synopsis": _synopsis,
    "/api/lookup/free": _free_copies,
    "/api/settings": lambda conn, query: _settings(store.get_settings(conn)),
    "/api/lookup/author": _author,
    "/api/lookup/saga": _saga,
    "/api/sagas/catalog": _saga_catalog,
    "/api/challenges/nobel": _nobel_challenge,
    "/api/kobo/preview": _kobo_preview,
    "/api/recommendations": _recommendations,
}
POST_ROUTES = {
    "/api/books": store.create_book,
    # One request for the whole selection, so it succeeds or fails as one.
    "/api/books/batch/status": store.set_status_of_books,
    "/api/books/batch/delete": store.delete_books,
    "/api/kobo/apply": store.kobo_apply,
    "/api/widgets": store.create_widget,
    "/api/recommendations": _recommend,
    "/api/recommendations/keep": store.keep_suggestion,
    "/api/recommendations/dismiss": store.dismiss_suggestion,
    "/api/recommendations/restore": store.restore_suggestion,
}
BOOK_PATH = re.compile(r"^/api/books/(\d+)$")
WIDGET_PATH = re.compile(r"^/api/widgets/(\d+)$")


class Handler(BaseHTTPRequestHandler):
    db_path = None

    def log_message(self, *args):
        pass

    def _send(self, status, body, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, value):
        self._send(status, json.dumps(value).encode("utf-8"))

    def _host_allowed(self):
        """Refuse other sites reaching this server through a rebound DNS name."""
        port = self.server.server_address[1]
        return self.headers.get("Host") in ("127.0.0.1:{}".format(port), "localhost:{}".format(port))

    def _body(self):
        # Requiring JSON forces a CORS preflight, which this server never approves.
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            raise BadRequest("Expected a JSON request")
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise BadRequest("Request too large")
        try:
            return json.loads(self.rfile.read(length) or b"null")
        except ValueError:
            raise BadRequest("Invalid JSON")

    def _dispatch(self, handler):
        if not self._host_allowed():
            self._json(403, {"error": "Forbidden host"})
            return
        conn = store.connect(self.db_path)
        try:
            handler(conn)
        except store.BatchError as error:
            self._json(400, {"error": str(error), "problems": error.problems})
        except (store.ValidationError, BadRequest) as error:
            self._json(400, {"error": str(error)})
        except store.NotFound as error:
            self._json(404, {"error": str(error)})
        except recommend.RecommendError as error:
            self._json(502, {"error": str(error)})
        except catalog.CatalogError:
            self._json(502, {"error": "The online catalog could not be reached"})
        except Exception:
            traceback.print_exc()
            self._json(500, {"error": "Something went wrong on the server"})
        finally:
            conn.close()

    def _handle_get(self, conn):
        url = urlsplit(self.path)
        if url.path in STATIC_FILES:
            name, content_type = STATIC_FILES[url.path]
            self._send(200, (ROOT / "static" / name).read_bytes(), content_type)
            return
        route = GET_ROUTES.get(url.path)
        if route is None:
            raise store.NotFound("Not found")
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        self._json(200, route(conn, query))

    def _handle_post(self, conn):
        path = urlsplit(self.path).path
        route = POST_ROUTES.get(path)
        if route is None:
            raise store.NotFound("Not found")
        # Batch actions change existing books rather than create anything.
        created = not path.startswith("/api/books/batch/")
        self._json(201 if created else 200, route(conn, self._body()))

    def _handle_put(self, conn):
        path = urlsplit(self.path).path
        if path == "/api/settings":
            self._json(200, _settings(store.update_settings(conn, self._body())))
            return
        if path == "/api/recommendations/taste":
            self._json(200, store.set_taste(conn, self._body()))
            return
        if path == "/api/widgets/order":
            self._json(200, _reorder(conn, self._body()))
            return
        match = BOOK_PATH.match(path)
        if match:
            self._json(200, store.update_book(conn, int(match.group(1)), self._body()))
            return
        match = WIDGET_PATH.match(path)
        if match:
            self._json(200, store.update_widget(conn, int(match.group(1)), self._body()))
            return
        raise store.NotFound("Not found")

    def _handle_delete(self, conn):
        path = urlsplit(self.path).path
        match = BOOK_PATH.match(path)
        if match:
            self._json(200, _delete_book(conn, match))
            return
        match = WIDGET_PATH.match(path)
        if match:
            self._json(200, _delete_widget(conn, match))
            return
        raise store.NotFound("Not found")

    def do_GET(self):
        self._dispatch(self._handle_get)

    def do_POST(self):
        self._dispatch(self._handle_post)

    def do_PUT(self):
        self._dispatch(self._handle_put)

    def do_DELETE(self):
        self._dispatch(self._handle_delete)


class Server(ThreadingHTTPServer):
    # The dashboard asks for about ten things at once. Python's default queue
    # of 5 refused some of them, which left the page without charts.
    request_queue_size = 64


def main():
    parser = argparse.ArgumentParser(description="Book Tracker")
    parser.add_argument("--port", type=int)
    parser.add_argument("--dev", action="store_true", help="use the development database")
    args = parser.parse_args()
    port = args.port or (8001 if args.dev else 8000)

    default_db = ROOT / "data" / ("dev.db" if args.dev else "books.db")
    db_path = Path(os.environ.get("BOOK_TRACKER_DB", default_db))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    store.backup_if_upgrading(db_path)
    conn = store.connect(db_path)
    store.init_db(conn)
    conn.close()

    Handler.db_path = db_path
    server = Server(("127.0.0.1", port), Handler)
    label = "Book Tracker (development)" if args.dev else "Book Tracker"
    print("{} is running at http://localhost:{}".format(label, port))
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
