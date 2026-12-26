import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { num, pct, pval } from "../lib/format";
import type { LabBundle } from "../lib/types";

type Coef = {
  term: string;
  coef: number;
  std_err: number;
  p_value: number;
};

type Model = {
  name: string;
  nobs: number;
  r_squared: number;
  adj_r_squared?: number;
  cov_type: string;
  coefficients: Coef[];
  vif?: { term: string; vif: number | null }[];
  diagnostics?: {
    breusch_pagan?: { lm_pvalue?: number };
    white?: { lm_pvalue?: number };
  };
  notes?: string;
};

export default function AnalysisPage({ lab }: { lab: LabBundle }) {
  const analysis = lab.analysis as {
    descriptives: {
      descriptives: Record<string, Record<string, number | number[] | null>>;
      correlations: { columns: string[]; pearson: (number | null)[][] };
      hypothesis_tests: Record<string, Record<string, number | string>>;
    };
    cross_section: Record<string, Model>;
    panel: { n_municipalities: number; model: Model; limitations: string[]; design: string };
  };

  const rent = lab.municipalities
    .map((row) => row.median_gross_rent)
    .filter((v): v is number => typeof v === "number");
  const bins = histogram(rent, 12);
  const scatter = lab.municipalities
    .filter((row) => typeof row.median_gross_rent === "number" && typeof row.median_hh_income === "number")
    .map((row) => ({
      income: row.median_hh_income as number,
      rent: row.median_gross_rent as number,
      name: row.name,
    }));

  const desc = analysis.descriptives.descriptives.median_gross_rent;
  const tests = analysis.descriptives.hypothesis_tests;
  const baseline = analysis.cross_section.baseline_log_ols;
  const county = analysis.cross_section.county_fe_log_ols;
  const panel = analysis.panel.model;

  return (
    <div className="space-y-8">
      <section>
        <h2 className="font-serif text-3xl text-navy">Empirical analysis</h2>
        <p className="mt-2 max-w-3xl leading-7">
          All figures on this page are computed from the processed municipal panel. Regression coefficients are
          conditional associations. They are not causal estimates of zoning, permits, or income shocks.
        </p>
      </section>

      <section className="grid gap-4 md:grid-cols-4">
        <Metric label="Towns with published rent" value={String(desc.n)} />
        <Metric label="Unweighted mean rent" value={`$${num(desc.mean as number, 0)}`} />
        <Metric label="Household-weighted median rent" value={`$${num(desc.weighted_median as number, 0)}`} />
        <Metric
          label="Pearson rent–income r"
          value={num(tests.rent_income_pearson.r as number, 3)}
        />
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Distribution of municipal median gross rent</h3>
          <div className="h-72">
            <ResponsiveContainer>
              <BarChart data={bins}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} label={{ value: "Median gross rent (dollars)", position: "insideBottom", offset: -2 }} />
                <YAxis label={{ value: "Municipalities", angle: -90, position: "insideLeft" }} />
                <Tooltip />
                <Bar dataKey="count" fill="#1b3348" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </article>
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Rent and household income</h3>
          <div className="h-72">
            <ResponsiveContainer>
              <ScatterChart>
                <CartesianGrid />
                <XAxis
                  dataKey="income"
                  name="Income"
                  type="number"
                  domain={["auto", "auto"]}
                  tickFormatter={(v) => `${Math.round(Number(v) / 1000)}k`}
                  label={{ value: "Median household income (dollars)", position: "insideBottom", offset: -2 }}
                />
                <YAxis dataKey="rent" name="Rent" type="number" domain={["auto", "auto"]} label={{ value: "Median gross rent (dollars)", angle: -90, position: "insideLeft" }} />
                <Tooltip cursor={{ strokeDasharray: "3 3" }} />
                <Scatter data={scatter} fill="#8f3d2c" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </article>
      </section>

      <section className="rounded-2xl border border-mist bg-white p-4 overflow-auto">
        <h3 className="font-serif text-xl text-navy">Pearson correlation matrix</h3>
        <table className="mt-3 min-w-full text-xs">
          <thead>
            <tr>
              <th className="px-2 py-1" />
              {analysis.descriptives.correlations.columns.map((col) => (
                <th key={col} className="px-2 py-1">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {analysis.descriptives.correlations.pearson.map((row, i) => (
              <tr key={analysis.descriptives.correlations.columns[i]}>
                <th className="px-2 py-1 text-left">{analysis.descriptives.correlations.columns[i]}</th>
                {row.map((value, j) => (
                  <td
                    key={`${i}-${j}`}
                    className="px-2 py-1 text-center"
                    style={{ background: heat(value) }}
                  >
                    {value === null ? "—" : value.toFixed(2)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <RegressionTable title="Cross-section log OLS, HC3" model={baseline} />
      <RegressionTable title="County fixed effects, HC3" model={county} />
      <RegressionTable title="Two-period first-difference panel, HC3" model={panel} />
      <DiagnosticsLab lab={lab} />

      <section className="rounded-2xl border-l-4 border-brick bg-white p-5">
        <h3 className="font-serif text-xl text-navy">Causal limitations</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5 leading-7">
          {analysis.panel.limitations.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <p className="mt-3 text-sm">
          Rent–income Pearson p-value: {pval(tests.rent_income_pearson.p_value as number)}. Mean real rent growth
          versus zero: {pct(tests.mean_real_rent_growth_vs_zero.mean as number)} (p=
          {pval(tests.mean_real_rent_growth_vs_zero.p_value as number)}).
        </p>
      </section>
    </div>
  );
}

function DiagnosticsLab({ lab }: { lab: LabBundle }) {
  const analysis = lab.analysis as {
    core_suite?: {
      baseline_diagnostics?: {
        white?: { lm_pvalue?: number };
        ramsey_reset?: { p_value?: number };
        influential_municipalities?: { name: string; cooks_d: number; leverage: number }[];
        residual_vs_fitted?: { fitted: number; residual: number }[];
        qq?: { theoretical: number; sample: number }[];
      };
      quantile_regression?: Record<string, { coefficients: Coef[] }>;
      wls_renter_weighted?: Model;
    };
    robustness?: {
      leave_one_county_out?: { excluded_county_fips: string; ln_income_coef: number; ci95_low: number; ci95_high: number }[];
      first_difference_investigation?: { takeaway?: string; high_precision_n?: number };
      bootstrap_ln_income?: { ci95_low: number; ci95_high: number };
    };
  };
  const audit = (lab.quality as { missing_rent_audit?: { municipalities?: { name: string; population: number; renter_occupied: number }[] } }).missing_rent_audit;
  const diag = analysis.core_suite?.baseline_diagnostics;
  return (
    <section className="space-y-4">
      <article className="rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Diagnostics and robustness lab</h3>
        <p className="mt-2 text-sm">
          White p={diag?.white?.lm_pvalue?.toFixed(4) ?? "n/a"}; Ramsey RESET p={diag?.ramsey_reset?.p_value?.toFixed(4) ?? "n/a"}.
          Bootstrap 95% CI for ln(income): [{analysis.robustness?.bootstrap_ln_income?.ci95_low.toFixed(3)}, {analysis.robustness?.bootstrap_ln_income?.ci95_high.toFixed(3)}].
        </p>
        <p className="mt-2 text-sm">{analysis.robustness?.first_difference_investigation?.takeaway}</p>
      </article>
      {diag?.residual_vs_fitted ? (
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Residuals versus fitted</h3>
          <div className="h-64">
            <ResponsiveContainer>
              <ScatterChart>
                <CartesianGrid />
                <XAxis dataKey="fitted" type="number" name="Fitted" />
                <YAxis dataKey="residual" type="number" name="Residual" />
                <Tooltip />
                <Scatter data={diag.residual_vs_fitted} fill="#1b3348" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </article>
      ) : null}
      {diag?.qq ? (
        <article className="rounded-2xl border border-mist bg-white p-4">
          <h3 className="font-serif text-xl text-navy">Normal Q-Q plot</h3>
          <div className="h-64">
            <ResponsiveContainer>
              <ScatterChart>
                <CartesianGrid />
                <XAxis dataKey="theoretical" type="number" />
                <YAxis dataKey="sample" type="number" />
                <Tooltip />
                <Scatter data={diag.qq} fill="#8f3d2c" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </article>
      ) : null}
      <article className="overflow-auto rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Influential municipalities</h3>
        <table className="mt-2 min-w-full text-sm">
          <thead><tr><th className="px-2 py-1 text-left">Town</th><th>Cook D</th><th>Leverage</th></tr></thead>
          <tbody>
            {(diag?.influential_municipalities ?? []).map((row) => (
              <tr key={row.name}><td className="px-2 py-1">{row.name}</td><td>{row.cooks_d.toFixed(3)}</td><td>{row.leverage.toFixed(3)}</td></tr>
            ))}
          </tbody>
        </table>
      </article>
      <article className="overflow-auto rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Leave-one-county-out ln(income)</h3>
        <table className="mt-2 min-w-full text-sm">
          <thead><tr><th className="px-2 py-1 text-left">Excluded county</th><th>Coefficient</th><th>95% CI</th></tr></thead>
          <tbody>
            {(analysis.robustness?.leave_one_county_out ?? []).map((row) => (
              <tr key={row.excluded_county_fips}>
                <td className="px-2 py-1">{row.excluded_county_fips}</td>
                <td>{row.ln_income_coef.toFixed(3)}</td>
                <td>[{row.ci95_low.toFixed(3)}, {row.ci95_high.toFixed(3)}]</td>
              </tr>
            ))}
          </tbody>
        </table>
      </article>
      <article className="overflow-auto rounded-2xl border border-mist bg-white p-4">
        <h3 className="font-serif text-xl text-navy">Missing ACS median rent audit</h3>
        <table className="mt-2 min-w-full text-sm">
          <thead><tr><th className="px-2 py-1 text-left">Municipality</th><th>Population</th><th>Renter units</th></tr></thead>
          <tbody>
            {(audit?.municipalities ?? []).map((row) => (
              <tr key={row.name}><td className="px-2 py-1">{row.name}</td><td>{row.population}</td><td>{row.renter_occupied}</td></tr>
            ))}
          </tbody>
        </table>
      </article>
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl border border-mist bg-white p-4">
      <p className="text-xs uppercase tracking-wide text-navy/70">{label}</p>
      <p className="mt-2 font-serif text-2xl text-navy">{value}</p>
    </div>
  );
}

function RegressionTable({ title, model }: { title: string; model: Model }) {
  return (
    <section className="overflow-auto rounded-2xl border border-mist bg-white p-4">
      <h3 className="font-serif text-xl text-navy">{title}</h3>
      <p className="mt-1 text-sm text-ink/70">
        N={model.nobs}; R²={num(model.r_squared, 3)}; covariance={model.cov_type}
        {model.diagnostics?.breusch_pagan?.lm_pvalue !== undefined
          ? `; Breusch–Pagan p=${pval(model.diagnostics.breusch_pagan.lm_pvalue)}`
          : ""}
      </p>
      <table className="mt-3 min-w-full text-sm">
        <thead>
          <tr className="border-b border-mist text-left">
            <th className="px-2 py-2">Term</th>
            <th className="px-2 py-2">Coefficient</th>
            <th className="px-2 py-2">HC3 SE</th>
            <th className="px-2 py-2">p-value</th>
          </tr>
        </thead>
        <tbody>
          {model.coefficients
            .filter((row) => !row.term.startsWith("county_"))
            .map((row) => (
              <tr key={row.term} className="border-b border-mist/70">
                <td className="px-2 py-2">{row.term}</td>
                <td className="px-2 py-2">{num(row.coef, 4)}</td>
                <td className="px-2 py-2">{num(row.std_err, 4)}</td>
                <td className="px-2 py-2">{pval(row.p_value)}</td>
              </tr>
            ))}
        </tbody>
      </table>
      {model.vif ? (
        <p className="mt-3 text-xs text-ink/70">
          VIF: {model.vif.map((row) => `${row.term}=${row.vif === null ? "n/a" : row.vif.toFixed(2)}`).join("; ")}
        </p>
      ) : null}
      {model.notes ? <p className="mt-2 text-sm">{model.notes}</p> : null}
    </section>
  );
}

function histogram(values: number[], bins: number) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const width = (max - min) / bins || 1;
  const counts = Array.from({ length: bins }, (_, i) => ({
    label: `${Math.round(min + i * width)}`,
    count: 0,
  }));
  for (const value of values) {
    const idx = Math.min(bins - 1, Math.floor((value - min) / width));
    counts[idx].count += 1;
  }
  return counts;
}

function heat(value: number | null) {
  if (value === null) return "#eee";
  const t = (value + 1) / 2;
  const r = Math.round(143 + (47 - 143) * t);
  const g = Math.round(61 + (93 - 61) * t);
  const b = Math.round(44 + (80 - 44) * t);
  return `rgba(${r}, ${g}, ${b}, 0.25)`;
}
