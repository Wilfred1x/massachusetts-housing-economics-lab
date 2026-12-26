"""Sensitivity and validation suite for the hypothetical equilibrium simulator."""

from __future__ import annotations

from typing import Any

from scripts.equilibrium import (
    calibrate_isoelastic,
    calibrate_linear,
    isoelastic_equilibrium,
    linear_equilibrium,
    simulate_scenario,
    validate_elasticities,
)


def known_answer_linear() -> dict[str, Any]:
    # Qd = 100 - 2P ; Qs = 10 + 1P => P* = 30, Q* = 40
    result = linear_equilibrium(100, 2, 10, 1)
    return {
        "p_star": result.p_star,
        "q_star": result.q_star,
        "expected_p": 30.0,
        "expected_q": 40.0,
        "pass": abs(result.p_star - 30.0) < 1e-12 and abs(result.q_star - 40.0) < 1e-12,
    }


def known_answer_isoelastic() -> dict[str, Any]:
    # A=100, εd=-1, B=1, εs=1 => P*^2 = 100 => P*=10, Q*=10
    result = isoelastic_equilibrium(100, -1, 1, 1)
    return {
        "p_star": result.p_star,
        "q_star": result.q_star,
        "expected_p": 10.0,
        "expected_q": 10.0,
        "pass": abs(result.p_star - 10.0) < 1e-12 and abs(result.q_star - 10.0) < 1e-12,
    }


def elasticity_heatmap(
    baseline_price: float,
    baseline_quantity: float,
    supply_shift_pct: float,
    demand_values: list[float],
    supply_values: list[float],
    model: str = "isoelastic",
) -> dict[str, Any]:
    grid = []
    for eps_s in supply_values:
        row = []
        for eps_d in demand_values:
            issues = validate_elasticities(eps_d, eps_s)
            if issues:
                row.append(None)
                continue
            sim = simulate_scenario(
                model,  # type: ignore[arg-type]
                baseline_price,
                baseline_quantity,
                eps_d,
                eps_s,
                supply_shift_pct=supply_shift_pct,
            )
            row.append(sim.pct_price_change)
        grid.append(row)
    return {
        "model": model,
        "supply_shift_pct": supply_shift_pct,
        "demand_elasticities": demand_values,
        "supply_elasticities": supply_values,
        "pct_price_change": grid,
        "notes": "Hypothetical sensitivity of equilibrium rent to supply expansion.",
    }


def scenario_band(
    baseline_price: float,
    baseline_quantity: float,
    supply_shift_pct: float,
) -> dict[str, Any]:
    specs = {
        "best_for_renters": {"demand_elast": -1.20, "supply_elast": 2.50},
        "baseline": {"demand_elast": -0.67, "supply_elast": 0.86},
        "worst_for_renters": {"demand_elast": -0.30, "supply_elast": 0.40},
    }
    out = {}
    for name, spec in specs.items():
        out[name] = {
            "linear": simulate_scenario(
                "linear",
                baseline_price,
                baseline_quantity,
                spec["demand_elast"],
                spec["supply_elast"],
                supply_shift_pct=supply_shift_pct,
            ).to_dict(),
            "isoelastic": simulate_scenario(
                "isoelastic",
                baseline_price,
                baseline_quantity,
                spec["demand_elast"],
                spec["supply_elast"],
                supply_shift_pct=supply_shift_pct,
            ).to_dict(),
            "elasticities": spec,
        }
    return out


def extreme_value_checks() -> dict[str, Any]:
    checks = []
    # Near-zero supply elasticity should produce a large price response.
    steep = simulate_scenario("isoelastic", 2000, 1000, -0.67, 0.05, supply_shift_pct=10)
    checks.append(
        {
            "name": "inelastic_supply_price_drop",
            "pct_price_change": steep.pct_price_change,
            "pass": steep.pct_price_change < 0,
        }
    )
    # Elastic supply should produce a smaller price drop than inelastic supply.
    elastic = simulate_scenario("isoelastic", 2000, 1000, -0.67, 3.0, supply_shift_pct=10)
    checks.append(
        {
            "name": "elastic_supply_smaller_price_drop",
            "inelastic_pct": steep.pct_price_change,
            "elastic_pct": elastic.pct_price_change,
            "pass": abs(elastic.pct_price_change) < abs(steep.pct_price_change),
        }
    )
    # Calibration recovers the baseline.
    lin = calibrate_linear(2000, 1000, 0.4, 0.3)
    rec = linear_equilibrium(lin["a"], lin["b"], lin["c"], lin["d"])
    checks.append(
        {
            "name": "linear_calibration_recovers_baseline",
            "pass": abs(rec.p_star - 2000) < 1e-8 and abs(rec.q_star - 1000) < 1e-8,
        }
    )
    iso = calibrate_isoelastic(2000, 1000, -0.67, 0.86)
    rec_i = isoelastic_equilibrium(iso["A"], iso["demand_elast"], iso["B"], iso["supply_elast"])
    checks.append(
        {
            "name": "isoelastic_calibration_recovers_baseline",
            "pass": abs(rec_i.p_star - 2000) < 1e-6 and abs(rec_i.q_star - 1000) < 1e-6,
        }
    )
    return {"checks": checks, "all_passed": all(c["pass"] for c in checks)}
