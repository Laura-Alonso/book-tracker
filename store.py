"""SQLite storage, validation and dashboard statistics."""
import json
import re
import shutil
import sqlite3
import unicodedata
from collections import Counter, namedtuple
from datetime import date, timedelta

import places

STATUSES = ("pending", "reading", "read", "abandoned")
GENRES = {
    "Fiction": (
        "History", "Drama", "Science fiction", "Contemporary",
        "Dystopia/Utopia", "Fantasy", "Existential", "Mystery", "Tale",
        "Heritage", "Adventure", "Humor", "Crime",
    ),
    "Non-fiction": ("Philosophy", "Psychology", "Science", "Anthropology", "Scientific dissemination"),
}
CATEGORIES = tuple(GENRES)
ALL_GENRES = tuple(genre for genres in GENRES.values() for genre in genres)
# The languages the user reads in, in the order they chose.
LANGUAGES = ("Spanish", "Portuguese", "English")
# Stored in origin and origin_detail when the answer is "none", which is
# different from NULL (not answered yet). Charts and suggestions skip it.
NO_ORIGIN = "none"
ORIGINS = ("gift", "recommendation", NO_ORIGIN)
FORMATS = ("Paper", "Ebook", "Audiobook")
MAX_READINGS = 100
SCHEMA_VERSION = 18
SAGA_CATALOG_DAYS = 30

BOOK_COLUMNS = (
    "title", "author", "status", "pages", "category", "genre", "language",
    "country", "author_nobel", "pub_year", "rating", "origin", "origin_detail",
    "isbn", "cover_url", "ol_key", "quote", "notes", "synopsis",
    "saga", "saga_number",
)

# The tables below describe schema version 2. New databases are created at
# that version and then go through the same migrations as existing ones.

BOOKS_TABLE = """
CREATE TABLE {name} (
    id           INTEGER PRIMARY KEY,
    title        TEXT NOT NULL,
    author       TEXT,
    status       TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'reading', 'read', 'abandoned')),
    pages        INTEGER,
    category     TEXT,
    genre        TEXT,
    country      TEXT,
    pub_year     INTEGER,
    rating       REAL,
    origin       TEXT,
    isbn         TEXT,
    cover_url    TEXT,
    ol_key       TEXT,
    quote        TEXT,
    notes        TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

READINGS_TABLE = """
CREATE TABLE readings (
    id          INTEGER PRIMARY KEY,
    book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    started_on  TEXT,
    finished_on TEXT,
    place       TEXT,
    format      TEXT
);
CREATE INDEX readings_book ON readings(book_id);
"""

WIDGETS_TABLE = """
CREATE TABLE widgets (
    id        INTEGER PRIMARY KEY,
    dimension TEXT NOT NULL,
    metric    TEXT NOT NULL,
    position  INTEGER NOT NULL
);
"""

# Version 1 kept one set of dates on the book, plus a current page.
MIGRATE_1_TO_2 = (
    "BEGIN;"
    + READINGS_TABLE
    + """
    INSERT INTO readings (book_id, started_on, finished_on)
        SELECT id, started_on, finished_on FROM books
        WHERE started_on IS NOT NULL OR finished_on IS NOT NULL;
    """
    + BOOKS_TABLE.format(name="books_new")
    + """
    INSERT INTO books_new (id, title, author, status, pages, genre, country,
                           pub_year, rating, isbn, cover_url, ol_key, notes, created_at)
        SELECT id, title, author, status, pages, genre, country,
               pub_year, rating, isbn, cover_url, ol_key, notes, created_at
        FROM books;
    DROP TABLE books;
    ALTER TABLE books_new RENAME TO books;
    PRAGMA user_version = 2;
    COMMIT;
    """
)

MIGRATE_2_TO_3 = """
BEGIN;
ALTER TABLE books ADD COLUMN origin_detail TEXT;
UPDATE readings SET format = 'Paper' WHERE format IN ('Paperback', 'Hardcover');
PRAGMA user_version = 3;
COMMIT;
"""

# Genres became a fixed list. Names are written out because this describes the
# list as it was at version 4, even if GENRES changes later. author_nobel stays
# NULL until an author has been looked up, which is different from 0 (no prize).
MIGRATE_3_TO_4 = """
BEGIN;
ALTER TABLE books ADD COLUMN language TEXT;
ALTER TABLE books ADD COLUMN author_nobel INTEGER;
UPDATE books SET genre = 'Crime' WHERE genre = 'Mystery & crime';
UPDATE books SET genre = 'Mystery' WHERE genre = 'Thriller';
UPDATE books SET genre = NULL WHERE genre NOT IN (
    'Historical fiction', 'Drama', 'Science fiction', 'Contemporary',
    'Dystopia/Utopia', 'Fantasy', 'Existential', 'Mystery', 'Short stories',
    'Slice of life', 'Adventure', 'Humor', 'Crime',
    'Philosophy', 'Psychology', 'Science', 'Anthropology', 'Popular science'
);
UPDATE books SET genre = NULL
    WHERE (category = 'Fiction' AND genre IN
              ('Philosophy', 'Psychology', 'Science', 'Anthropology', 'Popular science'))
       OR (category = 'Non-fiction' AND genre NOT IN
              ('Philosophy', 'Psychology', 'Science', 'Anthropology', 'Popular science'));
UPDATE books SET category = CASE
        WHEN genre IN ('Philosophy', 'Psychology', 'Science', 'Anthropology', 'Popular science')
        THEN 'Non-fiction' ELSE 'Fiction' END
    WHERE category IS NULL AND genre IS NOT NULL;
PRAGMA user_version = 4;
COMMIT;
"""

MIGRATE_4_TO_5 = """
BEGIN;
UPDATE books SET genre = 'History' WHERE genre = 'Historical fiction';
UPDATE books SET genre = 'Tale' WHERE genre = 'Short stories';
UPDATE books SET genre = 'Heritage' WHERE genre = 'Slice of life';
UPDATE books SET genre = 'Scientific dissemination' WHERE genre = 'Popular science';
PRAGMA user_version = 5;
COMMIT;
"""

MIGRATE_5_TO_6 = """
BEGIN;
ALTER TABLE books ADD COLUMN needs_review INTEGER NOT NULL DEFAULT 0;
PRAGMA user_version = 6;
COMMIT;
"""

# Charts gained types: a plain breakdown, two years compared, or two values
# compared. options holds the years or values as JSON.
MIGRATE_6_TO_7 = """
BEGIN;
ALTER TABLE widgets ADD COLUMN kind TEXT NOT NULL DEFAULT 'chart';
ALTER TABLE widgets ADD COLUMN options TEXT NOT NULL DEFAULT '{}';
PRAGMA user_version = 7;
COMMIT;
"""

# A book can belong to a saga, with its place in it (2.5 allows in-between novellas).
MIGRATE_7_TO_8 = """
BEGIN;
ALTER TABLE books ADD COLUMN saga TEXT;
ALTER TABLE books ADD COLUMN saga_number REAL;
PRAGMA user_version = 8;
COMMIT;
"""

# Each saga's full book list from Wikidata, kept so the Sagas page doesn't ask
# again every time it opens. key is the saga name in title_key form.
MIGRATE_8_TO_9 = """
BEGIN;
CREATE TABLE saga_catalog (
    key        TEXT PRIMARY KEY,
    data       TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
PRAGMA user_version = 9;
COMMIT;
"""

# Saga numbers became whole numbers. Decimals round down, so a 0.5 prequel
# becomes 0 and still comes first. Saved saga lists are dropped so they are
# fetched again under the same rule.
MIGRATE_9_TO_10 = """
BEGIN;
UPDATE books SET saga_number = CAST(saga_number AS INTEGER) WHERE saga_number IS NOT NULL;
UPDATE books SET saga_number = 0 WHERE saga_number < 0;
DELETE FROM saga_catalog;
PRAGMA user_version = 10;
COMMIT;
"""

# Settings each reader chooses, like their own Google Books key. They live in
# the database, which is never committed, so a key never reaches git.
MIGRATE_10_TO_11 = """
BEGIN;
CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
PRAGMA user_version = 11;
COMMIT;
"""

# Lists fetched from outside and kept for a while, like every Nobel laureate
# in Literature for the reading challenges. key names the list.
MIGRATE_14_TO_15 = """
BEGIN;
CREATE TABLE IF NOT EXISTS reference_lists (
    key        TEXT PRIMARY KEY,
    data       TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
PRAGMA user_version = 15;
COMMIT;
"""

# Book suggestions. The last ones asked for are "new", and dismissed ones are
# kept so they never come back. taste has at most one row: what the reader
# seems to enjoy, with edited = 1 once they correct it themselves.
MIGRATE_15_TO_16 = """
BEGIN;
CREATE TABLE IF NOT EXISTS suggestions (
    id         INTEGER PRIMARY KEY,
    status     TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'dismissed')),
    kind       TEXT NOT NULL CHECK (kind IN ('safe', 'explore')),
    title      TEXT NOT NULL,
    original_title TEXT,
    author     TEXT NOT NULL,
    reason     TEXT,
    genre      TEXT,
    pages      INTEGER,
    pub_year   INTEGER,
    cover_url  TEXT,
    ol_key     TEXT,
    checked    INTEGER NOT NULL,
    created_on TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS taste (
    id     INTEGER PRIMARY KEY CHECK (id = 1),
    text   TEXT NOT NULL,
    edited INTEGER NOT NULL
);
PRAGMA user_version = 16;
COMMIT;
"""


def _add_suggestion_mode(conn):
    """Version 17: what each suggestion was asked for, like trends or a surprise."""
    with conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(suggestions)")]
        if "mode" not in columns:
            conn.execute("ALTER TABLE suggestions ADD COLUMN mode TEXT NOT NULL DEFAULT 'taste'")
        conn.execute("PRAGMA user_version = 17")


def _add_synopsis(conn):
    """Version 18: a catalog's synopsis has its own place, apart from the reader's notes."""
    with conn:
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(books)")]
        if "synopsis" not in columns:
            conn.execute("ALTER TABLE books ADD COLUMN synopsis TEXT")
        conn.execute("PRAGMA user_version = 18")


# The dashboard the user asked for on 2026-12-02, fixed: charts can't be
# added, moved or edited. Versions 12 to 14 put these in place. Each is
# (kind, dimension, metric).
DASHBOARD_LAYOUT = (
    ("calendar", "finish_month", "books"),
    ("stack", "genre", "books"),
    ("donut", "language", "books"),
    ("donut", "format", "reads"),
    ("stack", "length", "books"),
    ("dots", "pub_decade", "books"),
    ("people", "origin_detail", "books"),
    ("heat", "pub_year", "books"),
    ("chart", "country", "books"),
)


def _apply_layout(conn, version):
    with conn:
        conn.execute("DELETE FROM widgets")
        conn.executemany(
            "INSERT INTO widgets (kind, dimension, metric, options, position) VALUES (?, ?, ?, '{}', ?)",
            [(kind, dimension, metric, position) for position, (kind, dimension, metric) in enumerate(DASHBOARD_LAYOUT)],
        )
        conn.execute("PRAGMA user_version = {:d}".format(version))

# Charts of version 2, which new databases start from before upgrading.
DEFAULT_WIDGETS = (
    ("finish_month", "pages"),
    ("finish_year", "books"),
    ("genre", "books"),
    ("author", "books"),
    ("country", "books"),
    ("pub_decade", "books"),
)


class ValidationError(ValueError):
    pass


class NotFound(LookupError):
    pass


# --- Dashboard vocabulary -------------------------------------------------
#
# To add a new breakdown, add one entry to DIMENSIONS (and a column to the
# books table if it needs new data). The dashboard picks it up automatically.
#
# kind: "category" draws ranked bars, "ordered" draws columns along an axis,
#       "map" draws the world map, shaded by value (keys must be place names).
# step: for ordered dimensions, the spacing used to show empty periods as
#       zeros ("month" for YYYY-MM keys, otherwise an integer).
#
# Dimensions are computed over SLICE, so they can use book columns and the
# reading columns (started_on, finished_on, place, format).

Dimension = namedtuple("Dimension", "label sql kind step format")
Metric = namedtuple("Metric", "label sql requires additive")

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _month_label(key):
    year, month = key.split("-")
    return "{} {}".format(MONTHS[int(month) - 1], year)


def _length_label(key):
    if key >= 800:
        return "800+ pages"
    if key == 0:
        return "Under 100 pages"
    return "{}–{} pages".format(key, key + 99)


def _capitalized(key):
    return key.capitalize()


def _rating_label(key):
    return "5 ★" if key >= 5 else "{0}–{0}.9 ★".format(key)


DIMENSIONS = {
    "category": Dimension("Fiction or non-fiction", "category", "category", None, str),
    "genre": Dimension("Genre", "genre", "category", None, str),
    "language": Dimension("Language", "language", "category", None, str),
    "author": Dimension("Author", "author", "category", None, str),
    "saga": Dimension("Saga", "saga", "category", None, str),
    "country": Dimension("Author's country", "country", "map", None, str),
    "continent": Dimension("Author's continent", "continent(country)", "map", None, str),
    "status": Dimension("Status", "status", "category", None, _capitalized),
    "origin": Dimension("Gift or recommendation", "NULLIF(origin, 'none')", "category", None, _capitalized),
    "origin_detail": Dimension(
        "Who or where it came from", "NULLIF(origin_detail, 'none')", "category", None, str,
    ),
    "place": Dimension("Place read", "place", "category", None, str),
    "format": Dimension("Format", "format", "category", None, str),
    "pub_year": Dimension("Publication year", "pub_year", "ordered", 1, str),
    "pub_decade": Dimension(
        "Publication decade", "(pub_year / 10) * 10", "ordered", 10,
        lambda key: "{}s".format(key),
    ),
    "finish_month": Dimension(
        "Month finished", "substr(finished_on, 1, 7)", "ordered", "month",
        _month_label,
    ),
    "finish_month_of_year": Dimension(
        "Month of the year", "CAST(substr(finished_on, 6, 2) AS INTEGER)", "ordered", 1,
        lambda key: MONTHS[key - 1],
    ),
    "finish_year": Dimension(
        "Year finished", "CAST(substr(finished_on, 1, 4) AS INTEGER)",
        "ordered", 1, str,
    ),
    "length": Dimension(
        "Book length", "MIN((pages / 100) * 100, 800)", "ordered", 100,
        _length_label,
    ),
    "rating": Dimension("Rating", "CAST(rating AS INTEGER)", "ordered", 1, _rating_label),
}

# Metrics are computed per book within each group: "pages" counts a book once
# per finished reading, while averages count each book once however often it
# was read.
METRICS = {
    "books": Metric("Books", "COUNT(*)", None, True),
    "reads": Metric("Readings", "SUM(reads)", None, True),
    "pages": Metric("Pages", "SUM(pages * MAX(reads, 1))", "pages", True),
    "avg_pages": Metric("Average length", "ROUND(AVG(pages))", "pages", False),
    "avg_rating": Metric("Average rating", "ROUND(AVG(rating), 1)", "rating", False),
}

# One row per finished reading, or one row for a book with none finished yet.
# Every reading of a Read book is finished, even when nobody knows the date.
SLICE = """
WITH slice AS (
    SELECT b.*, r.started_on, r.finished_on, r.place, r.format, 1 AS finished
    FROM books b JOIN readings r ON r.book_id = b.id
    WHERE r.finished_on IS NOT NULL OR b.status = 'read'
    UNION ALL
    SELECT b.*, NULL, NULL, NULL, NULL, 0
    FROM books b
    WHERE NOT EXISTS (
        SELECT 1 FROM readings r
        WHERE r.book_id = b.id AND (r.finished_on IS NOT NULL OR b.status = 'read')
    )
)
"""


# --- Connection -----------------------------------------------------------

def connect(path):
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    # Lets dashboard queries group countries into continents.
    conn.create_function("continent", 1, places.continent_of, deterministic=True)
    return conn


def schema_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _create_schema(conn):
    """Create everything once, so deleted default widgets stay deleted."""
    conn.executescript(
        "BEGIN;"
        + BOOKS_TABLE.format(name="books")
        + READINGS_TABLE
        + WIDGETS_TABLE
        + "COMMIT;"
    )
    conn.executemany(
        "INSERT INTO widgets (dimension, metric, position) VALUES (?, ?, ?)",
        [(d, m, i) for i, (d, m) in enumerate(DEFAULT_WIDGETS)],
    )
    conn.execute("PRAGMA user_version = 2")
    conn.commit()


def init_db(conn):
    version = schema_version(conn)
    if version == 0:
        _create_schema(conn)
        version = 2
    if version == 1:
        # With foreign keys on, dropping the old books table would delete the
        # readings just copied. This pragma has no effect inside a transaction.
        conn.execute("PRAGMA foreign_keys = OFF")
        try:
            conn.executescript(MIGRATE_1_TO_2)
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
        version = 2
    if version == 2:
        conn.executescript(MIGRATE_2_TO_3)
        version = 3
    if version == 3:
        conn.executescript(MIGRATE_3_TO_4)
        version = 4
    if version == 4:
        conn.executescript(MIGRATE_4_TO_5)
        version = 5
    if version == 5:
        conn.executescript(MIGRATE_5_TO_6)
        version = 6
    if version == 6:
        conn.executescript(MIGRATE_6_TO_7)
        version = 7
    if version == 7:
        conn.executescript(MIGRATE_7_TO_8)
        version = 8
    if version == 8:
        conn.executescript(MIGRATE_8_TO_9)
        version = 9
    if version == 9:
        conn.executescript(MIGRATE_9_TO_10)
        version = 10
    if version == 10:
        conn.executescript(MIGRATE_10_TO_11)
        version = 11
    if version in (11, 12, 13):
        # Versions 12 and 13 had drafts of the layout. All get the current one.
        _apply_layout(conn, 14)
        version = 14
    if version == 14:
        conn.executescript(MIGRATE_14_TO_15)
        version = 15
    if version == 15:
        conn.executescript(MIGRATE_15_TO_16)
        version = 16
    if version == 16:
        _add_suggestion_mode(conn)
        version = 17
    if version == 17:
        _add_synopsis(conn)


def backup_if_upgrading(path):
    """Copy an existing database aside before its schema changes."""
    conn = connect(path)
    version = schema_version(conn)
    conn.close()
    if 0 < version < SCHEMA_VERSION:
        backup = path.with_name("{}.v{}.bak".format(path.name, version))
        if not backup.exists():
            shutil.copy2(str(path), str(backup))


# --- Validation -----------------------------------------------------------

def _text(data, field):
    value = data.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError("{} must be text".format(field))
    return value.strip() or None


def _integer(data, field, low, high):
    value = data.get(field)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("{} must be a whole number".format(field))
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError("{} must be a whole number".format(field))
    if not low <= number <= high:
        raise ValidationError("{} must be between {} and {}".format(field, low, high))
    return number


def _rating(data):
    value = data.get("rating")
    if value is None or value == "":
        return None
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
    if isinstance(value, bool):
        raise ValidationError("The rating must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError("The rating must be a number")
    if not 1 <= number <= 5:
        raise ValidationError("The rating must be between 1 and 5")
    if abs(round(number, 1) - number) > 1e-9:
        raise ValidationError("The rating can have at most one decimal, like 4.2")
    return round(number, 1)


def _publication_year(data):
    year = _integer(data, "pub_year", 0, 9999)
    if year is not None and year > date.today().year:
        raise ValidationError("The publication year can't be in the future")
    return year


EARLIEST_DATE = date(1900, 1, 1)
DATE_LABELS = {"started_on": "A start date", "finished_on": "A finish date"}


def _date(data, field):
    value = _text(data, field)
    if value is None:
        return None
    label = DATE_LABELS.get(field, field)
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise ValidationError("{} must be a date like 2026-01-31".format(label))
    if day > date.today():
        raise ValidationError("{} can't be in the future".format(label))
    if day < EARLIEST_DATE:
        raise ValidationError("{} can't be before {}".format(label, EARLIEST_DATE.year))
    return day.isoformat()


def _check_readings_after_publication(book, readings):
    """A book can't be read before it was published."""
    published = book["pub_year"]
    if published is None:
        return
    for reading in readings:
        for field in ("started_on", "finished_on"):
            if reading[field] and int(reading[field][:4]) < published:
                raise ValidationError("{} is before the book was published in {}".format(
                    DATE_LABELS[field], published))


def _choice(data, field, options, label):
    value = _text(data, field)
    if value is not None and value not in options:
        raise ValidationError("Unknown {}: {}".format(label, value))
    return value


def _flag(data, field):
    """Return 1, 0, or None when the answer isn't known yet."""
    value = data.get(field)
    if value is None or value == "":
        return None
    if value not in (True, False):  # 1 and 0 compare equal to these
        raise ValidationError("{} must be yes or no".format(field))
    return int(value)


def _category_and_genre(data):
    category = _choice(data, "category", CATEGORIES, "category")
    genre = _choice(data, "genre", ALL_GENRES, "genre")
    if genre is None:
        return category, None
    owner = next(name for name, genres in GENRES.items() if genre in genres)
    if category not in (None, owner):
        raise ValidationError("{} is a genre of {}, not {}".format(genre, owner, category))
    return owner, genre


def clean_readings(items):
    if items is None:
        return []
    if not isinstance(items, list) or len(items) > MAX_READINGS:
        raise ValidationError("Readings must be a list of at most {}".format(MAX_READINGS))
    readings = []
    for item in items:
        if not isinstance(item, dict):
            raise ValidationError("Expected a reading object")
        reading = {
            "started_on": _date(item, "started_on"),
            "finished_on": _date(item, "finished_on"),
            "place": _text(item, "place"),
            "format": _choice(item, "format", FORMATS, "format"),
        }
        if reading["started_on"] and reading["finished_on"] and reading["finished_on"] < reading["started_on"]:
            raise ValidationError("A finish date is before its start date")
        if any(reading.values()):
            readings.append(reading)
    return readings


def clean_book(data):
    if not isinstance(data, dict):
        raise ValidationError("Expected a book object")
    title = _text(data, "title")
    if not title:
        raise ValidationError("A title is required")
    status = data.get("status") or "pending"
    if status not in STATUSES:
        raise ValidationError("Unknown status: {}".format(status))

    category, genre = _category_and_genre(data)
    book = {
        "title": title,
        "status": status,
        "pages": _integer(data, "pages", 1, 100000),
        "pub_year": _publication_year(data),
        "rating": _rating(data),
        "category": category,
        "genre": genre,
        "language": _choice(data, "language", LANGUAGES, "language"),
        "author_nobel": _flag(data, "author_nobel"),
        "origin": _choice(data, "origin", ORIGINS, "origin"),
    }
    for field in ("author", "country", "origin_detail", "isbn", "cover_url", "ol_key", "quote", "notes", "synopsis"):
        book[field] = _text(data, field)
    if book["origin"] == NO_ORIGIN:
        book["origin_detail"] = NO_ORIGIN
    book["saga"] = _text(data, "saga")
    book["saga_number"] = _saga_number(data)
    if book["saga_number"] is not None and book["saga"] is None:
        raise ValidationError("Add the saga's name to go with its number")
    return book


def _saga_number(data):
    """A whole number, as the user asked: 0 for a prequel, then 1, 2, 3…"""
    value = data.get("saga_number")
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("The number in the saga must be a whole number, like 3")
    try:
        number = float(str(value).strip().replace(",", "."))
    except ValueError:
        raise ValidationError("The number in the saga must be a whole number, like 3")
    if number != int(number):
        raise ValidationError("The number in the saga must be a whole number, like 3")
    if not 0 <= number <= 1000:
        raise ValidationError("The number in the saga must be between 0 and 1000")
    return int(number)


# --- Books ----------------------------------------------------------------

def _attach_readings(conn, books):
    by_book = {book["id"]: book for book in books}
    for book in books:
        book["readings"] = []
    # Unfinished readings have no finish date, and belong after finished ones.
    rows = conn.execute(
        "SELECT id, book_id, started_on, finished_on, place, format FROM readings"
        " ORDER BY COALESCE(finished_on, started_on, '9999'), id"
    )
    for row in rows:
        book = by_book.get(row["book_id"])
        if book is not None:
            reading = dict(row)
            del reading["book_id"]
            book["readings"].append(reading)
    return books


def list_books(conn):
    rows = conn.execute("SELECT * FROM books ORDER BY created_at DESC, id DESC")
    return _attach_readings(conn, [dict(row) for row in rows])


def known_author(conn, author):
    """What the library already knows about an author, with None for the unknown."""
    def latest(column):
        row = conn.execute(
            "SELECT {0} FROM books WHERE author = ? AND {0} IS NOT NULL"
            " ORDER BY id DESC LIMIT 1".format(column),
            (author,),
        ).fetchone()
        return row[0] if row else None

    nobel = latest("author_nobel")
    return {"country": latest("country"), "nobel": None if nobel is None else bool(nobel)}


def get_book(conn, book_id):
    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        raise NotFound("Book not found")
    return _attach_readings(conn, [dict(row)])[0]


def _save_readings(conn, book_id, readings):
    conn.execute("DELETE FROM readings WHERE book_id = ?", (book_id,))
    conn.executemany(
        "INSERT INTO readings (book_id, started_on, finished_on, place, format)"
        " VALUES (?, ?, ?, ?, ?)",
        [(book_id, r["started_on"], r["finished_on"], r["place"], r["format"]) for r in readings],
    )


def create_book(conn, data):
    book = clean_book(data)
    readings = clean_readings(data.get("readings"))
    _check_readings_after_publication(book, readings)
    columns = ", ".join(BOOK_COLUMNS)
    marks = ", ".join("?" for _ in BOOK_COLUMNS)
    cursor = conn.execute(
        "INSERT INTO books ({}) VALUES ({})".format(columns, marks),
        [book[c] for c in BOOK_COLUMNS],
    )
    _save_readings(conn, cursor.lastrowid, readings)
    conn.commit()
    return get_book(conn, cursor.lastrowid)


def update_book(conn, book_id, data):
    book = clean_book(data)
    readings = clean_readings(data.get("readings"))
    _check_readings_after_publication(book, readings)
    assignments = ", ".join("{} = ?".format(c) for c in BOOK_COLUMNS)
    cursor = conn.execute(
        "UPDATE books SET {} WHERE id = ?".format(assignments),
        [book[c] for c in BOOK_COLUMNS] + [book_id],
    )
    if cursor.rowcount == 0:
        raise NotFound("Book not found")
    _save_readings(conn, book_id, readings)
    # Only the edit form sends this, so a quick status change keeps the mark.
    if data.get("reviewed") is True:
        conn.execute("UPDATE books SET needs_review = 0 WHERE id = ?", (book_id,))
    conn.commit()
    return get_book(conn, book_id)


def delete_book(conn, book_id):
    cursor = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Book not found")


# --- Several books at once ------------------------------------------------

MAX_BATCH = 5000
# Kept well under SQLite's limit on "?" placeholders in one statement.
ID_CHUNK = 500
BATCH_STATUSES = ("read", "reading", "pending")


class BatchError(ValidationError):
    """Some books in a batch break a rule. Lists them, and nothing is saved."""

    def __init__(self, message, problems):
        super().__init__(message)
        self.problems = problems


def _book_ids(data):
    ids = data.get("ids") if isinstance(data, dict) else None
    if not isinstance(ids, list) or not ids or not all(type(i) is int for i in ids):
        raise ValidationError("Choose at least one book")
    if len(ids) > MAX_BATCH:
        raise ValidationError("Choose at most {} books at a time".format(MAX_BATCH))
    return list(dict.fromkeys(ids))


def _chunks(ids):
    for start in range(0, len(ids), ID_CHUNK):
        chunk = ids[start:start + ID_CHUNK]
        yield chunk, ", ".join("?" for _ in chunk)


def _books_by_id(conn, ids):
    books = []
    for chunk, marks in _chunks(ids):
        rows = conn.execute("SELECT * FROM books WHERE id IN ({})".format(marks), chunk)
        books.extend(dict(row) for row in rows)
    if len(books) != len(ids):
        raise NotFound("Some of these books no longer exist. Reload the page and try again.")
    by_id = {book["id"]: book for book in _attach_readings(conn, books)}
    return [by_id[book_id] for book_id in ids]


def _readings_for_status(book, status, finished_on):
    """The same date changes as the status menu on a single book."""
    readings = [dict(reading) for reading in book["readings"]]
    unfinished = next((reading for reading in readings if not reading["finished_on"]), None)
    # Without a date, Read leaves the readings alone, like the Kobo sync does.
    if status == "read" and finished_on:
        if unfinished:
            unfinished["finished_on"] = finished_on
        elif not readings:
            readings.append({"finished_on": finished_on})
    # Going back to Reading on a finished book starts a re-read.
    # So does a book read at an unknown date: its undated reading is a past one.
    past = book["status"] == "read" and unfinished and not unfinished["started_on"]
    if status == "reading" and (not unfinished or past):
        readings.append({"started_on": date.today().isoformat()})
    # Pending keeps every date: they are a record of past readings.
    return readings


def set_status_of_books(conn, data):
    """Give several books one status. Either every book changes or none does."""
    ids = _book_ids(data)
    status = data.get("status")
    if status not in BATCH_STATUSES:
        raise ValidationError("Choose Read, Reading or Pending")
    finished_on = _date(data, "finished_on") if status == "read" else None

    changes, problems, unchanged = [], [], 0
    for book in _books_by_id(conn, ids):
        if book["status"] == status:
            unchanged += 1
            continue
        try:
            readings = clean_readings(_readings_for_status(book, status, finished_on))
            _check_readings_after_publication(book, readings)
            dates_changed = readings != clean_readings(book["readings"])
        except ValidationError as error:
            problems.append({"id": book["id"], "title": book["title"], "error": str(error)})
            continue
        changes.append((book["id"], readings if dates_changed else None))

    if problems:
        noun = "book breaks" if len(problems) == 1 else "books break"
        raise BatchError("{} {} a date rule, so nothing was changed".format(len(problems), noun), problems)

    # A quick status change keeps the To review mark, as it does for one book.
    with conn:
        for book_id, readings in changes:
            conn.execute("UPDATE books SET status = ? WHERE id = ?", (status, book_id))
            if readings is not None:
                _save_readings(conn, book_id, readings)
    return {"updated": len(changes), "unchanged": unchanged}


def delete_books(conn, data):
    """Delete several books, all of them or none."""
    ids = _book_ids(data)
    with conn:
        deleted = 0
        for chunk, marks in _chunks(ids):
            deleted += conn.execute("DELETE FROM books WHERE id IN ({})".format(marks), chunk).rowcount
        if deleted != len(ids):
            # Raising inside the block rolls the deletions back.
            raise NotFound("Some of these books no longer exist, so nothing was deleted. Reload the page and try again.")
    return {"deleted": deleted}


# --- Kobo sync ------------------------------------------------------------

READING_ORDER = {"pending": 0, "reading": 1, "read": 2}


def title_key(title):
    """Compare titles without caring about accents, capitals or spacing."""
    decomposed = unicodedata.normalize("NFKD", title)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


def _kobo_change(book, status, ambiguous_note):
    current = book["status"]
    note = ambiguous_note
    if current == "abandoned":
        note = note or "You marked this one as Abandoned."
    elif READING_ORDER[status] < READING_ORDER[current]:
        note = note or "This would move it back to an earlier status."
    return {
        "book_id": book["id"], "title": book["title"], "from": current, "to": status,
        "selected": note is None, "note": note,
    }


def kobo_preview(conn, device_books):
    """Compare what the Kobo reports with the library. Saves nothing."""
    library = {}
    for book in conn.execute("SELECT id, title, status FROM books ORDER BY id"):
        library.setdefault(title_key(book["title"]), []).append(book)
    copies = Counter(title_key(device["title"]) for device in device_books)

    additions, changes, unchanged = [], [], 0
    for device in device_books:
        key = title_key(device["title"])
        matches = library.get(key, [])
        repeated = "This title is on the Kobo more than once." if copies[key] > 1 else None
        if not matches:
            note = repeated or (None if device["on_device"] else "In your Kobo account, but not downloaded.")
            additions.append({
                "title": device["title"], "status": device["status"],
                "selected": note is None, "note": note,
            })
            continue
        many = "More than one book in your library has this title." if len(matches) > 1 else None
        for book in matches:
            if book["status"] == device["status"]:
                unchanged += 1
            else:
                changes.append(_kobo_change(book, device["status"], repeated or many))
    return {"additions": additions, "changes": changes, "unchanged": unchanged}


def _items(data, field):
    items = data.get(field, []) if isinstance(data, dict) else None
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValidationError("Expected a list of {}".format(field))
    return items


def kobo_apply(conn, data):
    """Save the choices made in the preview, either all of them or none."""
    additions = [
        clean_book({"title": item.get("title"), "status": item.get("status")})
        for item in _items(data, "additions")
    ]
    changes = []
    for item in _items(data, "changes"):
        book_id, status = item.get("book_id"), item.get("status")
        if type(book_id) is not int or status not in STATUSES:
            raise ValidationError("Unknown book or status in the Kobo changes")
        changes.append((status, book_id))

    columns = BOOK_COLUMNS + ("needs_review",)
    insert = "INSERT INTO books ({}) VALUES ({})".format(
        ", ".join(columns), ", ".join("?" for _ in columns)
    )
    with conn:
        for book in additions:
            conn.execute(insert, [book[column] for column in BOOK_COLUMNS] + [1])
        for status, book_id in changes:
            if conn.execute("UPDATE books SET status = ? WHERE id = ?", (status, book_id)).rowcount == 0:
                raise NotFound("Book not found")
    return {"added": len(additions), "updated": len(changes)}


def saga_catalog(conn, name):
    """A saga's saved book list, marked stale after SAGA_CATALOG_DAYS, or None."""
    row = conn.execute(
        "SELECT data, fetched_at FROM saga_catalog WHERE key = ?", (title_key(name),)
    ).fetchone()
    if row is None:
        return None
    fetched = date.fromisoformat(row["fetched_at"])
    return dict(json.loads(row["data"]), fetched_at=row["fetched_at"],
                stale=fetched < date.today() - timedelta(days=SAGA_CATALOG_DAYS))


REFERENCE_DAYS = 30


def reference_list(conn, key):
    """A saved list and when it was fetched, or None. stale is True after REFERENCE_DAYS."""
    row = conn.execute("SELECT data, fetched_at FROM reference_lists WHERE key = ?", (key,)).fetchone()
    if row is None:
        return None
    fetched = date.fromisoformat(row["fetched_at"])
    return {"items": json.loads(row["data"]), "fetched_at": row["fetched_at"],
            "stale": date.today() - fetched > timedelta(days=REFERENCE_DAYS)}


def save_reference_list(conn, key, items):
    today = date.today().isoformat()
    with conn:
        conn.execute(
            "INSERT INTO reference_lists (key, data, fetched_at) VALUES (?, ?, ?)"
            " ON CONFLICT(key) DO UPDATE SET data = excluded.data, fetched_at = excluded.fetched_at",
            (key, json.dumps(items), today),
        )
    return {"items": items, "fetched_at": today, "stale": False}


def save_saga_catalog(conn, name, data):
    fetched = date.today().isoformat()
    conn.execute(
        "INSERT OR REPLACE INTO saga_catalog (key, data, fetched_at) VALUES (?, ?, ?)",
        (title_key(name), json.dumps(data), fetched),
    )
    conn.commit()
    return dict(data, fetched_at=fetched, stale=False)


# --- Suggestions ------------------------------------------------------------

SUGGESTION_COLUMNS = ("mode", "kind", "title", "original_title", "author", "reason", "genre",
                      "pages", "pub_year", "cover_url", "ol_key", "checked")
TASTE_LIMIT = 1500


def suggestions(conn, status):
    rows = conn.execute("SELECT * FROM suggestions WHERE status = ? ORDER BY id", (status,))
    return [dict(row, checked=bool(row["checked"])) for row in rows]


def taste(conn):
    row = conn.execute("SELECT text, edited FROM taste").fetchone()
    return {"text": row["text"], "edited": bool(row["edited"])} if row else {"text": "", "edited": False}


def save_suggestions(conn, found):
    """Replace the last suggestions. A taste summary the reader corrected is kept."""
    today = date.today().isoformat()
    marks = ", ".join("?" for _ in SUGGESTION_COLUMNS)
    with conn:
        conn.execute("DELETE FROM suggestions WHERE status = 'new'")
        conn.executemany(
            "INSERT INTO suggestions ({}, created_on) VALUES ({}, ?)".format(", ".join(SUGGESTION_COLUMNS), marks),
            [[item.get(column) for column in SUGGESTION_COLUMNS] + [today] for item in found["books"]],
        )
        if found.get("taste"):
            conn.execute(
                "INSERT INTO taste (id, text, edited) VALUES (1, ?, 0)"
                " ON CONFLICT(id) DO UPDATE SET text = excluded.text WHERE edited = 0",
                (found["taste"],),
            )


def set_taste(conn, data):
    """The reader's own correction. Empty text goes back to Claude's next summary."""
    text = data.get("text") if isinstance(data, dict) else None
    if not isinstance(text, str) or len(text.strip()) > TASTE_LIMIT:
        raise ValidationError("Describe your taste in at most {} characters".format(TASTE_LIMIT))
    with conn:
        conn.execute("DELETE FROM taste")
        if text.strip():
            conn.execute("INSERT INTO taste (id, text, edited) VALUES (1, ?, 1)", (text.strip(),))
    return taste(conn)


def _suggestion(conn, data):
    number = data.get("id") if isinstance(data, dict) else None
    if not isinstance(number, int) or isinstance(number, bool):
        raise ValidationError("Expected a suggestion id")
    row = conn.execute("SELECT * FROM suggestions WHERE id = ?", (number,)).fetchone()
    if row is None:
        raise NotFound("Suggestion not found")
    return row


def keep_suggestion(conn, data):
    """Add a suggestion to the library as Pending.

    Its type and genre stay empty, because the user always chooses them.
    """
    row = _suggestion(conn, data)
    book = {field: row[field] for field in ("title", "author", "pages", "pub_year", "cover_url", "ol_key")}
    if book["pub_year"] is not None and not 0 <= book["pub_year"] <= date.today().year:
        book["pub_year"] = None
    # Not committed yet: create_book saves both changes together.
    conn.execute("DELETE FROM suggestions WHERE id = ?", (row["id"],))
    return create_book(conn, dict(book, status="pending"))


def dismiss_suggestion(conn, data):
    with conn:
        conn.execute("UPDATE suggestions SET status = 'dismissed' WHERE id = ?", (_suggestion(conn, data)["id"],))
    return {"ok": True}


def restore_suggestion(conn, data):
    """Undo a dismissal, so the book is shown again and can be suggested again."""
    with conn:
        conn.execute("UPDATE suggestions SET status = 'new' WHERE id = ?", (_suggestion(conn, data)["id"],))
    return {"ok": True}


# --- Widgets --------------------------------------------------------------

WIDGET_KINDS = ("chart", "years", "values", "calendar", "stack", "donut", "split", "shelf", "dots", "people", "heat")
# Which breakdowns each drawing can show. Missing kinds take any breakdown.
KIND_DIMENSIONS = {
    "stack": ("category", "ordered"),
    "donut": ("category",),
    "split": ("category",),
    "shelf": ("ordered",),
    "dots": ("ordered",),
    "heat": ("ordered",),
}
COMPARABLE_KINDS = ("category", "map")


def _two_years(years):
    if not (isinstance(years, list) and len(years) == 2
            and all(isinstance(year, str) and re.fullmatch(r"\d{4}", year) for year in years)):
        raise ValidationError("Choose two years to compare")
    return years


def _two_values(dimension, values):
    if DIMENSIONS[dimension].kind not in COMPARABLE_KINDS:
        raise ValidationError("Two values can be compared for a breakdown like genre or country")
    if not (isinstance(values, list) and len(values) == 2
            and all(isinstance(value, str) and value.strip() for value in values)):
        raise ValidationError("Choose two values to compare")
    return [value.strip() for value in values]


def _check_widget(data):
    if not isinstance(data, dict):
        raise ValidationError("Expected a widget object")
    kind = data.get("kind") or "chart"
    dimension, metric = data.get("dimension"), data.get("metric")
    if kind not in WIDGET_KINDS:
        raise ValidationError("Unknown chart type: {}".format(kind))
    if dimension not in DIMENSIONS:
        raise ValidationError("Unknown dimension: {}".format(dimension))
    if metric not in METRICS:
        raise ValidationError("Unknown metric: {}".format(metric))
    if kind in KIND_DIMENSIONS and DIMENSIONS[dimension].kind not in KIND_DIMENSIONS[kind]:
        raise ValidationError("That chart can't show this breakdown")
    if kind == "people":
        dimension = "origin_detail"
    options = data.get("options") or {}
    if not isinstance(options, dict):
        raise ValidationError("Chart options must be an object")
    if kind == "years":
        options = {"years": _two_years(options.get("years"))}
    elif kind == "values":
        options = {"values": _two_values(dimension, options.get("values"))}
    else:
        options = {}
    return kind, dimension, metric, json.dumps(options)


def _widget(row):
    widget = dict(row)
    widget["options"] = json.loads(widget["options"] or "{}")
    return widget


def list_widgets(conn):
    rows = conn.execute("SELECT * FROM widgets ORDER BY position, id")
    return [_widget(row) for row in rows]


def create_widget(conn, data):
    kind, dimension, metric, options = _check_widget(data)
    position = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM widgets").fetchone()[0]
    cursor = conn.execute(
        "INSERT INTO widgets (kind, dimension, metric, options, position) VALUES (?, ?, ?, ?, ?)",
        (kind, dimension, metric, options, position),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM widgets WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _widget(row)


def update_widget(conn, widget_id, data):
    kind, dimension, metric, options = _check_widget(data)
    cursor = conn.execute(
        "UPDATE widgets SET kind = ?, dimension = ?, metric = ?, options = ? WHERE id = ?",
        (kind, dimension, metric, options, widget_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Chart not found")
    row = conn.execute("SELECT * FROM widgets WHERE id = ?", (widget_id,)).fetchone()
    return _widget(row)


def delete_widget(conn, widget_id):
    cursor = conn.execute("DELETE FROM widgets WHERE id = ?", (widget_id,))
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Chart not found")


def reorder_widgets(conn, ids):
    if not isinstance(ids, list):
        raise ValidationError("Expected a list of chart ids")
    conn.executemany(
        "UPDATE widgets SET position = ? WHERE id = ?",
        [(position, widget_id) for position, widget_id in enumerate(ids)],
    )
    conn.commit()


# --- Statistics -----------------------------------------------------------

def _filter_clause(filters):
    clauses, params = ["1 = 1"], []
    if filters.get("status"):
        clauses.append("status = ?")
        params.append(filters["status"])
    if filters.get("year"):
        clauses.append("substr(finished_on, 1, 4) = ?")
        params.append(filters["year"])
    if filters.get("category"):
        clauses.append("category = ?")
        params.append(filters["category"])
    if filters.get("genre"):
        clauses.append("genre = ?")
        params.append(filters["genre"])
    if filters.get("country"):
        clauses.append("country = ?")
        params.append(filters["country"])
    return " AND ".join(clauses), params


def _month_range(first, last):
    year, month = int(first[:4]), int(first[5:7])
    end = (int(last[:4]), int(last[5:7]))
    while (year, month) <= end:
        yield "{:04d}-{:02d}".format(year, month)
        month += 1
        if month > 12:
            year, month = year + 1, 1


def _all_keys(step, keys):
    if step == "month":
        return list(_month_range(min(keys), max(keys)))
    return list(range(min(keys), max(keys) + 1, step))


def stats(conn, dimension, metric, filters):
    if dimension not in DIMENSIONS:
        raise ValidationError("Unknown dimension: {}".format(dimension))
    if metric not in METRICS:
        raise ValidationError("Unknown metric: {}".format(metric))
    dim, met = DIMENSIONS[dimension], METRICS[metric]

    where, params = _filter_clause(filters)
    total = conn.execute(
        SLICE + "SELECT COUNT(DISTINCT id) FROM slice WHERE " + where, params
    ).fetchone()[0]

    # Both names below come from the fixed tables above, never from the request.
    where += " AND ({}) IS NOT NULL".format(dim.sql)
    if met.requires:
        where += " AND {} IS NOT NULL".format(met.requires)
    counted = conn.execute(
        SLICE + "SELECT COUNT(DISTINCT id) FROM slice WHERE " + where, params
    ).fetchone()[0]

    query = SLICE + """
        SELECT key, {m} AS value FROM (
            SELECT {d} AS key, id, MAX(pages) AS pages, MAX(rating) AS rating,
                   SUM(finished) AS reads
            FROM slice WHERE {w} GROUP BY key, id
        )
        GROUP BY key
    """
    found = conn.execute(query.format(d=dim.sql, m=met.sql, w=where), params).fetchall()
    values = {row["key"]: row["value"] for row in found}

    if dim.kind == "ordered" and values:
        keys = _all_keys(dim.step, list(values))
    else:
        keys = list(values)

    empty = 0 if met.additive else None
    rows = [{"key": k, "label": dim.format(k), "value": values.get(k, empty)} for k in keys]
    if dim.kind in ("category", "map"):
        rows.sort(key=lambda row: (-row["value"], row["label"].lower()))

    return {
        "dimension": dimension,
        "metric": metric,
        "kind": dim.kind,
        "rows": rows,
        "total": total,
        "excluded": total - counted,
    }


def summary(conn, filters, extra=None):
    """Totals for the filtered books. extra is one more (sql, params) condition."""
    where, params = _filter_clause(filters)
    if extra:
        where += " AND " + extra[0]
        params = params + list(extra[1])
    row = conn.execute(
        SLICE + """
        SELECT COUNT(*) AS books, COALESCE(SUM(reads), 0) AS reads,
               COALESCE(SUM(pages * MAX(reads, 1)), 0) AS pages,
               ROUND(AVG(pages)) AS avg_pages, ROUND(AVG(rating), 1) AS avg_rating,
               COUNT(DISTINCT CASE WHEN nobel = 1 THEN author END) AS nobel_authors
        FROM (
            SELECT id, MAX(pages) AS pages, MAX(rating) AS rating,
                   SUM(finished) AS reads, MAX(author) AS author, MAX(author_nobel) AS nobel
            FROM slice WHERE """ + where + """ GROUP BY id
        )
        """,
        params,
    ).fetchone()
    # Days from start to finish, both counted, over finished readings with a start date.
    days = conn.execute(
        SLICE + "SELECT ROUND(AVG(julianday(finished_on) - julianday(started_on) + 1)) FROM slice"
        " WHERE started_on IS NOT NULL AND finished_on IS NOT NULL AND " + where,
        params,
    ).fetchone()[0]
    return dict(row, avg_days=days)


CALENDAR_FILTERS = ("category", "genre", "country")


def reading_calendar(conn, year, filters):
    """Readings that touch a year, with start and end days, for the reading calendar.

    The calendar has its own year, so the dashboard's year and status filters
    don't apply. A book still being read runs up to today.
    """
    year = str(year)
    if not re.fullmatch(r"\d{4}", year):
        raise ValidationError("Choose a year for the reading calendar")
    first, last = "{}-01-01".format(year), "{}-12-31".format(year)
    where, params = _filter_clause({key: filters[key] for key in CALENDAR_FILTERS if filters.get(key)})
    rows = conn.execute(
        """
        SELECT b.id AS book_id, b.title, b.author, r.id AS reading_id, r.started_on, r.finished_on, r.format
        FROM books b JOIN readings r ON r.book_id = b.id
        WHERE r.started_on IS NOT NULL AND r.started_on <= ?
          AND (r.finished_on >= ? OR (r.finished_on IS NULL AND b.status = 'reading'))
          AND """ + where + """
        ORDER BY r.started_on, r.id
        """,
        [last, first] + params,
    ).fetchall()
    today = date.today().isoformat()
    readings = [{
        "book_id": row["book_id"], "reading_id": row["reading_id"], "title": row["title"],
        "author": row["author"], "start": row["started_on"],
        "end": row["finished_on"] or today, "ongoing": row["finished_on"] is None,
        "format": row["format"],
    } for row in rows]
    without_start = conn.execute(
        "SELECT COUNT(*) FROM books b JOIN readings r ON r.book_id = b.id"
        " WHERE r.started_on IS NULL AND r.finished_on BETWEEN ? AND ? AND " + where,
        [first, last] + params,
    ).fetchone()[0]
    return {"kind": "calendar", "year": year, "readings": readings, "without_start": without_start}


def book_groups(conn, dimension, filters):
    """The filtered books in each group of a breakdown, for charts that draw each book.

    A book appears once per group. Its format is the one of its latest finished
    reading. Ordered breakdowns include empty groups, so gaps show.
    """
    if dimension not in DIMENSIONS:
        raise ValidationError("Unknown dimension: {}".format(dimension))
    dim = DIMENSIONS[dimension]
    where, params = _filter_clause(filters)
    total = conn.execute(SLICE + "SELECT COUNT(DISTINCT id) FROM slice WHERE " + where, params).fetchone()[0]
    # dim.sql comes from the fixed table above, never from the request.
    where += " AND ({}) IS NOT NULL".format(dim.sql)
    rows = conn.execute(SLICE + """
        SELECT {d} AS key, id, MAX(title) AS title, MAX(author) AS author, MAX(pages) AS pages,
               MAX(rating) AS rating, MAX(pub_year) AS pub_year, MAX(finished_on) AS finished_on,
               (SELECT format FROM readings r WHERE r.book_id = slice.id
                  AND (r.finished_on IS NOT NULL OR slice.status = 'read')
                ORDER BY r.finished_on DESC, r.id DESC LIMIT 1) AS format
        FROM slice WHERE {w} GROUP BY key, id
        ORDER BY MAX(finished_on), MAX(title)
    """.format(d=dim.sql, w=where), params).fetchall()
    groups = {}
    for row in rows:
        book = {name: row[name] for name in ("id", "title", "author", "pages", "rating", "pub_year", "finished_on", "format")}
        groups.setdefault(row["key"], []).append(book)
    if dim.kind == "ordered" and groups:
        keys = _all_keys(dim.step, list(groups))
    else:
        keys = sorted(groups, key=lambda key: (-len(groups[key]), str(dim.format(key)).lower()))
    shown = len({book["id"] for books in groups.values() for book in books})
    return {
        "kind": "groups",
        "dimension": dimension,
        "ordered": dim.kind == "ordered",
        "groups": [{"key": key, "label": dim.format(key), "books": groups.get(key, [])} for key in keys],
        "excluded": total - shown,
    }


def people(conn, filters):
    """Everyone who gave or recommended a book: how many, of which kind, and their average rating."""
    where, params = _filter_clause(filters)
    rows = conn.execute(SLICE + """
        SELECT name, COUNT(*) AS books, ROUND(AVG(rating), 1) AS avg_rating, COUNT(rating) AS rated,
               SUM(origin = 'gift') AS gifts, SUM(origin = 'recommendation') AS recommendations
        FROM (
            SELECT origin_detail AS name, id, MAX(rating) AS rating, MAX(origin) AS origin
            FROM slice
            WHERE origin_detail IS NOT NULL AND origin_detail != 'none' AND """ + where + """
            GROUP BY name, id
        )
        GROUP BY name
        ORDER BY books DESC, name
    """, params).fetchall()
    return {"kind": "people", "people": [dict(row) for row in rows]}


def compare_years(conn, dimension, metric, years, filters):
    """One metric by a breakdown, for two years side by side. The year filter is replaced."""
    years = _two_years(list(years))
    others = {key: value for key, value in filters.items() if key != "year"}
    results = [stats(conn, dimension, metric, dict(others, year=year)) for year in years]
    found = [{row["key"]: row["value"] for row in result["rows"]} for result in results]
    dim = DIMENSIONS[dimension]
    keys = set(found[0]) | set(found[1])
    if dim.kind == "ordered" and keys:
        keys = _all_keys(dim.step, list(keys))
    else:
        total = lambda key: sum(values.get(key) or 0 for values in found)
        keys = sorted(keys, key=lambda key: (-total(key), str(dim.format(key)).lower()))
    # A count or sum with nothing in it is zero. An average with nothing in it stays empty.
    empty = 0 if METRICS[metric].additive else None
    return {
        "kind": "years",
        "dimension": dimension,
        "metric": metric,
        "ordered": dim.kind == "ordered",
        "series": years,
        "rows": [{"key": key, "label": dim.format(key), "values": [values.get(key, empty) for values in found]}
                 for key in keys],
    }


def compare_values(conn, dimension, values, filters):
    """Every metric for two values of one breakdown, like Fiction and Non-fiction."""
    if dimension not in DIMENSIONS:
        raise ValidationError("Unknown dimension: {}".format(dimension))
    values = _two_values(dimension, list(values))
    dim = DIMENSIONS[dimension]
    # dim.sql comes from the fixed table above, never from the request.
    totals = [summary(conn, filters, ("({}) = ?".format(dim.sql), [value])) for value in values]
    return {
        "kind": "values",
        "dimension": dimension,
        "series": [dim.format(value) for value in values],
        "metrics": [{"id": key, "label": metric.label, "values": [total[key] for total in totals]}
                    for key, metric in METRICS.items()],
    }


# --- Settings ---------------------------------------------------------------

# search_language: "" means any language. spain_isbn and suggestions: "1" or "0".
# Suggestions use the reader's Claude plan, so they stay off until asked for.
SETTING_DEFAULTS = {"search_language": "", "spain_isbn": "1", "google_books_key": "", "suggestions": "0"}
GOOGLE_KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{20,100}")


def _stored_settings(conn):
    saved = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return {key: saved.get(key, default) for key, default in SETTING_DEFAULTS.items()}


def catalog_settings(conn):
    """What the catalog search needs, including the key. Never sent to the page."""
    saved = _stored_settings(conn)
    return {
        "search_language": saved["search_language"],
        "spain_isbn": saved["spain_isbn"] == "1",
        "google_books_key": saved["google_books_key"] or None,
    }


def suggestions_on(conn):
    return _stored_settings(conn)["suggestions"] == "1"


def get_settings(conn):
    """Settings for the page. The key itself is never sent back, only its last characters."""
    saved = _stored_settings(conn)
    key = saved["google_books_key"]
    return {
        "search_language": saved["search_language"],
        "spain_isbn": saved["spain_isbn"] == "1",
        "suggestions": saved["suggestions"] == "1",
        "google_books_key_set": bool(key),
        "google_books_key_end": key[-4:] if key else None,
        "languages": list(LANGUAGES),
    }


def update_settings(conn, data):
    """Change only the settings given. An empty Google Books key removes it."""
    if not isinstance(data, dict):
        raise ValidationError("Expected an object")
    changes = {}
    if "search_language" in data:
        language = data["search_language"] or ""
        if language not in ("",) + LANGUAGES:
            raise ValidationError("Unknown search language")
        changes["search_language"] = language
    for switch in ("spain_isbn", "suggestions"):
        if switch in data:
            if not isinstance(data[switch], bool):
                raise ValidationError("{} must be true or false".format(switch))
            changes[switch] = "1" if data[switch] else "0"
    if "google_books_key" in data:
        key = data["google_books_key"]
        if key is not None and not isinstance(key, str):
            raise ValidationError("The key must be text")
        key = (key or "").strip()
        if key and not GOOGLE_KEY_PATTERN.fullmatch(key):
            raise ValidationError("That doesn't look like a Google API key. Copy it again from the Google Cloud console.")
        changes["google_books_key"] = key
    unknown = set(data) - set(SETTING_DEFAULTS)
    if unknown:
        raise ValidationError("Unknown setting: {}".format(", ".join(sorted(unknown))))
    with conn:
        conn.executemany(
            "INSERT INTO settings (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            changes.items(),
        )
    return get_settings(conn)


def meta(conn):
    def distinct(sql):
        return [row[0] for row in conn.execute(sql)]

    return {
        "suggestions_on": suggestions_on(conn),
        "statuses": list(STATUSES),
        "categories": list(CATEGORIES),
        "formats": list(FORMATS),
        "genre_options": {name: list(genres) for name, genres in GENRES.items()},
        "languages": list(LANGUAGES),
        "dimensions": [{"id": k, "label": d.label, "kind": d.kind} for k, d in DIMENSIONS.items()],
        "metrics": [{"id": k, "label": m.label} for k, m in METRICS.items()],
        "genres": distinct("SELECT DISTINCT genre FROM books WHERE genre IS NOT NULL ORDER BY genre"),
        "countries": distinct("SELECT DISTINCT country FROM books WHERE country IS NOT NULL ORDER BY country"),
        "sagas": distinct("SELECT DISTINCT saga FROM books WHERE saga IS NOT NULL ORDER BY saga"),
        "places": distinct("SELECT DISTINCT place FROM readings WHERE place IS NOT NULL ORDER BY place"),
        "origin_details": distinct(
            "SELECT DISTINCT origin_detail FROM books"
            " WHERE origin_detail IS NOT NULL AND origin_detail != 'none' ORDER BY origin_detail"
        ),
        "years": distinct(
            "SELECT DISTINCT substr(finished_on, 1, 4) AS y FROM readings"
            " WHERE finished_on IS NOT NULL ORDER BY y DESC"
        ),
    }
