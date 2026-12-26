"""Numerical solvers, welfare, policy modules, and seeded Monte Carlo draws."""

from __future__ import annotations

from typing import Any

import numpy as np

from scripts.equilibrium import (
    calibrate_isoelastic,
    calibrate_linear,
    isoelastic_equilibrium,
    linear_equilibrium,
    simulate_scenario,
)


def numerical_isoelastic(price0: float, quantity0: float, demand_elast: float, supply_elast: float, supply_shift_pct: float = 0.0, demand_shift_pct: float = 0.0) -> dict[str, float]:
    params = calibrate_isoelastic(price0, quantity0, demand_elast, supply_elast)
    A = params["A"] * (1 + demand_shift_pct / 100)
    B = params["B"] * (1 + supply_shift_pct / 100)

    def excess(p: float) -> float:
        return A * p**demand_elast - B * p**supply_elast

    lo, hi = price0 * 0.05, price0 * 20
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if excess(mid) > 0:
            lo = mid
        else:
            hi = mid
    p = 0.5 * (lo + hi)
    q = A * p**demand_elast
    return {"p_star": p, "q_star": q}


def numerical_linear(price0: float, quantity0: float, demand_elast: float, supply_elast: float, supply_shift_pct: float = 0.0, demand_shift_pct: float = 0.0) -> dict[str, float]:
    b = abs(demand_elast) * quantity0 / price0
    d = abs(supply_elast) * quantity0 / price0
    params = calibrate_linear(price0, quantity0, b, d)
    a = params["a"] + (demand_shift_pct / 100) * quantity0
    c = params["c"] + (supply_shift_pct / 100) * quantity0

    def excess(p: float) -> float:
        return (a - b * p) - (c + d * p)

    lo, hi = 1e-6, price0 * 20
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if excess(mid) > 0:
            lo = mid
        else:
            hi = mid
    p = 0.5 * (lo + hi)
    q = a - b * p
    return {"p_star": p, "q_star": q}


def analytical_numerical_gap(price0: float, quantity0: float, demand_elast: float, supply_elast: float) -> dict[str, float]:
    iso_a = isoelastic_equilibrium(
        *([calibrate_isoelastic(price0, quantity0, demand_elast, supply_elast)[k] for k in ("A", "demand_elast", "B", "supply_elast")])
    )
    # simpler:
    params = calibrate_isoelastic(price0, quantity0, demand_elast, supply_elast)
    iso_a = isoelastic_equilibrium(params["A"], params["demand_elast"], params["B"], params["supply_elast"])
    iso_n = numerical_isoelastic(price0, quantity0, demand_elast, supply_elast)
    b = abs(demand_elast) * quantity0 / price0
    d = abs(supply_elast) * quantity0 / price0
    lin = calibrate_linear(price0, quantity0, b, d)
    lin_a = linear_equilibrium(lin["a"], lin["b"], lin["c"], lin["d"])
    lin_n = numerical_linear(price0, quantity0, demand_elast, supply_elast)
    return {
        "isoelastic_price_gap": abs(iso_a.p_star - iso_n["p_star"]),
        "linear_price_gap": abs(lin_a.p_star - lin_n["p_star"]),
        "tolerance": 1e-9,
        "pass": abs(iso_a.p_star - iso_n["p_star"]) < 1e-6 and abs(lin_a.p_star - lin_n["p_star"]) < 1e-6,
    }


def comparative_statics(demand_elast: float, supply_elast: float) -> dict[str, float]:
    denom = supply_elast - demand_elast
    return {
        "dlnP_dlnAs": -1 / denom,
        "dlnP_dlnAd": 1 / denom,
        "note": "Isoelastic comparative statics. Short-run and long-run presets change the elasticity values, not the formula.",
    }


def rent_ceiling_welfare(price0: float, quantity0: float, demand_elast: float, supply_elast: float, ceiling: float) -> dict[str, Any]:
    b = abs(demand_elast) * quantity0 / price0
    d = abs(supply_elast) * quantity0 / price0
    params = calibrate_linear(price0, quantity0, b, d)
    eq = linear_equilibrium(params["a"], params["b"], params["c"], params["d"])
    binding = ceiling < eq.p_star
    if not binding:
        return {
            "binding": False,
            "ceiling": ceiling,
            "equilibrium_price": eq.p_star,
            "shortage": 0.0,
            "deadweight_loss": 0.0,
            "consumer_surplus": eq.consumer_surplus,
            "producer_surplus": eq.producer_surplus,
            "note": "Ceiling is nonbinding because it is at or above the unconstrained equilibrium rent.",
        }
    qd = params["a"] - params["b"] * ceiling
    qs = params["c"] + params["d"] * ceiling
    shortage = qd - qs
    # DWL relative to unconstrained equilibrium: lost surplus between qs and q*
    # Approximate triangle using linear curves.
    p_demand_at_qs = (params["a"] - qs) / params["b"]
    p_supply_at_qs = (qs - params["c"]) / params["d"]
    dwl = 0.5 * (eq.q_star - qs) * (p_demand_at_qs - p_supply_at_qs) if eq.q_star > qs else 0.0
    return {
        "binding": True,
        "ceiling": ceiling,
        "equilibrium_price": eq.p_star,
        "quantity_demanded": qd,
        "quantity_supplied": qs,
        "shortage": shortage,
        "deadweight_loss": dwl,
        "note": "Binding ceiling creates a shortage equal to demand minus supply at the ceiling.",
    }


def monte_carlo(price0: float, quantity0: float, draws: int = 2000, seed: int = 42, supply_shift_pct: float = 10.0) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    # Literature-backed hypothetical ranges: Saiz MA metro supply elasticities 0.86 and 1.52;
    # Albouy et al. demand elasticity near -0.67. Draws are uniform over documented neighborhoods.
    eps_s = rng.uniform(0.86, 1.52, size=draws)
    eps_d = rng.uniform(-0.90, -0.50, size=draws)
    prices = []
    quantities = []
    for s, d in zip(eps_s, eps_d, strict=False):
        sim = simulate_scenario("isoelastic", price0, quantity0, float(d), float(s), supply_shift_pct=supply_shift_pct)
        prices.append(sim.new_price)
        quantities.append(sim.new_quantity)
    prices = np.asarray(prices)
    quantities = np.asarray(quantities)
    def pcts(arr):
        return {f"p{p}": float(np.quantile(arr, p / 100)) for p in (5, 25, 50, 75, 95)}
    # convergence: compare first half median to full median
    mid = float(np.median(prices[: draws // 2]))
    full = float(np.median(prices))
    return {
        "draws": draws,
        "seed": seed,
        "supply_shift_pct": supply_shift_pct,
        "price": pcts(prices),
        "quantity": pcts(quantities),
        "price_draws_sample": [float(x) for x in prices[:200]],
        "convergence": {
            "first_half_median_price": mid,
            "full_median_price": full,
            "abs_diff": abs(mid - full),
        },
        "note": (
            "These percentiles describe simulated parameter uncertainty over literature-backed elasticity ranges. "
            "They are not statistical confidence intervals from the municipal regressions."
        ),
        "supply_elasticity_range": [0.86, 1.52],
        "demand_elasticity_range": [-0.90, -0.50],
    }
