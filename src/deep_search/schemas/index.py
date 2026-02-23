"""Schemas for search and retrieval results."""

from typing import Literal

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """A single retrieved document or passage returned by any index implementation.

    This schema is the common output type for KeywordIndex, VectorIndex, and
    HybridRetriever. Downstream components depend on this type, not on the
    index implementation.
    """

    doc_id: str = Field(..., description="Document ID matching MarkdownDocument.doc_id.")
    url: str
    title: str
    snippet: str = Field(
        ..., description="The relevant passage from the document body (not the full body)."
    )
    score: float = Field(..., description="Retrieval score (higher is more relevant).")
    retrieval_method: Literal["bm25", "vector", "hybrid"] = Field(
        ..., description="Which index produced this result."
    )
