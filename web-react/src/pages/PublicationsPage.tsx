import { dataUrl } from "../lib/data";

export default function PublicationsPage() {
  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">Publications and downloads</h2>
      <p className="max-w-3xl leading-7">
        This hub holds the current data products and the planned v5.0 writing package. Working-paper files will be
        added here after the empirical platform is locked. No placeholder paper is presented as if it were finished.
      </p>
      <section className="grid gap-4 md:grid-cols-3">
        <article className="rounded-2xl border border-mist bg-white p-5">
          <h3 className="font-serif text-xl text-navy">Executive brief</h3>
          <p className="mt-2 text-sm">v5.0 brief forthcoming. The live lab currently publishes the underlying estimates.</p>
        </article>
        <article className="rounded-2xl border border-mist bg-white p-5">
          <h3 className="font-serif text-xl text-navy">Main working paper</h3>
          <p className="mt-2 text-sm">v5.0 working paper forthcoming.</p>
        </article>
        <article className="rounded-2xl border border-mist bg-white p-5">
          <h3 className="font-serif text-xl text-navy">Technical appendix</h3>
          <p className="mt-2 text-sm">v5.0 appendix forthcoming. Methods are documented on the Methodology page.</p>
        </article>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5">
        <h3 className="font-serif text-xl text-navy">Downloadable datasets</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li><a className="text-brick underline" href={dataUrl("municipalities_acs2024.csv")}>ACS 2024 municipal CSV</a></li>
          <li><a className="text-brick underline" href={dataUrl("municipalities_acs2019.csv")}>ACS 2019 municipal CSV</a></li>
          <li><a className="text-brick underline" href={dataUrl("municipalities.json")}>Municipal JSON</a></li>
          <li><a className="text-brick underline" href={dataUrl("analysis.json")}>Analysis JSON</a></li>
          <li><a className="text-brick underline" href={dataUrl("data_quality_report.json")}>Data quality report</a></li>
          <li><a className="text-brick underline" href={dataUrl("ma_municipalities.geojson")}>351-municipality GeoJSON</a></li>
        </ul>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Verified bibliography</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li>U.S. Census Bureau. American Community Survey 5-Year Estimates, 2019 and 2024.</li>
          <li>U.S. Census Bureau. Building Permits Survey, annual place files, Northeast Region.</li>
          <li>U.S. Bureau of Labor Statistics. CPI-U, U.S. city average, all items, series CUUR0000SA0.</li>
          <li>Saiz, A. (2010). The geographic determinants of housing supply. Quarterly Journal of Economics, 125(3), 1253–1296.</li>
          <li>Albouy, D., Ehrlich, G., and Liu, Y. (2016). Housing demand, cost-of-living inequality, and the affordability crisis. NBER Working Paper 22816.</li>
        </ul>
      </section>
    </div>
  );
}
