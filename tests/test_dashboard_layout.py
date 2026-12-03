"""The dashboard asked for on 2026-12-02. Books here are made up."""
import unittest

import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


def add(conn, title, **fields):
    book = {"title": title, "status": "read"}
    book.update(fields)
    return store.create_book(conn, book)


class Totals(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add(self.conn, "A", author="Author B", author_nobel=True, pages=200,
            readings=[{"started_on": "2026-01-01", "finished_on": "2026-01-10"}])
        add(self.conn, "B", author="Author B", author_nobel=True, pages=300,
            readings=[{"started_on": "2026-02-01", "finished_on": "2026-02-20"}])
        add(self.conn, "C", author="Author C", author_nobel=False, pages=100,
            readings=[{"finished_on": "2026-03-01"}])
        add(self.conn, "D", author="Author D", author_nobel=True, pages=100,
            readings=[{"started_on": "2025-05-01", "finished_on": "2025-05-04"}])

    def test_nobel_authors_counted_once(self):
        self.assertEqual(store.summary(self.conn, {})["nobel_authors"], 2)
        self.assertEqual(store.summary(self.conn, {"year": "2026"})["nobel_authors"], 1)

    def test_average_days_counts_both_ends(self):
        # 10 and 20 days in 2026. The reading without a start date is left out.
        self.assertEqual(store.summary(self.conn, {"year": "2026"})["avg_days"], 15)
        self.assertEqual(store.summary(self.conn, {"year": "2024"})["avg_days"], None)

    def test_readings_measure_is_named_readings(self):
        self.assertEqual(store.METRICS["reads"].label, "Readings")


class Groups(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add(self.conn, "A", genre="Fantasy", pages=150, pub_year=1995,
            readings=[{"finished_on": "2026-01-10", "format": "Ebook"}])
        add(self.conn, "B", genre="Fantasy", pages=420, pub_year=2012,
            readings=[{"finished_on": "2025-01-10", "format": "Paper"}, {"finished_on": "2026-02-10", "format": "Ebook"}])
        add(self.conn, "C", genre="Mystery", pages=90, readings=[{"finished_on": "2026-03-10", "format": "Paper"}])
        add(self.conn, "D", readings=[{"finished_on": "2026-04-10"}])

    def test_each_book_once_per_group_with_its_latest_format(self):
        result = store.book_groups(self.conn, "genre", {})
        groups = {group["label"]: group["books"] for group in result["groups"]}
        self.assertEqual([book["title"] for book in groups["Fantasy"]], ["A", "B"])
        self.assertEqual({book["title"]: book["format"] for book in groups["Fantasy"]}, {"A": "Ebook", "B": "Ebook"})
        self.assertEqual(result["excluded"], 1)
        self.assertEqual(result["groups"][0]["label"], "Fantasy")

    def test_ordered_groups_keep_the_gaps(self):
        result = store.book_groups(self.conn, "pub_decade", {})
        self.assertEqual([group["label"] for group in result["groups"]], ["1990s", "2000s", "2010s"])
        self.assertEqual(result["groups"][1]["books"], [])

    def test_length_in_steps_of_100(self):
        labels = [group["label"] for group in store.book_groups(self.conn, "length", {})["groups"]]
        self.assertEqual(labels[0], "Under 100 pages")
        self.assertIn("400–499 pages", labels)

    def test_filters_apply(self):
        result = store.book_groups(self.conn, "genre", {"year": "2025"})
        self.assertEqual([book["title"] for group in result["groups"] for book in group["books"]], ["B"])


class People(unittest.TestCase):
    def test_gifts_and_recommendations_per_person(self):
        conn = make_conn()
        add(conn, "A", origin="gift", origin_detail="Person C", rating=4)
        add(conn, "B", origin="recommendation", origin_detail="Person C", rating=5)
        add(conn, "C", origin="gift", origin_detail="Person D")
        add(conn, "D", origin="none", origin_detail="none")
        people = store.people(conn, {})["people"]
        self.assertEqual([person["name"] for person in people], ["Person C", "Person D"])
        first = people[0]
        self.assertEqual((first["books"], first["gifts"], first["recommendations"], first["avg_rating"]), (2, 1, 1, 4.5))
        self.assertIsNone(people[1]["avg_rating"])


class ChartKinds(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def test_each_drawing_takes_only_fitting_breakdowns(self):
        for kind, dimension in (("stack", "genre"), ("stack", "length"), ("donut", "language"),
                                ("split", "format"), ("shelf", "pub_decade"), ("dots", "pub_year"), ("heat", "pub_year")):
            store.create_widget(self.conn, {"kind": kind, "dimension": dimension, "metric": "books"})
        for kind, dimension in (("donut", "pub_year"), ("shelf", "genre"), ("stack", "country"), ("heat", "genre")):
            with self.assertRaises(store.ValidationError, msg=kind):
                store.create_widget(self.conn, {"kind": kind, "dimension": dimension, "metric": "books"})

    def test_people_always_groups_by_person(self):
        widget = store.create_widget(self.conn, {"kind": "people", "dimension": "genre", "metric": "books"})
        self.assertEqual(widget["dimension"], "origin_detail")

    def test_calendar_readings_carry_their_format(self):
        add(self.conn, "A", readings=[{"started_on": "2026-01-01", "finished_on": "2026-01-05", "format": "Audiobook"}])
        reading = store.reading_calendar(self.conn, "2026", {})["readings"][0]
        self.assertEqual(reading["format"], "Audiobook")


if __name__ == "__main__":
    unittest.main()


class FinalLayout(unittest.TestCase):
    def test_decades_and_years_are_separate_charts(self):
        conn = make_conn()
        kinds = [(w["kind"], w["dimension"]) for w in store.list_widgets(conn)]
        self.assertIn(("dots", "pub_decade"), kinds)
        self.assertIn(("heat", "pub_year"), kinds)
        self.assertEqual(store.schema_version(conn), store.SCHEMA_VERSION)

    def test_earlier_drafts_get_the_final_layout(self):
        conn = make_conn()
        conn.execute("DELETE FROM widgets")
        conn.execute("PRAGMA user_version = 12")
        store.init_db(conn)
        self.assertEqual(len(store.list_widgets(conn)), len(store.DASHBOARD_LAYOUT))


class NobelChallenge(unittest.TestCase):
    PAYLOAD = {"nobelPrizes": [
        {"awardYear": "1904", "laureates": [
            {"id": "2", "sortOrder": "2", "knownName": {"en": "Author C"}, "fullName": {"en": "Author C Full"}},
            {"id": "1", "sortOrder": "1", "knownName": {"en": "Author B"}, "fullName": {"en": "Author B"}}]},
        {"awardYear": "1914"},
        {"awardYear": "1950", "laureates": [{"id": "3", "sortOrder": "1", "knownName": {"en": "Author D"}}]},
    ]}

    def test_one_entry_per_laureate_in_year_order(self):
        from unittest import mock
        import catalog
        with mock.patch.object(catalog, "_get_json", return_value=self.PAYLOAD):
            laureates = catalog.nobel_literature()
        self.assertEqual([(item["year"], item["name"]) for item in laureates],
                         [(1904, "Author B"), (1904, "Author C"), (1950, "Author D")])
        self.assertEqual(laureates[1]["full_name"], "Author C Full")

    def test_list_is_kept_and_goes_stale(self):
        conn = make_conn()
        self.assertIsNone(store.reference_list(conn, "nobel_literature"))
        store.save_reference_list(conn, "nobel_literature", [{"year": 1950, "name": "Author D"}])
        saved = store.reference_list(conn, "nobel_literature")
        self.assertEqual((saved["items"][0]["name"], saved["stale"]), ("Author D", False))
        conn.execute("UPDATE reference_lists SET fetched_at = '2020-01-01'")
        self.assertTrue(store.reference_list(conn, "nobel_literature")["stale"])
