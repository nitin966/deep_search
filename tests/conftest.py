"""Shared pytest fixtures for all test layers (unit, integration, e2e)."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from deep_search.schemas import (
    Budget,
    IngestedPage,
    MarkdownDocument,
    RawPage,
    SearchResult,
    TrajectoryStep,
    TreeNode,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _sha256(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


# ---------------------------------------------------------------------------
# Corpus fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def sample_raw_page() -> RawPage:
    """Minimal valid RawPage for use in unit tests."""
    return RawPage(
        url="https://example.com/article",
        fetched_at=_utcnow(),
        status_code=200,
        content_type="text/html",
        raw_bytes=b"<html><body><h1>Test</h1><p>Content.</p></body></html>",
        shard_id="shard-0001",
        crawl_config_hash=_sha256("default-config"),
    )


@pytest.fixture()
def sample_ingested_page(sample_raw_page: RawPage) -> IngestedPage:
    """Minimal valid IngestedPage derived from sample_raw_page."""
    return IngestedPage(
        url=sample_raw_page.url,
        fetched_at=sample_raw_page.fetched_at,
        content_type=sample_raw_page.content_type,
        raw_bytes=sample_raw_page.raw_bytes,
        language="en",
        shard_id=sample_raw_page.shard_id,
        crawl_config_hash=sample_raw_page.crawl_config_hash,
        content_hash=_sha256(sample_raw_page.raw_bytes.decode(errors="replace")),
    )


@pytest.fixture()
def sample_markdown_doc() -> MarkdownDocument:
    """Minimal valid MarkdownDocument for use in index and agent tests."""
    url = "https://example.com/article"
    fetched_at = _utcnow()
    return MarkdownDocument(
        doc_id=_sha256(url + fetched_at.isoformat()),
        url=url,
        title="Test Article",
        body_md="# Test\n\nThis is a test document with enough content to be useful.",
        word_count=12,
        language="en",
        fetched_at=fetched_at,
        processed_at=_utcnow(),
    )


@pytest.fixture()
def small_markdown_corpus(sample_markdown_doc: MarkdownDocument) -> list[MarkdownDocument]:
    """A tiny corpus of three MarkdownDocuments for index tests."""
    docs = []
    for i in range(3):
        url = f"https://example.com/article-{i}"
        fetched_at = _utcnow()
        docs.append(
            MarkdownDocument(
                doc_id=_sha256(url + fetched_at.isoformat()),
                url=url,
                title=f"Article {i}",
                body_md=f"# Article {i}\n\nContent about topic {i}. " * 5,
                word_count=30,
                language="en",
                fetched_at=fetched_at,
                processed_at=_utcnow(),
            )
        )
    return docs


# ---------------------------------------------------------------------------
# Search / retrieval fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def sample_search_result() -> SearchResult:
    """Minimal valid SearchResult."""
    return SearchResult(
        doc_id=_sha256("https://example.com/article"),
        url="https://example.com/article",
        title="Test Article",
        snippet="This is a relevant snippet from the article.",
        score=0.85,
        retrieval_method="hybrid",
    )


# ---------------------------------------------------------------------------
# Agent fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def default_budget() -> Budget:
    """Budget with small limits suitable for unit tests."""
    return Budget(
        max_steps=5,
        max_tokens=10_000,
        max_latency_seconds=30.0,
        max_cost_usd=0.10,
    )


@pytest.fixture()
def sample_trajectory_step(sample_search_result: SearchResult) -> TrajectoryStep:
    """Minimal valid TrajectoryStep."""
    return TrajectoryStep(
        step_id="step-0001",
        sub_query="What is the main topic?",
        retrieved=[sample_search_result],
        reasoning="The retrieved document discusses the main topic clearly.",
        partial_answer="The main topic is testing.",
        confidence=0.8,
        tokens_used=500,
    )


@pytest.fixture()
def sample_tree_node(sample_trajectory_step: TrajectoryStep) -> TreeNode:
    """Minimal valid active TreeNode with one step."""
    return TreeNode(
        node_id="node-root",
        parent_id=None,
        depth=0,
        hypothesis="The answer can be found by searching for the main topic.",
        steps=[sample_trajectory_step],
        status="active",
    )


# ---------------------------------------------------------------------------
# Filesystem fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_data_dir(tmp_path: Path) -> Path:
    """Temporary directory structure mirroring data/ for integration tests."""
    (tmp_path / "raw").mkdir()
    (tmp_path / "md").mkdir()
    (tmp_path / "indexes" / "bm25").mkdir(parents=True)
    (tmp_path / "indexes" / "vector").mkdir(parents=True)
    (tmp_path / "traces").mkdir()
    return tmp_path
