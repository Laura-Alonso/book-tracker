import io
import json
import unittest
from unittest import mock

import catalog
import places
import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


class SagaFields(unittest.TestCase):
    def test_saga_and_number_are_saved(self):
        book = store.create_book(make_conn(), {"title": "x", "saga": " Saga A ", "saga_number": "3"})
        self.assertEqual((book["saga"], book["saga_number"]), ("Saga A", 3))

    def test_numbers_are_whole_and_zero_is_a_prequel(self):
        for given, expected in ((0, 0), ("0", 0), (2, 2), ("2.0", 2), (1000, 1000)):
            self.assertEqual(store.clean_book({"title": "x", "saga": "S", "saga_number": given})["saga_number"], expected)
        for bad in ("2.5", "2,5", 2.5, True):
            with self.assertRaisesRegex(store.ValidationError, "whole number", msg=str(bad)):
                store.clean_book({"title": "x", "saga": "S", "saga_number": bad})

    def test_a_number_needs_a_saga(self):
        with self.assertRaisesRegex(store.ValidationError, "saga's name"):
            store.clean_book({"title": "x", "saga_number": 3})

    def test_bad_numbers_are_rejected(self):
        for bad in ("first", -1, 5000):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.clean_book({"title": "x", "saga": "S", "saga_number": bad})

    def test_saga_is_a_dashboard_breakdown_and_a_suggestion(self):
        conn = make_conn()
        for number in (1, 2):
            store.create_book(conn, {"title": "Book %d" % number, "saga": "S", "saga_number": number})
        rows = store.stats(conn, "saga", "books", {})["rows"]
        self.assertEqual([(row["label"], row["value"]) for row in rows], [("S", 2)])
        self.assertEqual(store.meta(conn)["sagas"], ["S"])


class MigrationFromVersion7(unittest.TestCase):
    def test_books_are_kept_without_a_saga(self):
        conn = make_conn()
        conn.executescript("""
            DROP TABLE saga_catalog;
            DROP TABLE settings;
            ALTER TABLE books DROP COLUMN saga;
            ALTER TABLE books DROP COLUMN saga_number;
            INSERT INTO books (id, title) VALUES (1, 'Kept');
            PRAGMA user_version = 7;
        """)
        store.init_db(conn)
        book = store.get_book(conn, 1)
        self.assertEqual((book["title"], book["saga"], book["saga_number"]), ("Kept", None, None))
        self.assertEqual(store.schema_version(conn), store.SCHEMA_VERSION)


def item(kinds=(), series=None, number=None, rank="normal"):
    claims = {"P31": [{"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": kind}}}} for kind in kinds]}
    if series:
        claim = {"rank": rank, "mainsnak": {"datavalue": {"value": {"id": series}}}}
        if number is not None:
            claim["qualifiers"] = {"P1545": [{"datavalue": {"value": number}}]}
        claims["P179"] = [claim]
    return {"claims": claims}


class MigrationFromVersion9(unittest.TestCase):
    def test_decimals_round_down_and_saved_lists_are_cleared(self):
        conn = make_conn()
        conn.executescript("""
            DROP TABLE settings;
            INSERT INTO books (id, title, saga, saga_number) VALUES
                (1, 'Prequel', 'S', 0.5), (2, 'One', 'S', 1.0), (3, 'Novella', 'S', 2.5), (4, 'Plain', NULL, NULL);
            INSERT INTO saga_catalog (key, data, fetched_at) VALUES ('s', '{}', '2026-11-01');
            PRAGMA user_version = 9;
        """)
        store.init_db(conn)
        numbers = {book["title"]: book["saga_number"] for book in store.list_books(conn)}
        self.assertEqual(numbers, {"Prequel": 0, "One": 1, "Novella": 2, "Plain": None})
        self.assertIsNone(store.saga_catalog(conn, "S"))
        for book in store.list_books(conn):
            store.update_book(conn, book["id"], book)


class SagaDetection(unittest.TestCase):
    def test_book_with_its_series_and_number(self):
        entities = {"Q1": item(["Q7725634"], series="Q100", number="3")}
        self.assertEqual(catalog._saga_choice(["Q1"], entities), ("Q100", "3"))

    def test_any_book_type_counts(self):
        entities = {"Q1": item(["Q99999999"], series="Q100", number="1")}
        self.assertEqual(catalog._saga_choice(["Q1"], entities), ("Q100", "1"))

    def test_films_with_the_same_title_are_skipped(self):
        entities = {"Q1": item(["Q11424"], series="Q200", number="1"), "Q2": item(["Q8261"], series="Q100", number="1")}
        self.assertEqual(catalog._saga_choice(["Q1", "Q2"], entities), ("Q100", "1"))

    def test_a_series_found_by_its_own_name(self):
        entities = {"Q5": item(["Q1667921"])}
        self.assertEqual(catalog._saga_choice(["Q5"], entities), ("Q5", None))

    def test_no_saga(self):
        self.assertIsNone(catalog._saga_choice(["Q1"], {"Q1": item(["Q7725634"])}))
        self.assertIsNone(catalog._saga_choice(["Q1"], {"Q1": item(["Q8261"], series="Q100", rank="deprecated")}))

    def test_numbers(self):
        self.assertEqual(catalog._saga_number("2"), 2)
        self.assertEqual(catalog._saga_number("2,5"), 2)
        self.assertEqual(catalog._saga_number("0.5"), 0)
        self.assertIsNone(catalog._saga_number("first"))
        self.assertIsNone(catalog._saga_number(None))


def binding(item, title=None, lang="es", ordinal=None, date=None):
    row = {"item": {"value": "http://www.wikidata.org/entity/" + item}}
    if title:
        row[lang] = {"value": title}
    if ordinal is not None:
        row["ordinal"] = {"value": ordinal}
    if date:
        row["date"] = {"value": date}
    return row


class SagaMembers(unittest.TestCase):
    def test_books_in_saga_order_with_spanish_titles_first(self):
        rows = [
            binding("Q2", "Book Two", "en", "2", "1999-07-08T00:00:00Z"),
            binding("Q1", "Libro uno", "es", "1", "1997-06-26T00:00:00Z"),
            binding("Q1", "Book One", "en", "1", "1997-06-26T00:00:00Z"),
            binding("Q3", "Side story", "en", None, "2001-01-01T00:00:00Z"),
        ]
        books = catalog._saga_members(rows)
        self.assertEqual([(b["title"], b["number"], b["year"]) for b in books],
                         [("Libro uno", 1.0, 1997), ("Book Two", 2.0, 1999), ("Side story", None, 2001)])

    def test_one_entry_per_book_with_its_earliest_year(self):
        rows = [binding("Q1", "A", "en", "1", "2005-01-01T00:00:00Z"), binding("Q1", "A", "en", "1", "2003-01-01T00:00:00Z")]
        self.assertEqual(catalog._saga_members(rows), [{"title": "A", "number": 1.0, "year": 2003}])

    def test_books_without_a_title_are_skipped(self):
        self.assertEqual(catalog._saga_members([binding("Q1")]), [])

    def test_series_found_by_type_then_by_description(self):
        entities = {"Q1": item(["Q8261"]), "Q2": item(["Q277759"])}
        self.assertEqual(catalog._series_choice(["Q1", "Q2"], entities), "Q2")
        described = {"Q1": {"claims": {}, "descriptions": {"es": {"value": "serie de novelas de Author B"}}}}
        self.assertEqual(catalog._series_choice(["Q1"], described), "Q1")
        tv = {"Q1": dict(item(["Q5398426"]), descriptions={"es": {"value": "serie de televisión"}})}
        self.assertIsNone(catalog._series_choice(["Q1"], tv))

    def test_query_only_takes_wikidata_items(self):
        with self.assertRaises(catalog.CatalogError):
            catalog._members_query("Q1 } DROP")


class SavedSagaLists(unittest.TestCase):
    def test_saved_list_is_found_by_any_spelling_and_goes_stale(self):
        conn = make_conn()
        store.save_saga_catalog(conn, "Saga A", {"found": True, "books": [{"title": "A", "number": 1, "year": 2020}]})
        saved = store.saga_catalog(conn, "saga a")
        self.assertEqual((saved["books"][0]["title"], saved["stale"]), ("A", False))
        conn.execute("UPDATE saga_catalog SET fetched_at = '2000-01-01'")
        self.assertTrue(store.saga_catalog(conn, "Saga A")["stale"])
        self.assertIsNone(store.saga_catalog(conn, "Unknown"))


class CatalogErrors(unittest.TestCase):
    def answer(self, body):
        response = mock.MagicMock()
        response.__enter__.return_value = io.BytesIO(json.dumps(body).encode())
        return mock.patch("urllib.request.urlopen", return_value=response)

    def test_an_error_inside_a_reply_is_a_failure_not_an_empty_result(self):
        with self.answer({"error": {"code": "maxlag", "info": "Too many requests"}}):
            with self.assertRaises(catalog.CatalogError):
                catalog._get_json(catalog.WIKIDATA_API, {"action": "wbsearchentities"})

    def test_a_normal_reply_is_returned(self):
        with self.answer({"search": []}):
            self.assertEqual(catalog._get_json(catalog.WIKIDATA_API, {}), {"search": []})


class FranceOnTheMap(unittest.TestCase):
    def test_france_is_drawn_only_in_europe(self):
        world = json.loads(places.WORLD_FILE.read_text(encoding="utf-8"))
        france = next(feature for feature in world["features"] if feature["id"] == "FRA")
        starts = [float(ring.split(" ")[0]) for ring in france["d"].split("M")[1:]]
        self.assertTrue(starts)
        # Europe is right of the Atlantic: everything west of x = 440 would be the Americas.
        self.assertTrue(all(x > 440 for x in starts), starts)


if __name__ == "__main__":
    unittest.main()
