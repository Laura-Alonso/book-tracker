"""Read titles and reading status from a Kobo connected over USB. Never writes to it."""
import sqlite3
from urllib.parse import quote

DEFAULT_DATABASE = "/Volumes/KOBOeReader/.kobo/KoboReader.sqlite"
BOOK_CONTENT_TYPE = 6
STATUSES = {0: "pending", 1: "reading", 2: "read"}
NOT_FOUND = "Kobo not found. Plug it in, tap Connect on its screen and try again."


class KoboError(RuntimeError):
    pass


def read_books(path=DEFAULT_DATABASE):
    # immutable stops SQLite from creating lock or journal files on the device.
    uri = "file:{}?mode=ro&immutable=1".format(quote(str(path)))
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        raise KoboError(NOT_FOUND)
    try:
        rows = conn.execute(
            "SELECT Title, ReadStatus, IsDownloaded FROM content WHERE ContentType = ?",
            (BOOK_CONTENT_TYPE,),
        ).fetchall()
    except sqlite3.Error:
        raise KoboError(NOT_FOUND)
    finally:
        conn.close()
    return [
        {"title": title.strip(), "status": STATUSES[status],
         "on_device": str(downloaded).lower() == "true"}
        for title, status, downloaded in rows
        if title and title.strip() and status in STATUSES
    ]
