import unittest

import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


def add(conn, title, genre, finished, pages, rating=None):
    store.create_book(conn, {
        "title": title, "genre": genre, "pages": pages, "rating": rating, "status": "read",
        "readings": [{"finished_on": finished}],
    })


class WidgetKinds(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def test_new_dashboard_keeps_the_world_map(self):
        widgets = store.list_widgets(self.conn)
        self.assertIn(("chart", "country", {}), [(w["kind"], w["dimension"], w["options"]) for w in widgets])

    def test_compare_two_years(self):
        widget = store.create_widget(self.conn, {
            "kind": "years", "dimension": "genre", "metric": "pages", "options": {"years": ["2025", "2026"]},
        })
        self.assertEqual((widget["kind"], widget["options"]), ("years", {"years": ["2025", "2026"]}))

    def test_compare_two_values(self):
        widget = store.create_widget(self.conn, {
            "kind": "values", "dimension": "category", "metric": "books",
            "options": {"values": ["Fiction", "Non-fiction"]},
        })
        self.assertEqual(widget["options"], {"values": ["Fiction", "Non-fiction"]})

    def test_changing_type_back_drops_old_options(self):
        widget = store.create_widget(self.conn, {
            "kind": "years", "dimension": "genre", "metric": "pages", "options": {"years": ["2025", "2026"]},
        })
        updated = store.update_widget(self.conn, widget["id"], {"kind": "chart", "dimension": "genre", "metric": "pages",
                                                                "options": {"years": ["2025", "2026"]}})
        self.assertEqual((updated["kind"], updated["options"]), ("chart", {}))

    def test_rejects_bad_widgets(self):
        base = {"dimension": "genre", "metric": "books"}
        for bad in (
            dict(base, kind="pie"),
            dict(base, kind="years", options={"years": ["2025"]}),
            dict(base, kind="years", options={"years": ["2025", "next"]}),
            dict(base, kind="values", options={"values": ["Crime", " "]}),
            dict(base, kind="values", dimension="pub_year", options={"values": ["1990", "2000"]}),
            dict(base, options="x"),
        ):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.create_widget(self.conn, bad)


class CompareYears(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add(self.conn, "a", "Fantasy", "2025-03-01", 100, 4)
        add(self.conn, "b", "Fantasy", "2026-03-05", 200, 2)
        add(self.conn, "c", "Crime", "2026-07-01", 50)
        add(self.conn, "d", "Crime", "2025-01-02", 80)

    def rows(self, dimension, metric, filters=None):
        result = store.compare_years(self.conn, dimension, metric, ["2025", "2026"], filters or {})
        return {row["label"]: row["values"] for row in result["rows"]}, result

    def test_months_line_up_across_years_and_empty_months_count_as_zero(self):
        rows, result = self.rows("finish_month_of_year", "pages")
        self.assertTrue(result["ordered"])
        self.assertEqual(list(rows), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"])
        self.assertEqual(rows["Jan"], [80, 0])
        self.assertEqual(rows["Mar"], [100, 200])
        self.assertEqual(rows["Jul"], [0, 50])

    def test_averages_leave_out_what_has_no_rating(self):
        rows, _ = self.rows("genre", "avg_rating")
        self.assertEqual(rows, {"Fantasy": [4.0, 2.0]})

    def test_average_missing_in_one_year_stays_empty(self):
        add(self.conn, "e", "Drama", "2026-02-01", 90, 3)
        rows, _ = self.rows("genre", "avg_rating")
        self.assertEqual(rows["Drama"], [None, 3.0])

    def test_the_global_year_filter_is_replaced(self):
        rows, _ = self.rows("genre", "books", {"year": "2024"})
        self.assertEqual(rows, {"Crime": [1, 1], "Fantasy": [1, 1]})

    def test_rejects_bad_years(self):
        with self.assertRaises(store.ValidationError):
            store.compare_years(self.conn, "genre", "books", ["2025", ""], {})


class CompareValues(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        add(self.conn, "a", "Fantasy", "2026-03-01", 100, 4)
        add(self.conn, "b", "Fantasy", "2026-04-01", 300, 2)
        add(self.conn, "c", "Crime", "2025-07-01", 50, 5)

    def test_every_metric_for_both_values(self):
        result = store.compare_values(self.conn, "genre", ["Fantasy", "Crime"], {})
        values = {metric["id"]: metric["values"] for metric in result["metrics"]}
        self.assertEqual(result["series"], ["Fantasy", "Crime"])
        self.assertEqual(values["books"], [2, 1])
        self.assertEqual(values["pages"], [400, 50])
        self.assertEqual(values["avg_rating"], [3.0, 5.0])
        self.assertEqual(set(values), set(store.METRICS))

    def test_dashboard_filters_still_apply(self):
        result = store.compare_values(self.conn, "genre", ["Fantasy", "Crime"], {"year": "2026"})
        books = next(metric for metric in result["metrics"] if metric["id"] == "books")
        self.assertEqual(books["values"], [2, 0])

    def test_labels_follow_the_breakdown(self):
        store.create_book(self.conn, {"title": "g", "origin": "gift"})
        store.create_book(self.conn, {"title": "r", "origin": "recommendation"})
        result = store.compare_values(self.conn, "origin", ["gift", "recommendation"], {})
        self.assertEqual(result["series"], ["Gift", "Recommendation"])


class MigrationFromVersion6(unittest.TestCase):
    def test_existing_charts_are_kept_as_breakdowns(self):
        conn = store.connect(":memory:")
        conn.executescript(store.WIDGETS_TABLE + """
            INSERT INTO widgets (dimension, metric, position) VALUES ('genre', 'books', 0);
            PRAGMA user_version = 6;
        """)
        conn.executescript(store.MIGRATE_6_TO_7)
        widget = store.list_widgets(conn)[0]
        self.assertEqual((widget["dimension"], widget["kind"], widget["options"]), ("genre", "chart", {}))
        self.assertEqual(store.schema_version(conn), 7)


if __name__ == "__main__":
    unittest.main()
