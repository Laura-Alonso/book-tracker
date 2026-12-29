import unittest
from unittest import mock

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

    def test_rejects_bad_values(self):
        for bad in (
            {"title": "x", "status": "lost"},
            {"title": "x", "rating": 6},
            {"title": "x", "rating": 0.5},
            {"title": "x", "rating": 4.25},
            {"title": "x", "rating": True},
            {"title": "x", "category": "Poetry"},
            {"title": "x", "genre": "Poetry"},
            {"title": "x", "genre": "Fantasy", "category": "Non-fiction"},
            {"title": "x", "language": "Klingon"},
            {"title": "x", "author_nobel": "maybe"},
            {"title": "x", "origin": "stolen"},
        ):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.clean_book(bad)

    def test_genre_fills_in_its_category(self):
        self.assertEqual(store.clean_book({"title": "x", "genre": "Crime"})["category"], "Fiction")
        self.assertEqual(store.clean_book({"title": "x", "genre": "Science"})["category"], "Non-fiction")

    def test_every_requested_genre_is_offered(self):
        self.assertEqual(len(store.GENRES["Fiction"]), 13)
        self.assertEqual(len(store.GENRES["Non-fiction"]), 5)
        self.assertEqual(len(set(store.ALL_GENRES)), 18)

    def test_only_the_users_languages_are_offered(self):
        self.assertEqual(store.LANGUAGES, ("Spanish", "Portuguese", "English"))
        with self.assertRaises(store.ValidationError):
            store.clean_book({"title": "x", "language": "French"})

    def test_nobel_is_yes_no_or_unknown(self):
        for given, expected in ((True, 1), (1, 1), (False, 0), (0, 0), (None, None)):
            self.assertEqual(store.clean_book({"title": "x", "author_nobel": given})["author_nobel"], expected)

    def test_rating_accepts_one_decimal(self):
        for given, expected in ((4, 4.0), (4.2, 4.2), ("4.2", 4.2), ("4,2", 4.2), (5, 5.0), (1, 1.0)):
            self.assertEqual(store.clean_book({"title": "x", "rating": given})["rating"], expected)


class ReadingValidation(unittest.TestCase):
    def test_rejects_bad_readings(self):
        for bad in (
            [{"finished_on": "31/01/2026"}],
            [{"started_on": "2026-02-01", "finished_on": "2026-01-01"}],
            [{"format": "Papyrus"}],
            [{"format": "Hardcover"}],
            ["not a reading"],
            "not a list",
            [{}] * (store.MAX_READINGS + 1),
        ):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.clean_readings(bad)

    def test_blank_rows_are_dropped(self):
        self.assertEqual(store.clean_readings([{"place": " ", "format": ""}, {}]), [])
        self.assertEqual(store.clean_readings(None), [])


class Readings(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        self.book = store.create_book(self.conn, {
            "title": "Dune", "status": "read", "quote": "Fear is the mind-killer.",
            "category": "Fiction", "origin": "gift", "origin_detail": "Book club", "rating": 4.2,
            "readings": [
                {"finished_on": "2026-03-01", "place": "Alicante", "format": "Ebook"},
                {"finished_on": "2020-01-01", "place": "Madrid", "format": "Paper"},
            ],
        })

    def test_book_keeps_its_new_fields(self):
        book = store.get_book(self.conn, self.book["id"])
        self.assertEqual(book["quote"], "Fear is the mind-killer.")
        self.assertEqual((book["category"], book["origin"], book["rating"]), ("Fiction", "gift", 4.2))
        self.assertEqual(book["origin_detail"], "Book club")

    def test_readings_come_back_oldest_first(self):
        places = [r["place"] for r in self.book["readings"]]
        self.assertEqual(places, ["Madrid", "Alicante"])

    def test_unfinished_reading_comes_last(self):
        readings = self.book["readings"] + [{"started_on": "2026-10-01"}]
        book = store.update_book(self.conn, self.book["id"], dict(self.book, readings=readings))
        self.assertIsNone(book["readings"][-1]["finished_on"])

    def test_update_replaces_readings(self):
        book = store.update_book(self.conn, self.book["id"], dict(self.book, readings=[{"place": "Paris"}]))
        self.assertEqual([r["place"] for r in book["readings"]], ["Paris"])

    def test_failed_update_keeps_readings(self):
        with self.assertRaises(store.ValidationError):
            store.update_book(self.conn, self.book["id"], dict(self.book, readings=[{"format": "Papyrus"}]))
        self.assertEqual(len(store.get_book(self.conn, self.book["id"])["readings"]), 2)

    def test_deleting_a_book_deletes_its_readings(self):
        store.delete_book(self.conn, self.book["id"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 0)


class Stats(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        for book in (
            {"title": "A", "author": "Ann", "status": "read", "pages": 100, "genre": "Fantasy",
             "category": "Fiction", "origin": "gift", "origin_detail": "Book club", "country": "Spain",
             "pub_year": 1975, "rating": 4.5,
             "readings": [{"finished_on": "2025-11-10", "place": "Alicante", "format": "Ebook"}]},
            {"title": "B", "author": "Ann", "status": "read", "pages": 300, "genre": "Fantasy",
             "category": "Fiction", "country": "Spain", "pub_year": 1992, "rating": 2,
             "readings": [{"finished_on": "2026-01-20", "place": "Alicante", "format": "Paper"}]},
            {"title": "C", "author": "Bo", "status": "read", "genre": "Humor", "language": "Spanish", "pub_year": 2001,
             "readings": [{"finished_on": "2026-01-25"}]},
            {"title": "D", "author": "Bo", "status": "pending", "pages": 900, "genre": "Philosophy",
             "category": "Non-fiction", "author_nobel": False},
        ):
            store.create_book(self.conn, book)

    def values(self, result):
        return {row["label"]: row["value"] for row in result["rows"]}

    def test_categories_are_ranked(self):
        result = store.stats(self.conn, "genre", "books", {"status": "read"})
        self.assertEqual([r["label"] for r in result["rows"]], ["Fantasy", "Humor"])
        self.assertEqual(self.values(result), {"Fantasy": 2, "Humor": 1})

    def test_months_without_books_appear_as_zero(self):
        result = store.stats(self.conn, "finish_month", "books", {})
        self.assertEqual(self.values(result), {"Nov 2025": 1, "Dec 2025": 0, "Jan 2026": 2})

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
        self.assertEqual(self.values(result), {"1970s": 4.5, "1980s": None, "1990s": 2.0})

    def test_length_buckets(self):
        result = store.stats(self.conn, "length", "books", {})
        self.assertEqual(self.values(result)["800+ pages"], 1)
        self.assertEqual(self.values(result)["100–199 pages"], 1)
        self.assertEqual(self.values(result)["300–399 pages"], 1)

    def test_decimal_ratings_group_into_whole_numbers(self):
        result = store.stats(self.conn, "rating", "books", {})
        self.assertEqual(self.values(result), {"2–2.9 ★": 1, "3–3.9 ★": 0, "4–4.9 ★": 1})

    def test_new_breakdowns(self):
        self.assertEqual(self.values(store.stats(self.conn, "category", "books", {})),
                         {"Fiction": 3, "Non-fiction": 1})
        self.assertEqual(self.values(store.stats(self.conn, "language", "books", {})), {"Spanish": 1})
        self.assertEqual(self.values(store.stats(self.conn, "origin", "books", {})), {"Gift": 1})
        self.assertEqual(self.values(store.stats(self.conn, "origin_detail", "books", {})), {"Book club": 1})
        self.assertEqual(self.values(store.stats(self.conn, "place", "books", {})), {"Alicante": 2})
        self.assertEqual(self.values(store.stats(self.conn, "format", "books", {})),
                         {"Ebook": 1, "Paper": 1})

    def test_filters_combine(self):
        result = store.summary(self.conn, {"year": "2026", "genre": "Fantasy"})
        self.assertEqual((result["books"], result["pages"]), (1, 300))

    def test_category_filter(self):
        self.assertEqual(store.summary(self.conn, {"category": "Non-fiction"})["books"], 1)

    def test_every_dimension_and_metric_runs(self):
        for dimension in store.DIMENSIONS:
            for metric in store.METRICS:
                store.stats(self.conn, dimension, metric, {})

    def test_known_author_comes_from_existing_books(self):
        self.assertEqual(store.known_author(self.conn, "Ann"), {"country": "Spain", "nobel": None})
        self.assertEqual(store.known_author(self.conn, "Bo"), {"country": None, "nobel": False})
        self.assertEqual(store.known_author(self.conn, "Nobody"), {"country": None, "nobel": None})

    def test_unknown_dimension_is_rejected(self):
        with self.assertRaises(store.ValidationError):
            store.stats(self.conn, "title; DROP TABLE books", "books", {})


class Rereads(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        store.create_book(self.conn, {
            "title": "Twice", "author": "Ann", "status": "read", "pages": 200, "rating": 5, "genre": "Fantasy",
            "readings": [
                {"finished_on": "2024-05-01", "format": "Paper"},
                {"finished_on": "2026-02-01", "format": "Ebook"},
            ],
        })
        store.create_book(self.conn, {
            "title": "Once", "author": "Bo", "status": "read", "pages": 100, "rating": 3, "genre": "Fantasy",
            "readings": [{"finished_on": "2026-03-01", "format": "Ebook"}],
        })

    def one(self, dimension, metric, filters=None):
        return {r["label"]: r["value"] for r in store.stats(self.conn, dimension, metric, filters or {})["rows"]}

    def test_summary_counts_books_once_and_pages_per_reading(self):
        result = store.summary(self.conn, {})
        self.assertEqual((result["books"], result["reads"], result["pages"]), (2, 3, 500))

    def test_averages_count_each_book_once(self):
        result = store.summary(self.conn, {})
        self.assertEqual((result["avg_pages"], result["avg_rating"]), (150, 4))

    def test_each_reading_lands_in_its_own_year(self):
        self.assertEqual(self.one("finish_year", "pages"), {"2024": 200, "2025": 0, "2026": 300})

    def test_genre_counts_book_once_but_pages_twice(self):
        self.assertEqual(self.one("genre", "books"), {"Fantasy": 2})
        self.assertEqual(self.one("genre", "reads"), {"Fantasy": 3})
        self.assertEqual(self.one("genre", "pages"), {"Fantasy": 500})

    def test_year_filter_counts_only_that_years_reading(self):
        result = store.summary(self.conn, {"year": "2026"})
        self.assertEqual((result["books"], result["reads"], result["pages"]), (2, 2, 300))

    def test_format_splits_by_reading(self):
        self.assertEqual(self.one("format", "reads"), {"Ebook": 2, "Paper": 1})

    def test_chart_totals_match_the_summary(self):
        months = sum(v for v in self.one("finish_month", "pages").values())
        self.assertEqual(months, store.summary(self.conn, {})["pages"])

    def test_book_read_in_two_months_is_not_excluded(self):
        self.assertEqual(store.stats(self.conn, "finish_month", "books", {})["excluded"], 0)

    def test_reread_in_progress_does_not_add_pages(self):
        book = store.list_books(self.conn)[-1]
        self.assertEqual(book["title"], "Twice")
        readings = book["readings"] + [{"started_on": "2026-10-01"}]
        store.update_book(self.conn, book["id"], dict(book, status="reading", readings=readings))
        self.assertEqual(store.summary(self.conn, {})["pages"], 500)

    def test_unfinished_first_reading_counts_book_with_no_reads(self):
        store.create_book(self.conn, {"title": "New", "status": "reading", "pages": 50,
                                      "readings": [{"started_on": "2026-10-01"}]})
        result = store.summary(self.conn, {"status": "reading"})
        self.assertEqual((result["books"], result["reads"], result["pages"]), (1, 0, 50))

    def test_a_read_book_without_dates_keeps_its_format_and_reading(self):
        store.create_book(self.conn, {"title": "Undated", "status": "read", "pages": 50, "genre": "Fantasy",
                                      "readings": [{"format": "Audiobook", "place": "Madrid"}]})
        self.assertEqual(self.one("format", "reads"), {"Ebook": 2, "Paper": 1, "Audiobook": 1})
        self.assertEqual(self.one("place", "books"), {"Madrid": 1})
        result = store.summary(self.conn, {})
        self.assertEqual((result["books"], result["reads"], result["pages"]), (3, 4, 550))
        books = store.book_groups(self.conn, "genre", {})["groups"][0]["books"]
        self.assertEqual({book["title"]: book["format"] for book in books},
                         {"Twice": "Ebook", "Once": "Ebook", "Undated": "Audiobook"})
        # Without a date it belongs to no year.
        self.assertEqual(store.summary(self.conn, {"year": "2026"})["books"], 2)


class Synopsis(unittest.TestCase):
    def test_synopsis_and_notes_are_kept_apart(self):
        conn = make_conn()
        book = store.create_book(conn, {"title": "Example", "notes": "Mine."})
        store.update_book(conn, book["id"], dict(book, synopsis="From a catalog."))
        saved = store.get_book(conn, book["id"])
        self.assertEqual((saved["notes"], saved["synopsis"]), ("Mine.", "From a catalog."))

    def test_upgrade_keeps_the_notes(self):
        conn = make_conn()
        store.create_book(conn, {"title": "Example", "notes": "Mine."})
        conn.executescript("PRAGMA user_version = 17;")
        store.init_db(conn)
        self.assertEqual(store.schema_version(conn), store.SCHEMA_VERSION)
        self.assertEqual(store.list_books(conn)[0]["notes"], "Mine.")


VERSION_1_SCHEMA = """
CREATE TABLE books (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, author TEXT,
    status TEXT NOT NULL DEFAULT 'pending', pages INTEGER, current_page INTEGER,
    genre TEXT, country TEXT, pub_year INTEGER, rating INTEGER,
    started_on TEXT, finished_on TEXT, isbn TEXT, cover_url TEXT, ol_key TEXT,
    notes TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE widgets (id INTEGER PRIMARY KEY, dimension TEXT NOT NULL,
                      metric TEXT NOT NULL, position INTEGER NOT NULL);
INSERT INTO books (id, title, author, status, pages, current_page, genre, rating, started_on, finished_on, notes)
VALUES (1, 'Read', 'Ann', 'read', 300, NULL, 'Fantasy', 4, '2026-01-01', '2026-02-01', 'kept'),
       (2, 'Started', 'Bo', 'reading', 200, 50, NULL, NULL, '2026-03-01', NULL, NULL),
       (3, 'Later', 'Cy', 'pending', 100, NULL, NULL, NULL, NULL, NULL, NULL);
INSERT INTO widgets (dimension, metric, position) VALUES ('genre', 'books', 0);
PRAGMA user_version = 1;
"""


class Migration(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.conn.executescript(VERSION_1_SCHEMA)
        store.init_db(self.conn)

    def test_version_is_updated(self):
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)

    def test_books_and_widgets_survive(self):
        books = {b["id"]: b for b in store.list_books(self.conn)}
        self.assertEqual(len(books), 3)
        self.assertEqual((books[1]["title"], books[1]["rating"], books[1]["notes"]), ("Read", 4, "kept"))
        # Version 12 replaced the old charts with the dashboard the user asked for.
        kinds = [(w["kind"], w["dimension"]) for w in store.list_widgets(self.conn)]
        self.assertEqual(kinds, [(kind, dimension) for kind, dimension, _ in store.DASHBOARD_LAYOUT])

    def test_dates_become_readings(self):
        books = {b["id"]: b for b in store.list_books(self.conn)}
        self.assertEqual(books[1]["readings"][0]["finished_on"], "2026-02-01")
        self.assertEqual(books[2]["readings"][0]["started_on"], "2026-03-01")
        self.assertEqual(books[3]["readings"], [])

    def test_old_columns_are_gone(self):
        columns = {row["name"] for row in self.conn.execute("PRAGMA table_info(books)")}
        self.assertFalse(columns & {"current_page", "started_on", "finished_on"})
        self.assertTrue({"category", "origin", "quote"} <= columns)

    def test_foreign_keys_work_afterwards(self):
        store.delete_book(self.conn, 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM readings WHERE book_id = 1").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 1)

    def test_running_again_changes_nothing(self):
        store.init_db(self.conn)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0], 2)


class MigrationFromVersion2(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.conn.executescript(
            store.BOOKS_TABLE.format(name="books") + store.READINGS_TABLE + store.WIDGETS_TABLE + """
            INSERT INTO books (id, title, status, origin) VALUES (1, 'Kept', 'read', 'gift');
            INSERT INTO readings (book_id, finished_on, format) VALUES
                (1, '2020-01-01', 'Paperback'), (1, '2021-01-01', 'Hardcover'),
                (1, '2022-01-01', 'Ebook'), (1, '2023-01-01', NULL);
            PRAGMA user_version = 2;
            """
        )
        store.init_db(self.conn)

    def test_paperback_and_hardcover_become_paper(self):
        formats = [r["format"] for r in store.get_book(self.conn, 1)["readings"]]
        self.assertEqual(formats, ["Paper", "Paper", "Ebook", None])

    def test_books_survive_with_the_new_field(self):
        book = store.get_book(self.conn, 1)
        self.assertEqual((book["title"], book["origin"], book["origin_detail"]), ("Kept", "gift", None))

    def test_version_is_updated_and_stable(self):
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)
        store.init_db(self.conn)
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)


class MigrationFromVersion3(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.conn.executescript(
            store.BOOKS_TABLE.format(name="books") + store.READINGS_TABLE + store.WIDGETS_TABLE + """
            ALTER TABLE books ADD COLUMN origin_detail TEXT;
            INSERT INTO books (id, title, genre, category) VALUES
                (1, 'Same name', 'Science fiction', NULL),
                (2, 'Renamed', 'Mystery & crime', 'Fiction'),
                (3, 'Not on the list', 'Poetry', 'Fiction'),
                (4, 'Wrong side', 'Fantasy', 'Non-fiction'),
                (5, 'Non-fiction', 'Philosophy', NULL),
                (6, 'No genre', NULL, 'Fiction');
            INSERT INTO readings (book_id, finished_on) VALUES (1, '2020-01-01');
            PRAGMA user_version = 3;
            """
        )
        store.init_db(self.conn)

    def pair(self, book_id):
        book = store.get_book(self.conn, book_id)
        return book["genre"], book["category"]

    def test_genres_on_the_list_are_kept_and_fill_the_type(self):
        self.assertEqual(self.pair(1), ("Science fiction", "Fiction"))
        self.assertEqual(self.pair(5), ("Philosophy", "Non-fiction"))

    def test_old_names_are_renamed(self):
        self.assertEqual(self.pair(2), ("Crime", "Fiction"))

    def test_genres_that_do_not_fit_are_cleared_but_the_book_stays(self):
        self.assertEqual(self.pair(3), (None, "Fiction"))
        self.assertEqual(self.pair(4), (None, "Non-fiction"))
        self.assertEqual(store.get_book(self.conn, 3)["title"], "Not on the list")
        self.assertEqual(self.pair(6), (None, "Fiction"))

    def test_new_fields_start_unknown(self):
        book = store.get_book(self.conn, 1)
        self.assertEqual((book["language"], book["author_nobel"]), (None, None))
        self.assertEqual(len(book["readings"]), 1)

    def test_every_migrated_book_can_be_saved_again(self):
        for book in store.list_books(self.conn):
            store.update_book(self.conn, book["id"], book)

    def test_version_is_updated_and_stable(self):
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)
        store.init_db(self.conn)
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)


class MigrationFromVersion4(unittest.TestCase):
    def setUp(self):
        self.conn = store.connect(":memory:")
        self.conn.executescript(
            store.BOOKS_TABLE.format(name="books") + store.READINGS_TABLE + store.WIDGETS_TABLE + """
            ALTER TABLE books ADD COLUMN origin_detail TEXT;
            ALTER TABLE books ADD COLUMN language TEXT;
            ALTER TABLE books ADD COLUMN author_nobel INTEGER;
            INSERT INTO books (id, title, genre, category, language, author_nobel) VALUES
                (1, 'A', 'Historical fiction', 'Fiction', 'Spanish', 1),
                (2, 'B', 'Short stories', 'Fiction', NULL, NULL),
                (3, 'C', 'Slice of life', 'Fiction', NULL, 0),
                (4, 'D', 'Popular science', 'Non-fiction', NULL, NULL),
                (5, 'E', 'Mystery', 'Fiction', NULL, NULL);
            PRAGMA user_version = 4;
            """
        )
        store.init_db(self.conn)

    def test_genres_are_renamed_and_books_keep_their_details(self):
        books = {book["id"]: book for book in store.list_books(self.conn)}
        self.assertEqual([books[i]["genre"] for i in range(1, 6)],
                         ["History", "Tale", "Heritage", "Scientific dissemination", "Mystery"])
        self.assertEqual((books[1]["language"], books[1]["author_nobel"]), ("Spanish", 1))
        self.assertEqual(books[3]["author_nobel"], 0)

    def test_every_migrated_book_can_be_saved_again(self):
        for book in store.list_books(self.conn):
            store.update_book(self.conn, book["id"], book)

    def test_version_is_updated(self):
        self.assertEqual(store.schema_version(self.conn), store.SCHEMA_VERSION)


class NoOrigin(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def add(self, **fields):
        return store.create_book(self.conn, dict(fields, title="x"))

    def values(self, dimension):
        rows = store.stats(self.conn, dimension, "books", {})["rows"]
        return {row["label"]: row["value"] for row in rows}

    def test_none_fills_in_the_detail(self):
        book = self.add(origin="none", origin_detail="Someone")
        self.assertEqual((book["origin"], book["origin_detail"]), ("none", "none"))

    def test_detail_can_be_none_by_itself(self):
        book = self.add(origin="gift", origin_detail="none")
        self.assertEqual((book["origin"], book["origin_detail"]), ("gift", "none"))

    def test_not_set_stays_empty(self):
        book = self.add()
        self.assertEqual((book["origin"], book["origin_detail"]), (None, None))

    def test_none_is_left_out_of_charts_and_suggestions(self):
        self.add(origin="none")
        self.add(origin="gift", origin_detail="Book club")
        self.assertEqual(self.values("origin"), {"Gift": 1})
        self.assertEqual(self.values("origin_detail"), {"Book club": 1})
        self.assertEqual(store.meta(self.conn)["origin_details"], ["Book club"])


class FreshDatabase(unittest.TestCase):
    def test_new_database_is_at_the_current_version(self):
        conn = make_conn()
        self.assertEqual(store.schema_version(conn), store.SCHEMA_VERSION)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(books)")}
        self.assertTrue({"origin_detail", "language", "author_nobel"} <= columns)


class Widgets(unittest.TestCase):
    def test_default_widgets_are_valid_and_not_recreated(self):
        conn = make_conn()
        widgets = store.list_widgets(conn)
        self.assertEqual(len(widgets), len(store.DASHBOARD_LAYOUT))
        for widget in widgets:
            store.delete_widget(conn, widget["id"])
        store.init_db(conn)
        self.assertEqual(store.list_widgets(conn), [])

    def test_reorder(self):
        conn = make_conn()
        ids = [w["id"] for w in store.list_widgets(conn)]
        store.reorder_widgets(conn, list(reversed(ids)))
        self.assertEqual([w["id"] for w in store.list_widgets(conn)], list(reversed(ids)))


class CatalogSearch(unittest.TestCase):
    def test_type_and_genre_are_never_guessed(self):
        payload = {"docs": [{"title": "Dune", "author_name": ["Frank Herbert"],
                             "subject": ["Fiction", "Science fiction"]}]}
        with mock.patch.object(catalog, "_get_json", return_value=payload):
            result = catalog.search_books("dune")["results"][0]
        self.assertEqual((result["title"], result["author"]), ("Dune", "Frank Herbert"))
        self.assertNotIn("genre", result)
        self.assertNotIn("category", result)


class NobelCheck(unittest.TestCase):
    @staticmethod
    def claim(award, rank="normal"):
        return {"rank": rank, "mainsnak": {"datavalue": {"value": {"id": award}}}}

    def test_any_nobel_counts(self):
        for award in ("Q37922", "Q47170", "Q35637"):
            self.assertTrue(catalog._has_nobel([self.claim("Q1"), self.claim(award)]), award)

    def test_other_awards_do_not_count(self):
        self.assertFalse(catalog._has_nobel([self.claim("Q1")]))
        self.assertFalse(catalog._has_nobel([]))

    def test_deprecated_claims_are_ignored(self):
        self.assertFalse(catalog._has_nobel([self.claim("Q37922", rank="deprecated")]))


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
