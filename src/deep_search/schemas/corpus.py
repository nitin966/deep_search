"""Schemas for raw crawl output, ingested pages, and parsed Markdown documents."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class RawPage(BaseModel):
    """A single page as fetched by the crawler, before any processing.

    All fields are immutable after construction. The raw bytes are stored
    verbatim; no encoding normalization is applied here.
    """

    url: str = Field(..., description="Normalized URL (percent-encoded, trailing slash stripped).")
    fetched_at: datetime = Field(..., description="UTC timestamp when the page was fetched.")
    status_code: int = Field(..., ge=100, le=599, description="HTTP status code.")
    content_type: str = Field(..., description="Content-Type header value, e.g. 'text/html'.")
    raw_bytes: bytes = Field(..., description="Raw response body bytes.")
    shard_id: str = Field(..., description="Identifier of the crawl shard that produced this page.")
    crawl_config_hash: str = Field(
        ..., description="SHA-256 hex digest of the CrawlConfig used for this crawl run."
    )

    @field_validator("url")
    @classmethod
    def url_must_be_nonempty(cls, v: str) -> str:
        """Ensure URL is not blank."""
        if not v.strip():
            raise ValueError("url must not be empty")
        return v

    @field_validator("content_type")
    @classmethod
    def content_type_must_be_nonempty(cls, v: str) -> str:
        """Ensure content_type is not blank."""
        if not v.strip():
            raise ValueError("content_type must not be empty")
        return v


class IngestedPage(BaseModel):
    """A raw page that has passed validation, deduplication, and language filtering.

    Produced by the Ingestor from a RawPage. The raw bytes are carried through
    for downstream conversion; no destructive transformation occurs here.
    """

    url: str
    fetched_at: datetime
    content_type: str
    raw_bytes: bytes
    language: str = Field(..., description="ISO 639-1 language code detected by langdetect.")
    shard_id: str
    crawl_config_hash: str
    content_hash: str = Field(
        ..., description="SHA-256 hex digest of raw_bytes, used for deduplication."
    )


class MarkdownDocument(BaseModel):
    """A fully processed document ready for indexing.

    Produced by the MarkdownConverter from an IngestedPage. The body_md field
    contains clean Markdown with boilerplate stripped.
    """

    doc_id: str = Field(
        ..., description="SHA-256(url + fetched_at ISO string) — stable, deterministic ID."
    )
    url: str
    title: str
    body_md: str = Field(..., description="Extracted body text as clean Markdown.")
    word_count: int = Field(..., ge=0)
    language: str = Field(..., description="ISO 639-1 language code.")
    fetched_at: datetime
    processed_at: datetime = Field(..., description="UTC timestamp of Markdown conversion.")
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary key-value metadata (e.g. author, publication date).",
    )

    @field_validator("body_md")
    @classmethod
    def body_must_be_nonempty(cls, v: str) -> str:
        """Reject documents with no extractable body content."""
        if not v.strip():
            raise ValueError("body_md must not be empty after stripping whitespace")
        return v
