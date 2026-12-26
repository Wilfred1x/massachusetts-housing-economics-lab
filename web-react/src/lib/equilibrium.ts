export type ModelName = "linear" | "isoelastic";

export interface ScenarioResult {
  model: ModelName;
  baselinePrice: number;
  baselineQuantity: number;
  newPrice: number;
  newQuantity: number;
  pctPriceChange: number;
  pctQuantityChange: number;
  rentSavingsPerUnit: number;
}

export function linearEquilibrium(a: number, b: number, c: number, d: number) {
  if (b <= 0 || d <= 0) throw new Error("Linear slopes must satisfy b > 0 and d > 0.");
  const pStar = (a - c) / (b + d);
  const qStar = a - b * pStar;
  if (pStar <= 0 || qStar <= 0) throw new Error("Linear parameters do not yield a positive equilibrium.");
  return { pStar, qStar };
}

export function isoelasticEquilibrium(demandA: number, demandElast: number, supplyB: number, supplyElast: number) {
  if (demandA <= 0 || supplyB <= 0) throw new Error("Scale parameters A and B must be positive.");
  if (demandElast >= 0) throw new Error("Demand elasticity must be negative.");
  if (supplyElast <= 0) throw new Error("Supply elasticity must be positive.");
  const pStar = (demandA / supplyB) ** (1 / (supplyElast - demandElast));
  const qStar = demandA * pStar ** demandElast;
  return { pStar, qStar };
}

export function calibrateLinear(price: number, quantity: number, demandSlopeAbs: number, supplySlope: number) {
  return {
    a: quantity + demandSlopeAbs * price,
    b: demandSlopeAbs,
    c: quantity - supplySlope * price,
    d: supplySlope,
  };
}

export function calibrateIsoelastic(price: number, quantity: number, demandElast: number, supplyElast: number) {
  return {
    A: quantity / price ** demandElast,
    B: quantity / price ** supplyElast,
    demandElast,
    supplyElast,
  };
}

export function simulateScenario(
  model: ModelName,
  baselinePrice: number,
  baselineQuantity: number,
  demandElast: number,
  supplyElast: number,
  supplyShiftPct = 0,
  demandShiftPct = 0,
): ScenarioResult {
  let basePrice: number;
  let baseQty: number;
  let newPrice: number;
  let newQty: number;

  if (model === "linear") {
    const demandSlopeAbs = Math.abs(demandElast) * baselineQuantity / baselinePrice;
    const supplySlope = Math.abs(supplyElast) * baselineQuantity / baselinePrice;
    const params = calibrateLinear(baselinePrice, baselineQuantity, demandSlopeAbs, supplySlope);
    const base = linearEquilibrium(params.a, params.b, params.c, params.d);
    const q0 = params.a - params.b * base.pStar;
    const shifted = {
      ...params,
      a: params.a + (demandShiftPct / 100) * q0,
      c: params.c + (supplyShiftPct / 100) * q0,
    };
    const next = linearEquilibrium(shifted.a, shifted.b, shifted.c, shifted.d);
    basePrice = base.pStar;
    baseQty = base.qStar;
    newPrice = next.pStar;
    newQty = next.qStar;
  } else {
    const params = calibrateIsoelastic(baselinePrice, baselineQuantity, demandElast, supplyElast);
    const base = isoelasticEquilibrium(params.A, params.demandElast, params.B, params.supplyElast);
    const next = isoelasticEquilibrium(
      params.A * (1 + demandShiftPct / 100),
      params.demandElast,
      params.B * (1 + supplyShiftPct / 100),
      params.supplyElast,
    );
    basePrice = base.pStar;
    baseQty = base.qStar;
    newPrice = next.pStar;
    newQty = next.qStar;
  }

  return {
    model,
    baselinePrice: basePrice,
    baselineQuantity: baseQty,
    newPrice,
    newQuantity: newQty,
    pctPriceChange: ((newPrice - basePrice) / basePrice) * 100,
    pctQuantityChange: ((newQty - baseQty) / baseQty) * 100,
    rentSavingsPerUnit: basePrice - newPrice,
  };
}

export function requiredSupplyShiftForRentCut(
  model: ModelName,
  baselinePrice: number,
  baselineQuantity: number,
  demandElast: number,
  supplyElast: number,
  targetRentCutPct: number,
  demandShiftPct = 0,
) {
  const targetPrice = baselinePrice * (1 - targetRentCutPct / 100);
  const priceAt = (shift: number): number | null => {
    try {
      return simulateScenario(
        model,
        baselinePrice,
        baselineQuantity,
        demandElast,
        supplyElast,
        shift,
        demandShiftPct,
      ).newPrice;
    } catch {
      return null;
    }
  };

  let lo = -20;
  let hi = 80;
  let pLo = priceAt(lo);
  let pHi = priceAt(hi);
  // Expand the search only while the linear model still yields a positive equilibrium.
  while (pHi === null && hi > 5) {
    hi *= 0.7;
    pHi = priceAt(hi);
  }
  while (pLo === null && lo < -1) {
    lo *= 0.7;
    pLo = priceAt(lo);
  }
  if (pLo === null || pHi === null) {
    return { requiredSupplyShiftPct: null, achieved: null, feasible: false };
  }
  for (let i = 0; i < 80; i += 1) {
    const mid = 0.5 * (lo + hi);
    const price = priceAt(mid);
    if (price === null) {
      hi = mid;
      continue;
    }
    if (price > targetPrice) lo = mid;
    else hi = mid;
  }
  const shift = 0.5 * (lo + hi);
  try {
    const achieved = simulateScenario(
      model,
      baselinePrice,
      baselineQuantity,
      demandElast,
      supplyElast,
      shift,
      demandShiftPct,
    );
    return { requiredSupplyShiftPct: shift, achieved, feasible: true };
  } catch {
    return { requiredSupplyShiftPct: null, achieved: null, feasible: false };
  }
}

export function affordabilityRentCeiling(monthlyIncome: number, targetBurden = 0.3) {
  return monthlyIncome * targetBurden;
}

export function numericalIsoelastic(price0: number, quantity0: number, demandElast: number, supplyElast: number) {
  const A = quantity0 / price0 ** demandElast;
  const B = quantity0 / price0 ** supplyElast;
  let lo = price0 * 0.05;
  let hi = price0 * 20;
  for (let i = 0; i < 200; i += 1) {
    const mid = 0.5 * (lo + hi);
    const excess = A * mid ** demandElast - B * mid ** supplyElast;
    if (excess > 0) lo = mid;
    else hi = mid;
  }
  const pStar = 0.5 * (lo + hi);
  return { pStar, qStar: A * pStar ** demandElast };
}

export function rentCeilingWelfare(
  price0: number,
  quantity0: number,
  demandElast: number,
  supplyElast: number,
  ceiling: number,
) {
  const b = Math.abs(demandElast) * quantity0 / price0;
  const d = Math.abs(supplyElast) * quantity0 / price0;
  const params = calibrateLinear(price0, quantity0, b, d);
  const eq = linearEquilibrium(params.a, params.b, params.c, params.d);
  if (ceiling >= eq.pStar) {
    return { binding: false, shortage: 0, deadweightLoss: 0, equilibriumPrice: eq.pStar };
  }
  const qd = params.a - params.b * ceiling;
  const qs = params.c + params.d * ceiling;
  const pDemand = (params.a - qs) / params.b;
  const pSupply = (qs - params.c) / params.d;
  const dwl = eq.qStar > qs ? 0.5 * (eq.qStar - qs) * (pDemand - pSupply) : 0;
  return {
    binding: true,
    shortage: qd - qs,
    deadweightLoss: dwl,
    equilibriumPrice: eq.pStar,
    quantityDemanded: qd,
    quantitySupplied: qs,
  };
}

function mulberry32(seed: number) {
  let t = seed >>> 0;
  return () => {
    t += 0x6d2b79f5;
    let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r);
    return ((r ^ (r >>> 14)) >>> 0) / 4294967296;
  };
}

export function monteCarloPrices(
  price0: number,
  quantity0: number,
  draws = 2000,
  seed = 42,
  supplyShiftPct = 10,
) {
  const rng = mulberry32(seed);
  const prices: number[] = [];
  for (let i = 0; i < draws; i += 1) {
    const epsS = 0.86 + rng() * (1.52 - 0.86);
    const epsD = -0.9 + rng() * 0.4;
    prices.push(simulateScenario("isoelastic", price0, quantity0, epsD, epsS, supplyShiftPct, 0).newPrice);
  }
  const sorted = [...prices].sort((a, b) => a - b);
  const q = (p: number) => sorted[Math.min(sorted.length - 1, Math.floor((p / 100) * (sorted.length - 1)))];
  return {
    prices,
    p5: q(5),
    p25: q(25),
    p50: q(50),
    p75: q(75),
    p95: q(95),
  };
}

export function demandCurvePoints(
  model: ModelName,
  baselinePrice: number,
  baselineQuantity: number,
  demandElast: number,
  _supplyElast: number,
  demandShiftPct: number,
  prices: number[],
): { price: number; quantity: number }[] {
  if (model === "linear") {
    const demandSlopeAbs = Math.abs(demandElast) * baselineQuantity / baselinePrice;
    const a = baselineQuantity + demandSlopeAbs * baselinePrice;
    const aShift = a + (demandShiftPct / 100) * baselineQuantity;
    return prices.map((price) => ({ price, quantity: Math.max(0, aShift - demandSlopeAbs * price) }));
  }
  const A = (baselineQuantity / baselinePrice ** demandElast) * (1 + demandShiftPct / 100);
  return prices.map((price) => ({ price, quantity: A * price ** demandElast }));
}

export function supplyCurvePoints(
  model: ModelName,
  baselinePrice: number,
  baselineQuantity: number,
  _demandElast: number,
  supplyElast: number,
  supplyShiftPct: number,
  prices: number[],
): { price: number; quantity: number }[] {
  if (model === "linear") {
    const supplySlope = Math.abs(supplyElast) * baselineQuantity / baselinePrice;
    const c = baselineQuantity - supplySlope * baselinePrice;
    const cShift = c + (supplyShiftPct / 100) * baselineQuantity;
    return prices.map((price) => ({ price, quantity: Math.max(0, cShift + supplySlope * price) }));
  }
  const B = (baselineQuantity / baselinePrice ** supplyElast) * (1 + supplyShiftPct / 100);
  return prices.map((price) => ({ price, quantity: B * price ** supplyElast }));
}
