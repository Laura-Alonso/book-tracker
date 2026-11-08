"""SQLite storage, validation and dashboard statistics."""
import sqlite3
from collections import namedtuple
from datetime import date

STATUSES = ("pending", "reading", "read", "abandoned")

BOOK_COLUMNS = (
    "title", "author", "status", "pages", "current_page", "genre", "country",
    "pub_year", "rating", "started_on", "finished_on", "isbn", "cover_url",
    "ol_key", "notes",
)

SCHEMA = """
CREATE TABLE books (
    id           INTEGER PRIMARY KEY,
    title        TEXT NOT NULL,
    author       TEXT,
    status       TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'reading', 'read', 'abandoned')),
    pages        INTEGER,
    current_page INTEGER,
    genre        TEXT,
    country      TEXT,
    pub_year     INTEGER,
    rating       INTEGER,
    started_on   TEXT,
    finished_on  TEXT,
    isbn         TEXT,
    cover_url    TEXT,
    ol_key       TEXT,
    notes        TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE widgets (
    id        INTEGER PRIMARY KEY,
    dimension TEXT NOT NULL,
    metric    TEXT NOT NULL,
    position  INTEGER NOT NULL
);
"""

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
# kind: "category" draws ranked bars, "ordered" draws columns along an axis.
# step: for ordered dimensions, the spacing used to show empty periods as
#       zeros ("month" for YYYY-MM keys, otherwise an integer).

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
        return "Under 200 pages"
    return "{}–{} pages".format(key, key + 199)


def _status_label(key):
    return key.capitalize()


DIMENSIONS = {
    "genre": Dimension("Genre", "genre", "category", None, str),
    "author": Dimension("Author", "author", "category", None, str),
    "country": Dimension("Author's country", "country", "category", None, str),
    "status": Dimension("Status", "status", "category", None, _status_label),
    "pub_year": Dimension("Publication year", "pub_year", "ordered", 1, str),
    "pub_decade": Dimension(
        "Publication decade", "(pub_year / 10) * 10", "ordered", 10,
        lambda key: "{}s".format(key),
    ),
    "finish_month": Dimension(
        "Month finished", "substr(finished_on, 1, 7)", "ordered", "month",
        _month_label,
    ),
    "finish_year": Dimension(
        "Year finished", "CAST(substr(finished_on, 1, 4) AS INTEGER)",
        "ordered", 1, str,
    ),
    "length": Dimension(
        "Book length", "MIN((pages / 200) * 200, 800)", "ordered", 200,
        _length_label,
    ),
    "rating": Dimension("Rating", "rating", "ordered", 1, lambda key: "{} ★".format(key)),
}

METRICS = {
    "books": Metric("Books", "COUNT(*)", None, True),
    "pages": Metric("Pages", "SUM(pages)", "pages", True),
    "avg_pages": Metric("Average length", "ROUND(AVG(pages))", "pages", False),
    "avg_rating": Metric("Average rating", "ROUND(AVG(rating), 1)", "rating", False),
}


# --- Connection -----------------------------------------------------------

def connect(path):
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn):
    """Create the schema once, so deleted default widgets stay deleted."""
    if conn.execute("PRAGMA user_version").fetchone()[0] != 0:
        return
    conn.executescript(SCHEMA)
    conn.executemany(
        "INSERT INTO widgets (dimension, metric, position) VALUES (?, ?, ?)",
        [(d, m, i) for i, (d, m) in enumerate(DEFAULT_WIDGETS)],
    )
    conn.execute("PRAGMA user_version = 1")
    conn.commit()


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


def _date(data, field):
    value = _text(data, field)
    if value is None:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValidationError("{} must be a date like 2026-01-31".format(field))


def clean_book(data):
    if not isinstance(data, dict):
        raise ValidationError("Expected a book object")
    title = _text(data, "title")
    if not title:
        raise ValidationError("A title is required")
    status = data.get("status") or "pending"
    if status not in STATUSES:
        raise ValidationError("Unknown status: {}".format(status))

    book = {
        "title": title,
        "status": status,
        "pages": _integer(data, "pages", 1, 100000),
        "current_page": _integer(data, "current_page", 0, 100000),
        "pub_year": _integer(data, "pub_year", 0, date.today().year + 1),
        "rating": _integer(data, "rating", 1, 5),
        "started_on": _date(data, "started_on"),
        "finished_on": _date(data, "finished_on"),
    }
    for field in ("author", "genre", "country", "isbn", "cover_url", "ol_key", "notes"):
        book[field] = _text(data, field)

    if book["started_on"] and book["finished_on"] and book["finished_on"] < book["started_on"]:
        raise ValidationError("The finish date is before the start date")
    if book["pages"] and book["current_page"] and book["current_page"] > book["pages"]:
        raise ValidationError("The current page is past the end of the book")
    return book


# --- Books ----------------------------------------------------------------

def list_books(conn):
    rows = conn.execute("SELECT * FROM books ORDER BY created_at DESC, id DESC")
    return [dict(row) for row in rows]


def known_country(conn, author):
    row = conn.execute(
        "SELECT country FROM books WHERE author = ? AND country IS NOT NULL"
        " ORDER BY id DESC LIMIT 1",
        (author,),
    ).fetchone()
    return row["country"] if row else None


def get_book(conn, book_id):
    row = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if row is None:
        raise NotFound("Book not found")
    return dict(row)


def create_book(conn, data):
    book = clean_book(data)
    columns = ", ".join(BOOK_COLUMNS)
    marks = ", ".join("?" for _ in BOOK_COLUMNS)
    cursor = conn.execute(
        "INSERT INTO books ({}) VALUES ({})".format(columns, marks),
        [book[c] for c in BOOK_COLUMNS],
    )
    conn.commit()
    return get_book(conn, cursor.lastrowid)


def update_book(conn, book_id, data):
    book = clean_book(data)
    assignments = ", ".join("{} = ?".format(c) for c in BOOK_COLUMNS)
    cursor = conn.execute(
        "UPDATE books SET {} WHERE id = ?".format(assignments),
        [book[c] for c in BOOK_COLUMNS] + [book_id],
    )
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Book not found")
    return get_book(conn, book_id)


def delete_book(conn, book_id):
    cursor = conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Book not found")


# --- Widgets --------------------------------------------------------------

def _check_widget(data):
    if not isinstance(data, dict):
        raise ValidationError("Expected a widget object")
    dimension, metric = data.get("dimension"), data.get("metric")
    if dimension not in DIMENSIONS:
        raise ValidationError("Unknown dimension: {}".format(dimension))
    if metric not in METRICS:
        raise ValidationError("Unknown metric: {}".format(metric))
    return dimension, metric


def list_widgets(conn):
    rows = conn.execute("SELECT * FROM widgets ORDER BY position, id")
    return [dict(row) for row in rows]


def create_widget(conn, data):
    dimension, metric = _check_widget(data)
    position = conn.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM widgets").fetchone()[0]
    cursor = conn.execute(
        "INSERT INTO widgets (dimension, metric, position) VALUES (?, ?, ?)",
        (dimension, metric, position),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM widgets WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(row)


def update_widget(conn, widget_id, data):
    dimension, metric = _check_widget(data)
    cursor = conn.execute(
        "UPDATE widgets SET dimension = ?, metric = ? WHERE id = ?",
        (dimension, metric, widget_id),
    )
    conn.commit()
    if cursor.rowcount == 0:
        raise NotFound("Chart not found")
    row = conn.execute("SELECT * FROM widgets WHERE id = ?", (widget_id,)).fetchone()
    return dict(row)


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
    total = conn.execute("SELECT COUNT(*) FROM books WHERE " + where, params).fetchone()[0]

    # Both names below come from the fixed tables above, never from the request.
    where += " AND ({}) IS NOT NULL".format(dim.sql)
    if met.requires:
        where += " AND {} IS NOT NULL".format(met.requires)
    query = "SELECT {d} AS key, {m} AS value, COUNT(*) AS n FROM books WHERE {w} GROUP BY key"
    found = conn.execute(query.format(d=dim.sql, m=met.sql, w=where), params).fetchall()

    values = {row["key"]: row["value"] for row in found}
    counted = sum(row["n"] for row in found)

    if dim.kind == "ordered" and values:
        keys = _all_keys(dim.step, list(values))
    else:
        keys = list(values)

    empty = 0 if met.additive else None
    rows = [{"key": k, "label": dim.format(k), "value": values.get(k, empty)} for k in keys]
    if dim.kind == "category":
        rows.sort(key=lambda row: (-row["value"], row["label"].lower()))

    return {
        "dimension": dimension,
        "metric": metric,
        "kind": dim.kind,
        "rows": rows,
        "total": total,
        "excluded": total - counted,
    }


def summary(conn, filters):
    where, params = _filter_clause(filters)
    row = conn.execute(
        "SELECT COUNT(*) AS books, COALESCE(SUM(pages), 0) AS pages,"
        " ROUND(AVG(pages)) AS avg_pages, ROUND(AVG(rating), 1) AS avg_rating"
        " FROM books WHERE " + where,
        params,
    ).fetchone()
    return dict(row)


def meta(conn):
    def distinct(sql):
        return [row[0] for row in conn.execute(sql)]

    return {
        "statuses": list(STATUSES),
        "dimensions": [{"id": k, "label": d.label} for k, d in DIMENSIONS.items()],
        "metrics": [{"id": k, "label": m.label} for k, m in METRICS.items()],
        "genres": distinct("SELECT DISTINCT genre FROM books WHERE genre IS NOT NULL ORDER BY genre"),
        "countries": distinct("SELECT DISTINCT country FROM books WHERE country IS NOT NULL ORDER BY country"),
        "years": distinct(
            "SELECT DISTINCT substr(finished_on, 1, 4) AS y FROM books"
            " WHERE finished_on IS NOT NULL ORDER BY y DESC"
        ),
    }
