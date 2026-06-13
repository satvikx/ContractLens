from pydantic import BaseModel
from typing import List, Optional


class ClauseHighlight(BaseModel):
    text: str
    risk_level: str          # "high" | "medium" | "low" | "info"
    risk_type: str           # e.g. "Liability", "Termination", "IP Rights" …
    explanation: str
    page: Optional[int] = None
    start_char: Optional[int] = None
    end_char: Optional[int] = None


class AnalysisResult(BaseModel):
    document_id: str
    filename: str
    summary: str
    overall_risk: str        # "high" | "medium" | "low"
    highlights: List[ClauseHighlight]
    total_pages: int


class QueryRequest(BaseModel):
    document_id: str
    question: str


class QueryResponse(BaseModel):
    answer: str
    source_clauses: List[ClauseHighlight]


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    total_pages: int
    message: str
