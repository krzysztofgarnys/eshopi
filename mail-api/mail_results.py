import sqlite3
from contextlib import closing
from pathlib import Path


def list_results(db_path: str | Path) -> list[dict[str, str | None]]:
    """Read the 50 newest classifications without opening the mail queue."""
    uri = Path(db_path).resolve().as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT category, intent
            FROM email_results
            ORDER BY rowid DESC
            LIMIT 50
        """).fetchall()

    return [dict(row) for row in rows]
