"""Small, transparent retrieval layer for the curated YouTube growth knowledge base."""
import json
from pathlib import Path

_DATA_PATH = Path(__file__).resolve().parent.parent / "knowledge" / "youtube_growth" / "youtube_growth_dataset.json"

def load_dataset():
    with _DATA_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)

def growth_context(query: str) -> str:
    """Return curated guidance only for YouTube/channel-growth related requests."""
    terms = ("youtube", "short", "channel", "monetiz", "subscriber", "views", "creator", "thumbnail", "retention", "ypp")
    if not any(term in query.lower() for term in terms):
        return ""
    data = load_dataset()
    sections = [
        "CURATED YOUTUBE GROWTH KNOWLEDGE (use as evidence, not guarantees):",
        "Monetization thresholds: " + json.dumps(data["monetization_thresholds"], ensure_ascii=False),
        "Channel case studies: " + json.dumps(data["channel_case_studies"], ensure_ascii=False),
        "Strategy evidence: " + json.dumps(data["strategy_evidence"], ensure_ascii=False),
        "Policy guardrails: " + json.dumps(data["policy_guardrails"], ensure_ascii=False),
        "30-day experiment: " + json.dumps(data["recommended_experiment"], ensure_ascii=False),
        "Source quality: " + data["source_quality_note"],
        "Cite source URLs in user-facing answers when useful. Never claim a case study guarantees results."
    ]
    return "\n".join(sections)

def growth_playbook():
    data = load_dataset()
    return {
        "dataset_version": data["dataset_version"],
        "last_reviewed": data["last_reviewed"],
        "monetization_thresholds": data["monetization_thresholds"],
        "recommended_experiment": data["recommended_experiment"],
        "policy_guardrails": data["policy_guardrails"],
        "source_quality_note": data["source_quality_note"]
    }
