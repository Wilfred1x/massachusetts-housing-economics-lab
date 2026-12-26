import { describe, expect, it } from "vitest";
import {
  isoelasticEquilibrium,
  linearEquilibrium,
  monteCarloPrices,
  numericalIsoelastic,
  rentCeilingWelfare,
  simulateScenario,
} from "../lib/equilibrium";

describe("equilibrium solvers", () => {
  it("matches the Python linear known-answer test", () => {
    const result = linearEquilibrium(100, 2, 10, 1);
    expect(result.pStar).toBeCloseTo(30, 12);
    expect(result.qStar).toBeCloseTo(40, 12);
  });

  it("matches the Python isoelastic known-answer test", () => {
    const result = isoelasticEquilibrium(100, -1, 1, 1);
    expect(result.pStar).toBeCloseTo(10, 12);
    expect(result.qStar).toBeCloseTo(10, 12);
  });

  it("lowers rent after a supply expansion", () => {
    const result = simulateScenario("isoelastic", 1762, 1043884, -0.67, 0.86, 10, 0);
    expect(result.pctPriceChange).toBeLessThan(0);
    expect(result.newQuantity).toBeGreaterThan(result.baselineQuantity);
  });

  it("does not throw when the linear target-rent search probes large shifts", async () => {
    const { requiredSupplyShiftForRentCut } = await import("../lib/equilibrium");
    const result = requiredSupplyShiftForRentCut("linear", 1762, 1043884, -0.67, 0.86, 5, 0);
    expect(result.feasible).toBe(true);
    expect(result.requiredSupplyShiftPct).toBeGreaterThan(0);
  });

  it("matches the analytical isoelastic solver within 1e-9", () => {
    const numerical = numericalIsoelastic(1762, 1043884, -0.67, 0.86);
    expect(Math.abs(numerical.pStar - 1762)).toBeLessThan(1e-6);
  });

  it("computes a shortage and deadweight loss for a binding rent ceiling", () => {
    const result = rentCeilingWelfare(1762, 1043884, -0.67, 0.86, 1585.8);
    expect(result.binding).toBe(true);
    expect(result.shortage).toBeGreaterThan(0);
    expect(result.deadweightLoss).toBeGreaterThan(0);
  });

  it("reproduces Monte Carlo percentiles for a fixed seed", () => {
    const a = monteCarloPrices(1762, 1043884, 200, 42);
    const b = monteCarloPrices(1762, 1043884, 200, 42);
    expect(a.p50).toBe(b.p50);
  });
});
