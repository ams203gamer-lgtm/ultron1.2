import unittest
from unittest.mock import patch

from app import self_healing


class SelfHealingTests(unittest.TestCase):
    def test_retries_transient_failure_then_succeeds(self):
        calls = {"count": 0}

        def operation():
            calls["count"] += 1
            if calls["count"] < 3:
                raise TimeoutError("temporary network timeout")
            return "recovered"

        result = self_healing.retry_transient(operation, sleep=lambda _: None)
        self.assertEqual(result, "recovered")
        self.assertEqual(calls["count"], 3)

    def test_does_not_retry_permanent_failure(self):
        calls = {"count": 0}

        def operation():
            calls["count"] += 1
            raise ValueError("bad request")

        with self.assertRaises(ValueError):
            self_healing.retry_transient(operation, sleep=lambda _: None)
        self.assertEqual(calls["count"], 1)

    def test_retry_attempts_are_bounded(self):
        with self.assertRaises(ValueError):
            self_healing.retry_transient(lambda: None, attempts=4)

    def test_health_report_includes_safe_repair_scope(self):
        with patch.object(self_healing, "GROQ_API_KEY", "configured"), patch.object(
            self_healing, "TOKEN", "configured"
        ):
            report = self_healing.health_report(repair=False)
        self.assertIn(report["status"], {"healthy", "degraded"})
        self.assertIn("workspace", report["checks"])
        self.assertIn("memory_database", report["checks"])
        self.assertIn("only", report["repair_scope"])


if __name__ == "__main__":
    unittest.main()
