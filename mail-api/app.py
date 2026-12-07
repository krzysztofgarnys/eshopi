import os
import re
import sqlite3
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from pydantic import BaseModel, StringConstraints

app = FastAPI(title="Lokalny analizator poczty")
Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Subject = Annotated[str, StringConstraints(max_length=1000)]
Body = Annotated[str, StringConstraints(max_length=50000)]
Category = Literal["needs_reply", "no_reply", "suspected_spam", "needs_review"]

class Email(BaseModel):
    source: Key
    message_id: Key
    subject: Subject
    body: Body

class Result(BaseModel):
    message_id: str
    category: Category
    intent: str | None
    duplicate: bool

def classify(email: Email) -> tuple[Category, str | None]:
    text = (email.subject + "\n" + email.body).casefold()
    if re.search(r"\b(gdzie (jest )?(moja )?(paczka|przesyłka)|status (paczki|przesyłki)|kiedy (dotrze|dojdzie))\b", text):
        return "needs_reply", "shipment_status"
    if re.search(r"\b(odbierz (swoją )?wygraną|podaj hasło|kliknij po nagrodę)\b", text):
        return "suspected_spam", None
    if re.search(r"\b(dziękuję za odpowiedź|paczka dotarła|potwierdzam odbiór)\b", text) and "?" not in text:
        return "no_reply", None
    return "needs_review", None

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/emails/analyze", response_model=Result)
def analyze(email: Email):
    path = Path(os.environ.get("MAIL_DB_PATH", "/data/mail-monitor.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS email_results (
                    source TEXT NOT NULL,
                    message_id TEXT NOT NULL,
                    category TEXT NOT NULL, 
                    intent TEXT,
                    PRIMARY KEY (source, message_id)
                )
            """)
            conn.execute("BEGIN IMMEDIATE")
            key = (email.source, email.message_id)
            cached = conn.execute(
                "SELECT category, intent FROM email_results WHERE source=? AND message_id=?", key
            ).fetchone()
            if cached is not None:
                return Result(message_id=email.message_id, category=cached[0],
                              intent=cached[1], duplicate=True)
            category, intent = classify(email)
            conn.execute(
                "INSERT INTO email_results (source, message_id, category, intent) VALUES (?, ?, ?, ?)",
                (*key, category, intent),
            )
            return Result(message_id=email.message_id, category=category, intent=intent, duplicate=False)
    finally:
        conn.close()
