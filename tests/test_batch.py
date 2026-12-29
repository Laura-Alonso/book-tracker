import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path

import server
import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


class BatchStatus(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add = lambda data: store.create_book(self.conn, data)["id"]
        self.started = add({"title": "Book A", "status": "reading", "readings": [{"started_on": "2026-02-01"}]})
        self.no_dates = add({"title": "Book B", "status": "pending"})
        self.finished = add({"title": "Book C", "status": "read", "readings": [{"finished_on": "2025-05-05"}]})

    def book(self, book_id):
        return store.get_book(self.conn, book_id)

    def dates(self, book_id):
        return [(r["started_on"], r["finished_on"]) for r in self.book(book_id)["readings"]]

    def test_read_with_a_date_finishes_the_open_reading_or_adds_one(self):
        result = store.set_status_of_books(self.conn, {
            "ids": [self.started, self.no_dates], "status": "read", "finished_on": "2026-03-01"})
        self.assertEqual(result, {"updated": 2, "unchanged": 0})
        self.assertEqual(self.dates(self.started), [("2026-02-01", "2026-03-01")])
        self.assertEqual(self.dates(self.no_dates), [(None, "2026-03-01")])
        self.assertEqual(self.book(self.no_dates)["status"], "read")

    def test_read_without_a_date_leaves_readings_alone(self):
        store.set_status_of_books(self.conn, {"ids": [self.started, self.no_dates], "status": "read"})
        self.assertEqual(self.dates(self.started), [("2026-02-01", None)])
        self.assertEqual(self.dates(self.no_dates), [])
        self.assertEqual(self.book(self.started)["status"], "read")

    def test_rereading_a_book_read_without_dates_keeps_the_past_reading(self):
        undated = store.create_book(self.conn, {"title": "Book U", "status": "read", "readings": [{"format": "Paper"}]})["id"]
        store.set_status_of_books(self.conn, {"ids": [undated], "status": "reading"})
        self.assertCountEqual(self.dates(undated), [(None, None), (date.today().isoformat(), None)])

    def test_reading_starts_a_reading_today_when_none_is_open(self):
        store.set_status_of_books(self.conn, {"ids": [self.no_dates, self.finished], "status": "reading"})
        today = date.today().isoformat()
        self.assertEqual(self.dates(self.no_dates), [(today, None)])
        self.assertEqual(self.dates(self.finished), [(None, "2025-05-05"), (today, None)])

    def test_pending_keeps_every_date(self):
        store.set_status_of_books(self.conn, {"ids": [self.started, self.finished], "status": "pending"})
        self.assertEqual(self.dates(self.started), [("2026-02-01", None)])
        self.assertEqual(self.dates(self.finished), [(None, "2025-05-05")])
        self.assertEqual(self.book(self.finished)["status"], "pending")

    def test_books_already_in_that_status_are_counted_and_untouched(self):
        result = store.set_status_of_books(self.conn, {
            "ids": [self.finished, self.no_dates], "status": "read", "finished_on": "2026-03-01"})
        self.assertEqual(result, {"updated": 1, "unchanged": 1})
        self.assertEqual(self.dates(self.finished), [(None, "2025-05-05")])

    def test_a_broken_date_rule_names_the_books_and_changes_nothing(self):
        published = store.create_book(self.conn, {"title": "Book D", "pub_year": 2026})["id"]
        with self.assertRaises(store.BatchError) as caught:
            store.set_status_of_books(self.conn, {
                "ids": [self.started, self.no_dates, published], "status": "read", "finished_on": "2025-12-31"})
        problems = caught.exception.problems
        self.assertEqual([p["title"] for p in problems], ["Book A", "Book D"])
        self.assertIn("before its start date", problems[0]["error"])
        self.assertIn("published in 2026", problems[1]["error"])
        # The book that had no problem wasn't changed either.
        self.assertEqual(self.book(self.no_dates)["status"], "pending")
        self.assertEqual(self.dates(self.started), [("2026-02-01", None)])

    def test_the_finish_date_itself_is_checked_once(self):
        with self.assertRaises(store.ValidationError) as caught:
            store.set_status_of_books(self.conn, {"ids": [self.no_dates], "status": "read", "finished_on": "2999-01-01"})
        self.assertNotIsInstance(caught.exception, store.BatchError)

    def test_rejects_bad_requests(self):
        for bad in (
            None,
            {"ids": [], "status": "read"},
            {"ids": [True], "status": "read"},
            {"ids": ["1"], "status": "read"},
            {"ids": "1", "status": "read"},
            {"ids": [self.no_dates], "status": "abandoned"},
            {"ids": [self.no_dates]},
            {"ids": list(range(store.MAX_BATCH + 1)), "status": "read"},
        ):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.set_status_of_books(self.conn, bad)

    def test_a_missing_book_changes_nothing(self):
        with self.assertRaises(store.NotFound):
            store.set_status_of_books(self.conn, {"ids": [self.no_dates, 9999], "status": "reading"})
        self.assertEqual(self.book(self.no_dates)["status"], "pending")

    def test_keeps_the_to_review_mark(self):
        store.kobo_apply(self.conn, {"additions": [{"title": "Book E", "status": "pending"}]})
        book_id = self.conn.execute("SELECT id FROM books WHERE title = 'Book E'").fetchone()[0]
        store.set_status_of_books(self.conn, {"ids": [book_id], "status": "read"})
        self.assertEqual(self.book(book_id)["needs_review"], 1)


class BatchDelete(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        self.ids = [
            store.create_book(self.conn, {"title": "Book {}".format(n), "readings": [{"finished_on": "2025-01-01"}]})["id"]
            for n in range(3)
        ]

    def count(self, table):
        return self.conn.execute("SELECT COUNT(*) FROM {}".format(table)).fetchone()[0]

    def test_deletes_the_books_and_their_readings(self):
        result = store.delete_books(self.conn, {"ids": self.ids[:2] + self.ids[:1]})
        self.assertEqual(result, {"deleted": 2})
        self.assertEqual(self.count("books"), 1)
        self.assertEqual(self.count("readings"), 1)

    def test_a_missing_book_deletes_nothing(self):
        with self.assertRaises(store.NotFound):
            store.delete_books(self.conn, {"ids": self.ids + [9999]})
        self.assertEqual(self.count("books"), 3)
        self.assertEqual(self.count("readings"), 3)

    def test_large_selections_are_deleted_in_chunks(self):
        many = [store.create_book(self.conn, {"title": "Bulk {}".format(n)})["id"]
                for n in range(store.ID_CHUNK + 20)]
        self.assertEqual(store.delete_books(self.conn, {"ids": many}), {"deleted": len(many)})
        self.assertEqual(self.count("books"), 3)

    def test_rejects_an_empty_selection(self):
        with self.assertRaises(store.ValidationError):
            store.delete_books(self.conn, {"ids": []})


class BatchRoutes(unittest.TestCase):
    """The routes through the real server, against a throwaway database."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        db_path = Path(folder.name) / "test.db"
        conn = store.connect(db_path)
        store.init_db(conn)
        self.ids = [store.create_book(conn, {"title": title, "status": "reading",
                                             "readings": [{"started_on": "2026-02-01"}]})["id"]
                    for title in ("Book A", "Book B")]
        conn.close()

        server.Handler.db_path = db_path
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def post(self, path, body):
        request = urllib.request.Request(
            "http://127.0.0.1:{}{}".format(self.httpd.server_address[1], path),
            data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_status_change_in_one_request(self):
        status, body = self.post("/api/books/batch/status", {"ids": self.ids, "status": "pending"})
        self.assertEqual((status, body), (200, {"updated": 2, "unchanged": 0}))

    def test_date_problems_come_back_with_titles(self):
        status, body = self.post("/api/books/batch/status",
                                 {"ids": self.ids, "status": "read", "finished_on": "2026-01-01"})
        self.assertEqual(status, 400)
        self.assertEqual([p["title"] for p in body["problems"]], ["Book A", "Book B"])

    def test_delete_in_one_request(self):
        self.assertEqual(self.post("/api/books/batch/delete", {"ids": self.ids}), (200, {"deleted": 2}))
        self.assertEqual(self.post("/api/books/batch/delete", {"ids": self.ids})[0], 404)


if __name__ == "__main__":
    unittest.main()
