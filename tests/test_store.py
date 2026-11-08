import unittest

import catalog
import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


class BookValidation(unittest.TestCase):
    def test_title_is_required(self):
        with self.assertRaises(store.ValidationError):
            store.clean_book({"title": "   "})

    def test_blank_values_become_null(self):
        book = store.clean_book({"title": "Dune", "genre": " ", "pages": ""})
        self.assertIsNone(book["genre"])
        self.assertIsNone(book["pages"])

    def test_rejects_bad_status_rating_and_dates(self):
        for bad in (
            {"title": "x", "status": "lost"},
            {"title": "x", "rating": 6},
            {"title": "x", "finished_on": "31/01/2026"},
            {"title": "x", "started_on": "2026-02-01", "finished_on": "2026-01-01"},
            {"title": "x", "pages": 100, "current_page": 101},
        ):
            with self.assertRaises(store.ValidationError):
                store.clean_book(bad)


class Stats(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        for book in (
            {"title": "A", "author": "Ann", "status": "read", "pages": 100, "genre": "Fantasy",
             "country": "Spain", "pub_year": 1975, "rating": 4, "finished_on": "2025-11-10"},
            {"title": "B", "author": "Ann", "status": "read", "pages": 300, "genre": "Fantasy",
             "country": "Spain", "pub_year": 1992, "rating": 2, "finished_on": "2026-01-20"},
            {"title": "C", "author": "Bo", "status": "read", "genre": "Poetry",
             "pub_year": 2001, "finished_on": "2026-01-25"},
            {"title": "D", "author": "Bo", "status": "pending", "pages": 900, "genre": "History"},
        ):
            store.create_book(self.conn, book)

    def values(self, result):
        return {row["label"]: row["value"] for row in result["rows"]}

    def test_categories_are_ranked(self):
        result = store.stats(self.conn, "genre", "books", {"status": "read"})
        self.assertEqual([r["label"] for r in result["rows"]], ["Fantasy", "Poetry"])
        self.assertEqual(self.values(result), {"Fantasy": 2, "Poetry": 1})

    def test_months_without_books_appear_as_zero(self):
        result = store.stats(self.conn, "finish_month", "books", {})
        self.assertEqual(
            self.values(result), {"Nov 2025": 1, "Dec 2025": 0, "Jan 2026": 2}
        )

    def test_books_without_a_value_are_counted_as_excluded(self):
        result = store.stats(self.conn, "country", "books", {"status": "read"})
        self.assertEqual(self.values(result), {"Spain": 2})
        self.assertEqual((result["total"], result["excluded"]), (3, 1))

    def test_pages_skip_books_without_a_page_count(self):
        result = store.stats(self.conn, "author", "pages", {"status": "read"})
        self.assertEqual(self.values(result), {"Ann": 400})
        self.assertEqual(result["excluded"], 1)

    def test_averages_leave_empty_periods_blank(self):
        result = store.stats(self.conn, "pub_decade", "avg_rating", {"status": "read"})
        self.assertEqual(
            self.values(result), {"1970s": 4.0, "1980s": None, "1990s": 2.0}
        )

    def test_length_buckets(self):
        result = store.stats(self.conn, "length", "books", {})
        self.assertEqual(self.values(result)["800+ pages"], 1)
        self.assertEqual(self.values(result)["Under 200 pages"], 1)

    def test_filters_combine(self):
        result = store.summary(self.conn, {"year": "2026", "genre": "Fantasy"})
        self.assertEqual((result["books"], result["pages"]), (1, 300))

    def test_every_dimension_and_metric_runs(self):
        for dimension in store.DIMENSIONS:
            for metric in store.METRICS:
                store.stats(self.conn, dimension, metric, {})

    def test_known_country_comes_from_existing_books(self):
        self.assertEqual(store.known_country(self.conn, "Ann"), "Spain")
        self.assertIsNone(store.known_country(self.conn, "Bo"))

    def test_unknown_dimension_is_rejected(self):
        with self.assertRaises(store.ValidationError):
            store.stats(self.conn, "title; DROP TABLE books", "books", {})


class Widgets(unittest.TestCase):
    def test_default_widgets_are_valid_and_not_recreated(self):
        conn = make_conn()
        widgets = store.list_widgets(conn)
        self.assertEqual(len(widgets), len(store.DEFAULT_WIDGETS))
        for widget in widgets:
            store.delete_widget(conn, widget["id"])
        store.init_db(conn)
        self.assertEqual(store.list_widgets(conn), [])

    def test_reorder(self):
        conn = make_conn()
        ids = [w["id"] for w in store.list_widgets(conn)]
        store.reorder_widgets(conn, list(reversed(ids)))
        self.assertEqual([w["id"] for w in store.list_widgets(conn)], list(reversed(ids)))


class GenreGuess(unittest.TestCase):
    def test_specific_fiction_wins(self):
        self.assertEqual(catalog.guess_genre(["Fiction", "Science fiction"]), "Science fiction")

    def test_history_in_a_novel_stays_fiction(self):
        self.assertEqual(catalog.guess_genre(["History", "Fiction"]), "Fiction")

    def test_nonfiction(self):
        self.assertEqual(catalog.guess_genre(["Spain", "History"]), "History")

    def test_unknown(self):
        self.assertIsNone(catalog.guess_genre(["Cats"]))
        self.assertIsNone(catalog.guess_genre(None))


class CountryChoice(unittest.TestCase):
    @staticmethod
    def claim(country, rank="normal", ended=False):
        claim = {"rank": rank, "mainsnak": {"datavalue": {"value": {"id": country}}}}
        if ended:
            claim["qualifiers"] = {"P582": []}
        return claim

    def test_skips_former_country(self):
        claims = [self.claim("Q1"), self.claim("Q2", ended=True)]
        self.assertEqual(catalog._current_citizenship(claims), "Q1")

    def test_preferred_rank_wins(self):
        claims = [self.claim("Q1", rank="preferred"), self.claim("Q2")]
        self.assertEqual(catalog._current_citizenship(claims), "Q1")

    def test_no_claims(self):
        self.assertIsNone(catalog._current_citizenship([]))


if __name__ == "__main__":
    unittest.main()
