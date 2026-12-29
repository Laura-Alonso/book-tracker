"""Book suggestions. Claude and the catalogs are always replaced, and the books are made up."""
import json
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import catalog
import recommend
import server
import store

SETTINGS = {"search_language": "Spanish", "spain_isbn": True, "google_books_key": None}
NO_TASTE = {"text": "", "edited": False}


def suggestion(title, kind="safe", author="Author Z", **more):
    return dict({"kind": kind, "title": title, "original_title": title, "author": author,
                 "year": 1990, "genre": "Drama", "reason": "Because it is a good example."}, **more)


def result(title, author="Author Z", **more):
    return dict({"title": title, "author": author, "pub_year": 1990, "pages": 200,
                 "cover_url": None, "ol_key": "/works/OL1W", "source": "Open Library"}, **more)


def found(*results):
    return {"results": list(results), "notes": []}


def new_library():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


class Prompt(unittest.TestCase):
    def setUp(self):
        self.conn = new_library()
        self.addCleanup(self.conn.close)

    def prompt(self, taste=NO_TASTE, dismissed=(), **request):
        return recommend.build_prompt(store.list_books(self.conn), list(dismissed), taste, recommend.clean_request(request))

    def test_only_the_agreed_fields_are_sent(self):
        store.create_book(self.conn, {
            "title": "Example one", "author": "Author A", "status": "read", "genre": "Drama", "language": "Spanish",
            "rating": 4.5, "notes": "NOTE-SENT", "quote": "QUOTE-SECRET", "origin": "gift", "origin_detail": "PERSON-SECRET",
            "country": "COUNTRY-SECRET",
            "readings": [{"finished_on": "2020-02-03", "place": "PLACE-SECRET", "format": "Paper"}]})
        text = self.prompt()
        for sent in ("Example one", "Author A", "Drama", "4.5", "NOTE-SENT", "2020-02-03"):
            self.assertIn(sent, text)
        self.assertNotIn("SECRET", text)
        self.assertNotIn("gift", text)

    def test_unread_books_send_only_title_and_author(self):
        store.create_book(self.conn, {"title": "Example two", "author": "Author B", "notes": "NOTE-SECRET"})
        text = self.prompt()
        self.assertIn("Example two", text)
        self.assertNotIn("SECRET", text)

    def test_wishes_dismissed_books_and_corrected_taste_are_included(self):
        text = self.prompt(taste={"text": "I like maps.", "edited": True}, dismissed=[suggestion("Rejected one")],
                           mood="something calm", lengths=["short", "long"], genres=["Humor", "Drama"], interface="es")
        for part in ("I like maps.", "Rejected one", "something calm", "under 250 pages, over 450 pages", "Humor, Drama", "Spanish (Spain)"):
            self.assertIn(part, text)

    def test_claudes_own_summary_is_not_sent_back(self):
        self.assertNotIn("Old summary", self.prompt(taste={"text": "Old summary", "edited": False}))

    def test_bad_requests_are_refused(self):
        for bad in ([], {"mood": "x" * 301}, {"mood": 3}, {"genres": ["Nope"]}, {"genres": "Drama"}, {"lengths": ["huge"]},
                    {"lengths": [["short"]]}, {"mode": "prizes"}, {"interface": "fr"}):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                recommend.clean_request(bad)


    def test_other_modes_never_mention_the_readers_books(self):
        store.create_book(self.conn, {"title": "Example one", "author": "Author A", "status": "read", "notes": "NOTE"})
        for mode in ("trends", "surprise"):
            text = self.prompt(mode=mode, dismissed=[suggestion("Rejected one")], taste={"text": "TASTE", "edited": True})
            for private in ("Example one", "Author A", "NOTE", "Rejected one", "TASTE"):
                self.assertNotIn(private, text, mode)

    def test_similar_sends_only_the_chosen_book(self):
        chosen = store.create_book(self.conn, {"title": "Example one", "status": "read"})
        store.create_book(self.conn, {"title": "Example two", "status": "read"})
        text = self.prompt(mode="similar", book_id=chosen["id"])
        self.assertIn("Example one", text)
        self.assertNotIn("Example two", text)
        with self.assertRaises(store.ValidationError):
            self.prompt(mode="similar")


class Choosing(unittest.TestCase):
    def choose(self, books, known=(), lengths=(), search=None, mode="taste"):
        search = search or (lambda query, settings: found(*[result(book["title"], book["author"]) for book in books]))
        with mock.patch.object(catalog, "search_books", side_effect=search) as self.search:
            return recommend.choose({"books": books}, list(known), SETTINGS, lengths, mode)

    def titles(self, *args, **more):
        return [item["title"] for item in self.choose(*args, **more)]

    def test_three_of_each_kind_without_extra_lookups(self):
        books = [suggestion("Safe number " + n) for n in "abcde"] + [suggestion("Far number " + n, "explore") for n in "abcde"]
        self.assertEqual(self.titles(books), ["Safe number a", "Safe number b", "Safe number c",
                                              "Far number a", "Far number b", "Far number c"])
        self.assertEqual(self.search.call_count, 6)

    def test_books_already_known_are_dropped_even_translated(self):
        known = [{"title": "La ventana", "author": "Author Z"}, {"title": "Known original", "author": "Author Z"}]
        books = [suggestion("La Ventana"), suggestion("Translated", original_title="Known original"), suggestion("Fresh one")]
        self.assertEqual(self.titles(books, known), ["Fresh one"])

    def test_a_second_name_doesnt_hide_a_known_book(self):
        known = [{"title": "Example", "author": "Author Z"}]
        self.assertEqual(self.titles([suggestion("Example o la otra cosa"), suggestion("Example; or, The Other")], known), [])

    def test_same_title_by_someone_else_is_kept(self):
        self.assertEqual(self.titles([suggestion("Example")], [{"title": "Example", "author": "Someone Else"}]), ["Example"])

    def test_invented_books_are_replaced_by_the_next(self):
        books = [suggestion("Real a"), suggestion("Invented"), suggestion("Real b"), suggestion("Real c")]
        real = found(*[result(title) for title in ("Real a", "Real b", "Real c")])
        self.assertEqual(self.titles(books, search=lambda query, settings: real), ["Real a", "Real b", "Real c"])

    def test_a_result_without_an_author_proves_nothing(self):
        self.assertEqual(self.titles([suggestion("Example")], search=lambda q, s: found(result("Example", None))), [])

    def test_the_first_year_wins_over_a_modern_edition(self):
        search = lambda query, settings: found(result("Example", pub_year=2018))
        self.assertEqual(self.choose([suggestion("Example")], search=search)[0]["pub_year"], 1990)
        self.assertEqual(self.choose([suggestion("Example", year=9999)], search=search)[0]["pub_year"], 2018)

    def test_unreachable_catalogs_leave_it_unchecked(self):
        item = self.choose([suggestion("Example")], search=catalog.CatalogError("down"))[0]
        self.assertFalse(item["checked"])
        self.assertEqual(item["pub_year"], 1990)

    def test_books_far_from_the_asked_length_are_dropped(self):
        search = lambda query, settings: found(result("Example", pages=700))
        self.assertEqual(self.titles([suggestion("Example")], lengths=["short"], search=search), [])
        self.assertEqual(self.titles([suggestion("Example")], lengths=["short", "long"], search=search), ["Example"])

    def test_other_modes_give_six_in_one_group(self):
        books = [{k: v for k, v in suggestion("Number " + n).items() if k != "kind"} for n in "abcdefgh"]
        chosen = self.choose(books, mode="surprise")
        self.assertEqual([(item["kind"], item["mode"]) for item in chosen], [("explore", "surprise")] * 6)

    def test_a_new_book_from_the_web_stays_unchecked(self):
        nothing = lambda query, settings: found()
        self.assertFalse(self.choose([suggestion("Brand new")], search=nothing, mode="trends")[0]["checked"])
        self.assertEqual(self.choose([suggestion("Brand new")], search=nothing, mode="surprise"), [])

    def test_filler_is_dropped(self):
        self.assertEqual(self.choose([suggestion("Example", reason="PLACEHOLDER")]), [])

    def test_an_unconfirmed_translation_shows_the_original_title(self):
        item = suggestion("Invented translation", original_title="Real original")
        search = lambda query, settings: found(result("Real original"))
        self.assertEqual(self.titles([item], search=search), ["Real original"])

    def test_a_short_answer_gets_one_more_try(self):
        answers = [{"books": [suggestion("One")]}, {"books": [suggestion("One"), suggestion("Two")]}]
        request = recommend.clean_request({"mode": "surprise"})
        with mock.patch.object(recommend, "ask_claude", side_effect=answers) as ask, \
                mock.patch.object(catalog, "search_books", return_value=found(result("One"), result("Two"))):
            given = recommend.recommend([], [], NO_TASTE, SETTINGS, request)
        self.assertEqual(([item["title"] for item in given["books"]], ask.call_count), (["One", "Two"], 2))

    def test_malformed_answers_are_ignored(self):
        self.assertEqual(self.choose(["x", {"kind": "other"}, suggestion(""), suggestion("Example", author="")]), [])


class FreeCopies(unittest.TestCase):
    def links(self, *docs, titles=("Example",)):
        with mock.patch.object(catalog, "_get_json", return_value={"docs": list(docs)}):
            return {link["name"]: link["url"] for link in catalog.free_copies(list(titles), "Author Z")}

    def doc(self, title="Example", author="Author Z", **more):
        return dict({"key": "/works/OL1W", "title": title, "author_name": [author], "ebook_access": "no_ebook"}, **more)

    def test_links_go_to_the_book_itself(self):
        doc = self.doc(ebook_access="public", id_project_gutenberg=["12"], id_standard_ebooks=["author-z/example"])
        self.assertEqual(self.links(doc), {
            "Project Gutenberg": "https://www.gutenberg.org/ebooks/12",
            "Standard Ebooks": "https://standardebooks.org/ebooks/author-z/example",
            "Open Library": "https://openlibrary.org/works/OL1W"})

    def test_no_copy_or_another_book_gives_no_link(self):
        self.assertEqual(self.links(self.doc()), {})
        self.assertEqual(self.links(self.doc(title="Other", ebook_access="public")), {})
        self.assertEqual(self.links(self.doc(author="Someone Else", ebook_access="public")), {})

    def test_strange_ids_are_ignored(self):
        self.assertEqual(self.links(self.doc(id_project_gutenberg=["1/../x"], id_standard_ebooks=["../x"])), {})


class AskingClaude(unittest.TestCase):
    def ask(self, stdout="", code=0, stderr="", error=None, mode="taste"):
        done = subprocess.CompletedProcess([], code, stdout, stderr)
        with mock.patch.object(recommend, "claude_path", return_value="/x/claude"), \
                mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "fake"}), \
                mock.patch.object(subprocess, "run", return_value=done, side_effect=error) as self.run_mock:
            return recommend.ask_claude("PROMPT-TEXT", mode)

    def test_no_tools_no_saved_session_and_no_paid_key(self):
        self.assertEqual(self.ask(json.dumps({"structured_output": {"books": []}})), {"books": []})
        command, options = self.run_mock.call_args[0][0], self.run_mock.call_args[1]
        self.assertEqual(command[command.index("--tools") + 1], "")
        for flag in ("--restricted", "--safe-mode", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, command)
        self.assertNotIn("ANTHROPIC_API_KEY", options["env"])
        self.assertNotIn("PROMPT-TEXT", " ".join(command))
        self.assertEqual(options["input"], "PROMPT-TEXT")

    def test_only_the_web_modes_can_search(self):
        for mode in recommend.MODES:
            self.ask(json.dumps({"structured_output": {"books": []}}), mode=mode)
            command = self.run_mock.call_args[0][0]
            self.assertEqual(command[command.index("--tools") + 1], "WebSearch" if mode == "trends" else "")

    def test_failures_say_what_to_do(self):
        cases = ((dict(stdout=json.dumps({"is_error": True, "result": "You've hit your session limit"}), code=1), "usage limit"),
                 (dict(stdout="Not logged in · Please run /login", code=1), "signed in"),
                 (dict(stdout=json.dumps({"result": "no books"})), "couldn't answer"),
                 (dict(stdout="garbled"), "couldn't answer"),
                 (dict(error=subprocess.TimeoutExpired("claude", 1)), "too long"),
                 (dict(error=OSError()), "couldn't be started"))
        for given, expected in cases:
            with self.assertRaises(recommend.RecommendError) as caught:
                self.ask(**given)
            self.assertIn(expected, str(caught.exception))

    def test_not_installed(self):
        with mock.patch.object(recommend, "claude_path", return_value=None):
            with self.assertRaisesRegex(recommend.RecommendError, "installed"):
                recommend.ask_claude("x")


class Saving(unittest.TestCase):
    def setUp(self):
        self.conn = new_library()
        self.addCleanup(self.conn.close)

    def save(self, *titles, taste="Summary"):
        books = [dict(suggestion(title), mode="taste", checked=True, pages=200, pub_year=1990, cover_url=None, ol_key=None) for title in titles]
        store.save_suggestions(self.conn, {"taste": taste, "books": books})
        return store.suggestions(self.conn, "new")

    def test_a_new_request_replaces_the_last_but_keeps_dismissed(self):
        first = self.save("One", "Two")
        store.dismiss_suggestion(self.conn, {"id": first[0]["id"]})
        self.assertEqual([item["title"] for item in self.save("Three")], ["Three"])
        self.assertEqual([item["title"] for item in store.suggestions(self.conn, "dismissed")], ["One"])
        store.restore_suggestion(self.conn, {"id": first[0]["id"]})
        self.assertEqual(len(store.suggestions(self.conn, "new")), 2)

    def test_keeping_adds_a_pending_book_without_genre(self):
        item = self.save("One")[0]
        book = store.keep_suggestion(self.conn, {"id": item["id"]})
        self.assertEqual((book["title"], book["status"], book["pages"], book["genre"]), ("One", "pending", 200, None))
        self.assertEqual(store.suggestions(self.conn, "new"), [])

    def test_bad_ids(self):
        for bad in (None, {}, {"id": "1"}, {"id": True}):
            with self.assertRaises(store.ValidationError):
                store.dismiss_suggestion(self.conn, bad)
        with self.assertRaises(store.NotFound):
            store.keep_suggestion(self.conn, {"id": 99})

    def test_corrected_taste_is_kept_until_cleared(self):
        self.save("One")
        self.assertEqual(store.taste(self.conn), {"text": "Summary", "edited": False})
        store.set_taste(self.conn, {"text": "Mine"})
        self.save("Two", taste="Newer")
        self.assertEqual(store.taste(self.conn), {"text": "Mine", "edited": True})
        store.set_taste(self.conn, {"text": ""})
        self.save("Three", taste="Newer")
        self.assertEqual(store.taste(self.conn), {"text": "Newer", "edited": False})

    def test_upgrade_from_15_keeps_the_books(self):
        store.create_book(self.conn, {"title": "Kept"})
        self.conn.executescript("DROP TABLE suggestions; DROP TABLE taste; PRAGMA user_version = 15;")
        store.init_db(self.conn)
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)
        self.assertEqual([book["title"] for book in store.list_books(self.conn)], ["Kept"])
        self.assertEqual(store.suggestions(self.conn, "new"), [])

    def test_upgrade_from_16_keeps_the_suggestions(self):
        self.save("One")
        self.conn.executescript("ALTER TABLE suggestions RENAME TO old; PRAGMA user_version = 15;")
        store.init_db(self.conn)
        self.conn.executescript("""
            DROP TABLE suggestions;
            CREATE TABLE suggestions AS SELECT id, status, kind, title, original_title, author, reason, genre,
                pages, pub_year, cover_url, ol_key, checked, created_on FROM old;
            PRAGMA user_version = 16;""")
        store.init_db(self.conn)
        self.assertEqual([(item["title"], item["mode"]) for item in store.suggestions(self.conn, "new")], [("One", "taste")])


class OverHttp(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "test.db"
        conn = store.connect(path)
        store.init_db(conn)
        store.create_book(conn, {"title": "Example one", "author": "Author A", "status": "read"})
        store.update_settings(conn, {"suggestions": True})
        conn.close()
        self.path = path
        server.Handler.db_path = path
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = "http://127.0.0.1:{}/api/recommendations".format(self.httpd.server_address[1])

    def request(self, path="", method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            return json.loads(response.read())

    def test_claude_is_never_asked_until_the_reader_turns_it_on(self):
        conn = store.connect(self.path)
        conn.execute("DELETE FROM settings")
        conn.commit()
        self.assertFalse(store.meta(conn)["suggestions_on"])
        self.assertFalse(store.get_settings(conn)["suggestions"])
        conn.close()
        with mock.patch.object(recommend, "ask_claude") as ask, self.assertRaises(urllib.error.HTTPError) as refused:
            self.request(method="POST", body={"interface": "en"})
        self.assertEqual(refused.exception.code, 400)
        refused.exception.close()
        ask.assert_not_called()

    def test_ask_dismiss_and_keep(self):
        answer = {"taste": "Summary", "books": [suggestion("One"), suggestion("Two", "explore")]}
        with mock.patch.object(recommend, "ask_claude", return_value=answer), \
                mock.patch.object(catalog, "search_books", return_value=found(result("One"), result("Two"))):
            given = self.request(method="POST", body={"interface": "es"})
        self.assertEqual([item["title"] for item in given["suggestions"]], ["One", "Two"])
        self.request("/dismiss", "POST", {"id": given["suggestions"][0]["id"]})
        self.request("/keep", "POST", {"id": given["suggestions"][1]["id"]})
        self.assertEqual(self.request("/taste", "PUT", {"text": "Mine"}), {"text": "Mine", "edited": True})
        after = self.request()
        self.assertEqual((after["suggestions"], len(after["dismissed"])), ([], 1))

    def test_free_copies_are_asked_for_once(self):
        links = [{"name": "Open Library", "url": "https://openlibrary.org/works/OL1W"}]
        self.base = self.base.replace("/api/recommendations", "/api/lookup/free")
        with mock.patch.object(catalog, "free_copies", return_value=links) as lookup:
            for _ in range(2):
                self.assertEqual(self.request("?title=Example&author=Author+Z"), links)
        self.assertEqual(lookup.call_count, 1)

    def test_a_failure_is_explained_and_a_new_try_is_allowed(self):
        for _ in range(2):
            with mock.patch.object(recommend, "ask_claude", side_effect=recommend.RecommendError("Say why")):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    self.request(method="POST", body={})
            self.assertEqual(caught.exception.code, 502)
            self.assertEqual(json.loads(caught.exception.read())["error"], "Say why")

    def test_one_request_at_a_time(self):
        with server._recommending, self.assertRaises(urllib.error.HTTPError) as caught:
            self.request(method="POST", body={})
        self.assertEqual(caught.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
