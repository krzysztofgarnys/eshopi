import sqlite3
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from imap_intake import IntakeError, poll_once
from mail_queue import process_next


class FakeIMAP:
    def __init__(self, *, uidnext, uids=(), fail_uid=None, validity=77):
        self.uidnext = uidnext
        self.uids = uids
        self.fail_uid = fail_uid
        self.validity = validity
        self.commands = []

    def select(self, mailbox, readonly):
        if not readonly:
            raise AssertionError("Must open in read-only mode")
        return "OK", [b"0"]

    def response(self, name):
        return name, [str({"UIDVALIDITY": self.validity, "UIDNEXT": self.uidnext}[name]).encode()]

    def uid(self, command, *args):
        self.commands.append((command, *args))
        if command == "SEARCH":
            return "OK", [" ".join(map(str, self.uids)).encode()]
        number = int(args[0])
        if not args[1].startswith("(UID BODY.PEEK[]"):
            raise AssertionError("Must fetch without setting Seen")
        if number == self.fail_uid:
            raise OSError("synthetic disconnect")
        message = EmailMessage()
        message["Subject"] = "DEMO"
        message.set_content("Gdzie jest moja paczka?")
        return "OK", [(f"1 (UID {number} BODY[]<0> {{123}}".encode(), message.as_bytes()), b")"]


class ImapIntakeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "imap-demo.db"

    def poll(self, client):
        return poll_once(client, self.db, source="synthetic-inbox")

    def read(self, sql):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def test_start_skips_history(self):
        client = FakeIMAP(uidnext=11, uids=(4, 9, 10))
        result = self.poll(client)
        self.assertTrue(result.initialized)
        self.assertEqual(result.last_uid, 10)
        self.assertEqual(client.commands, [])

    def test_resume_after_disconnect_classifies_each_once(self):
        self.poll(FakeIMAP(uidnext=11))
        with self.assertRaises(OSError):
            self.poll(FakeIMAP(uidnext=14, uids=(13, 11, 12), fail_uid=12))
        self.assertEqual(self.read("SELECT last_uid FROM imap_checkpoint"), [(11,)])
        self.assertEqual(self.read("SELECT message_id FROM mail_queue"), [("77:11",)])
        # Fresh IMAP session; previous task can be processed independently.
        self.assertEqual(process_next(self.db), "processed")
        client = FakeIMAP(uidnext=14, uids=(11, 12, 13))
        self.assertEqual(self.poll(client).queued, 2)
        self.assertEqual(client.commands[0], ("SEARCH", None, "UID", "12:*"))
        self.assertEqual(process_next(self.db), "processed")
        self.assertEqual(process_next(self.db), "processed")
        self.assertEqual(process_next(self.db), "idle")
        self.assertEqual(self.read("SELECT message_id, intent FROM email_results ORDER BY message_id"),
                         [(f"77:{uid}", "shipment_status") for uid in (11, 12, 13)])

    def test_queue_and_checkpoint_roll_back_together(self):
        self.poll(FakeIMAP(uidnext=11))
        self.read("""CREATE TRIGGER simulate_checkpoint_failure
                     BEFORE UPDATE ON imap_checkpoint BEGIN
                     SELECT RAISE(ABORT, 'synthetic write failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.poll(FakeIMAP(uidnext=12, uids=(11,)))
        self.assertEqual(self.read("SELECT last_uid FROM imap_checkpoint"), [(10,)])
        self.assertEqual(self.read("SELECT * FROM mail_queue"), [])
        self.read("DROP TRIGGER simulate_checkpoint_failure")
        self.assertEqual(self.poll(FakeIMAP(uidnext=12, uids=(11,))).queued, 1)

    def test_changed_uidvalidity_does_not_skip_or_fetch(self):
        self.poll(FakeIMAP(uidnext=11))
        client = FakeIMAP(uidnext=17, validity=78)
        with self.assertRaisesRegex(IntakeError, "UIDVALIDITY"):
            self.poll(client)
        self.assertEqual(client.commands, [])
        self.assertEqual(self.read("SELECT uidvalidity, last_uid FROM imap_checkpoint"), [(77, 10)])

    def test_wildcard_can_return_already_seen_uid(self):
        self.poll(FakeIMAP(uidnext=11))
        client = FakeIMAP(uidnext=11, uids=(10,))
        self.assertEqual(self.poll(client).queued, 0)
        self.assertEqual(len(client.commands), 1)


if __name__ == "__main__":
    unittest.main()

