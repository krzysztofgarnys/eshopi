import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from app import Email
from imap_auto_demo import run_demo
from mail_queue import enqueue


class AutoDemoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "auto.db"
        self.elapsed = 0
        self.email = Email(source="test", message_id="8:12", subject="DEMO",
                           body="Gdzie jest moja paczka?")

    def sleep(self, seconds):
        self.elapsed += seconds

    def run_auto(self, poll):
        return run_demo(self.path, "test", poll, timeout=9, interval=2,
                        clock=lambda: self.elapsed, sleep=self.sleep)

    def test_waits_until_arrival_then_processes_and_does_not_repeat(self):
        polls = Mock(side_effect=["not_found", None])

        def incoming():
            if polls() == "not_found":
                return "not_found"
            self.assertTrue(enqueue(self.path, self.email))
            return "queued=1"

        self.assertEqual(self.run_auto(incoming), ("needs_reply", "shipment_status"))
        self.assertEqual(polls.call_count, 2)
        never = Mock(side_effect=AssertionError("Already complete"))
        self.assertEqual(self.run_auto(never), ("needs_reply", "shipment_status"))
        never.assert_not_called()

    def test_existing_pending_finishes_without_refetching(self):
        self.assertTrue(enqueue(self.path, self.email))
        never = Mock(side_effect=AssertionError("Already queued"))
        self.assertEqual(self.run_auto(never), ("needs_reply", "shipment_status"))
        never.assert_not_called()

    def test_no_message_times_out(self):
        with self.assertRaises(TimeoutError):
            self.run_auto(lambda: "not_found")
        self.assertEqual(self.elapsed, 9)

