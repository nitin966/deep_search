"""Schemas for the agentic scaffolding: tree nodes, budgets, and research results."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from deep_search.schemas.index import SearchResult


@dataclass
class Budget:
    """Multi-dimensional resource budget for a single research session.

    All four dimensions are checked at each agent step. The session terminates
    when any dimension is exhausted. Budget exhaustion is normal control flow,
    not an exception.
    """

    max_steps: int = Field(20, gt=0, description="Maximum total tree nodes to expand.")
    max_tokens: int = Field(100_000, gt=0, description="Maximum total LLM tokens (input + output).")
    max_latency_seconds: float = Field(
        120.0, gt=0.0, description="Wall-clock time budget for the session."
    )
    max_cost_usd: float = Field(
        1.0, gt=0.0, description="Estimated monetary cost budget (based on token pricing)."
    )

    # Mutable accounting fields — updated in-place by the Orchestrator.
    steps_used: int = field(default=0, init=False)
    tokens_used: int = field(default=0, init=False)
    cost_used_usd: float = field(default=0.0, init=False)

    def is_exhausted(self) -> bool:
        """Return True if any budget dimension has been reached or exceeded."""
        return (
            self.steps_used >= self.max_steps
            or self.tokens_used >= self.max_tokens
            or self.cost_used_usd >= self.max_cost_usd
        )

    def remaining_fraction(self) -> float:
        """Return the minimum remaining fraction across all dimensions (0–1).

        A value of 0.0 means at least one dimension is fully exhausted.
        A value of 1.0 means no resources have been consumed.
        """
        return min(
            1.0 - self.steps_used / self.max_steps,
            1.0 - self.tokens_used / self.max_tokens,
            1.0 - self.cost_used_usd / self.max_cost_usd,
        )


class NodeScore(BaseModel):
    """Composite quality score for a single tree node's partial answer."""

    relevance: float = Field(..., ge=0.0, le=1.0, description="Answer relevance to root query.")
    groundedness: float = Field(
        ..., ge=0.0, le=1.0, description="Fraction of claims attributable to retrieved snippets."
    )
    completeness: float = Field(
        ..., ge=0.0, le=1.0, description="Estimated completeness of the partial answer."
    )

    @property
    def composite(self) -> float:
        """Weighted composite score (equal weights by default)."""
        return (self.relevance + self.groundedness + self.completeness) / 3.0


class TrajectoryStep(BaseModel):
    """One step within a research trajectory (one sub-query + retrieval + reasoning cycle)."""

    step_id: str
    sub_query: str = Field(..., description="The sub-query issued to the retriever.")
    retrieved: list[SearchResult] = Field(
        ..., description="Documents retrieved for this sub-query."
    )
    reasoning: str = Field(..., description="Model chain-of-thought for this step.")
    partial_answer: str = Field(..., description="Model's partial answer after this step.")
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Model's self-reported confidence (0–1)."
    )
    tokens_used: int = Field(0, ge=0, description="LLM tokens consumed in this step.")


class TreeNode(BaseModel):
    """A single hypothesis branch in the research tree."""

    node_id: str
    parent_id: str | None = Field(None, description="None for the root node.")
    depth: int = Field(..., ge=0)
    hypothesis: str = Field(
        ..., description="The research framing / hypothesis being explored in this branch."
    )
    steps: list[TrajectoryStep] = Field(default_factory=list)
    score: NodeScore | None = Field(None, description="Set after LeafEvaluator scores the node.")
    status: Literal["active", "accepted", "terminated", "pruned"] = "active"


class TrainingTrajectory(BaseModel):
    """A complete research trajectory used as a training example for SFT.

    Positive trajectories (outcome='accepted') are the primary SFT signal.
    Rejected trajectories may be used for DPO or filtered out entirely.
    """

    trajectory_id: str
    session_id: str
    root_query: str
    steps: list[TrajectoryStep]
    final_answer: str
    outcome: Literal["accepted", "rejected", "partial"]
    quality_score: float = Field(..., ge=0.0, le=1.0)
    created_at: datetime


class ReconcilerDecision(BaseModel):
    """The output of the Reconciler after evaluating all active branches."""

    decision: Literal["accept", "refine", "exhaust"]
    answer: str | None = Field(
        None, description="The synthesized final answer (set when decision='accept' or 'exhaust')."
    )
    new_hypotheses: list[str] = Field(
        default_factory=list,
        description="New hypothesis branches to open (set when decision='refine').",
    )
    reasoning: str = Field(..., description="Reconciler's explanation for its decision.")
    citations: list[SearchResult] = Field(default_factory=list)


class ResearchResult(BaseModel):
    """The final output of a completed research session."""

    session_id: str
    query: str
    answer: str
    citations: list[SearchResult]
    tree_summary: dict[str, Any] = Field(
        ..., description="Node counts by status: active, accepted, terminated, pruned."
    )
    budget_used: dict[str, Any] = Field(
        ..., description="Serialized Budget state at session end."
    )
    quality_score: float = Field(..., ge=0.0, le=1.0)
    created_at: datetime
