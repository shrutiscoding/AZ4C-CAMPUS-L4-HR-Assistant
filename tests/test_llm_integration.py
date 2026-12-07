
from assistant import qa


def test_llm_disabled_by_default(monkeypatch):
    monkeypatch.delenv("HR_ASSISTANT_USE_LLM", raising=False)
    assert qa._llm_enabled() is False


def test_llm_disabled_returns_original_answer(monkeypatch):
    monkeypatch.setenv("HR_ASSISTANT_USE_LLM", "0")

    original = {
        "answer": "You get 18 days of leave. (Section 4.2)",
        "section": "4.2 Earned leave",
    }

    def should_not_call(**kwargs):
        raise AssertionError("LLM should not be called")

    monkeypatch.setattr(qa, "_safe_llm_rewrite", should_not_call)

    assert qa._maybe_rewrite_answer(original) == original


def test_llm_rewrite_preserves_numbers_and_citation(monkeypatch):
    monkeypatch.setenv("HR_ASSISTANT_USE_LLM", "1")

    monkeypatch.setattr(
        "assistant.llm.chat",
        lambda *args, **kwargs:
            "Employees receive 18 days of leave each year. (Section 4.2)",
    )

    original = {
        "answer": "You get 18 days of leave. (Section 4.2)",
        "section": "4.2 Earned leave",
    }

    result = qa._maybe_rewrite_answer(original)

    assert result["answer"] == (
        "Employees receive 18 days of leave each year. (Section 4.2)"
    )
    assert result["section"] == "4.2 Earned leave"


def test_llm_cannot_change_numeric_values(monkeypatch):
    monkeypatch.setattr(
        "assistant.llm.chat",
        lambda *args, **kwargs:
            "Employees receive 20 days of leave. (Section 4.2)",
    )

    original = "Employees receive 18 days of leave. (Section 4.2)"

    result = qa._safe_llm_rewrite(original, "4.2 Earned leave")

    assert result == original


def test_llm_cannot_remove_section_citation(monkeypatch):
    monkeypatch.setattr(
        "assistant.llm.chat",
        lambda *args, **kwargs:
            "Employees receive 18 days of leave.",
    )

    original = "Employees receive 18 days of leave. (Section 4.2)"

    result = qa._safe_llm_rewrite(original, "4.2 Earned leave")

    assert result == original


def test_llm_api_failure_returns_original(monkeypatch):
    monkeypatch.setenv("HR_ASSISTANT_USE_LLM", "1")

    def failing_chat(*args, **kwargs):
        raise RuntimeError("API unavailable")

    monkeypatch.setattr("assistant.llm.chat", failing_chat)

    original = {
        "answer": "You get 18 days of leave. (Section 4.2)",
        "section": "4.2 Earned leave",
    }

    result = qa._maybe_rewrite_answer(original)

    assert result == original


def test_unsupported_answer_does_not_call_llm(monkeypatch):
    monkeypatch.setenv("HR_ASSISTANT_USE_LLM", "1")

    def unexpected_call(**kwargs):
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr(qa, "_safe_llm_rewrite", unexpected_call)

    original = {
        "answer": "The handbook does not cover this. Please ask HR.",
        "section": None,
    }

    assert qa._maybe_rewrite_answer(original) == original
