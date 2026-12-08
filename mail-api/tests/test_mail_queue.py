import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app import Email
from mail_queue import enqueue, process_next


class MailQueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "queue-demo.db"
        self.email = Email(source="synthetic", message_id="case-1042",
                           subject="DEMO", body="Gdzie jest moja paczka?")

    def read(self, sql):
        with sqlite3.connect(self.db) as conn:
            return conn.execute(sql).fetchall()

    def worker(self):
        return subprocess.check_output(
            [sys.executable, "-B", "-c", "import sys; from mail_queue import process_next; print(process_next(sys.argv[1]))", str(self.db)],
            text=True,
            cwd=Path(__file__).resolve().parents[1],
        ).strip()

    def test_worker_starts_in_new_process_and_does_not_repeat(self):
        self.assertTrue(enqueue(self.db, self.email))
        self.assertFalse(enqueue(self.db, self.email))
        self.assertEqual(self.worker(), "processed")
        self.assertEqual(self.worker(), "idle")
        self.assertEqual(self.read("SELECT category, intent FROM email_results"),
                         [("needs_reply", "shipment_status")])
        self.assertEqual(self.read("SELECT * FROM mail_queue"), [])
        self.assertFalse(enqueue(self.db, self.email))

    def test_classifier_failure_preserves_work_until_retry(self):
        self.assertTrue(enqueue(self.db, self.email))

        def fail(_email):
            raise RuntimeError("synthetic outage")

        self.assertEqual(process_next(self.db, classifier=fail, now=100), "retry_scheduled")
        self.assertEqual(self.read("SELECT attempts, available_at FROM mail_queue"), [(1, 102)])
        self.assertEqual(self.read("SELECT * FROM email_results"), [])
        self.assertEqual(process_next(self.db, now=101), "idle")
        self.assertEqual(process_next(self.db, now=102), "processed")
        self.assertEqual(self.read("SELECT * FROM mail_queue"), [])

    def test_two_workers_commit_one_result(self):
        self.assertTrue(enqueue(self.db, self.email))
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: process_next(self.db), range(2)))
        self.assertCountEqual(outcomes, ["processed", "idle"])
        self.assertEqual(self.read("SELECT count(*) FROM email_results"), [(1,)])


if __name__ == "__main__":
    unittest.main()

