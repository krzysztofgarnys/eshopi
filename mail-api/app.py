"""Mail data validation and local rule-based classification."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints

Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]
Subject = Annotated[str, StringConstraints(max_length=1000)]
Body = Annotated[str, StringConstraints(max_length=50000)]
Category = Literal["needs_reply", "no_reply", "suspected_spam", "needs_review"]

class Email(BaseModel):
    source: Key
    message_id: Key
    subject: Subject
    body: Body

def classify(email: Email) -> tuple[Category, str | None]:
    text = (email.subject + "\n" + email.body).casefold()
    if re.search(r"\b(gdzie (jest )?(moja )?(paczka|przesyłka)|status (paczki|przesyłki)|kiedy (dotrze|dojdzie))\b", text):
        return "needs_reply", "shipment_status"
    if re.search(r"\b(odbierz (swoją )?wygraną|podaj hasło|kliknij po nagrodę)\b", text):
        return "suspected_spam", None
    if re.search(r"\b(dziękuję za odpowiedź|paczka dotarła|potwierdzam odbiór)\b", text) and "?" not in text:
        return "no_reply", None
    return "needs_review", None
