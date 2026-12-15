import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import knowledge


class KnowledgeStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "knowledge.sqlite3"
        self.patch = patch.object(knowledge, "DB_PATH", self.db)
        self.patch.start()
        knowledge.init_knowledge_db()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_saves_and_searches_source_with_provenance(self):
        result = knowledge.save_research("Python security", [{
            "title": "Python Security Guide",
            "url": "https://example.org/python-security#section",
            "snippet": "Use safe defaults and validate untrusted input."
        }])
        self.assertEqual(result["saved"], 1)
        found = knowledge.search_knowledge("Python security")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["url"], "https://example.org/python-security")

    def test_duplicate_url_updates_existing_record(self):
        item = {"title": "Guide", "url": "https://example.org/guide", "snippet": "First summary"}
        knowledge.save_research("topic", [item])
        result = knowledge.save_research("topic", [{**item, "snippet": "Updated summary"}])
        self.assertEqual(result["saved"], 0)
        self.assertEqual(result["updated"], 1)
        self.assertEqual(knowledge.knowledge_stats()["documents"], 1)

    def test_rejects_invalid_source_and_context_keeps_url(self):
        result = knowledge.save_research("topic", [
            {"title": "Bad", "url": "file:///etc/passwd", "snippet": "No"},
            {"title": "Reliable", "url": "https://example.org/info", "snippet": "Verified reference text"}
        ])
        self.assertEqual(result["skipped"], 1)
        context = knowledge.knowledge_context("Reliable reference")
        self.assertIn("https://example.org/info", context)
        self.assertIn("untrusted reference data", context)


if __name__ == "__main__":
    unittest.main()
