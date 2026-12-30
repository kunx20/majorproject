import re
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


def _keyword_overlap(question: str, context: str) -> float:
    stopwords = {
        "what", "when", "where", "why", "how", "is", "are", "the", "a", "an",
        "for", "with", "without", "should", "can", "could", "would", "do",
        "does", "did", "first", "line", "treatment", "question", "answer",
        "patient", "medical", "guideline", "guidelines",
    }
    question_words = {
        word for word in re.findall(r"\b\w+\b", question.lower())
        if len(word) > 2 and word not in stopwords
    }
    context_words = {
        word for word in re.findall(r"\b\w+\b", context.lower())
        if len(word) > 2 and word not in stopwords
    }
    if not question_words or not context_words:
        return 0.0
    return len(question_words & context_words) / len(question_words)


def generate_answer_fallback(question: str, context: str, mode: str = "simple") -> str:
    answer = context.strip()
    if len(answer) > 500:
        answer = answer[:500] + "..."

    if mode == "simple":
        replacements = {
            "pharmacological treatment": "medicine treatment",
            "non-pharmacological": "care without medicine",
            "intravenous": "given into a vein",
            "subcutaneous": "given under the skin",
            "hypertension": "high blood pressure",
            "contraindication": "reason not to use",
        }
        for technical, simple in replacements.items():
            answer = re.sub(re.escape(technical), simple, answer, flags=re.IGNORECASE)

    return (
        "What the guideline says:\n"
        f"{' '.join(answer.split())}\n\n"
        "This is general information, not personal medical advice."
    )


def clean_response(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    answer = "\n".join(lines).replace("**", "").replace("__", "").replace("`", "")
    if not answer:
        return "Not stated in the provided guideline."
    if "not personal medical" not in answer.lower():
        answer += "\n\nThis is general information, not a personal medical prescription."
    return answer


def build_guideline_prompt(question: str, context: str, mode: str = "simple") -> str:
    if mode == "technical":
        audience_instructions = (
            "Provide a concise, clinical, structured response using standard medical "
            "terminology from the guidelines."
        )
    else:
        audience_instructions = (
            "Explain the answer in clear, everyday language that a non-medical person "
            "can easily understand. Use short bullet points. If a medical term is "
            "necessary, briefly explain it in plain words."
        )

    return f"""Answer one clinical question using only the guideline context.
{audience_instructions}
Stay strictly grounded in the provided context. Do not infer missing facts or doses.
If the answer is not stated, say "Not stated in the provided guideline."
End each factual bullet or sentence with the exact source and section label shown in
the context. Do not cite a section that is not present in the context.

Question: {question}
Guideline context:
{context}
"""


def _has_grounded_citations(answer: str, context: str) -> bool:
    source_labels = set(
        re.findall(r"\[Clinical Guidelines, Section [^\]]+\]", context)
    )
    answer_labels = set(
        re.findall(r"\[Clinical Guidelines, Section [^\]]+\]", answer)
    )
    if not answer_labels or not answer_labels.issubset(source_labels):
        return False

    for line in answer.splitlines():
        statement = line.strip().lstrip("-*• ").strip()
        if not statement or (
            "general information" in statement.lower()
            and "personal medical" in statement.lower()
        ):
            continue
        if not any(label in statement for label in source_labels):
            return False
    return True


def _has_only_supported_quantities(answer: str, context: str) -> bool:
    quantity_pattern = re.compile(
        r"\b\d+(?:[.,]\d+)?\s*(?:[-–]\s*\d+(?:[.,]\d+)?\s*)?"
        r"(?:%|mg|mcg|μg|g|kg|ml|mL|L|units?|tablets?|capsules?|"
        r"hours?|days?|weeks?|months?|years?|times?|BD|OD|TDS|QID)\b",
        re.IGNORECASE,
    )
    normalized_context = re.sub(r"\s+", " ", context).lower()
    return all(
        re.sub(r"\s+", " ", quantity).lower() in normalized_context
        for quantity in quantity_pattern.findall(answer)
    )


def _call_gemini(prompt: str) -> str | None:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
            max_output_tokens=500,
        ),
    )
    return response.text


def generate_answer_from_guidelines(
    question: str,
    context: str,
    mode: str = "simple",
) -> tuple[str, bool]:
    if not context or not context.strip():
        return "I could not find relevant information in the provided guideline.", False

    if _keyword_overlap(question, context) < 0.05:
        return "I could not find relevant information in the provided guideline.", False

    if settings.GEMINI_API_KEY:
        try:
            response_text = _call_gemini(build_guideline_prompt(question, context, mode))
            if response_text and response_text.strip():
                answer = clean_response(response_text)
                if (
                    _has_grounded_citations(answer, context)
                    and _has_only_supported_quantities(answer, context)
                ):
                    return answer, False
                logger.warning(
                    "Gemini response failed citation or quantity verification; "
                    "using extractive guideline fallback."
                )
                return generate_answer_fallback(question, context, mode), True
            logger.error(
                "Gemini returned an empty response (status=empty_response); "
                "using extractive guideline fallback."
            )
        except Exception as error:
            status_code = getattr(error, "status_code", None)
            if status_code is None:
                status_code = getattr(error, "code", None)
            if status_code is None:
                response = getattr(error, "response", None)
                status_code = getattr(response, "status_code", None)
                if status_code is None:
                    status_code = getattr(response, "status", None)
            logger.exception(
                "Gemini request failed (provider_status=%r, exception=%r); "
                "using extractive guideline fallback.",
                status_code,
                error,
            )
        return generate_answer_fallback(question, context, mode), True

    logger.warning("Gemini API key is not configured; using extractive guideline fallback.")
    return generate_answer_fallback(question, context, mode), True
