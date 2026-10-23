"""Unit tests for DocumentSpecialist."""

from backend.adix.specialists.documents import DocumentSpecialist


def test_document_summarize_empty():
    res = DocumentSpecialist.summarize("")
    assert res["word_count"] == 0
    assert res["key_takeaways"] == []
    assert res["action_items"] == []


def test_document_summarize_structured():
    sample_text = """
    ADIX is an autonomous desktop assistant for Windows.
    It executes tasks in a strictly sandboxed workspace with no external cloud requirements.
    Review the proposed media pipeline before deployment.
    Ensure all unit tests pass with zero errors.
    """
    res = DocumentSpecialist.summarize(sample_text)
    assert res["word_count"] > 10
    assert "ADIX is an autonomous desktop assistant" in res["executive_summary"]
    assert len(res["key_takeaways"]) > 0
    assert any("Review" in item or "Ensure" in item for item in res["action_items"])


def test_document_draft_email_professional():
    draft = DocumentSpecialist.draft_email(
        intent="Follow up on systems engineer interview",
        recipient="Jane Doe",
        tone="professional",
        context="Discussing the technical architecture interview from yesterday.",
    )
    assert draft["to"] == "Jane Doe"
    assert "Inquiry & Application Follow-Up" in draft["subject"]
    assert "Dear Jane Doe," in draft["body"]
    assert "Kind regards," in draft["body"]
    assert "Adib Ahasan Chowdhury" in draft["body"]


def test_document_draft_email_casual_and_urgent():
    casual = DocumentSpecialist.draft_email(intent="lunch sync", recipient="Sam", tone="casual")
    assert "Hi Sam," in casual["body"]
    assert "Best," in casual["body"]

    urgent = DocumentSpecialist.draft_email(intent="server outage", recipient="DevOps", tone="urgent")
    assert "Action Required: Server outage" in urgent["subject"]
    assert "prompt attention" in urgent["body"]


def test_document_research_brief():
    brief = DocumentSpecialist.research_brief(
        topic="Local Speech Recognition Latency",
        notes="Whisper large-v3 turbo achieves sub-200ms inference on RTX 4060.",
    )
    assert "Local Speech Recognition Latency" in brief["title"]
    assert len(brief["key_findings"]) >= 3
    assert any("RTX 4060" in f for f in brief["key_findings"])
    assert len(brief["sources"]) > 0
    assert len(brief["next_steps"]) > 0
