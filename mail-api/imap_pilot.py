"""Opt-in, read-only IMAP intake and local SQLite analysis."""
import getpass
import hashlib
import imaplib
import json
import logging
import os
import signal
import sqlite3
import ssl
import threading
import warnings
from functools import partial
from pathlib import Path

from imap_intake import IntakeError, poll_once
from mail_ai_shadow import shadow_worker
from mail_queue import process_next
from telegram_alerts import TelegramAlerts, TelegramError, read_token

LOG = logging.getLogger("imap_pilot")


def drain_ready(path, *, worker=process_next, limit=40):
    count = 0
    for _ in range(limit):
        result = worker(path)
        if result == "idle":
            break
        if result == "processed":
            count += 1
        elif result == "retry_scheduled":
            LOG.warning("local_classification_retry_scheduled")
    return count


def run_cycle(path, poll, *, drain=drain_ready):
    before = drain(path)
    try:
        poll_result = poll()
    except (imaplib.IMAP4.abort, OSError):
        # TLS verification failures are converted
        # to IntakeError by the adapter; only transient transport errors reach here.
        LOG.warning("imap_transport_error_will_retry")
        return None, before + drain(path)
    return poll_result, before + drain(path)


def poll_remote(path, *, host, user, mailbox, source, password):
    try:
        with imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context(), timeout=15) as client:
            try:
                status, _ = client.login(user, password)
            except imaplib.IMAP4.abort:
                raise
            except imaplib.IMAP4.error as exc:
                raise IntakeError("IMAP login rejected; pilot stopped to avoid repeated login failures") from exc
            if status != "OK":
                raise IntakeError("IMAP login rejected; pilot stopped")
            return poll_once(client, path, source=source, mailbox=mailbox)
    except ssl.SSLCertVerificationError as exc:
        raise IntakeError("IMAP TLS certificate did not validate; pilot stopped") from exc
    except imaplib.IMAP4.abort:
        raise
    except imaplib.IMAP4.error as exc:
        raise IntakeError("IMAP protocol error; pilot stopped for review") from exc


def configured_password():
    secret_path = os.environ.get("ESHOPI_IMAP_PASSWORD_FILE")
    if secret_path is not None:
        try:
            password = Path(secret_path).read_text(encoding="utf-8-sig").rstrip("\r\n")
        except (OSError, UnicodeError):
            raise IntakeError("pilot_password_file_unavailable") from None
    else:
        try:
            # Never fall back to an echoing prompt.
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("IMAP password: ")
        except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
            raise IntakeError("pilot_requires_private_interactive_password_input") from None
    if not password or "\r" in password or "\n" in password or "\0" in password:
        raise IntakeError("pilot_requires_one_nonempty_password")
    return password


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if os.environ.get("ESHOPI_IMAP_PILOT_ENABLED") != "1":
        LOG.info("pilot_disabled_no_network")
        return 0
    host = os.environ.get("ESHOPI_IMAP_PILOT_HOST", "").strip()
    user = os.environ.get("ESHOPI_IMAP_PILOT_USER", "").strip()
    mailbox = os.environ.get("ESHOPI_IMAP_PILOT_MAILBOX", "INBOX")
    if not host or not user:
        LOG.error("pilot_requires_explicit_host_and_user")
        return 2
    try:
        interval = int(os.environ.get("ESHOPI_IMAP_PILOT_INTERVAL", "120"))
        if not 30 <= interval <= 900:
            raise ValueError
    except ValueError:
        LOG.error("pilot_interval_must_be_30_to_900_seconds")
        return 2
    path = Path("/pilot-data/pilot.db")
    telegram = None
    if os.environ.get("ESHOPI_TELEGRAM_ENABLED") == "1":
        try:
            telegram = TelegramAlerts(os.environ.get("ESHOPI_TELEGRAM_CHAT_ID", "").strip(), read_token())
        except TelegramError as exc:
            LOG.error("%s", exc)
            return 2
    try:
        password = configured_password()
    except IntakeError as exc:
        LOG.error("%s", exc)
        return 2
    source = "imap:" + hashlib.sha256(json.dumps(
        [host.lower(), user, mailbox], ensure_ascii=True
    ).encode()).hexdigest()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    on_result = telegram.enqueue if telegram else None
    if os.environ.get("ESHOPI_IMAP_AI_SHADOW") == "1":
        worker = shadow_worker(on_result=on_result)
    else:
        worker = partial(process_next, on_result=on_result)

    def drain(db_path):
        return drain_ready(db_path, worker=worker)

    LOG.info("pilot_started_read_only")
    while not stop.is_set():
        try:
            result, processed = run_cycle(path, lambda: poll_remote(
                path, host=host, user=user, mailbox=mailbox, source=source,
                password=password,
            ), drain=drain)
        except IntakeError as exc:
            LOG.error("%s", exc)
            return 2
        except (sqlite3.Error, ValueError):
            LOG.error("pilot_stopped_check_local_database_and_configuration")
            return 2
        if result is not None:
            LOG.info("pilot_poll initialized=%s queued=%d processed=%d",
                     result.initialized, result.queued, processed)
        elif processed:
            LOG.info("pilot_processed_during_disconnect count=%d", processed)
        if telegram and not stop.is_set():
            try:
                outcome = telegram.flush_one(path)
            except sqlite3.Error:
                LOG.warning("telegram_outbox_unavailable")
            else:
                if outcome != "idle":
                    LOG.info("telegram_%s", outcome)
        stop.wait(interval)
    LOG.info("pilot_stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
