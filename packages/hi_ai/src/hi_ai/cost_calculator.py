from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from hi_ai.models import (
    CostBreakdown,
    ModelCost,
    ModelCostTier,
    Usage,
)


@dataclass
class CostResult:
    input_cost: float
    output_cost: float
    cache_read_cost: float
    cache_write_cost: float
    total_cost: float

    def to_breakdown(self) -> CostBreakdown:
        return CostBreakdown(
            input_cost=round(self.input_cost, 6),
            output_cost=round(self.output_cost, 6),
            cache_read_cost=round(self.cache_read_cost, 6),
            cache_write_cost=round(self.cache_write_cost, 6),
        )


class CostCalculator:
    """Calculates cost from Usage and model pricing."""

    def __init__(self) -> None:
        self._pricing: dict[str, ModelCost] = {}

    def register_pricing(self, model_id: str, pricing: ModelCost) -> None:
        self._pricing[model_id] = pricing

    def register_from_dict(self, model_id: str, data: dict[str, Any]) -> None:
        tiers = []
        for t in data.get("tiers", []):
            tiers.append(ModelCostTier(**t))
        self._pricing[model_id] = ModelCost(tiers=tiers)

    def get_pricing(self, model_id: str) -> ModelCost | None:
        return self._pricing.get(model_id)

    def calculate(
        self,
        model: str,
        usage: Usage,
        pricing: ModelCost | None = None,
    ) -> CostBreakdown:
        cost_model = pricing or self._pricing.get(model)
        if cost_model is None:
            return CostBreakdown()
        return cost_model.calculate(usage)

    def estimate(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        *,
        cache_read_tokens: int = 0,
        cache_write_tokens: int = 0,
        pricing: ModelCost | None = None,
    ) -> CostBreakdown:
        usage = Usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_tokens=cache_read_tokens,
            cache_write_tokens=cache_write_tokens,
        )
        return self.calculate(model, usage, pricing)
