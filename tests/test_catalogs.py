"""Settings, Google Books and Spain's ISBN agency. Books here are made up."""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

import catalog
import server
import store

# Shaped like the agency's results page, in Latin-1 as the site sends it.
SPAIN_RESULT = """
<div class="isbnResultado">
  <input type="checkbox" name="params[0].sidTitul" value="{sid}" />
  ISBN 13: <a href="/webISBN/tituloDetalle.do?sidTitul={sid}&amp;action=x">{isbn}</a>
  <div class="isbnResDescripcion">
    <p><span>T\xedtulo:&nbsp;<strong>
      <a href="/webISBN/tituloDetalle.do?sidTitul={sid}">{title}</a>
      &nbsp;&nbsp;[Monograf\xeda]&nbsp;&nbsp;({year})&nbsp;&nbsp;[NO DISPONIBLE]</strong></p>
    <p><span>Autor/es:&nbsp;<strong>{author}</strong></span></p>
    <p><span>Editorial/es:&nbsp;<a href="/webISBN/editorialDetalle.do?sidEditorial=1">{publisher}</a></span></p>
  </div>
</div>
"""
SPAIN_DETAIL = """
<p>Lengua de publicaci&oacute;n: <strong>Castellano</strong></p>
<p>Descripci\xf3n: <strong>212 p. 21x14 cm</strong></p>
"""


def spain_page(*books):
    return "<html><body>" + "".join(SPAIN_RESULT.format(**book) for book in books) + "</body></html>"


def book(sid="1", isbn="978-84-0000-000-1", title="Ejemplo de t\xedtulo", year="2001",
         author="Autora, Ana (1950- )", publisher="Editorial A"):
    return dict(sid=sid, isbn=isbn, title=title, year=year, author=author, publisher=publisher)


class SpainParsing(unittest.TestCase):
    def test_reads_each_result(self):
        result = catalog.parse_spain_results(spain_page(book()))[0]
        self.assertEqual(result["title"], "Ejemplo de título")
        self.assertEqual(result["author"], "Ana Autora")
        self.assertEqual(result["pub_year"], 2001)
        self.assertEqual(result["isbn"], "9788400000001")
        self.assertEqual(result["publisher"], "Editorial A")
        self.assertEqual(result["spain_id"], "1")
        self.assertIsNone(result["pages"])

    def test_article_goes_back_in_front(self):
        result = catalog.parse_spain_results(spain_page(book(title="Ventana del patio, la")))[0]
        self.assertEqual(result["title"], "La ventana del patio")

    def test_author_without_comma_is_kept(self):
        self.assertEqual(catalog._spain_author("Colectivo B"), "Colectivo B")

    def test_details_give_pages_and_language(self):
        self.assertEqual(catalog.parse_spain_details(SPAIN_DETAIL), {"pages": 212, "language": "Spanish"})

    def test_missing_details_are_none(self):
        self.assertEqual(catalog.parse_spain_details("<p>Nothing here</p>"), {"pages": None, "language": None})

    def test_best_matches_come_first(self):
        results = catalog.parse_spain_results(spain_page(
            book(sid="1", title="Apicultura y otras cosas"),
            book(sid="2", title="Ejemplo de t\xedtulo"),
            book(sid="3", title="Ejemplo largo de un t\xedtulo"),
        ))
        ranked = catalog.best_matches(results, "ejemplo de titulo")
        self.assertEqual([r["spain_id"] for r in ranked], ["2", "3", "1"])

    def test_detail_ids_are_checked(self):
        with self.assertRaises(catalog.CatalogError):
            catalog.spain_details("1&x=2")


class GoogleBooks(unittest.TestCase):
    PAYLOAD = {"items": [{"volumeInfo": {
        "title": "Example title", "authors": ["Author B", "Author C"], "publishedDate": "2019-05-01",
        "pageCount": 320, "publisher": "Publisher D", "language": "es",
        "imageLinks": {"thumbnail": "http://books.google.com/x"},
        "industryIdentifiers": [{"type": "ISBN_10", "identifier": "8400000001"},
                                {"type": "ISBN_13", "identifier": "9788400000001"}],
    }}]}

    def test_reads_a_volume(self):
        with mock.patch.object(catalog, "_get_json", return_value=self.PAYLOAD) as call:
            result = catalog._google_books("example", None, "Spanish", "k" * 39)[0]
        params = call.call_args[0][1]
        self.assertEqual(params["langRestrict"], "es")
        self.assertEqual(result["author"], "Author B")
        self.assertEqual((result["pub_year"], result["pages"], result["isbn"]), (2019, 320, "9788400000001"))
        self.assertEqual(result["language"], "Spanish")
        self.assertTrue(result["cover_url"].startswith("https://"))

    def test_isbn_search_ignores_language(self):
        with mock.patch.object(catalog, "_get_json", return_value={}) as call:
            catalog._google_books("978-84-0000-000-1", "9788400000001", "Spanish", "k" * 39)
        params = call.call_args[0][1]
        self.assertEqual(params["q"], "isbn:9788400000001")
        self.assertNotIn("langRestrict", params)

    def test_refused_key_is_its_own_error(self):
        with mock.patch.object(catalog, "_get_json", side_effect=catalog.CatalogError("HTTP Error 400: Bad Request")):
            with self.assertRaises(catalog.KeyRejected):
                catalog._google_books("x", None, "", "k" * 39)


def fake_sources(**answers):
    """Stand-ins for the three catalogs: a list of results, or an exception to raise."""
    def make(name):
        def call(*args):
            answer = answers.get(name, [])
            if isinstance(answer, Exception):
                raise answer
            return [dict(result) for result in answer]
        return call
    return mock.patch.multiple(
        catalog, _open_library=make("open_library"), _google_books=make("google_books"), _spain_isbn=make("spain_isbn"),
    )


def result(source, title="Example title", author="Author B", isbn=None, year=None, pages=None):
    return {"title": title, "author": author, "isbn": isbn, "pub_year": year, "pages": pages,
            "cover_url": None, "source": source}


class SearchingEveryCatalog(unittest.TestCase):
    def test_sources_follow_the_settings(self):
        self.assertEqual(catalog.sources_for({}), ["open_library"])
        self.assertEqual(catalog.sources_for({"spain_isbn": True}), ["open_library", "spain_isbn"])
        everything = {"spain_isbn": True, "google_books_key": "k"}
        self.assertEqual(catalog.sources_for(everything), ["open_library", "google_books", "spain_isbn"])
        # Spanish puts the Spanish catalog first. Other languages skip it.
        self.assertEqual(catalog.sources_for(dict(everything, search_language="Spanish")),
                         ["spain_isbn", "google_books", "open_library"])
        self.assertEqual(catalog.sources_for(dict(everything, search_language="English")),
                         ["open_library", "google_books"])

    def test_same_book_across_catalogs_is_merged(self):
        with fake_sources(open_library=[result("Open Library", year=2001)],
                          spain_isbn=[result("ISBN Spain", isbn="9788400000001", pages=200)]):
            found = catalog.search_books("example", {"spain_isbn": True})
        self.assertEqual(len(found["results"]), 1)
        merged = found["results"][0]
        self.assertEqual((merged["source"], merged["isbn"], merged["pages"]), ("Open Library", "9788400000001", 200))

    def test_editions_stay_apart(self):
        editions = [result("ISBN Spain", isbn="9788400000001"), result("ISBN Spain", isbn="9788400000002")]
        with fake_sources(spain_isbn=editions, open_library=[result("Open Library", isbn="9788400000003")]):
            found = catalog.search_books("example", {"spain_isbn": True})
        self.assertEqual(len(found["results"]), 3)

    def test_one_failing_catalog_leaves_a_note(self):
        with fake_sources(open_library=[result("Open Library")], google_books=catalog.KeyRejected("no")):
            found = catalog.search_books("example", {"google_books_key": "k"})
        self.assertEqual(len(found["results"]), 1)
        self.assertEqual(found["notes"], ["Google Books refused your key. Check it in Settings."])

    def test_fails_only_when_every_catalog_fails(self):
        with fake_sources(open_library=catalog.CatalogError("down"), spain_isbn=catalog.CatalogError("down")):
            with self.assertRaises(catalog.CatalogError):
                catalog.search_books("example", {"spain_isbn": True})


KEY = "not-a-real-key-0000000000000000000wxyz"


class Settings(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        store.init_db(self.conn)

    def test_defaults(self):
        settings = store.get_settings(self.conn)
        self.assertEqual(settings["search_language"], "")
        self.assertTrue(settings["spain_isbn"])
        self.assertFalse(settings["google_books_key_set"])

    def test_key_is_stored_but_never_sent_back(self):
        settings = store.update_settings(self.conn, {"google_books_key": "  " + KEY + " "})
        self.assertTrue(settings["google_books_key_set"])
        self.assertEqual(settings["google_books_key_end"], KEY[-4:])
        self.assertNotIn(KEY, json.dumps(settings))
        self.assertEqual(store.catalog_settings(self.conn)["google_books_key"], KEY)

    def test_empty_key_removes_it(self):
        store.update_settings(self.conn, {"google_books_key": KEY})
        store.update_settings(self.conn, {"google_books_key": ""})
        self.assertIsNone(store.catalog_settings(self.conn)["google_books_key"])

    def test_only_given_settings_change(self):
        store.update_settings(self.conn, {"google_books_key": KEY})
        store.update_settings(self.conn, {"search_language": "Spanish", "spain_isbn": False})
        saved = store.catalog_settings(self.conn)
        self.assertEqual(saved, {"search_language": "Spanish", "spain_isbn": False, "google_books_key": KEY})

    def test_bad_values_are_refused(self):
        for bad in ({"search_language": "Klingon"}, {"spain_isbn": "yes"}, {"google_books_key": "short"},
                    {"google_books_key": "has spaces in it and is long enough"}, {"theme": "dark"}, ["x"]):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.update_settings(self.conn, bad)


class SettingsOverHttp(unittest.TestCase):
    def setUp(self):
        import tempfile
        from pathlib import Path
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "test.db"
        conn = store.connect(path)
        store.init_db(conn)
        conn.close()
        server.Handler.db_path = path
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = "http://127.0.0.1:{}".format(self.httpd.server_address[1])

    def request(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method,
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return response.read().decode()

    def test_key_round_trip_never_returns_the_key(self):
        saved = self.request("/api/settings", "PUT", {"google_books_key": KEY})
        self.assertNotIn(KEY, saved)
        self.assertNotIn(KEY, self.request("/api/settings"))
        self.assertTrue(json.loads(self.request("/api/settings"))["google_books_key_set"])

    def test_search_passes_the_settings_to_the_catalogs(self):
        self.request("/api/settings", "PUT", {"google_books_key": KEY, "search_language": "English"})
        with mock.patch.object(catalog, "search_books", return_value={"results": [], "notes": []}) as search:
            self.request("/api/lookup/search?q=example")
        self.assertEqual(search.call_args[0][1]["google_books_key"], KEY)
        self.assertEqual(search.call_args[0][1]["search_language"], "English")


class Synopses(unittest.TestCase):
    def test_plain_text_from_html_and_markdown(self):
        text = catalog.plain_synopsis("<p>An <b>invented</b> story &amp; more.</p><br>See *[Example](https://example.org)*."
                                      "\n\n----------\nAlso contained in: something")
        self.assertEqual(text, "An invented story & more.\n\nSee Example.")

    def test_long_text_is_cut_at_a_word(self):
        text = catalog.plain_synopsis("word " * 1000)
        self.assertLessEqual(len(text), catalog.SYNOPSIS_LIMIT + 1)
        self.assertTrue(text.endswith("…"))

    def test_google_first_with_a_key_then_open_library(self):
        with mock.patch.object(catalog, "_google_synopsis", return_value=None), \
                mock.patch.object(catalog, "_open_library_synopsis", return_value="From the other one."):
            found = catalog.book_synopsis("Example title", "Author B", None, {"google_books_key": "k"})
        self.assertEqual(found, {"synopsis": "From the other one.", "source": "Open Library", "note": None})

    def test_refused_key_falls_back(self):
        with mock.patch.object(catalog, "_google_synopsis", side_effect=catalog.KeyRejected("no")), \
                mock.patch.object(catalog, "_open_library_synopsis", return_value="Text."):
            found = catalog.book_synopsis("Example title", settings={"google_books_key": "k"})
        self.assertEqual(found["source"], "Open Library")
        self.assertIn("refused your key", found["note"])

    def test_nothing_found_is_not_an_error(self):
        with mock.patch.object(catalog, "_open_library_synopsis", return_value=None):
            self.assertEqual(catalog.book_synopsis("Example title"), {"synopsis": None, "source": None, "note": None})

    def test_unreachable_everywhere_is_an_error(self):
        with mock.patch.object(catalog, "_open_library_synopsis", side_effect=catalog.CatalogError("down")):
            with self.assertRaises(catalog.CatalogError):
                catalog.book_synopsis("Example title")


class SynopsisMatching(unittest.TestCase):
    def test_titles_must_be_the_same_apart_from_a_subtitle(self):
        self.assertTrue(catalog.same_title("Example title", "Example title: a novel"))
        self.assertTrue(catalog.same_title("Example title (a novel)", "Example title"))
        self.assertFalse(catalog.same_title("It", "It Ends with Us"))
        self.assertFalse(catalog.same_title("¿?", "Anything at all"))

    def test_escaped_brackets_and_lone_asterisks_stay(self):
        self.assertEqual(catalog.plain_synopsis("If a &lt; b and c &gt; d, 5 * 3 is **big**."),
                         "If a < b and c > d, 5 * 3 is big.")

    def test_another_authors_book_is_not_taken(self):
        answers = [{"docs": [{"key": "/works/OL3W", "title": "Example title", "author_name": ["Someone Else"]}]}]
        with mock.patch.object(catalog, "_get_json", side_effect=answers):
            self.assertIsNone(catalog._open_library_synopsis("Example title", "Author B", None))

    def test_google_skips_a_book_with_another_title(self):
        payload = {"items": [{"volumeInfo": {"title": "Example title and more", "description": "Wrong."}},
                             {"volumeInfo": {"title": "Example title", "description": "Right."}}]}
        with mock.patch.object(catalog, "_get_json", return_value=payload):
            self.assertEqual(catalog._google_synopsis("Example title", None, "", "k"), "Right.")

    def test_another_books_synopsis_is_not_taken(self):
        answers = [{"docs": [{"key": "/works/OL1W", "title": "Something else"}]}]
        with mock.patch.object(catalog, "_get_json", side_effect=answers):
            self.assertIsNone(catalog._open_library_synopsis("Example title", "Author B", None))

    def test_matching_title_is_used(self):
        answers = [{"docs": [{"key": "/works/OL2W", "title": "Example title: a novel"}]},
                   {"description": {"value": "An invented story."}}]
        with mock.patch.object(catalog, "_get_json", side_effect=answers):
            self.assertEqual(catalog._open_library_synopsis("Example title", "Author B", None), "An invented story.")


class SynopsisOverHttp(unittest.TestCase):
    # The same server as above, without running its tests a second time.
    setUp = SettingsOverHttp.setUp
    request = SettingsOverHttp.request

    def test_a_title_is_required(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.request("/api/lookup/synopsis?author=Author+B")
        self.assertEqual(caught.exception.code, 400)

    def test_the_lookup_gets_the_book_and_the_settings(self):
        found = {"synopsis": "An invented story.", "source": "Open Library", "note": None}
        with mock.patch.object(catalog, "book_synopsis", return_value=found) as lookup:
            answer = json.loads(self.request("/api/lookup/synopsis?title=Example+title&author=Author+B&ol_key=%2Fworks%2FOL2W"))
        self.assertEqual(answer, found)
        self.assertEqual(lookup.call_args[0][:3], ("Example title", "Author B", "/works/OL2W"))


if __name__ == "__main__":
    unittest.main()
