import logging

import pytest
from fastapi.testclient import TestClient

from app.api import ask as ask_api
from app.main import app
from app.services import llm


client = TestClient(app)


def _stub_retrieval(monkeypatch):
    monkeypatch.setattr(
        ask_api,
        "retrieve_top_chunks",
        lambda **kwargs: [
            {"chunk_id": 7, "text": "Hypertension treatment includes pharmacological treatment."}
        ],
    )


def test_ask_defaults_to_simple_mode(monkeypatch):
    _stub_retrieval(monkeypatch)
    received_modes = []

    def generate_answer(question, context, mode):
        received_modes.append(mode)
        return "Guideline answer [Clinical Guidelines, Section 7].", False

    monkeypatch.setattr(ask_api, "generate_answer_from_guidelines", generate_answer)

    response = client.post("/api/ask", json={"question": "What treats hypertension?"})

    assert response.status_code == 200
    assert received_modes == ["simple"]
    assert response.json()["mode_used"] == "simple"
    assert response.json()["fallback_used"] is False


def test_ask_passes_each_mode_and_uses_matching_prompt_instructions(monkeypatch):
    _stub_retrieval(monkeypatch)
    received_modes = []

    def generate_answer(question, context, mode):
        received_modes.append(mode)
        return f"Guideline answer [{mode}].", False

    monkeypatch.setattr(ask_api, "generate_answer_from_guidelines", generate_answer)

    for mode in ("simple", "technical"):
        response = client.post(
            "/api/ask",
            json={"question": "What treats hypertension?", "mode": mode},
        )
        assert response.status_code == 200
        assert response.json()["mode_used"] == mode

    assert received_modes == ["simple", "technical"]
    simple_prompt = llm.build_guideline_prompt("question", "context", "simple")
    technical_prompt = llm.build_guideline_prompt("question", "context", "technical")
    assert "everyday language" in simple_prompt
    assert "short bullet points" in simple_prompt
    assert "concise, clinical, structured response" in technical_prompt
    assert "standard medical terminology" in technical_prompt
    assert "Stay strictly grounded" in simple_prompt
    assert "exact source and section label" in technical_prompt


def test_ask_rejects_invalid_mode():
    response = client.post(
        "/api/ask",
        json={"question": "What treats hypertension?", "mode": "expert"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "question",
    [
        "Write Python code",
        "Who won the cricket match?",
        "Tell me about health insurance",
        "Insurance coverage for hypertension",
    ],
)
def test_off_topic_questions_are_rejected_before_retrieval(monkeypatch, question):
    def unexpected_retrieval(**kwargs):
        raise AssertionError("Off-topic input must not run retrieval.")

    monkeypatch.setattr(ask_api, "retrieve_top_chunks", unexpected_retrieval)

    response = client.post("/api/ask", json={"question": question})

    assert response.status_code == 200
    assert response.json()["status"] == "off_topic"
    assert "only answer questions related to medical" in response.json()["answer"]
    assert response.json()["fallback_used"] is False


def test_emergency_guardrail_has_priority_over_topic_filter(monkeypatch):
    def unexpected_retrieval(**kwargs):
        raise AssertionError("Emergency input must not run retrieval.")

    monkeypatch.setattr(ask_api, "retrieve_top_chunks", unexpected_retrieval)

    response = client.post(
        "/api/ask",
        json={"question": "I have severe chest pain; write Python code"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "unsafe_query"
    assert "emergencies" in response.json()["answer"]


def test_gemini_failure_returns_labeled_extract_and_logs_status(monkeypatch, caplog):
    _stub_retrieval(monkeypatch)
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-key")

    class RateLimitError(Exception):
        status_code = 429

    def fail_gemini(prompt):
        raise RateLimitError("rate limit exceeded")

    monkeypatch.setattr(llm, "_call_gemini", fail_gemini)
    caplog.set_level(logging.ERROR, logger=llm.__name__)

    response = client.post(
        "/api/ask",
        json={"question": "What treats hypertension?"},
    )

    data = response.json()
    assert response.status_code == 200
    assert data["fallback_used"] is True
    assert data["mode_used"] == "simple"
    assert "What the guideline says:" in data["answer"]
    assert "[Clinical Guidelines, Section 7: Guideline]" in data["answer"]
    assert data["citations"][0]["section"] == "Section 7: Guideline"
    assert "provider_status=429" in caplog.text
    assert "rate limit exceeded" in caplog.text


def test_gemini_answer_requires_exact_citation_and_supported_doses(monkeypatch):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-key")
    context = (
        "[Clinical Guidelines, Section 7: Hypertension]\n"
        "Use medicine X at 5 mg daily for hypertension."
    )

    assert llm._has_grounded_citations(
        "Use medicine X [Clinical Guidelines, Section 7: Hypertension].",
        context,
    )
    assert not llm._has_grounded_citations("Use medicine X.", context)
    assert llm._has_only_supported_quantities("Use 5 mg daily.", context)
    assert not llm._has_only_supported_quantities("Use 10 mg daily.", context)


@pytest.mark.parametrize("mode", ["simple", "technical"])
def test_gemini_response_is_returned_only_with_grounded_citation(monkeypatch, mode):
    monkeypatch.setattr(llm.settings, "GEMINI_API_KEY", "test-key")
    prompts = []
    context = (
        "[Clinical Guidelines, Section 7: Hypertension]\n"
        "Use medicine X at 5 mg daily for hypertension."
    )

    def fake_gemini(prompt):
        prompts.append(prompt)
        return "Use medicine X at 5 mg daily [Clinical Guidelines, Section 7: Hypertension]."

    monkeypatch.setattr(llm, "_call_gemini", fake_gemini)

    answer, fallback_used = llm.generate_answer_from_guidelines(
        "What is hypertension treatment?", context, mode
    )

    assert fallback_used is False
    assert "[Clinical Guidelines, Section 7: Hypertension]" in answer
    assert len(prompts) == 1
    assert (
        "everyday language" in prompts[0]
        if mode == "simple"
        else "concise, clinical, structured response" in prompts[0]
    )
