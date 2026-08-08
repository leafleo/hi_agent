from __future__ import annotations

import pytest
from hi_ai.cost_calculator import CostCalculator
from hi_ai.models import ModelCost, ModelCostTier, Usage


class TestCostCalculator:
    @pytest.fixture
    def calculator(self) -> CostCalculator:
        c = CostCalculator()
        c.register_from_dict("gpt-4o", {
            "tiers": [
                {
                    "up_to_tokens": None,
                    "input_cost_per_million": 2.5,
                    "output_cost_per_million": 10.0,
                    "cache_read_cost_per_million": 1.25,
                    "cache_write_cost_per_million": 0.0,
                }
            ]
        })
        c.register_from_dict("gpt-4o-mini", {
            "tiers": [
                {
                    "up_to_tokens": None,
                    "input_cost_per_million": 0.15,
                    "output_cost_per_million": 0.6,
                }
            ]
        })
        return c

    def test_basic_cost_calculation(self, calculator: CostCalculator) -> None:
        usage = Usage(input_tokens=1_000_000, output_tokens=500_000)
        breakdown = calculator.calculate("gpt-4o", usage)
        assert breakdown.input_cost == pytest.approx(2.5)
        assert breakdown.output_cost == pytest.approx(5.0)
        assert breakdown.total_cost == pytest.approx(7.5)

    def test_cache_costs(self, calculator: CostCalculator) -> None:
        usage = Usage(
            input_tokens=100_000,
            output_tokens=50_000,
            cache_read_tokens=1_000_000,
            cache_write_tokens=100_000,
        )
        breakdown = calculator.calculate("gpt-4o", usage)
        assert breakdown.cache_read_cost == pytest.approx(1.25)
        assert breakdown.total_cost > 0

    def test_unknown_model_returns_zero(self, calculator: CostCalculator) -> None:
        usage = Usage(input_tokens=100, output_tokens=100)
        breakdown = calculator.calculate("unknown-model", usage)
        assert breakdown.input_cost == 0.0
        assert breakdown.output_cost == 0.0
        assert breakdown.total_cost == 0.0

    def test_tiered_pricing(self) -> None:
        c = CostCalculator()
        c.register_from_dict("tiered", {
            "tiers": [
                {
                    "up_to_tokens": 100_000,
                    "input_cost_per_million": 1.0,
                    "output_cost_per_million": 5.0,
                },
                {
                    "up_to_tokens": None,
                    "input_cost_per_million": 2.0,
                    "output_cost_per_million": 10.0,
                },
            ]
        })
        usage = Usage(input_tokens=200_000, output_tokens=100_000)
        breakdown = c.calculate("tiered", usage)
        assert breakdown.input_cost == pytest.approx(0.4)
        assert breakdown.output_cost == pytest.approx(1.0)

    def test_estimate(self, calculator: CostCalculator) -> None:
        breakdown = calculator.estimate(
            "gpt-4o-mini",
            input_tokens=1_000_000,
            output_tokens=1_000_000,
        )
        assert breakdown.input_cost == pytest.approx(0.15)
        assert breakdown.output_cost == pytest.approx(0.6)
        assert breakdown.total_cost == pytest.approx(0.75)

    def test_register_pricing_with_model(self) -> None:
        c = CostCalculator()
        pricing = ModelCost(
            tiers=[
                ModelCostTier(
                    up_to_tokens=None,
                    input_cost_per_million=5.0,
                    output_cost_per_million=20.0,
                )
            ]
        )
        c.register_pricing("custom", pricing)
        usage = Usage(input_tokens=100_000, output_tokens=100_000)
        breakdown = c.calculate("custom", usage)
        assert breakdown.input_cost == pytest.approx(0.5)
        assert breakdown.output_cost == pytest.approx(2.0)

    def test_get_pricing(self, calculator: CostCalculator) -> None:
        pricing = calculator.get_pricing("gpt-4o")
        assert pricing is not None
        assert len(pricing.tiers) == 1
        assert pricing.tiers[0].input_cost_per_million == 2.5