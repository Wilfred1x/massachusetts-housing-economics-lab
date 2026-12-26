import { EventStudyPlot } from "../components/EventStudyPlot";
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

  const v7 = lab.analysis as {
    econometric_models?: Record<string, { coefficients: { term: string; coef: number; hc3_se: number; conley_30km_se: number }[] }>;
    mbta_policy_study?: {
      did: Record<string, { coefficient: { coef: number; p_value: number } }>;
      event_study: Record<string, { pretrend_wald_chi2: number; pretrend_wald_p: number; pretrend_f_stat: number; pretrend_f_p: number; coefficients: { year: number; coef: number; ci95_low: number; ci95_high: number; base?: boolean }[] }>;
    };
    measurement_error?: {
      reliability_ratios: Record<string, { reliability_ratio: number }>;
      simex_cross_section: { naive_coef: number; extrapolated_zeta_minus_1: number };
      simex_cross_section_household_income_B19013?: { naive_coef: number; extrapolated_zeta_minus_1: number };
    };
  };
  const did = v7.mbta_policy_study?.did.section_3a_vs_not__asinh_multifamily?.coefficient;
  const event = v7.mbta_policy_study?.event_study.asinh_multifamily;
  const modelA = v7.econometric_models?.model_a_baseline?.coefficients.find((row) => row.term === "ln_income");
  const modelB = v7.econometric_models?.model_b_expanded?.coefficients.find((row) => row.term === "ln_income");
  const me = v7.measurement_error;

  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">Findings</h2>
      <section className="rounded-2xl border-l-4 border-navy bg-white p-5">
        <p className="text-xs uppercase tracking-[0.18em] text-navy">v7 identification results</p>
        <h3 className="mt-2 font-serif text-2xl text-navy">What the municipal data can and cannot identify</h3>
        <ul className="mt-4 list-disc space-y-3 pl-5 leading-7">
          <li>
            Early enactment-based Section 3A comparison: the post-2021 multifamily permit coefficient is{" "}
            {did ? num(did.coef, 3) : "n/a"} (p={did ? pval(did.p_value) : "n/a"}). This does not demonstrate that the law failed.
            It means this early specification does not detect a statistically significant differential change in multifamily permitting through 2024.
            January 2021 enactment does not coincide with the staggered 2023–2025 compliance deadlines.
          </li>
          <li>
            Baseline Model A ln(income) is {modelA ? num(modelA.coef, 3) : "n/a"} with HC3 SE {modelA ? num(modelA.hc3_se, 3) : "n/a"} and
            Conley 30 km SE {modelA ? num(modelA.conley_30km_se, 3) : "n/a"}. Expanded Model B ln(income) is{" "}
            {modelB ? num(modelB.coef, 3) : "n/a"} with HC3 SE {modelB ? num(modelB.hc3_se, 3) : "n/a"} and Conley 30 km SE{" "}
            {modelB ? num(modelB.conley_30km_se, 3) : "n/a"}. The two specifications are reported separately.
          </li>
          <li>
            Cross-sectional reliability is {me ? num(me.reliability_ratios.ln_median_household_income_B19013_2024.reliability_ratio, 3) : "n/a"} for
            B19013 household income and {me ? num(me.reliability_ratios.ln_median_renter_income_2024.reliability_ratio, 3) : "n/a"} for
            B25119 renter income. Bivariate SIMEX moves the B25119 coefficient from{" "}
            {me ? num(me.simex_cross_section.naive_coef, 3) : "n/a"} to {me ? num(me.simex_cross_section.extrapolated_zeta_minus_1, 3) : "n/a"},
            and the B19013 coefficient from {me ? num(me.simex_cross_section_household_income_B19013?.naive_coef, 3) : "n/a"} to{" "}
            {me ? num(me.simex_cross_section_household_income_B19013?.extrapolated_zeta_minus_1, 3) : "n/a"}.
          </li>
        </ul>
        {event ? (
          <div className="mt-4">
            <EventStudyPlot rows={event.coefficients} waldChi2={event.pretrend_wald_chi2} waldP={event.pretrend_wald_p} fStat={event.pretrend_f_stat} fP={event.pretrend_f_p} />
          </div>
        ) : null}
      </section>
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
