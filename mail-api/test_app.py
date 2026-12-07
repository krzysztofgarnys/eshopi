import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app import Email, analyze


class AnalyzeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"MAIL_DB_PATH": str(Path(tmp.name) / "mails.db")})
        env.start()
        self.addCleanup(env.stop)

    def test_triage(self):
        samples = {
            "Status paczki": ("needs_reply", "shipment_status"),
            "Odbierz swoją wygraną": ("suspected_spam", None),
            "Potwierdzam odbiór": ("no_reply", None),
            "Inna wiadomość": ("needs_review", None),
        }
        for i, (subject, expected) in enumerate(samples.items()):
            result = analyze(Email(source="demo", message_id=str(i), subject=subject, body=""))
            self.assertEqual((result.category, result.intent), expected)
            self.assertFalse(result.duplicate)

    def test_duplicate_and_source_scope(self):
        email = Email(source="a", message_id="1", subject="Gdzie jest moja paczka?", body="")
        self.assertFalse(analyze(email).duplicate)
        self.assertTrue(analyze(email).duplicate)
        self.assertFalse(analyze(email.model_copy(update={"source": "b"})).duplicate)

    def test_concurrent_duplicates(self):
        email = Email(source="a", message_id="1", subject="Status paczki", body="")
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(analyze, [email] * 16))
        self.assertEqual(sum(not outcome.duplicate for outcome in outcomes), 1)


if __name__ == "__main__":
    unittest.main()
