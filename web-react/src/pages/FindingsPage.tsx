import { money, num, pct, pval } from "../lib/format";
import type { LabBundle } from "../lib/types";

export default function FindingsPage({ lab }: { lab: LabBundle }) {
  const analysis = lab.analysis as {
    headline: Record<string, number>;
    descriptives: { hypothesis_tests: Record<string, Record<string, number>> };
    cross_section: {
      baseline_log_ols: {
        nobs: number;
        r_squared: number;
        coefficients: { term: string; coef: number; std_err: number; p_value: number }[];
      };
    };
    panel: {
      n_municipalities: number;
      model: { coefficients: { term: string; coef: number; std_err: number; p_value: number }[] };
    };
  };
  const income = analysis.cross_section.baseline_log_ols.coefficients.find((row) => row.term === "ln_income");
  const panelIncome = analysis.panel.model.coefficients.find((row) => row.term === "d_ln_income");
  const sim = lab.simulator as {
    example_supply_expansion_10pct: { isoelastic: { pct_price_change: number; new_price: number } };
  };

  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">Findings</h2>
      <section className="rounded-2xl border-l-4 border-pine bg-white p-5">
        <p className="text-xs uppercase tracking-[0.18em] text-pine">Observed Massachusetts data</p>
        <h3 className="mt-2 font-serif text-2xl text-navy">What the municipal record shows</h3>
        <ul className="mt-4 list-disc space-y-3 pl-5 leading-7">
          <li>
            The ACS 2020–2024 statewide median gross rent is {money(lab.headline.state_median_gross_rent)} (MOE{" "}
            {money(lab.headline.state_median_gross_rent_moe)}). The unweighted municipal median is{" "}
            {money(lab.headline.municipal_unweighted_median_rent)}.
          </li>
          <li>
            Across towns with both published rents and incomes, median rent and median household income are
            positively correlated (Pearson r={num(analysis.descriptives.hypothesis_tests.rent_income_pearson.r, 3)},
            p={pval(analysis.descriptives.hypothesis_tests.rent_income_pearson.p_value)}).
          </li>
          <li>
            In the baseline log OLS model (N={analysis.cross_section.baseline_log_ols.nobs}, R²=
            {num(analysis.cross_section.baseline_log_ols.r_squared, 3)}), the HC3 coefficient on ln(income) is{" "}
            {income ? num(income.coef, 3) : "n/a"} (SE {income ? num(income.std_err, 3) : "n/a"}, p=
            {income ? pval(income.p_value) : "n/a"}).
          </li>
          <li>
            Mean municipal real rent growth between the 2015–2019 and 2020–2024 ACS vintages is{" "}
            {pct(analysis.descriptives.hypothesis_tests.mean_real_rent_growth_vs_zero.mean)} (p=
            {pval(analysis.descriptives.hypothesis_tests.mean_real_rent_growth_vs_zero.p_value)}).
          </li>
          <li>
            The two-period first-difference model uses {analysis.panel.n_municipalities} municipalities. The
            coefficient on the change in ln(income) is {panelIncome ? num(panelIncome.coef, 3) : "n/a"} (p=
            {panelIncome ? pval(panelIncome.p_value) : "n/a"}). This within-town association is imprecise and is
            not a causal income effect. Classical measurement error in income can attenuate a levels coefficient
            toward zero; error in rent inflates standard errors. ACS uncertainty does not necessarily attenuate
            every coefficient.
          </li>
        </ul>
      </section>

      <section className="rounded-2xl border-l-4 border-gold bg-white p-5">
        <p className="text-xs uppercase tracking-[0.18em] text-gold">Hypothetical modeled scenarios</p>
        <h3 className="mt-2 font-serif text-2xl text-navy">What the simulator shows under stated assumptions</h3>
        <p className="mt-3 leading-7">
          Calibrated to the statewide ACS median rent of {money(lab.headline.state_median_gross_rent)}, a
          hypothetical 10% supply expansion in the constant-elasticity model with εs=0.86 and εd=−0.67 changes
          equilibrium rent by {num(sim.example_supply_expansion_10pct.isoelastic.pct_price_change, 2)}%, to{" "}
          {money(sim.example_supply_expansion_10pct.isoelastic.new_price)}. This is a comparative-static
          calculation, not an estimated impact of Massachusetts permitting.
        </p>
      </section>
    </div>
  );
}
