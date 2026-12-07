"""Poll for one synthetic email, process its queue, then exit."""
import argparse
import getpass
import hashlib
import imaplib
import re
import sqlite3
import ssl
import time
from pathlib import Path

from imap_demo import IntakeError, SUBJECT_FORMAT, queue_test_message
from mail_queue import _transaction, process_next


def run_demo(path, source, poll, *, timeout=180, interval=5,
             clock=time.monotonic, sleep=time.sleep, worker=process_next):
    deadline = clock() + timeout
    while clock() < deadline:
        with _transaction(path) as conn:
            saved = conn.execute(
                "SELECT category, intent FROM email_results WHERE source=?", (source,)
            ).fetchall()
            pending = conn.execute(
                "SELECT count(*) FROM mail_queue WHERE source=?", (source,)
            ).fetchone()[0]
            other = conn.execute(
                "SELECT 1 FROM mail_queue WHERE source<>? LIMIT 1", (source,)
            ).fetchone()
        if other or len(saved) + pending > 1:
            raise IntakeError("Use a fresh dedicated database for one test message")
        if saved:
            return saved[0]
        if pending or poll() != "not_found":
            if worker(path) == "processed":
                # Loop back to read the committed category, not the email.
                continue
        remaining = deadline - clock()
        if remaining > 0:
            sleep(min(interval, remaining))
    raise TimeoutError("Test did not complete before timeout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if not re.fullmatch(SUBJECT_FORMAT, args.subject) or not 1 <= args.timeout <= 600:
        parser.error("Use a valid ESHOPI-TEST- token and a timeout of 1..600 seconds")
    if not args.data_dir.is_dir():
        parser.error("Mount a dedicated test data directory")
    path = args.data_dir / f"{args.subject}.db"
    source = "imap-auto-demo:" + hashlib.sha256(
        (args.host.lower() + "\0" + args.user + "\0" + args.subject).encode()
    ).hexdigest()
    password = getpass.getpass("IMAP password: ")
    try:
        # Keep one read-only session; do not retry failed logins.
        with imaplib.IMAP4_SSL(args.host, 993, ssl_context=ssl.create_default_context(), timeout=10) as client:
            client.login(args.user, password)
            del password
            print(f"Waiting for: {args.subject}", flush=True)
            category, intent = run_demo(
                path, source,
                lambda: queue_test_message(client, path, source=source, subject=args.subject),
                timeout=args.timeout,
            )
    except (TimeoutError, IntakeError) as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, sqlite3.Error, imaplib.IMAP4.error):
        parser.exit(1, "IMAP connection or local database error; no email contents logged.\n")
    print(f"processed: category={category}, intent={intent or 'none'}")


if __name__ == "__main__":
    main()

