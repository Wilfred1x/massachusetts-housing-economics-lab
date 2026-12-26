import { StatCard } from "../components/StatCard";
import { money, num, pct } from "../lib/format";
import type { LabBundle } from "../lib/types";

export default function OverviewPage({ lab }: { lab: LabBundle }) {
  const h = lab.headline;
  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-white p-6 shadow-card">
        <p className="text-sm uppercase tracking-[0.18em] text-brick">Applied municipal housing economics</p>
        <h2 className="mt-2 font-serif text-3xl text-navy">What explains rents and multifamily supply across 351 Massachusetts municipalities?</h2>
        <p className="mt-4 max-w-3xl leading-7">
          The central question is what municipal rental prices and multifamily housing supply reveal once spatial
          spillovers, ACS survey measurement error, and the MBTA Communities Act (M.G.L. c. 40A, § 3A) are taken
          seriously. Cross-sectional associations, Conley spatial standard errors, first differences, and the
          Section 3A permit study are reported as identification exercises, not as automatic causal findings.
          The Policy Lab remains a separate hypothetical calculator and is not a forecast.
        </p>
      </section>

      <section>
        <h3 className="font-serif text-2xl text-navy">Observed statewide ACS 2020–2024 headlines</h3>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="MA median gross rent"
            value={money(h.state_median_gross_rent)}
            note={`MOE ${money(h.state_median_gross_rent_moe)} · ACS table B25064`}
          />
          <StatCard
            label="MA median household income"
            value={money(h.state_median_hh_income)}
            note={`MOE ${money(h.state_median_hh_income_moe)} · ACS table B19013`}
          />
          <StatCard
            label="Unweighted municipal median rent"
            value={money(h.municipal_unweighted_median_rent)}
            note="Not the statewide ACS median. Household-weighted municipal median is also distinct from $1,762."
          />
          <StatCard
            label="Median-rent / median-renter-income"
            value={pct(h.municipal_unweighted_median_rent_to_income)}
            note="A ratio of medians, not the B25070 household rent-burden distribution"
          />
        </div>
        <p className="mt-3 text-sm text-ink/70">
          {num(h.municipalities_missing_median_rent)} municipalities have no published ACS median gross rent and
          remain missing. Statewide figures are Census state-level estimates, not averages of town medians.
        </p>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <article className="rounded-2xl border border-mist bg-white p-6">
          <h3 className="font-serif text-2xl text-navy">Research questions</h3>
          <ol className="mt-4 list-decimal space-y-3 pl-5 leading-7">
            <li>How widely do median gross rents and renter rent-to-income ratios vary across the 351 municipalities?</li>
            <li>Are higher municipal rents associated with higher incomes, lower rental vacancy, or recent permitted supply?</li>
            <li>Did real rents rise between the non-overlapping 2015–2019 and 2020–2024 ACS 5-year periods?</li>
            <li>Under transparent supply-demand assumptions, how sensitive is hypothetical rent to supply expansion?</li>
          </ol>
        </article>
        <article className="rounded-2xl border border-mist bg-white p-6">
          <h3 className="font-serif text-2xl text-navy">Testable hypotheses</h3>
          <ul className="mt-4 list-disc space-y-3 pl-5 leading-7">
            <li>H1: Municipal median gross rent is positively correlated with median household income.</li>
            <li>H2: In a log-linear municipal regression, ln(income) remains positively associated with ln(rent) after vacancy, permits, renter share, population, and county indicators.</li>
            <li>H3: Mean municipal real rent growth between the two ACS vintages differs from zero.</li>
            <li>H4: In the hypothetical isoelastic model, a given supply expansion reduces rent more when supply is less elastic.</li>
          </ul>
        </article>
      </section>

      <section className="rounded-2xl border-l-4 border-gold bg-white p-6">
        <h3 className="font-serif text-2xl text-navy">Observed versus simulated</h3>
        <p className="mt-3 leading-7">
          Maps, tables, correlations, and regressions use only fetched public data. Missing ACS values stay missing.
          The statewide median gross rent is $1,762 (MOE $9). That figure is not the household-weighted municipal median.
          Policy Lab diagrams are hypothetical simulations, not empirical forecasts. Metropolitan elasticity benchmarks
          from Saiz (2010) are not municipal rental-market estimates.
        </p>
      </section>
    </div>
  );
}
