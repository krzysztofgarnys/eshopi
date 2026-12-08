import io
import json
import sqlite3
import tempfile
import unittest
import urllib.error
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from app import Email
from mail_ai_shadow import shadow_worker
from mail_queue import enqueue, process_next
from telegram_alerts import ALERT, TelegramAlerts, TelegramError, _request, setup_chat_ids


class TelegramAlertTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "pilot.db"
        self.alerts = TelegramAlerts("123", "42:" + "x" * 32)

    def add(self, key, subject="Status paczki"):
        return enqueue(self.db, Email(source="test", message_id=key, subject=subject, body="secret body"))

    def test_only_new_rule_needs_reply_for_the_enabled_chat(self):
        self.add("old")
        process_next(self.db)
        self.assertEqual(self.alerts.flush_one(self.db), "idle")
        self.add("no", "Inna wiadomość")
        process_next(self.db, on_result=self.alerts.enqueue)
        self.assertEqual(self.alerts.flush_one(self.db), "idle")
        self.add("new")
        process_next(self.db, on_result=self.alerts.enqueue)
        other = TelegramAlerts("987", self.alerts.token)
        self.assertEqual(other.flush_one(self.db), "idle")
        sent = []

        def send():
            with closing(sqlite3.connect(self.db, timeout=0)) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")  # no lock over network
                self.assertEqual(conn.execute(
                    "SELECT category FROM email_results WHERE message_id='new'"
                ).fetchone(), ("needs_reply",))
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM mail_queue").fetchone(), (0,))
            sent.append(True)

        self.assertEqual(self.alerts.flush_one(self.db, send=send), "sent")
        self.assertEqual(self.alerts.flush_one(self.db, send=send), "idle")
        self.assertFalse(self.add("new"))
        self.assertEqual(sent, [True])

    def test_retry_survives_new_sender_instance_in_shadow_mode(self):
        self.add("new")
        worker = shadow_worker(predictor=lambda *a: ("suspected_spam", None), on_result=self.alerts.enqueue)
        self.assertEqual(worker(self.db), "processed")

        def fail():
            raise TelegramError("synthetic outage")

        self.assertEqual(self.alerts.flush_one(self.db, now=1000, send=fail), "retry_scheduled")
        fresh = TelegramAlerts(self.alerts.chat_id, self.alerts.token)
        self.assertEqual(fresh.flush_one(self.db, now=1119, send=fail), "idle")
        self.assertEqual(fresh.flush_one(self.db, now=1120, send=lambda: None), "sent")

    def test_sender_posts_only_the_fixed_notice_and_chat_id(self):
        class Opener:
            def open(inner, request, timeout):
                self.assertEqual(request.full_url.split("/")[2], "api.telegram.org")
                self.assertTrue(request.full_url.endswith("/sendMessage"))
                self.assertEqual(request.get_method(), "POST")
                self.assertEqual(json.loads(request.data), {"chat_id": 123, "text": ALERT})
                return io.BytesIO(b'{"ok":true,"result":{}}')

        with patch("telegram_alerts.urllib.request.build_opener", return_value=Opener()):
            self.alerts.send()
        self.assertNotIn(self.alerts.token, repr(self.alerts))

    def test_error_does_not_expose_secret(self):
        class Opener:
            def open(inner, request, timeout):
                raise urllib.error.HTTPError(request.full_url, 401, self.alerts.token, {}, None)

        with self.assertRaises(TelegramError) as err:
            _request(self.alerts.token, "sendMessage", {}, opener=Opener())
        self.assertNotIn(self.alerts.token, str(err.exception))

    def test_setup_only_lists_private_start_requests(self):
        updates = [
            {"message": {"chat": {"id": 123, "type": "private"}, "text": "/start"}},
            {"message": {"chat": {"id": -1, "type": "group"}, "text": "/start"}},
            {"message": {"chat": {"id": 789, "type": "private"}, "text": "else"}},
        ]
        with patch("telegram_alerts.read_token", return_value=self.alerts.token), \
                patch("telegram_alerts._request", return_value=updates):
            self.assertEqual(setup_chat_ids(), ["123"])
