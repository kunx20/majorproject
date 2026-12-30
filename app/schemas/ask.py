from pydantic import BaseModel, Field
from typing import List, Literal

class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500, description="Clinical question to answer")
    mode: Literal["simple", "technical"] = "simple"

class Citation(BaseModel):
    source: str
    section: str
    text: str

class AskResponse(BaseModel):
    question: str
    answer: str
    citations: List[Citation]
    status: str
    fallback_used: bool
    mode_used: str
