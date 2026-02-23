"""Unit tests for all Pydantic schemas.

Tests cover:
- Valid construction
- Field validation (empty strings, out-of-range numerics)
- Computed properties
- Edge cases that downstream components rely on
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from deep_search.schemas.agent import Budget, NodeScore, ReconcilerDecision, TreeNode
from deep_search.schemas.corpus import IngestedPage, MarkdownDocument, RawPage
from deep_search.schemas.index import SearchResult


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


# ---------------------------------------------------------------------------
# RawPage
# ---------------------------------------------------------------------------

class TestRawPage:
    def test_valid_construction(self) -> None:
        page = RawPage(
            url="https://example.com/",
            fetched_at=_utcnow(),
            status_code=200,
            content_type="text/html",
            raw_bytes=b"<html/>",
            shard_id="s1",
            crawl_config_hash=_sha256("cfg"),
        )
        assert page.url == "https://example.com/"

    def test_empty_url_raises(self) -> None:
        with pytest.raises(ValidationError, match="url must not be empty"):
            RawPage(
                url="   ",
                fetched_at=_utcnow(),
                status_code=200,
                content_type="text/html",
                raw_bytes=b"",
                shard_id="s1",
                crawl_config_hash=_sha256("cfg"),
            )

    def test_empty_content_type_raises(self) -> None:
        with pytest.raises(ValidationError, match="content_type must not be empty"):
            RawPage(
                url="https://example.com/",
                fetched_at=_utcnow(),
                status_code=200,
                content_type="",
                raw_bytes=b"",
                shard_id="s1",
                crawl_config_hash=_sha256("cfg"),
            )

    @pytest.mark.parametrize("code", [99, 600])
    def test_invalid_status_code_raises(self, code: int) -> None:
        with pytest.raises(ValidationError):
            RawPage(
                url="https://example.com/",
                fetched_at=_utcnow(),
                status_code=code,
                content_type="text/html",
                raw_bytes=b"",
                shard_id="s1",
                crawl_config_hash=_sha256("cfg"),
            )

    @pytest.mark.parametrize("code", [100, 200, 301, 404, 500, 599])
    def test_boundary_status_codes_accepted(self, code: int) -> None:
        page = RawPage(
            url="https://example.com/",
            fetched_at=_utcnow(),
            status_code=code,
            content_type="text/html",
            raw_bytes=b"",
            shard_id="s1",
            crawl_config_hash=_sha256("cfg"),
        )
        assert page.status_code == code


# ---------------------------------------------------------------------------
# MarkdownDocument
# ---------------------------------------------------------------------------

class TestMarkdownDocument:
    def test_valid_construction(self) -> None:
        doc = MarkdownDocument(
            doc_id=_sha256("url"),
            url="https://example.com/",
            title="Title",
            body_md="# Heading\n\nBody text here.",
            word_count=4,
            language="en",
            fetched_at=_utcnow(),
            processed_at=_utcnow(),
        )
        assert doc.word_count == 4

    def test_empty_body_raises(self) -> None:
        with pytest.raises(ValidationError, match="body_md must not be empty"):
            MarkdownDocument(
                doc_id=_sha256("url"),
                url="https://example.com/",
                title="Title",
                body_md="   \n  ",
                word_count=0,
                language="en",
                fetched_at=_utcnow(),
                processed_at=_utcnow(),
            )

    def test_zero_word_count_allowed(self) -> None:
        """word_count=0 is allowed; the validator is on body_md, not word_count."""
        doc = MarkdownDocument(
            doc_id=_sha256("url"),
            url="https://example.com/",
            title="Title",
            body_md="content",
            word_count=0,
            language="en",
            fetched_at=_utcnow(),
            processed_at=_utcnow(),
        )
        assert doc.word_count == 0

    def test_metadata_defaults_to_empty_dict(self) -> None:
        doc = MarkdownDocument(
            doc_id=_sha256("url"),
            url="https://example.com/",
            title="Title",
            body_md="content",
            word_count=1,
            language="en",
            fetched_at=_utcnow(),
            processed_at=_utcnow(),
        )
        assert doc.metadata == {}


# ---------------------------------------------------------------------------
# NodeScore
# ---------------------------------------------------------------------------

class TestNodeScore:
    def test_composite_is_mean_of_three(self) -> None:
        score = NodeScore(relevance=0.9, groundedness=0.6, completeness=0.3)
        assert abs(score.composite - 0.6) < 1e-9

    def test_all_ones_composite_is_one(self) -> None:
        score = NodeScore(relevance=1.0, groundedness=1.0, completeness=1.0)
        assert score.composite == 1.0

    def test_all_zeros_composite_is_zero(self) -> None:
        score = NodeScore(relevance=0.0, groundedness=0.0, completeness=0.0)
        assert score.composite == 0.0

    @pytest.mark.parametrize("field_name", ["relevance", "groundedness", "completeness"])
    def test_out_of_range_raises(self, field_name: str) -> None:
        with pytest.raises(ValidationError):
            NodeScore(**{field_name: 1.1, **{f: 0.5 for f in ["relevance", "groundedness", "completeness"] if f != field_name}})


# ---------------------------------------------------------------------------
# Budget
# ---------------------------------------------------------------------------

class TestBudget:
    def test_fresh_budget_is_not_exhausted(self) -> None:
        b = Budget(max_steps=10, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=1.0)
        assert not b.is_exhausted()

    def test_steps_exhaustion(self) -> None:
        b = Budget(max_steps=2, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=1.0)
        b.steps_used = 2
        assert b.is_exhausted()

    def test_token_exhaustion(self) -> None:
        b = Budget(max_steps=10, max_tokens=100, max_latency_seconds=60.0, max_cost_usd=1.0)
        b.tokens_used = 100
        assert b.is_exhausted()

    def test_cost_exhaustion(self) -> None:
        b = Budget(max_steps=10, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=0.50)
        b.cost_used_usd = 0.50
        assert b.is_exhausted()

    def test_remaining_fraction_full(self) -> None:
        b = Budget(max_steps=10, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=1.0)
        assert b.remaining_fraction() == 1.0

    def test_remaining_fraction_half_steps(self) -> None:
        b = Budget(max_steps=10, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=1.0)
        b.steps_used = 5
        assert b.remaining_fraction() == 0.5

    def test_remaining_fraction_bottleneck_is_min(self) -> None:
        b = Budget(max_steps=10, max_tokens=1000, max_latency_seconds=60.0, max_cost_usd=1.0)
        b.steps_used = 8   # 20% remaining
        b.tokens_used = 100  # 90% remaining
        assert abs(b.remaining_fraction() - 0.2) < 1e-9


# ---------------------------------------------------------------------------
# SearchResult
# ---------------------------------------------------------------------------

class TestSearchResult:
    @pytest.mark.parametrize("method", ["bm25", "vector", "hybrid"])
    def test_valid_retrieval_methods(self, method: str) -> None:
        result = SearchResult(
            doc_id="abc",
            url="https://example.com/",
            title="T",
            snippet="snippet",
            score=0.5,
            retrieval_method=method,  # type: ignore[arg-type]
        )
        assert result.retrieval_method == method

    def test_invalid_retrieval_method_raises(self) -> None:
        with pytest.raises(ValidationError):
            SearchResult(
                doc_id="abc",
                url="https://example.com/",
                title="T",
                snippet="snippet",
                score=0.5,
                retrieval_method="elasticsearch",  # type: ignore[arg-type]
            )


# ---------------------------------------------------------------------------
# Property-based tests (hypothesis)
# ---------------------------------------------------------------------------

@given(
    relevance=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
    groundedness=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
    completeness=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
)
@settings(max_examples=200)
def test_node_score_composite_always_in_range(
    relevance: float, groundedness: float, completeness: float
) -> None:
    """composite() must always be in [0, 1] for valid input."""
    score = NodeScore(relevance=relevance, groundedness=groundedness, completeness=completeness)
    assert 0.0 <= score.composite <= 1.0
