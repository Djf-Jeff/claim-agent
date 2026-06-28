from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, HttpUrl


class EvidenceStance(str, Enum):
    SUPPORT = "support"
    REFUTE = "refute"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


class Verdict(str, Enum):
    VERIFIED = "verified"
    MOSTLY_SUPPORTED = "mostly_supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    INSUFFICIENT = "insufficient"
    LIKELY_FALSE = "likely_false"


class RetrievalMode(str, Enum):
    DEMO = "demo"
    ONLINE = "online"
    HYBRID = "hybrid"


class VerifyRequest(BaseModel):
    text: str = ""
    language: str = "auto"
    retrieval_mode: RetrievalMode = RetrievalMode.HYBRID
    source_url: Optional[HttpUrl] = None


class Claim(BaseModel):
    id: str
    text: str
    claim_type: str
    importance: int = Field(..., ge=1, le=5)


class SearchQuery(BaseModel):
    claim_id: str
    query: str


class Evidence(BaseModel):
    id: str
    claim_id: str
    title: str
    source: str
    url: Optional[HttpUrl] = None
    published_at: str
    snippet: str
    stance: EvidenceStance
    source_quality: int = Field(..., ge=1, le=5)
    relevance: int = Field(..., ge=1, le=5)
    freshness: int = Field(..., ge=1, le=5)
    quality_summary: str = ""
    quality_reasons: List[str] = Field(default_factory=list)


class ClaimAssessment(BaseModel):
    claim: Claim
    queries: List[SearchQuery]
    evidence: List[Evidence]
    verdict: Verdict
    confidence: int = Field(..., ge=0, le=100)
    rationale: str


class AgentStep(BaseModel):
    name: str
    status: str
    detail: str


class VerifyResponse(BaseModel):
    input_text: str
    retrieval_mode: RetrievalMode
    claims: List[Claim]
    assessments: List[ClaimAssessment]
    report_markdown: str
    steps: List[AgentStep]


class FeedbackRequest(BaseModel):
    claim_id: str
    verdict: Verdict
    useful: bool
    comment: str = ""
