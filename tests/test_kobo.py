import sqlite3
import tempfile
import unittest
from pathlib import Path

import kobo
import store


def make_conn():
    conn = store.connect(":memory:")
    store.init_db(conn)
    return conn


def device(title, status="pending", on_device=True):
    return {"title": title, "status": status, "on_device": on_device}


class ReadDevice(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "KoboReader.sqlite"
        conn = sqlite3.connect(str(self.path))
        conn.executescript("""
            CREATE TABLE content (ContentType TEXT, Title TEXT, ReadStatus INT, IsDownloaded TEXT);
            INSERT INTO content VALUES
                ('6', 'Unread', 0, 'true'), ('6', 'Started', 1, 'true'),
                ('6', 'Finished', 2, 'true'), ('6', 'Remote', 0, 'false'),
                ('9', 'A chapter', 2, 'true'), ('6', '  ', 2, 'true'), ('6', 'Odd', 7, 'true');
        """)
        conn.close()

    def test_only_books_with_a_known_status_are_read(self):
        self.assertEqual(kobo.read_books(self.path), [
            device("Unread"), device("Started", "reading"), device("Finished", "read"),
            device("Remote", on_device=False),
        ])

    def test_the_device_file_is_not_changed(self):
        before = self.path.read_bytes()
        kobo.read_books(self.path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], [self.path.name])

    def test_missing_device_explains_what_to_do(self):
        with self.assertRaisesRegex(kobo.KoboError, "Plug it in"):
            kobo.read_books(self.path.parent / "absent.sqlite")


class TitleMatching(unittest.TestCase):
    def test_ignores_accents_capitals_and_spacing(self):
        self.assertEqual(store.title_key("  El  OTOÑO "), store.title_key("el otono"))

    def test_different_titles_stay_different(self):
        self.assertNotEqual(store.title_key("Dune"), store.title_key("Dune II"))


class Preview(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def add(self, title, status="pending"):
        return store.create_book(self.conn, {"title": title, "status": status})["id"]

    def preview(self, *books):
        return store.kobo_preview(self.conn, list(books))

    def test_new_book_is_selected(self):
        addition = self.preview(device("New", "read"))["additions"][0]
        self.assertEqual((addition["title"], addition["status"], addition["selected"]), ("New", "read", True))

    def test_preview_saves_nothing(self):
        self.preview(device("New"))
        self.assertEqual(store.list_books(self.conn), [])

    def test_not_downloaded_is_offered_but_not_selected(self):
        addition = self.preview(device("Remote", on_device=False))["additions"][0]
        self.assertFalse(addition["selected"])
        self.assertIn("not downloaded", addition["note"])

    def test_same_status_counts_as_unchanged(self):
        self.add("Same", "read")
        result = self.preview(device("same", "read"))
        self.assertEqual((result["additions"], result["changes"], result["unchanged"]), ([], [], 1))

    def test_moving_forward_is_selected(self):
        book_id = self.add("Book", "reading")
        change = self.preview(device("BOOK", "read"))["changes"][0]
        self.assertEqual((change["book_id"], change["from"], change["to"], change["selected"]),
                         (book_id, "reading", "read", True))

    def test_moving_back_is_shown_but_not_selected(self):
        self.add("Book", "read")
        self.assertFalse(self.preview(device("Book", "reading"))["changes"][0]["selected"])

    def test_abandoned_is_shown_but_not_selected(self):
        self.add("Book", "abandoned")
        change = self.preview(device("Book", "reading"))["changes"][0]
        self.assertFalse(change["selected"])
        self.assertIn("Abandoned", change["note"])

    def test_title_twice_on_the_kobo_is_left_to_the_user(self):
        additions = self.preview(device("Twin"), device("twin", "read"))["additions"]
        self.assertEqual([item["selected"] for item in additions], [False, False])

    def test_title_twice_in_the_library_is_left_to_the_user(self):
        self.add("Twin")
        self.add("Twin")
        changes = self.preview(device("Twin", "read"))["changes"]
        self.assertEqual([item["selected"] for item in changes], [False, False])


class Apply(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()

    def test_new_books_have_only_title_and_status_and_need_review(self):
        store.kobo_apply(self.conn, {"additions": [{"title": "New", "status": "read"}], "changes": []})
        book = store.list_books(self.conn)[0]
        self.assertEqual((book["title"], book["status"], book["needs_review"]), ("New", "read", 1))
        self.assertEqual((book["author"], book["genre"], book["category"], book["readings"]),
                         (None, None, None, []))

    def test_changes_touch_only_the_status(self):
        book = store.create_book(self.conn, {"title": "Mine", "author": "Ann", "genre": "Crime", "status": "reading"})
        result = store.kobo_apply(self.conn, {"changes": [{"book_id": book["id"], "status": "read"}]})
        updated = store.get_book(self.conn, book["id"])
        self.assertEqual(result, {"added": 0, "updated": 1})
        self.assertEqual((updated["status"], updated["author"], updated["genre"], updated["needs_review"]),
                         ("read", "Ann", "Crime", 0))

    def test_syncing_again_adds_nothing_new(self):
        store.kobo_apply(self.conn, {"additions": [{"title": "New", "status": "read"}]})
        result = store.kobo_preview(self.conn, [device("New", "read")])
        self.assertEqual((result["additions"], result["changes"], result["unchanged"]), ([], [], 1))

    def test_a_bad_item_saves_nothing(self):
        with self.assertRaises(store.NotFound):
            store.kobo_apply(self.conn, {
                "additions": [{"title": "New", "status": "read"}],
                "changes": [{"book_id": 999, "status": "read"}],
            })
        self.assertEqual(store.list_books(self.conn), [])

    def test_rejects_bad_input(self):
        for bad in (None, {"additions": "x"}, {"additions": ["x"]}, {"additions": [{"title": " "}]},
                    {"changes": [{"book_id": True, "status": "read"}]},
                    {"changes": [{"book_id": 1, "status": "lost"}]}):
            with self.assertRaises(store.ValidationError, msg=str(bad)):
                store.kobo_apply(self.conn, bad)


class ReviewMark(unittest.TestCase):
    def setUp(self):
        self.conn = make_conn()
        store.kobo_apply(self.conn, {"additions": [{"title": "New", "status": "pending"}]})
        self.book = store.list_books(self.conn)[0]

    def test_quick_status_change_keeps_the_mark(self):
        updated = store.update_book(self.conn, self.book["id"], dict(self.book, status="reading"))
        self.assertEqual(updated["needs_review"], 1)

    def test_saving_the_form_clears_the_mark(self):
        updated = store.update_book(self.conn, self.book["id"], dict(self.book, reviewed=True))
        self.assertEqual(updated["needs_review"], 0)

    def test_books_added_by_hand_are_not_marked(self):
        self.assertEqual(store.create_book(self.conn, {"title": "Typed"})["needs_review"], 0)


class MigrationFromVersion5(unittest.TestCase):
    def test_existing_books_are_kept_and_not_marked(self):
        conn = store.connect(":memory:")
        conn.executescript(
            store.BOOKS_TABLE.format(name="books") + store.READINGS_TABLE + store.WIDGETS_TABLE + """
            ALTER TABLE books ADD COLUMN origin_detail TEXT;
            ALTER TABLE books ADD COLUMN language TEXT;
            ALTER TABLE books ADD COLUMN author_nobel INTEGER;
            INSERT INTO books (id, title, genre) VALUES (1, 'Kept', 'Tale');
            PRAGMA user_version = 5;
            """
        )
        store.init_db(conn)
        book = store.get_book(conn, 1)
        self.assertEqual((book["title"], book["genre"], book["needs_review"]), ("Kept", "Tale", 0))
        self.assertEqual(store.schema_version(conn), store.SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
