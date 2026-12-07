"""Opt-in IMAP smoke test for one synthetic message in INBOX."""
import argparse
import getpass
import hashlib
import imaplib
import re
import ssl
from email import policy
from email.parser import BytesHeaderParser
from pathlib import Path

from imap_intake import IntakeError, _fetch, _parse, _positive_number, _response_number
from mail_queue import enqueue

SUBJECT_FORMAT = r"ESHOPI-TEST-[A-F0-9]{12}"


def queue_test_message(client, path, *, source, subject):
    if not re.fullmatch(SUBJECT_FORMAT, subject):
        raise IntakeError("Use a unique ESHOPI-TEST- token with 12 uppercase hex digits")
    if client.select("INBOX", readonly=True)[0] != "OK":
        raise IntakeError("Cannot open INBOX read-only")
    validity = _response_number(client, "UIDVALIDITY")
    status, data = client.uid("SEARCH", None, "SUBJECT", f'"{subject}"')
    if status != "OK" or not data or not isinstance(data[0], bytes):
        raise IntakeError("IMAP SEARCH failed")
    uids = {_positive_number(n) for n in data[0].split()}
    if not uids:
        return "not_found"
    if len(uids) != 1:
        raise IntakeError("Ambiguous subject; generate a new test token")
    uid = uids.pop()
    status, data = client.uid("FETCH", str(uid), "(UID BODY.PEEK[HEADER.FIELDS (SUBJECT)])")
    literals = [item for item in (data or ()) if isinstance(item, tuple)]
    if status != "OK" or len(literals) != 1:
        raise IntakeError("Cannot verify the test subject")
    info, raw_header = literals[0]
    trailer = b" ".join(part for part in data if isinstance(part, bytes))
    match = re.search(rb"\bUID ([0-9]+)\b", info + b" " + trailer, re.IGNORECASE)
    headers = BytesHeaderParser(policy=policy.default).parsebytes(raw_header)
    if not match or _positive_number(match[1]) != uid or str(headers.get("Subject", "")) != subject:
        raise IntakeError("Subject or UID did not match exactly; no message body fetched")
    message = _parse(_fetch(client, uid), source, validity, uid)
    if message.subject != subject:
        raise IntakeError("Subject changed; message not queued")
    return "queued=1" if enqueue(path, message) else "queued=0 (already queued or processed)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--subject", required=True)
    args = parser.parse_args()
    if args.db.name != "imap-demo.db" or not re.fullmatch(SUBJECT_FORMAT, args.subject):
        parser.error("Use a separate imap-demo.db and a valid ESHOPI-TEST- token")
    password = getpass.getpass("IMAP password: ")
    source = "imap-demo:" + hashlib.sha256(
        (args.host.lower() + "\0" + args.user + "\0INBOX").encode()
    ).hexdigest()
    try:
        with imaplib.IMAP4_SSL(args.host, 993, ssl_context=ssl.create_default_context(), timeout=15) as client:
            client.login(args.user, password)
            result = queue_test_message(client, args.db, source=source, subject=args.subject)
    except IntakeError as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, imaplib.IMAP4.error):
        parser.exit(1, "IMAP connection, TLS, login or session failed.\n")
    print(result)


if __name__ == "__main__":
    main()

