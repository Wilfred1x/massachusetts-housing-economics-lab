"""Linear and constant-elasticity housing supply-demand equilibrium solvers.

These functions implement hypothetical policy simulations. They are mathematical
identities, not estimates from the municipal Census panel.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

ModelName = Literal["linear", "isoelastic"]


@dataclass
class EquilibriumResult:
    model: str
    p_star: float
    q_star: float
    consumer_surplus: float | None
    producer_surplus: float | None
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ScenarioResult:
    model: str
    baseline_price: float
    baseline_quantity: float
    new_price: float
    new_quantity: float
    pct_price_change: float
    pct_quantity_change: float
    rent_savings_per_unit: float
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def linear_equilibrium(a: float, b: float, c: float, d: float) -> EquilibriumResult:
    """Solve Qd = a - b P and Qs = c + d P.

    Requires b > 0, d > 0, and a positive equilibrium price and quantity.
    """
    if b <= 0 or d <= 0:
        raise ValueError("Linear slopes must satisfy b > 0 and d > 0.")
    p_star = (a - c) / (b + d)
    q_star = a - b * p_star
    if p_star <= 0 or q_star <= 0:
        raise ValueError("Linear parameters do not yield a positive equilibrium.")
    # Inverse demand: P = (a - Q)/b ; CS = integral_0^{Q*} P(Q) dQ - P* Q*
    cs = ((a / b) * q_star - (q_star**2) / (2 * b)) - p_star * q_star
    # Inverse supply: P = (Q - c)/d ; PS = P* Q* - integral_0^{Q*} P(Q) dQ
    # If c < 0, supply intercept is positive; integrate carefully from Q=max(c,0).
    q_min = max(c, 0.0)
    if q_star <= q_min:
        ps = 0.0
    else:
        # integral_{q_min}^{q_star} (Q - c)/d dQ
        integ = ((q_star**2 - q_min**2) / 2 - c * (q_star - q_min)) / d
        ps = p_star * (q_star - q_min) - integ
    return EquilibriumResult(
        model="linear",
        p_star=p_star,
        q_star=q_star,
        consumer_surplus=cs,
        producer_surplus=ps,
        notes="Linear inverse demand and supply; surplus uses standard triangle/integral formulas.",
    )


def isoelastic_equilibrium(demand_a: float, demand_elast: float, supply_b: float, supply_elast: float) -> EquilibriumResult:
    """Solve Qd = A P^{εd} and Qs = B P^{εs}.

    demand_elast must be negative; supply_elast must be positive.
    """
    if demand_a <= 0 or supply_b <= 0:
        raise ValueError("Scale parameters A and B must be positive.")
    if demand_elast >= 0:
        raise ValueError("Demand elasticity must be negative.")
    if supply_elast <= 0:
        raise ValueError("Supply elasticity must be positive.")
    p_star = (demand_a / supply_b) ** (1.0 / (supply_elast - demand_elast))
    q_star = demand_a * (p_star**demand_elast)
    if p_star <= 0 or q_star <= 0:
        raise ValueError("Isoelastic parameters do not yield a positive equilibrium.")
    return EquilibriumResult(
        model="isoelastic",
        p_star=p_star,
        q_star=q_star,
        consumer_surplus=None,
        producer_surplus=None,
        notes=(
            "Constant-elasticity surplus is not reported as a finite closed-form "
            "triangle; rent-savings metrics are used instead."
        ),
    )


def calibrate_linear(price: float, quantity: float, demand_slope_abs: float, supply_slope: float) -> dict[str, float]:
    """Calibrate linear intercepts so the baseline equilibrium is (price, quantity)."""
    if price <= 0 or quantity <= 0:
        raise ValueError("Baseline price and quantity must be positive.")
    if demand_slope_abs <= 0 or supply_slope <= 0:
        raise ValueError("Slopes must be positive.")
    a = quantity + demand_slope_abs * price
    c = quantity - supply_slope * price
    return {"a": a, "b": demand_slope_abs, "c": c, "d": supply_slope}


def calibrate_isoelastic(
    price: float, quantity: float, demand_elast: float, supply_elast: float
) -> dict[str, float]:
    if price <= 0 or quantity <= 0:
        raise ValueError("Baseline price and quantity must be positive.")
    if demand_elast >= 0 or supply_elast <= 0:
        raise ValueError("Elasticities must satisfy εd < 0 < εs.")
    demand_a = quantity / (price**demand_elast)
    supply_b = quantity / (price**supply_elast)
    return {
        "A": demand_a,
        "B": supply_b,
        "demand_elast": demand_elast,
        "supply_elast": supply_elast,
    }


def apply_supply_shift_linear(params: dict[str, float], supply_shift_pct: float) -> dict[str, float]:
    """Shift the linear supply intercept so quantity at the baseline price changes by supply_shift_pct.

    A positive shift increases supply. The intercept c is adjusted by ΔQ = (shift/100)*Q0
    evaluated at the original calibration quantity, which equals Qs at P0.
    """
    q0 = params["c"] + params["d"] * _implied_price_linear(params)
    delta_q = (supply_shift_pct / 100.0) * q0
    out = dict(params)
    out["c"] = params["c"] + delta_q
    return out


def apply_demand_shift_linear(params: dict[str, float], demand_shift_pct: float) -> dict[str, float]:
    q0 = params["a"] - params["b"] * _implied_price_linear(params)
    delta_q = (demand_shift_pct / 100.0) * q0
    out = dict(params)
    out["a"] = params["a"] + delta_q
    return out


def _implied_price_linear(params: dict[str, float]) -> float:
    return (params["a"] - params["c"]) / (params["b"] + params["d"])


def apply_supply_shift_isoelastic(params: dict[str, float], supply_shift_pct: float) -> dict[str, float]:
    out = dict(params)
    out["B"] = params["B"] * (1.0 + supply_shift_pct / 100.0)
    return out


def apply_demand_shift_isoelastic(params: dict[str, float], demand_shift_pct: float) -> dict[str, float]:
    out = dict(params)
    out["A"] = params["A"] * (1.0 + demand_shift_pct / 100.0)
    return out


def simulate_scenario(
    model: ModelName,
    baseline_price: float,
    baseline_quantity: float,
    demand_elast: float,
    supply_elast: float,
    supply_shift_pct: float = 0.0,
    demand_shift_pct: float = 0.0,
) -> ScenarioResult:
    if model == "linear":
        # Convert local elasticities at the baseline into linear slopes:
        # ε = (dQ/dP) * (P/Q) => |dQ/dP| = |ε| * Q/P
        demand_slope_abs = abs(demand_elast) * baseline_quantity / baseline_price
        supply_slope = abs(supply_elast) * baseline_quantity / baseline_price
        params = calibrate_linear(baseline_price, baseline_quantity, demand_slope_abs, supply_slope)
        base = linear_equilibrium(**{"a": params["a"], "b": params["b"], "c": params["c"], "d": params["d"]})
        shifted = apply_demand_shift_linear(params, demand_shift_pct)
        shifted = apply_supply_shift_linear(shifted, supply_shift_pct)
        new = linear_equilibrium(shifted["a"], shifted["b"], shifted["c"], shifted["d"])
    elif model == "isoelastic":
        params = calibrate_isoelastic(baseline_price, baseline_quantity, demand_elast, supply_elast)
        base = isoelastic_equilibrium(params["A"], params["demand_elast"], params["B"], params["supply_elast"])
        shifted = apply_demand_shift_isoelastic(params, demand_shift_pct)
        shifted = apply_supply_shift_isoelastic(shifted, supply_shift_pct)
        new = isoelastic_equilibrium(shifted["A"], shifted["demand_elast"], shifted["B"], shifted["supply_elast"])
    else:
        raise ValueError(f"Unknown model: {model}")

    pct_p = (new.p_star - base.p_star) / base.p_star * 100.0
    pct_q = (new.q_star - base.q_star) / base.q_star * 100.0
    return ScenarioResult(
        model=model,
        baseline_price=base.p_star,
        baseline_quantity=base.q_star,
        new_price=new.p_star,
        new_quantity=new.q_star,
        pct_price_change=pct_p,
        pct_quantity_change=pct_q,
        rent_savings_per_unit=base.p_star - new.p_star,
        notes="Hypothetical comparative-static scenario; not an observed municipal outcome.",
    )


def required_supply_shift_for_rent_cut(
    model: ModelName,
    baseline_price: float,
    baseline_quantity: float,
    demand_elast: float,
    supply_elast: float,
    target_rent_cut_pct: float,
    demand_shift_pct: float = 0.0,
) -> dict[str, Any]:
    """Find the supply shift (percent) that achieves a target rent reduction.

    Uses a bounded bisection search on the simulated price change.
    """
    if target_rent_cut_pct <= 0 or target_rent_cut_pct >= 100:
        raise ValueError("Target rent cut must be between 0 and 100 percent.")
    target_price = baseline_price * (1.0 - target_rent_cut_pct / 100.0)

    def price_at(shift: float) -> float:
        result = simulate_scenario(
            model,
            baseline_price,
            baseline_quantity,
            demand_elast,
            supply_elast,
            supply_shift_pct=shift,
            demand_shift_pct=demand_shift_pct,
        )
        return result.new_price

    lo, hi = -50.0, 400.0
    p_lo, p_hi = price_at(lo), price_at(hi)
    if not (min(p_lo, p_hi) <= target_price <= max(p_lo, p_hi)):
        return {
            "feasible": False,
            "required_supply_shift_pct": None,
            "target_price": target_price,
            "notes": "Target price is outside the searched supply-shift range.",
        }
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        p_mid = price_at(mid)
        if p_mid > target_price:
            lo = mid
        else:
            hi = mid
    shift = 0.5 * (lo + hi)
    achieved = simulate_scenario(
        model,
        baseline_price,
        baseline_quantity,
        demand_elast,
        supply_elast,
        supply_shift_pct=shift,
        demand_shift_pct=demand_shift_pct,
    )
    return {
        "feasible": True,
        "required_supply_shift_pct": shift,
        "target_price": target_price,
        "achieved_price": achieved.new_price,
        "achieved_quantity": achieved.new_quantity,
        "notes": "Hypothetical required supply expansion; not an observed permit forecast.",
    }


def affordability_rent_ceiling(monthly_income: float, target_burden: float = 0.30) -> dict[str, float]:
    if monthly_income <= 0:
        raise ValueError("Income must be positive.")
    if not (0 < target_burden < 1):
        raise ValueError("Target burden must be between 0 and 1.")
    ceiling = monthly_income * target_burden
    return {
        "monthly_income": monthly_income,
        "target_burden": target_burden,
        "max_affordable_monthly_rent": ceiling,
    }


def validate_elasticities(demand_elast: float, supply_elast: float) -> list[str]:
    issues = []
    if demand_elast >= 0:
        issues.append("Demand elasticity must be negative.")
    if supply_elast <= 0:
        issues.append("Supply elasticity must be positive.")
    if abs(demand_elast) > 5:
        issues.append("Demand elasticity magnitude above 5 is outside the supported range.")
    if supply_elast > 10:
        issues.append("Supply elasticity above 10 is outside the supported range.")
    return issues
