import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Response

from mail_dashboard.server import dashboard, dashboard_script, mail_results


class MailDashboardTests(unittest.TestCase):
    def test_reads_real_sqlite_results_without_message_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "pilot.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE email_results (message_id TEXT, category TEXT, intent TEXT)")
                db.execute("INSERT INTO email_results VALUES (?, ?, ?)",
                           ("private-id", "needs_reply", "shipment_status"))
            response = Response()
            with patch.dict("os.environ", {"ESHOPI_DASHBOARD_DB_PATH": str(path)}):
                rows = mail_results(response)
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(rows, [{"category": "needs_reply", "intent": "shipment_status"}])

    def test_missing_database_is_reported_without_leaking_its_path(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "private.db"
            with patch.dict("os.environ", {"ESHOPI_DASHBOARD_DB_PATH": str(path)}):
                with self.assertRaises(HTTPException) as error:
                    mail_results(Response())
            self.assertFalse(path.exists())
        self.assertEqual(error.exception.status_code, 503)
        self.assertNotIn("private.db", error.exception.detail)

    def test_page_and_refresh_script_are_served(self):
        page, script = dashboard(), dashboard_script()
        self.assertIn("Wyniki poczty", Path(page.path).read_text(encoding="utf-8"))
        self.assertIn("Wymaga odpowiedzi", Path(page.path).read_text(encoding="utf-8"))
        self.assertEqual(page.headers["cache-control"], "no-store")
        self.assertIn("setInterval(refresh, 15000)", Path(script.path).read_text(encoding="utf-8"))
