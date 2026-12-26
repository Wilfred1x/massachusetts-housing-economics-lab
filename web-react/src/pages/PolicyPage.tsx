import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  affordabilityRentCeiling,
  demandCurvePoints,
  monteCarloPrices,
  numericalIsoelastic,
  rentCeilingWelfare,
  requiredSupplyShiftForRentCut,
  simulateScenario,
  supplyCurvePoints,
  type ModelName,
} from "../lib/equilibrium";
import { money, num } from "../lib/format";
import type { LabBundle } from "../lib/types";

export default function PolicyPage({ lab }: { lab: LabBundle }) {
  const defaults = lab.simulator as {
    baseline_price: number;
    baseline_quantity: number;
    default_supply_elasticity: number;
    default_demand_elasticity: number;
    disclosure: string;
  };

  const params = new URLSearchParams(window.location.search);
  const [model, setModel] = useState<ModelName>((params.get("model") as ModelName) || "isoelastic");
  const [price, setPrice] = useState(Number(params.get("p") || defaults.baseline_price));
  const [quantity] = useState(defaults.baseline_quantity);
  const [supplyElast, setSupplyElast] = useState(Number(params.get("es") || defaults.default_supply_elasticity));
  const [demandElast, setDemandElast] = useState(Number(params.get("ed") || defaults.default_demand_elasticity));
  const [supplyShift, setSupplyShift] = useState(Number(params.get("ss") || 10));
  const [demandShift, setDemandShift] = useState(Number(params.get("ds") || 0));
  const [targetCut, setTargetCut] = useState(5);
  const [income, setIncome] = useState(Number(lab.headline.state_median_renter_hh_income || 60987) / 12);

  useEffect(() => {
    const next = new URLSearchParams({
      model,
      p: String(price),
      es: String(supplyElast),
      ed: String(demandElast),
      ss: String(supplyShift),
      ds: String(demandShift),
    });
    window.history.replaceState(null, "", `${window.location.pathname}?${next.toString()}`);
  }, [model, price, supplyElast, demandElast, supplyShift, demandShift]);

  const scenario = useMemo(() => {
    try {
      return simulateScenario(model, price, quantity, demandElast, supplyElast, supplyShift, demandShift);
    } catch {
      return null;
    }
  }, [model, price, quantity, demandElast, supplyElast, supplyShift, demandShift]);
  const alt = useMemo(() => {
    try {
      return simulateScenario(
        model === "linear" ? "isoelastic" : "linear",
        price,
        quantity,
        demandElast,
        supplyElast,
        supplyShift,
        demandShift,
      );
    } catch {
      return null;
    }
  }, [model, price, quantity, demandElast, supplyElast, supplyShift, demandShift]);
  const target = useMemo(
    () => requiredSupplyShiftForRentCut(model, price, quantity, demandElast, supplyElast, targetCut, demandShift),
    [model, price, quantity, demandElast, supplyElast, targetCut, demandShift],
  );

  const prices = Array.from({ length: 25 }, (_, i) => price * (0.55 + (i * 0.9) / 24));
  const demand = demandCurvePoints(model, price, quantity, demandElast, supplyElast, 0, prices);
  const demand2 = demandCurvePoints(model, price, quantity, demandElast, supplyElast, demandShift, prices);
  const supply = supplyCurvePoints(model, price, quantity, demandElast, supplyElast, 0, prices);
  const supply2 = supplyCurvePoints(model, price, quantity, demandElast, supplyElast, supplyShift, prices);
  const demandSeries = demand.map((pt) => ({ x: Math.round(pt.quantity), y: Math.round(pt.price) }));
  const demandShiftSeries = demand2.map((pt) => ({ x: Math.round(pt.quantity), y: Math.round(pt.price) }));
  const supplySeries = supply.map((pt) => ({ x: Math.round(pt.quantity), y: Math.round(pt.price) }));
  const supplyShiftSeries = supply2.map((pt) => ({ x: Math.round(pt.quantity), y: Math.round(pt.price) }));

  const heatDemand = [-1.2, -0.9, -0.67, -0.5, -0.3];
  const heatSupply = [0.4, 0.86, 1.2, 1.52, 2.5];

  function exportJson() {
    if (!scenario) return;
    const blob = new Blob([JSON.stringify({ scenario, alt, target }, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "policy_lab_scenario.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border-l-4 border-gold bg-white p-5">
        <h2 className="font-serif text-3xl text-navy">Policy Lab and hypothetical simulator</h2>
        <p className="mt-3 leading-7">{defaults.disclosure}</p>
        <p className="mt-2 text-sm text-ink/70">
          Default supply elasticity 0.86 is the Saiz (2010, QJE) estimate for the Boston metro area. Default demand
          elasticity −0.67 is the preferred uncompensated estimate in Albouy, Ehrlich, and Liu (2016). These are
          academic benchmarks, not coefficients estimated from this municipal panel. Applying metropolitan elasticities
          to Massachusetts municipal rental markets is a modeling assumption, not an empirical municipal estimate.
          Hypothetical policy simulations are not forecasts.
        </p>
      </section>

      <section className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <form className="space-y-3 rounded-2xl border border-mist bg-white p-4" onSubmit={(e) => e.preventDefault()}>
          <label className="block text-sm">
            Model
            <select className="mt-1 w-full rounded border px-3 py-2" value={model} onChange={(e) => setModel(e.target.value as ModelName)}>
              <option value="isoelastic">Constant elasticity</option>
              <option value="linear">Linear</option>
            </select>
          </label>
          <Slider label={`Baseline monthly rent (${money(price)})`} min={800} max={3000} step={1} value={price} onChange={setPrice} />
          <Slider label={`Supply elasticity εs = ${supplyElast.toFixed(2)}`} min={0.2} max={3} step={0.01} value={supplyElast} onChange={setSupplyElast} />
          <Slider label={`Demand elasticity εd = ${demandElast.toFixed(2)}`} min={-1.5} max={-0.15} step={0.01} value={demandElast} onChange={setDemandElast} />
          <Slider label={`Supply shift ${supplyShift.toFixed(1)}%`} min={-20} max={40} step={0.5} value={supplyShift} onChange={setSupplyShift} />
          <Slider label={`Demand shift ${demandShift.toFixed(1)}%`} min={-20} max={40} step={0.5} value={demandShift} onChange={setDemandShift} />
          <div className="flex flex-wrap gap-2">
            <button type="button" className="rounded bg-pine px-3 py-2 text-white" onClick={() => { setSupplyShift(10); setDemandShift(0); }}>
              Supply expansion
            </button>
            <button type="button" className="rounded bg-navy px-3 py-2 text-white" onClick={() => { setSupplyShift(0); setDemandShift(8); }}>
              Demand growth
            </button>
            <button type="button" className="rounded bg-brick px-3 py-2 text-white" onClick={() => { setSupplyShift(-8); setDemandShift(0); }}>
              Supply constraint
            </button>
            <button type="button" className="rounded border px-3 py-2" onClick={exportJson}>
              Export JSON
            </button>
          </div>
        </form>

        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Equilibrium diagram</h3>
          <div className="h-80">
            <ResponsiveContainer>
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="x" type="number" name="Quantity" label={{ value: "Quantity (housing units)", position: "insideBottom", offset: -2 }} />
                <YAxis dataKey="y" type="number" name="Rent" label={{ value: "Monthly Rent ($/month)", angle: -90, position: "insideLeft" }} />
                <Tooltip />
                <Legend />
                <Scatter data={demandSeries} name="Demand" fill="#8f3d2c" line={{ stroke: "#8f3d2c" }} />
                <Scatter data={supplySeries} name="Supply" fill="#1b3348" line={{ stroke: "#1b3348" }} />
                {supplyShift !== 0 ? (
                  <Scatter data={supplyShiftSeries} name="Shifted supply" fill="#2f5d50" line={{ stroke: "#2f5d50" }} />
                ) : null}
                {demandShift !== 0 ? (
                  <Scatter data={demandShiftSeries} name="Shifted demand" fill="#b0893e" line={{ stroke: "#b0893e" }} />
                ) : null}
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        {scenario ? (
          <ResultCard title={`Selected model: ${model}`} result={scenario} />
        ) : (
          <article className="rounded-2xl border border-mist bg-white p-4">
            The selected linear parameters do not yield a positive equilibrium. Reduce the supply or demand shift.
          </article>
        )}
        {alt ? (
          <ResultCard title={`Comparison model: ${alt.model}`} result={alt} />
        ) : (
          <article className="rounded-2xl border border-mist bg-white p-4">
            The comparison model does not yield a positive equilibrium at these shifts.
          </article>
        )}
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Target rent-reduction calculator</h3>
          <Slider label={`Target rent cut ${targetCut}%`} min={1} max={20} step={0.5} value={targetCut} onChange={setTargetCut} />
          <p className="mt-3">
            Required supply shift:{" "}
            <strong>
              {target.feasible && target.requiredSupplyShiftPct !== null
                ? `${num(target.requiredSupplyShiftPct, 2)}%`
                : "Not feasible in the searched range"}
            </strong>
          </p>
          <p className="text-sm text-ink/70">Hypothetical %ΔS needed to reach the target rent, holding the chosen elasticities fixed.</p>
        </article>
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Affordability threshold calculator</h3>
          <Slider label={`Monthly renter income ${money(income)}`} min={1500} max={12000} step={50} value={income} onChange={setIncome} />
          <p className="mt-3">
            30% rent ceiling: <strong>{money(affordabilityRentCeiling(income, 0.3))}</strong>
          </p>
          <p className="text-sm text-ink/70">This is an accounting threshold, not an estimated willingness-to-pay function.</p>
        </article>
      </section>

      <PolicyExtras price={price} quantity={quantity} demandElast={demandElast} supplyElast={supplyElast} />
      <section className="overflow-auto rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Elasticity sensitivity: % rent change after a 10% supply expansion</h3>
        <table className="mt-3 min-w-full text-sm">
          <thead>
            <tr>
              <th className="px-2 py-1">εs \ εd</th>
              {heatDemand.map((d) => (
                <th key={d} className="px-2 py-1">
                  {d}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {heatSupply.map((s) => (
              <tr key={s}>
                <th className="px-2 py-1">{s}</th>
                {heatDemand.map((d) => {
                  const cell = simulateScenario(model, price, quantity, d, s, 10, 0);
                  return (
                    <td key={`${s}-${d}`} className="px-2 py-1 text-center" style={{ background: `rgba(143,61,44,${Math.min(0.7, Math.abs(cell.pctPriceChange) / 20)})` }}>
                      {cell.pctPriceChange.toFixed(1)}%
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function PolicyExtras({
  price,
  quantity,
  demandElast,
  supplyElast,
}: {
  price: number;
  quantity: number;
  demandElast: number;
  supplyElast: number;
}) {
  const numerical = numericalIsoelastic(price, quantity, demandElast, supplyElast);
  const analytical = simulateScenario("isoelastic", price, quantity, demandElast, supplyElast, 0, 0);
  const gap = Math.abs(numerical.pStar - analytical.baselinePrice);
  const ceiling = rentCeilingWelfare(price, quantity, demandElast, supplyElast, price * 0.9);
  const mc = monteCarloPrices(price, quantity);
  return (
    <section className="grid gap-4 md:grid-cols-2">
      <article className="rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Analytical vs numerical solver</h3>
        <p className="mt-2 text-sm">Absolute price gap: {gap.toExponential(2)}. Cross-check {gap < 1e-6 ? "passed" : "review"}.</p>
        <p className="mt-2 text-sm">
          Binding 10% rent ceiling shortage: {ceiling.shortage.toFixed(0)} housing units. Deadweight loss: {ceiling.deadweightLoss.toFixed(0)} dollars per month.
        </p>
        <p className="mt-2 text-sm">
          Policy modules enter the model as supply shifts, demand shifts, cost or tax shifters, subsidies, or ceilings.
          Each module is a hypothetical comparative static.
        </p>
      </article>
      <article className="rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Monte Carlo uncertainty lab</h3>
        <p className="mt-2 text-sm">
          Seed 42, 2,000 draws. Rent percentiles after a 10% supply expansion: p5 {mc.p5.toFixed(0)}, p25 {mc.p25.toFixed(0)},
          p50 {mc.p50.toFixed(0)}, p75 {mc.p75.toFixed(0)}, p95 {mc.p95.toFixed(0)} simulated monthly rent ($/month).
        </p>
        <p className="mt-2 text-sm">These bands describe simulated elasticity uncertainty, not regression confidence intervals.</p>
      </article>
    </section>
  );
}

function Slider({
  label,
  min,
  max,
  step,
  value,
  onChange,
}: {
  label: string;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="block text-sm">
      {label}
      <input
        className="mt-1 w-full"
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}

function ResultCard({ title, result }: { title: string; result: ReturnType<typeof simulateScenario> }) {
  return (
    <article className="rounded-2xl border border-mist bg-white p-4">
      <h3 className="font-serif text-xl text-navy">{title}</h3>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div>
          <dt>New rent</dt>
          <dd className="font-semibold">{money(result.newPrice, 0)}</dd>
        </div>
        <div>
          <dt>%ΔP</dt>
          <dd className="font-semibold">{result.pctPriceChange.toFixed(2)}%</dd>
        </div>
        <div>
          <dt>%ΔQ</dt>
          <dd className="font-semibold">{result.pctQuantityChange.toFixed(2)}%</dd>
        </div>
        <div>
          <dt>Rent change per unit</dt>
          <dd className="font-semibold">{money(result.rentSavingsPerUnit, 0)}</dd>
        </div>
      </dl>
    </article>
  );
}
