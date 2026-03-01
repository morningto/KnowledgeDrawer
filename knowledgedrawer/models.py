"""Pydantic data models for KnowledgeDrawer."""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class RawContent(BaseModel):
    """Output from a Fetcher: raw extracted text and metadata."""

    source: str
    source_type: str  # "web" | "pdf" | "docx" | "txt"
    title: str
    text: str
    metadata: dict = Field(default_factory=dict)


class TechConcept(BaseModel):
    """A technical concept/term discovered in Phase 1 of summarization."""

    id: int
    name: str
    one_line: str  # one-sentence description to help the user decide


class ConceptExplanation(BaseModel):
    """Full explanation for a concept chosen by the user."""

    name: str
    brief: str
    how_it_works: str
    analogy: str
    relation_to_topic: str


class Principle(BaseModel):
    name: str
    summary: str
    details: str


class Improvement(BaseModel):
    previous_tech: str
    aspect: str
    description: str


class Application(BaseModel):
    industry: str
    use_case: str
    example: str


class Tip(BaseModel):
    title: str
    content: str


class Reference(BaseModel):
    title: str
    citation: str
    url: Optional[str] = None


class KnowledgeSummary(BaseModel):
    """Full structured summary produced by Phase 2 of summarization."""

    topic: str
    core_principles: list[Principle] = Field(default_factory=list)
    improvements: list[Improvement] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    industry_applications: list[Application] = Field(default_factory=list)
    tips: list[Tip] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)
    concept_explanations: list[ConceptExplanation] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.now)
