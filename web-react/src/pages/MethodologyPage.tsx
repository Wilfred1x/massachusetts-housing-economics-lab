import type { LabBundle } from "../lib/types";

export default function MethodologyPage({ lab }: { lab: LabBundle }) {
  const quality = lab.quality as {
    n_municipalities_latest: number;
    missing_latest: Record<string, number>;
    bps_match: Record<string, { matched_municipalities: number; name_matches: number }>;
    geoid_crosswalk_2019_to_2024?: unknown[];
    cpi: { series_id: string; base_year: number };
  };
  const validation = (lab.simulator as { extreme_value_checks: { all_passed: boolean } }).extreme_value_checks;

  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">Methodology and reproducibility</h2>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Data sources</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li>ACS 2020–2024 5-year estimates, county subdivisions, state FIPS 25. Tables B25064, B19013, B25119, B25070, B25001, B25003, B25004, B01003, B11001.</li>
          <li>ACS 2015–2019 5-year estimates for the earlier non-overlapping panel period.</li>
          <li>Census Building Permits Survey annual Northeast place files for 2019, 2024, and 2025.</li>
          <li>BLS CPI-U series {quality.cpi.series_id}, annual averages, base year {quality.cpi.base_year}.</li>
          <li>Census cartographic boundary file cb_2024_25_cousub_500k, simplified for the web map.</li>
        </ul>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Measurement error</h3>
        <p className="mt-3">
          Classical measurement error in a regressor attenuates OLS coefficients toward zero. Classical measurement
          error in the dependent variable inflates standard errors without biasing coefficients. ACS uncertainty does
          not necessarily attenuate every coefficient.
        </p>
        <h3 className="mt-4 font-serif text-xl text-navy">ACS margins of error</h3>
        <p className="mt-3">
          Census publishes 90% margins of error. The lab converts MOE to a coefficient of variation with
          CV = (MOE / 1.645) / estimate. CV above 0.30 is flagged as caution; CV above 0.40 is flagged as
          unreliable. Jam values such as −666666666 are treated as missing. Missing values are never replaced
          with zeros.
        </p>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Econometric specifications</h3>
        <p className="mt-3">
          The baseline municipal model is ln(median gross rent) on ln(median household income), rental vacancy,
          2024 permits per 1,000 housing units, renter share, and ln(population), with HC3 standard errors.
          A second specification adds county indicators. The panel model first-differences the 2019 and 2024
          vintages, which is algebraically equivalent to a two-period municipality fixed-effects regression.
        </p>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Mathematical equilibrium</h3>
        <p className="mt-3">
          Linear demand is Qd = a − bP and linear supply is Qs = c + dP, so P* = (a − c)/(b + d). Constant-elasticity
          demand is Qd = A P^εd and supply is Qs = B P^εs, so P* = (A/B)^(1/(εs − εd)). Local slopes are calibrated
          so the baseline equilibrium equals the chosen rent and renter-occupied stock.
        </p>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Data quality and validation</h3>
        <p className="mt-3">
          Latest ACS coverage: {quality.n_municipalities_latest} of 351 municipalities. Missing median gross rent:{" "}
          {quality.missing_latest.median_gross_rent}. BPS 2024 matches: {quality.bps_match["2024"].matched_municipalities}{" "}
          towns, including {quality.bps_match["2024"].name_matches} documented name matches where MCD codes differ
          from TIGER GEOIDs. GEOID crosswalk rows for 2019 to 2024: {quality.geoid_crosswalk_2019_to_2024?.length ?? 0}.
          Simulator extreme-value checks passed: {validation.all_passed ? "yes" : "no"}.
        </p>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Reproduction commands</h3>
        <pre className="mt-3 overflow-auto rounded bg-navy p-4 text-sm text-paper">{`python -m pip install -e ".[dev]"
python -m scripts.run_pipeline
python -m pytest
python -m ruff check scripts tests
cd web-react && npm install && npm test && npm run build`}</pre>
      </section>
    </div>
  );
}
