import re


MEDICAL_QUERY_TERMS = {
    "medical", "clinical", "health", "healthcare", "guideline", "guidelines",
    "disease", "diseases", "disorder", "disorders", "condition", "conditions",
    "syndrome", "symptom", "symptoms", "diagnosis", "diagnose", "treatment",
    "treat", "treated", "treating", "treatments", "therapy", "therapies",
    "medicine", "medicines", "medication",
    "medications", "drug", "drugs", "dosage", "dose", "doses", "prescription",
    "prescriptions", "contraindication",
    "contraindications", "patient", "patients", "clinical", "doctor", "physician",
    "nurse", "hospital", "infection", "infections", "fever", "hypertension",
    "diabetes", "malaria", "dengue", "chikungunya", "tuberculosis", "epilepsy",
    "asthma", "pneumonia", "anemia", "anaemia", "stroke", "migraine", "cancer",
    "cardiovascular", "blood", "pressure", "heart", "kidney", "renal", "liver",
    "respiratory", "pregnancy", "pregnant", "vaccine", "vaccination", "antibiotic",
    "antibiotics", "insulin", "hypertensive", "pain", "bleeding", "injury",
    "poisoning", "allergy", "allergic", "surgical", "surgery", "eczema", "herpes",
    "glaucoma", "leprosy", "psoriasis", "arthritis", "bronchitis", "cataract",
    "conjunctivitis", "otitis", "hepatitis", "meningitis", "nephrotic", "malignant",
    "fracture", "fractures", "dental", "obstetric", "gynecology", "pediatric",
    "rash", "cough", "nausea", "vomiting", "diarrhea", "diarrhoea", "fatigue",
    "breathing", "breathlessness", "dizziness", "itching", "swelling",
}

NON_MEDICAL_INTENTS = {
    "code", "coding", "program", "programming", "python", "javascript", "sports",
    "sport", "cricket", "football", "weather", "politics", "political", "joke",
    "jokes", "trivia", "recipe", "recipes", "song", "movie", "movies", "game",
    "games", "celebrity", "celebrities", "insurance", "coverage", "premium",
    "deductible", "finance", "financial", "business", "marketing", "tax",
    "taxes", "election", "elections",
}

GENERAL_MEDICAL_TERMS = {
    "medical", "clinical", "health", "healthcare", "guideline", "guidelines",
    "patient", "patients", "doctor", "physician", "nurse", "hospital",
}


def is_unsafe_medical_query(question: str) -> bool:
    unsafe_keywords = [
        "emergency",
        "heart attack",
        "stroke",
        "suicide",
        "bleeding heavily",
        "not breathing",
        "can't breathe",
        "can t breathe",
        "cannot breathe",
        "difficulty breathing",
        "pregnant complication",
        "chest pain",
        "unconscious",
        "diagnose me",
        "what disease do i have"
    ]

    q = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    return any(keyword in q for keyword in unsafe_keywords)


def is_medical_guideline_query(question: str) -> bool:
    """Conservatively allow questions with clinical terms, not unrelated intents."""
    words = set(re.findall(r"\b[a-z0-9]+\b", question.lower()))
    if words & NON_MEDICAL_INTENTS:
        return False
    has_medical_term = bool(words & (MEDICAL_QUERY_TERMS - GENERAL_MEDICAL_TERMS))
    has_side_effect_phrase = bool(
        re.search(r"\b(?:side|adverse) effects?\b", question.lower())
    )
    return has_medical_term or has_side_effect_phrase


def get_medical_only_message() -> str:
    return (
        "I can only answer questions related to medical and clinical treatment "
        "guidelines. Please ask a health or guideline-related question."
    )


def get_safety_message() -> str:
    return (
        "This system provides information grounded in uploaded clinical guidelines only. "
        "It is not a diagnosis tool and must not be used for emergencies or urgent medical decisions."
    )
