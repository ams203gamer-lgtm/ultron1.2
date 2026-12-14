import unittest

from app.youtube_growth import growth_context, growth_playbook, load_dataset


class YouTubeGrowthKnowledgeTests(unittest.TestCase):
    def test_dataset_has_sources_and_policy_guardrails(self):
        data = load_dataset()
        self.assertTrue(data["channel_case_studies"])
        self.assertTrue(data["strategy_evidence"])
        self.assertTrue(data["policy_guardrails"])
        self.assertTrue(all(item.get("source", "").startswith("https://") for item in data["channel_case_studies"]))

    def test_growth_context_only_loads_for_relevant_queries(self):
        self.assertEqual(growth_context("What is a router?"), "")
        context = growth_context("How can my YouTube Shorts channel reach monetization?")
        self.assertIn("10 million", context)
        self.assertIn("Policy guardrails", context)

    def test_playbook_exposes_safe_summary(self):
        result = growth_playbook()
        self.assertEqual(result["dataset_version"], "1.0")
        self.assertIn("workflow", result["recommended_experiment"])
        self.assertIn("source_quality_note", result)


if __name__ == "__main__":
    unittest.main()
