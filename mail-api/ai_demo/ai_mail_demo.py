"""Compare a local language model with the rules on built-in synthetic email only."""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from uuid import uuid4

# Keep the demo imports available for tests and local benchmark scripts.
from .ai_mail_cases import CASES, Case
from ai_mail_ollama import (
    CATEGORIES,
    ENDPOINT,
    GUIDE,
    INTENTS,
    SCHEMA,
    InvalidPrediction,
    ModelUnavailable,
    NoRedirect,
    parse_prediction,
    predict,
)
from app import Email, classify


def summarize(results):
    summary = {"total": len(results), "ai_invalid": sum(row["ai"] is None for row in results)}
    for kind in ("rules", "ai"):
        summary[kind + "_category_correct"] = sum(
            bool(row[kind]) and row[kind][0] == row["expected"][0] for row in results
        )
        summary[kind + "_exact_correct"] = sum(row[kind] == row["expected"] for row in results)
    return summary


def evaluate(model: str, classifier=predict, cases=CASES):
    results = []
    for case in cases:
        row = {
            "id": case.key,
            "language": case.language,
            "expected": case.expected,
            "rules": classify(Email(source="synthetic", message_id=case.key,
                                    subject=case.subject, body=case.body)),
        }
        try:
            row["ai"] = classifier(case, model)
        except InvalidPrediction:
            row["ai"] = None
        results.append(row)
    by_language = {
        language: summarize([row for row in results if row["language"] == language])
        for language in ("pl", "en") if any(row["language"] == language for row in results)
    }
    return {"model": model, "summary": summarize(results), "by_language": by_language, "cases": results}


def save_report(path, report):
    run_id = uuid4().hex
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("""
            CREATE TABLE IF NOT EXISTS ai_eval_runs (
                run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, model TEXT NOT NULL,
                summary_json TEXT NOT NULL, by_language_json TEXT NOT NULL
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS ai_eval_cases (
                run_id TEXT NOT NULL REFERENCES ai_eval_runs(run_id),
                case_id TEXT NOT NULL, language TEXT NOT NULL,
                subject TEXT NOT NULL, body TEXT NOT NULL,
                expected_category TEXT NOT NULL, expected_intent TEXT,
                rules_category TEXT NOT NULL, rules_intent TEXT,
                ai_category TEXT, ai_intent TEXT,
                PRIMARY KEY (run_id, case_id)
            )
        """)
        existing = {column[1] for column in db.execute("PRAGMA table_info(ai_eval_cases)")}
        if "subject" not in existing:
            db.execute("ALTER TABLE ai_eval_cases ADD COLUMN subject TEXT NOT NULL DEFAULT ''")
        if "body" not in existing:
            db.execute("ALTER TABLE ai_eval_cases ADD COLUMN body TEXT NOT NULL DEFAULT ''")
        db.execute("INSERT INTO ai_eval_runs VALUES (?, ?, ?, ?, ?)", (
            run_id, datetime.now(timezone.utc).isoformat(), report["model"],
            json.dumps(report["summary"]), json.dumps(report["by_language"]),
        ))
        fixtures = {case.key: case for case in CASES}
        db.executemany("""
            INSERT INTO ai_eval_cases (
                run_id, case_id, language, subject, body, expected_category, expected_intent,
                rules_category, rules_intent, ai_category, ai_intent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            (run_id, row["id"], row["language"], fixtures[row["id"]].subject, fixtures[row["id"]].body,
             *row["expected"], *row["rules"], *(row["ai"] or (None, None)))
            for row in report["cases"]
        ))
    return run_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="qwen2.5:1.5b")
    args = parser.parse_args()
    try:
        report = evaluate(args.model)
    except ModelUnavailable as exc:
        parser.exit(2, f"{exc}\n")
    db_path = os.environ.get("ESHOPI_AI_RESULTS_DB")
    if db_path:
        report["run_id"] = save_report(db_path, report)
    print(json.dumps(report, indent=2))
    return 0 if report["summary"]["ai_invalid"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
