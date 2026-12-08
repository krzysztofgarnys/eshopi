"""Optional local AI comparison. Never replace the rules result."""
import logging
import sqlite3
from contextlib import closing

from ai_mail_cases import Case
from ai_mail_ollama import InvalidPrediction, ModelUnavailable, predict
from app import classify
from mail_queue import process_next

LOG = logging.getLogger(__name__)
DEFAULT_MODEL = "qwen2.5:1.5b"


def _save(path, email, model, status, prediction):
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS email_ai_shadow (
                source TEXT NOT NULL, message_id TEXT NOT NULL,
                model TEXT NOT NULL, status TEXT NOT NULL,
                category TEXT, intent TEXT,
                PRIMARY KEY (source, message_id, model)
            )
        """)
        db.execute("""
            INSERT OR IGNORE INTO email_ai_shadow
                (source, message_id, model, status, category, intent)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (email.source, email.message_id, model, status, *prediction))


def shadow_worker(model=DEFAULT_MODEL, *, predictor=predict):
    """Wrap the existing queue worker; call AI only after the rule commit."""
    def work(path):
        email_to_compare = None

        def capture(email):
            nonlocal email_to_compare
            result = classify(email)
            email_to_compare = email
            return result

        result = process_next(path, classifier=capture)
        if result != "processed" or email_to_compare is None:
            return result

        email = email_to_compare
        # The local model has a small context window. Keep this payload in memory.
        sample = Case(email.message_id, email.subject[:250], email.body[:1500], "needs_review")
        try:
            prediction = predictor(sample, model)
            status = "ok"
        except InvalidPrediction:
            status, prediction = "invalid_output", (None, None)
        except ModelUnavailable:
            status, prediction = "unavailable", (None, None)

        try:
            _save(path, email, model, status, prediction)
        except sqlite3.Error:
            LOG.warning("ai_shadow_result_not_saved")
        return result

    return work
