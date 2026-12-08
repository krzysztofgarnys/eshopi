import unittest

from app import Email, classify


class RuleClassifierTests(unittest.TestCase):
    def test_triage(self):
        samples = {
            "Status paczki": ("needs_reply", "shipment_status"),
            "Odbierz swoją wygraną": ("suspected_spam", None),
            "Potwierdzam odbiór": ("no_reply", None),
            "Inna wiadomość": ("needs_review", None),
        }
        for i, (subject, expected) in enumerate(samples.items()):
            with self.subTest(subject=subject):
                email = Email(source='test', message_id=str(i), subject=subject, body='')
                self.assertEqual(classify(email), expected)
