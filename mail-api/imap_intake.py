"""Read-only, resumable IMAP intake. Not started by Docker Compose."""

import argparse
import getpass
import hashlib
import imaplib
import json
import re
import ssl
from dataclasses import dataclass
from email import policy
from email.parser import BytesParser

from app import Email
from mail_queue import _transaction, enqueue_in_transaction

MAX_RAW_BYTES = 2 * 1024 * 1024
MAX_UID = 2**32 - 1


class IntakeError(RuntimeError):
    pass


@dataclass(frozen=True)
class PollResult:
    initialized: bool
    queued: int
    last_uid: int


def _positive_number(raw):
    if not isinstance(raw, bytes) or not re.fullmatch(rb"[0-9]{1,10}", raw):
        raise IntakeError("Missing or invalid IMAP identifier")
    n = int(raw)
    if not 1 <= n <= MAX_UID:
        raise IntakeError("IMAP identifier out of range")
    return n


def _response_number(client, name):
    _, data = client.response(name)
    if not data or len(data) != 1:
        raise IntakeError(f"Missing IMAP {name}")
    return _positive_number(data[0])


def _state(conn, source):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS imap_checkpoint (
            source TEXT PRIMARY KEY NOT NULL,
            uidvalidity INTEGER NOT NULL,
            last_uid INTEGER NOT NULL
        )
    """)
    return conn.execute(
        "SELECT uidvalidity, last_uid FROM imap_checkpoint WHERE source=?", (source,)
    ).fetchone()


def _load_or_initialize(path, source, validity, uidnext):
    with _transaction(path) as conn:
        state = _state(conn, source)
        if state is None:
            conn.execute("INSERT INTO imap_checkpoint VALUES (?, ?, ?)",
                         (source, validity, uidnext - 1))
            return True, uidnext - 1
        if state[0] != validity:
            raise IntakeError("Mailbox UIDVALIDITY changed; review checkpoint before resuming")
        return False, state[1]


def _fetch(client, uid):
    status, data = client.uid("FETCH", str(uid), f"(UID BODY.PEEK[]<0.{MAX_RAW_BYTES + 1}>)")
    if status != "OK":
        raise IntakeError(f"IMAP FETCH failed for UID {uid}")
    items = [part for part in (data or []) if isinstance(part, tuple)]
    if len(items) != 1:
        raise IntakeError(f"Message unavailable for UID {uid}; checkpoint unchanged")
    meta, raw = items[0]
    # Some servers place UID after the literal instead of before it.
    trailer = b" ".join(part for part in data if isinstance(part, bytes))
    match = re.search(rb"\bUID ([0-9]+)\b", meta + b" " + trailer, re.IGNORECASE)
    if not match or _positive_number(match[1]) != uid or not isinstance(raw, bytes):
        raise IntakeError(f"Unexpected FETCH response for UID {uid}")
    if len(raw) > MAX_RAW_BYTES:
        raise IntakeError(f"Message UID {uid} exceeds the 2 MiB test limit; checkpoint unchanged")
    return raw


def _parse(raw, source, validity, uid):
    message = BytesParser(policy=policy.default).parsebytes(raw)
    plain = message.get_body(preferencelist=("plain",))
    body = "" if plain is None else plain.get_content(errors="replace")
    return Email(source=source, message_id=f"{validity}:{uid}",
                 subject=str(message.get("Subject", ""))[:1000], body=body[:50000])


def poll_once(client, path, *, source, mailbox="INBOX", limit=20):
    """First run records UIDNEXT - 1 and deliberately does not fetch old mail."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be 1..100")
    if not re.fullmatch(r"[A-Za-z0-9._/-]+", mailbox):
        raise ValueError("Use a simple ASCII mailbox name such as INBOX")
    status, _ = client.select(mailbox, readonly=True)
    if status != "OK":
        raise IntakeError("Could not open the IMAP mailbox read-only")
    validity = _response_number(client, "UIDVALIDITY")
    uidnext = _response_number(client, "UIDNEXT")
    initialized, last = _load_or_initialize(path, source, validity, uidnext)
    if initialized or last >= MAX_UID:
        return PollResult(initialized, 0, last)

    status, data = client.uid("SEARCH", None, "UID", f"{last + 1}:*")
    if status != "OK" or not data or not isinstance(data[0], bytes):
        raise IntakeError("IMAP UID SEARCH failed")
    # IMAP interprets N:* as a range even when N exceeds the highest UID.
    uids = sorted({_positive_number(value) for value in data[0].split()})
    queued = 0
    for uid in [value for value in uids if value > last][:limit]:
        email = _parse(_fetch(client, uid), source, validity, uid)
        with _transaction(path) as conn:
            if _state(conn, source) != (validity, last):
                raise IntakeError("Another reader moved the checkpoint; retry this poll")
            inserted = enqueue_in_transaction(conn, email)
            conn.execute("UPDATE imap_checkpoint SET last_uid=? WHERE source=?", (uid, source))
        last = uid
        queued += int(inserted)
    return PollResult(False, queued, last)


def main():
    parser = argparse.ArgumentParser(description="One explicit, read-only IMAP poll")
    parser.add_argument("--db", required=True, help="Local SQLite path")
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--mailbox", default="INBOX")
    args = parser.parse_args()
    source = "imap:" + hashlib.sha256(json.dumps(
        [args.host.lower(), args.user, args.mailbox], ensure_ascii=True
    ).encode()).hexdigest()
    password = getpass.getpass("IMAP password: ")
    try:
        with imaplib.IMAP4_SSL(args.host, 993, ssl_context=ssl.create_default_context(), timeout=15) as client:
            client.login(args.user, password)
            result = poll_once(client, args.db, source=source, mailbox=args.mailbox)
    except (OSError, imaplib.IMAP4.error):
        parser.exit(1, "IMAP connection, TLS, login or session failed; no password or message logged.\n")
    except IntakeError as exc:
        parser.exit(1, f"{exc}\n")
    print(f"initialized={result.initialized}, queued={result.queued}, last_uid={result.last_uid}")


if __name__ == "__main__":
    main()

