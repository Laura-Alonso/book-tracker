import unittest
from datetime import date, timedelta

import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


TODAY = date.today().isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()


class ReadingDates(unittest.TestCase):
    def test_today_is_allowed(self):
        self.assertEqual(store.clean_readings([{"finished_on": TODAY}])[0]["finished_on"], TODAY)

    def test_future_dates_are_rejected(self):
        for field in ("started_on", "finished_on"):
            with self.assertRaisesRegex(store.ValidationError, "can't be in the future"):
                store.clean_readings([{field: TOMORROW}])

    def test_dates_before_1900_are_rejected(self):
        with self.assertRaisesRegex(store.ValidationError, "before 1900"):
            store.clean_readings([{"finished_on": "0226-05-01"}])

    def test_messages_name_the_field_plainly(self):
        with self.assertRaisesRegex(store.ValidationError, "^A finish date must be a date"):
            store.clean_readings([{"finished_on": "soon"}])


class PublicationYear(unittest.TestCase):
    def test_this_year_is_allowed(self):
        self.assertEqual(store.clean_book({"title": "x", "pub_year": date.today().year})["pub_year"], date.today().year)

    def test_future_year_is_rejected(self):
        with self.assertRaisesRegex(store.ValidationError, "publication year can't be in the future"):
            store.clean_book({"title": "x", "pub_year": date.today().year + 1})


class ReadBeforePublished(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def test_reading_before_publication_is_rejected(self):
        for field in ("started_on", "finished_on"):
            with self.assertRaisesRegex(store.ValidationError, "before the book was published in 2010"):
                store.create_book(self.conn, {"title": "x", "pub_year": 2010, "readings": [{field: "2009-12-31"}]})

    def test_reading_in_the_publication_year_is_allowed(self):
        book = store.create_book(self.conn, {"title": "x", "pub_year": 2010, "readings": [{"finished_on": "2010-01-01"}]})
        self.assertEqual(len(book["readings"]), 1)

    def test_editing_checks_it_too(self):
        book = store.create_book(self.conn, {"title": "x", "readings": [{"finished_on": "2005-06-01"}]})
        with self.assertRaises(store.ValidationError):
            store.update_book(self.conn, book["id"], dict(book, pub_year=2010))

    def test_without_a_publication_year_any_past_date_is_fine(self):
        book = store.create_book(self.conn, {"title": "x", "readings": [{"finished_on": "1950-06-01"}]})
        self.assertEqual(book["readings"][0]["finished_on"], "1950-06-01")


if __name__ == "__main__":
    unittest.main()
