import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import Email
from imap_intake import PollResult
from imap_pilot import main, run_cycle
from mail_queue import enqueue


class ImapPilotTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "pilot.db"
        self.email = Email(source="fixture", message_id="88:1", subject="DEMO",
                           body="Gdzie jest moja paczka?")

    @patch("imap_pilot.poll_remote")
    def test_disabled_never_polls(self, poll):
        with patch.dict(os.environ, {"ESHOPI_IMAP_PILOT_ENABLED": "0"}):
            self.assertEqual(main(), 0)
        poll.assert_not_called()

    def test_old_queued_task_is_processed_even_if_imap_is_down(self):
        enqueue(self.db, self.email)

        def disconnected():
            raise OSError("synthetic transport error")

        self.assertEqual(run_cycle(self.db, disconnected), (None, 1))
        self.assertEqual(run_cycle(self.db, disconnected), (None, 0))

    def test_polls_and_processes_a_new_job_only_once(self):
        def incoming():
            return PollResult(False, int(enqueue(self.db, self.email)), 1)

        self.assertEqual(run_cycle(self.db, incoming), (PollResult(False, 1, 1), 1))
        self.assertEqual(run_cycle(self.db, incoming), (PollResult(False, 0, 1), 0))
        conn = sqlite3.connect(self.db)
        try:
            self.assertEqual(conn.execute("SELECT category, intent FROM email_results").fetchall(),
                             [("needs_reply", "shipment_status")])
        finally:
            conn.close()
