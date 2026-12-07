import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app import Email
from imap_demo import IntakeError, queue_test_message

TOPIC = "ESHOPI-TEST-012345ABCDEF"


class ImapDemoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "imap-demo.db"
        self.client = Mock()
        self.client.select.return_value = ("OK", [b"1"])
        self.client.response.return_value = ("UIDVALIDITY", [b"8"])

    def fetch_header(self, topic, uids=b"6"):
        self.client.uid.side_effect = [
            ("OK", [uids]),
            ("OK", [(b"1 (UID 6 BODY[HEADER.FIELDS (SUBJECT)] {1}",
                     f"Subject: {topic}\r\n\r\n".encode()), b")"]),
        ]

    def run_demo(self):
        return queue_test_message(self.client, self.path, source="fixture", subject=TOPIC)

    @patch("imap_demo._fetch")
    def test_partial_subject_does_not_fetch_body(self, fetch):
        self.fetch_header("Re: " + TOPIC)
        with self.assertRaisesRegex(IntakeError, "exactly"):
            self.run_demo()
        fetch.assert_not_called()
        self.assertFalse(self.path.exists())

    @patch("imap_demo._fetch")
    def test_ambiguity_does_not_fetch_body(self, fetch):
        self.client.uid.return_value = ("OK", [b"4 6"])
        with self.assertRaisesRegex(IntakeError, "Ambiguous"):
            self.run_demo()
        fetch.assert_not_called()

    @patch("imap_demo._parse")
    @patch("imap_demo._fetch")
    def test_exact_subject_queues_once(self, fetch, parse):
        fetch.return_value = b"synthetic"
        parse.return_value = Email(source="fixture", message_id="8:6", subject=TOPIC, body="Test")
        self.fetch_header(TOPIC)
        self.assertEqual(self.run_demo(), "queued=1")
        self.client.select.assert_called_with("INBOX", readonly=True)
        self.fetch_header(TOPIC)
        self.assertTrue(self.run_demo().startswith("queued=0"))

