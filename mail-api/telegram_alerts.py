"""Optional Telegram alerts. Never put message contents in the payload."""

import argparse
import http.client
import json
import logging
import re
import sqlite3
import time
import urllib.request
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

LOG = logging.getLogger(__name__)
ALERT = "eShopi: nowy e-mail wymaga odpowiedzi. Sprawdź skrzynkę."
TOKEN_FILE = Path("/run/secrets/telegram_bot_token")
TOKEN_PATTERN = r"[1-9][0-9]{0,18}:[A-Za-z0-9_-]{20,128}"
CHAT_PATTERN = r"[1-9][0-9]{0,18}"


class TelegramError(Exception):
    """Sanitized failure; Bot API URLs contain the token."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_token():
    try:
        token = TOKEN_FILE.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError):
        raise TelegramError("telegram_token_file_unavailable") from None
    if not re.fullmatch(TOKEN_PATTERN, token):
        raise TelegramError("telegram_token_format_invalid")
    return token


def _request(token, method, data, *, opener=None):
    if not re.fullmatch(TOKEN_PATTERN, token) or method not in {"sendMessage", "getUpdates"}:
        raise TelegramError("telegram_configuration_invalid")
    opener = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(data, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with opener.open(req, timeout=8) as response:
            result = json.loads(response.read(256 * 1024))
    except (OSError, http.client.HTTPException, ValueError):
        raise TelegramError("telegram_api_unavailable") from None
    if not isinstance(result, dict) or result.get("ok") is not True:
        raise TelegramError("telegram_api_rejected_request")
    return result.get("result")


@dataclass(frozen=True)
class TelegramAlerts:
    chat_id: str
    token: str = field(repr=False)

    def __post_init__(self):
        if not re.fullmatch(CHAT_PATTERN, self.chat_id) or not re.fullmatch(TOKEN_PATTERN, self.token):
            raise TelegramError("telegram_configuration_invalid")

    @property
    def route(self):
        # Only the public bot ID, never its secret, is persisted.
        return f"{self.token.split(':', 1)[0]}:{self.chat_id}"

    def enqueue(self, conn, key, category, _intent):
        if category != "needs_reply":
            return
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telegram_outbox (
                source TEXT NOT NULL, message_id TEXT NOT NULL, route TEXT NOT NULL,
                retry_at INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (source, message_id, route)
            )
        """)
        conn.execute(
            "INSERT OR IGNORE INTO telegram_outbox (source, message_id, route) VALUES (?, ?, ?)",
            (*key, self.route),
        )

    def send(self):
        _request(self.token, "sendMessage", {"chat_id": int(self.chat_id), "text": ALERT})

    def flush_one(self, path, *, now=None, send=None):
        send = self.send if send is None else send
        now = int(time.time()) if now is None else now
        with closing(sqlite3.connect(path, timeout=10)) as conn:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='telegram_outbox'"
                ).fetchone():
                    return "idle"
                row = conn.execute(
                    """SELECT source, message_id, attempts FROM telegram_outbox
                    WHERE route=? AND retry_at<=? ORDER BY rowid LIMIT 1""", (self.route, now)
                ).fetchone()
                if row is None:
                    return "idle"
                source, message_id, attempts = row
                key = (source, message_id, self.route)
                retry = now + min(3600, 120 * 2 ** min(attempts, 5))
                conn.execute(
                    """UPDATE telegram_outbox SET retry_at=?, attempts=attempts+1
                    WHERE source=? AND message_id=? AND route=?""", (retry, *key)
                )
            # Network I/O is outside the SQLite write transaction.
            try:
                send()
            except TelegramError:
                return "retry_scheduled"
            with conn:
                conn.execute(
                    "DELETE FROM telegram_outbox WHERE source=? AND message_id=? AND route=?", key
                )
            return "sent"


def setup_chat_ids():
    result = _request(read_token(), "getUpdates", {"limit": 100, "allowed_updates": ["message"]})
    if not isinstance(result, list):
        raise TelegramError("telegram_response_invalid")
    found = set()
    for update in result:
        message = update.get("message", {}) if isinstance(update, dict) else {}
        chat = message.get("chat", {})
        chat_id = str(chat.get("id", ""))
        if (chat.get("type") == "private" and message.get("text") == "/start"
                and re.fullmatch(CHAT_PATTERN, chat_id)):
            found.add(chat_id)
    return sorted(found)


def main():
    parser = argparse.ArgumentParser(description="Find the private chat ID for a dedicated Telegram bot")
    parser.add_argument("command", choices=["chat-id"])
    parser.parse_args()
    try:
        ids = setup_chat_ids()
    except TelegramError as exc:
        print(exc)
        return 2
    if len(ids) != 1:
        print("Expected exactly one private chat with a recent /start; use your own dedicated bot.")
        return 2
    print(ids[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
