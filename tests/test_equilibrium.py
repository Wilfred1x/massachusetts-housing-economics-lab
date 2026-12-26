"""Known-answer and extreme-value tests for the equilibrium simulator."""

from __future__ import annotations

import pytest
from scripts.equilibrium import (
    affordability_rent_ceiling,
    calibrate_isoelastic,
    calibrate_linear,
    isoelastic_equilibrium,
    linear_equilibrium,
    required_supply_shift_for_rent_cut,
    simulate_scenario,
    validate_elasticities,
)
from scripts.sensitivity import extreme_value_checks, known_answer_isoelastic, known_answer_linear


def test_linear_known_answer() -> None:
    result = linear_equilibrium(100, 2, 10, 1)
    assert result.p_star == pytest.approx(30.0)
    assert result.q_star == pytest.approx(40.0)
    assert known_answer_linear()["pass"] is True


def test_isoelastic_known_answer() -> None:
    result = isoelastic_equilibrium(100, -1, 1, 1)
    assert result.p_star == pytest.approx(10.0)
    assert result.q_star == pytest.approx(10.0)
    assert known_answer_isoelastic()["pass"] is True


def test_linear_rejects_nonpositive_slopes() -> None:
    with pytest.raises(ValueError):
        linear_equilibrium(100, 0, 10, 1)
    with pytest.raises(ValueError):
        linear_equilibrium(100, 2, 10, -1)


def test_isoelastic_rejects_wrong_elasticity_signs() -> None:
    with pytest.raises(ValueError):
        isoelastic_equilibrium(100, 0.5, 1, 1)
    with pytest.raises(ValueError):
        isoelastic_equilibrium(100, -1, 1, 0)


def test_calibration_recovers_baseline() -> None:
    lin = calibrate_linear(1762, 1000, 0.4, 0.3)
    rec = linear_equilibrium(lin["a"], lin["b"], lin["c"], lin["d"])
    assert rec.p_star == pytest.approx(1762)
    assert rec.q_star == pytest.approx(1000)
    iso = calibrate_isoelastic(1762, 1000, -0.67, 0.86)
    rec_i = isoelastic_equilibrium(iso["A"], iso["demand_elast"], iso["B"], iso["supply_elast"])
    assert rec_i.p_star == pytest.approx(1762, rel=1e-9)
    assert rec_i.q_star == pytest.approx(1000, rel=1e-9)


def test_supply_expansion_lowers_rent() -> None:
    sim = simulate_scenario("isoelastic", 1762, 1000, -0.67, 0.86, supply_shift_pct=10)
    assert sim.new_price < sim.baseline_price
    assert sim.new_quantity > sim.baseline_quantity
    assert sim.pct_price_change < 0


def test_more_elastic_supply_mutes_price_response() -> None:
    inelastic = simulate_scenario("isoelastic", 1762, 1000, -0.67, 0.4, supply_shift_pct=10)
    elastic = simulate_scenario("isoelastic", 1762, 1000, -0.67, 2.5, supply_shift_pct=10)
    assert abs(elastic.pct_price_change) < abs(inelastic.pct_price_change)


def test_target_rent_cut_solver() -> None:
    out = required_supply_shift_for_rent_cut("isoelastic", 1762, 1000, -0.67, 0.86, 5)
    assert out["feasible"] is True
    assert out["required_supply_shift_pct"] > 0
    assert out["achieved_price"] == pytest.approx(1762 * 0.95, rel=1e-4)


def test_affordability_ceiling() -> None:
    out = affordability_rent_ceiling(5000, 0.30)
    assert out["max_affordable_monthly_rent"] == pytest.approx(1500)


def test_elasticity_validation() -> None:
    assert validate_elasticities(-0.67, 0.86) == []
    assert validate_elasticities(0.2, 0.86)
    assert validate_elasticities(-0.67, -1)


def test_extreme_value_suite() -> None:
    assert extreme_value_checks()["all_passed"] is True
