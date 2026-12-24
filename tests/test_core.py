import tempfile
import unittest
from pathlib import Path
from support.model import Classifier, ROOT, read_rows, get_model
from support.store import Store
from support.triage import triage
from train import evaluate
from support.drafts import generate_draft
from unittest.mock import patch

class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_rows(ROOT / "data" / "demo.csv")
        cls.model = Classifier().fit(cls.rows)

    def test_classification(self):
        self.assertEqual(self.model.predict("I need a refund for my purchase")[0], "REFUND")
        self.assertEqual(self.model.predict("download my invoice")[0], "INVOICE")

    def test_unknown(self):
        self.assertEqual(self.model.predict("zzqqg wwwwzz"), ("UNKNOWN", 0.0))

    def test_security_override(self):
        ticket = triage(self.model, "Unauthorized payment", "My account was hacked")
        self.assertEqual(ticket["priority"], "Critical")
        self.assertEqual(ticket["department"], "Security Review")
        self.assertTrue(ticket["manual_review"])

    def test_sentiment(self):
        self.assertEqual(triage(self.model, "Order", "Terrible experience, I am angry")["sentiment"], "Negative")

    def test_model_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "model.json"
            self.model.save(path)
            self.assertEqual(self.model.predict("refund please"), Classifier.load(path).predict("refund please"))

    def test_store_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            db = Store(Path(d) / "test.db")
            result = triage(self.model, "Refund", "Request a refund")
            created = db.create("Refund", "Request a refund", result)
            self.assertEqual(db.get(created["id"])["status"], "Open")
            assigned = db.assign_department(created["id"], "Returns & Refunds")
            self.assertEqual(assigned["department"], "Returns & Refunds")
            self.assertFalse(assigned["manual_review"])
            db.change_status(created["id"], "In Progress")
            db.change_status(created["id"], "Resolved")
            self.assertEqual(db.stats()["by_status"], {"Resolved": 1})
            self.assertEqual(len(db.list("Resolved")), 1)
            with self.assertRaises(ValueError):
                db.change_status(created["id"], "Resolved")
            with self.assertRaises(KeyError):
                db.change_status("missing", "Open")
            with self.assertRaises(ValueError):
                db.create("  ", "valid", result)

    def test_template_draft(self):
        ticket = {"draft": "Please share an order reference."}
        with patch.dict("os.environ", {"OLLAMA_MODEL": ""}):
            self.assertEqual(generate_draft(ticket), {"draft": ticket["draft"], "source": "template"})

    def test_dataset_aliases_and_review_default(self):
        from support.triage import ROUTES
        class FixedModel:
            def predict(self, text):
                return "CANCEL", 0.99
        self.assertEqual(ROUTES["SHIPPING"], "Logistics")
        self.assertEqual(ROUTES["SUBSCRIPTION"], "Marketing")
        with patch.dict("os.environ", {"TICKET_AUTO_ROUTE": "0"}):
            result = triage(FixedModel(), "Cancellation fee", "I was billed")
            self.assertEqual(result["department"], "Manual Triage")
            self.assertEqual(result["suggested_department"], "Billing")
            self.assertTrue(result["manual_review"])
        with patch.dict("os.environ", {"TICKET_AUTO_ROUTE": "1"}):
            self.assertEqual(triage(FixedModel(), "Cancellation fee", "I was billed")["department"], "Billing")

    def test_holdout(self):
        report, _ = evaluate(self.rows)
        self.assertGreater(report["test_rows"], 0)
        self.assertGreaterEqual(report["accuracy"], 0)
        self.assertLessEqual(report["accuracy"], 1)

if __name__ == "__main__":
    unittest.main()
