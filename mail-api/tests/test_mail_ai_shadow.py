import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from ai_mail_ollama import InvalidPrediction, ModelUnavailable
from app import Email
from imap_pilot import drain_ready, run_cycle
from mail_ai_shadow import DEFAULT_MODEL, shadow_worker
from mail_queue import enqueue


class MailAiShadowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "pilot-test.db"
        self.email = Email(source="synthetic", message_id="case-1",
                           subject="Example", body="My order has not arrived.")

    def read(self, sql):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute(sql).fetchall()

    def test_pilot_cycle_saves_ai_separately_and_skips_duplicate(self):
        calls = []

        def predict(case, model):
            calls.append((case.body, model))
            # The rule result is visible to a second connection before inference.
            self.assertEqual(self.read("SELECT category FROM email_results"), [("needs_review",)])
            self.assertEqual(self.read("SELECT * FROM mail_queue"), [])
            return "needs_reply", "shipment_status"

        worker = shadow_worker(predictor=predict)
        def drain(path):
            return drain_ready(path, worker=worker)

        self.assertEqual(run_cycle(self.db, lambda: enqueue(self.db, self.email), drain=drain), (True, 1))
        self.assertEqual(run_cycle(self.db, lambda: enqueue(self.db, self.email), drain=drain), (False, 0))
        self.assertEqual(calls, [(self.email.body, DEFAULT_MODEL)])
        self.assertEqual(self.read("SELECT * FROM email_ai_shadow"), [
            ("synthetic", "case-1", DEFAULT_MODEL, "ok", "needs_reply", "shipment_status")
        ])

    def test_model_errors_preserve_rule_results(self):
        for error, status in ((InvalidPrediction, "invalid_output"), (ModelUnavailable, "unavailable")):
            with self.subTest(status=status):
                def fail(case, model):
                    raise error()

                email = self.email.model_copy(update={"message_id": status})
                self.assertTrue(enqueue(self.db, email))
                self.assertEqual(shadow_worker(predictor=fail)(self.db), "processed")
                self.assertIn((status, "needs_review"), self.read("SELECT message_id,category FROM email_results"))
                self.assertIn((status, None, None), self.read("SELECT status,category,intent FROM email_ai_shadow"))
