import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from mail_dashboard.mail_results import list_results


class MailResultsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "pilot results #1.db"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE email_results (
                    source TEXT, message_id TEXT, category TEXT, intent TEXT,
                    PRIMARY KEY (source, message_id)
                )
            """)

    def test_reads_only_categories_and_intents_in_reverse_insertion_order(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executemany(
                "INSERT INTO email_results VALUES (?, ?, ?, ?)",
                [("test-source", f"fixture-{i}", "needs_review", f"test-{i}") for i in range(50)]
                + [("test-source", "fixture-50", "suspected_spam", None)],
            )

        rows = list_results(self.path)
        self.assertEqual(len(rows), 50)
        self.assertEqual(rows[0], {"category": "suspected_spam", "intent": None})
        self.assertEqual(rows[-1], {"category": "needs_review", "intent": "test-1"})

    def test_empty_database_returns_no_results(self):
        self.assertEqual(list_results(self.path), [])

    def test_missing_database_is_not_created(self):
        missing = self.path.with_name("missing.db")
        with self.assertRaises(sqlite3.OperationalError):
            list_results(missing)
        self.assertFalse(missing.exists())
