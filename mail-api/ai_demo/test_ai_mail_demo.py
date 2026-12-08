import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from ai_demo.ai_mail_demo import CASES, ENDPOINT, InvalidPrediction, SCHEMA, evaluate, parse_prediction, predict, save_report


class AiMailDemoTests(unittest.TestCase):
    def test_strict_category_and_intent(self):
        self.assertEqual(parse_prediction('{"category":"needs_reply","intent":"return_request"}'),
                         ("needs_reply", "return_request"))
        for raw in (
            "not JSON", '[]', '{"category":"bad","intent":null}',
            '{"category":"no_reply","intent":"shipment_status"}',
            '{"category":"needs_reply","intent":null}', '{"category":"needs_review","intent":null,"x":1}',
        ):
            with self.subTest(raw=raw), self.assertRaises(InvalidPrediction):
                parse_prediction(raw)

    def test_ollama_contract_uses_separate_synthetic_user_message(self):
        requests = []
        class StubOpener:
            def open(self, request, timeout):
                requests.append(request)
                response = {"message": {"content": '{"category":"needs_reply","intent":"shipment_status"}'}}
                return io.BytesIO(json.dumps(response).encode())

        case = CASES[0]
        self.assertEqual(predict(case, "test-model", opener=StubOpener()), case.expected)
        request = requests[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, ENDPOINT)
        self.assertEqual(payload["format"], SCHEMA)
        self.assertFalse(payload["stream"])
        self.assertEqual(json.loads(payload["messages"][1]["content"]),
                         {"subject":case.subject, "body":case.body})

    def test_benchmark_counts_invalid_output_as_miss(self):
        def fake(case, model):
            if case is CASES[1]:
                raise InvalidPrediction("bad model output")
            return case.expected

        report = evaluate("stub", fake, CASES[:2])
        self.assertEqual(report["summary"]["total"], 2)
        self.assertEqual(report["summary"]["ai_exact_correct"], 1)
        self.assertEqual(report["summary"]["ai_invalid"], 1)
        self.assertNotIn(CASES[0].body, json.dumps(report))

    def test_bilingual_report_saves_labels_and_synthetic_text(self):
        report = evaluate("stub", lambda case, _: case.expected)
        self.assertEqual(report["by_language"]["pl"]["total"], 13)
        self.assertEqual(report["by_language"]["en"]["total"], 13)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "comparison.db"
            first, second = save_report(path, report), save_report(path, report)
            self.assertNotEqual(first, second)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM ai_eval_runs").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM ai_eval_cases").fetchone()[0], 52)
                row = db.execute(
                    "SELECT language, expected_category, ai_intent, subject, body FROM ai_eval_cases WHERE run_id=? AND case_id=?",
                    (first, "en-return-instructions"),
                ).fetchone()
                fixture = next(case for case in CASES if case.key == "en-return-instructions")
                self.assertEqual(row, ("en", "needs_reply", "return_request", fixture.subject, fixture.body))
                self.assertNotIn(fixture.body, json.dumps(report))
