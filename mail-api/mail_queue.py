"""Durable local queue for the rule-based classifier; no live IMAP or sends."""

import argparse
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from app import Email, classify


@contextmanager
def _transaction(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""
                CREATE TABLE IF NOT EXISTS email_results (
                    source TEXT NOT NULL, message_id TEXT NOT NULL,
                    category TEXT NOT NULL, intent TEXT,
                    PRIMARY KEY (source, message_id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS mail_queue (
                    source TEXT NOT NULL, message_id TEXT NOT NULL,
                    subject TEXT NOT NULL, body TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    available_at INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (source, message_id)
                )
            """)
            yield conn
    finally:
        conn.close()


def enqueue_in_transaction(conn, email: Email) -> bool:
    """Insert without committing; the caller owns the transaction."""
    key = (email.source, email.message_id)
    return conn.execute("""
        INSERT OR IGNORE INTO mail_queue (source, message_id, subject, body)
        SELECT ?, ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM email_results WHERE source=? AND message_id=?
        )
    """, (*key, email.subject, email.body, *key)).rowcount == 1


def enqueue(path, email: Email) -> bool:
    """Commit a message before returning. Replays never overwrite it."""
    with _transaction(path) as conn:
        return enqueue_in_transaction(conn, email)


def process_next(path, *, classifier=classify, now=None) -> str:
    """Process one due job. Commit the result and remove the payload atomically."""
    now = int(time.time()) if now is None else now
    with _transaction(path) as conn:
        row = conn.execute("""
            SELECT source, message_id, subject, body, attempts
            FROM mail_queue WHERE available_at <= ?
            ORDER BY rowid LIMIT 1
        """, (now,)).fetchone()
        if row is None:
            return "idle"
        source, message_id, subject, body, attempts = row
        key = (source, message_id)
        if conn.execute(
            "SELECT 1 FROM email_results WHERE source=? AND message_id=?", key
        ).fetchone() is None:
            # Only a fast local classifier belongs inside this SQLite write lock.
            try:
                category, intent = classifier(
                    Email(source=source, message_id=message_id, subject=subject, body=body)
                )
            except Exception:
                delay = min(300, 2 ** min(attempts + 1, 9))
                conn.execute("""
                    UPDATE mail_queue SET attempts=attempts+1, available_at=?
                    WHERE source=? AND message_id=?
                """, (now + delay, *key))
                return "retry_scheduled"
            conn.execute("""
                INSERT INTO email_results (source, message_id, category, intent)
                VALUES (?, ?, ?, ?)
            """, (*key, category, intent))
        conn.execute("DELETE FROM mail_queue WHERE source=? AND message_id=?", key)
        return "processed"


def main():
    parser = argparse.ArgumentParser(description="Process the local SQLite mail queue")
    parser.add_argument("--db", default=os.environ.get("MAIL_DB_PATH", "/data/mail-monitor.db"))
    parser.add_argument("--watch", action="store_true", help="poll continuously")
    args = parser.parse_args()
    while True:
        outcome = process_next(args.db)
        if not args.watch or outcome != "idle":
            print(outcome, flush=True)
        if not args.watch:
            return
        if outcome != "processed":
            time.sleep(1)


if __name__ == "__main__":
    main()

