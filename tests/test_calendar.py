import unittest
from datetime import date

import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


class ReadingCalendar(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add = lambda title, readings, **extra: store.create_book(self.conn, dict(extra, title=title, readings=readings))
        add("Across new year", [{"started_on": "2025-12-20", "finished_on": "2026-01-10"}], status="read")
        add("Short", [{"started_on": "2026-02-01", "finished_on": "2026-02-03"}], status="read", genre="Crime")
        add("Still reading", [{"started_on": "2026-03-01"}], status="reading")
        add("No start", [{"finished_on": "2026-05-01"}], status="read")
        add("Other year", [{"started_on": "2024-01-01", "finished_on": "2024-01-05"}], status="read")
        add("Paused", [{"started_on": "2026-04-01"}], status="pending")

    def titles(self, year="2026", filters=None):
        result = store.reading_calendar(self.conn, year, filters or {})
        return [reading["title"] for reading in result["readings"]], result

    def test_readings_that_touch_the_year_in_start_order(self):
        titles, result = self.titles()
        self.assertEqual(titles, ["Across new year", "Short", "Still reading"])
        self.assertEqual(result["year"], "2026")

    def test_a_book_still_being_read_runs_to_today(self):
        _, result = self.titles()
        ongoing = next(reading for reading in result["readings"] if reading["title"] == "Still reading")
        self.assertEqual((ongoing["end"], ongoing["ongoing"]), (date.today().isoformat(), True))

    def test_readings_without_a_start_are_counted_not_drawn(self):
        titles, result = self.titles()
        self.assertNotIn("No start", titles)
        self.assertEqual(result["without_start"], 1)

    def test_own_year_but_dashboard_filters_for_type_genre_and_country(self):
        titles, _ = self.titles("2026", {"genre": "Crime", "year": "2020", "status": "pending"})
        self.assertEqual(titles, ["Short"])

    def test_other_years(self):
        self.assertEqual(self.titles("2024")[0], ["Other year"])
        self.assertEqual(self.titles("2025")[0], ["Across new year"])

    def test_rejects_a_bad_year(self):
        with self.assertRaises(store.ValidationError):
            store.reading_calendar(self.conn, "this year", {})

    def test_calendar_is_a_chart_type(self):
        widget = store.create_widget(self.conn, {"kind": "calendar", "dimension": "finish_month", "metric": "books"})
        self.assertEqual((widget["kind"], widget["options"]), ("calendar", {}))


if __name__ == "__main__":
    unittest.main()
