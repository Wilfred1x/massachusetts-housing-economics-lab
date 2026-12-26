import { useEffect, useState } from "react";

const base = import.meta.env.BASE_URL;

type DocMeta = {
  pdf: string;
  docx: string;
  pages: number;
};

type PublicationsMeta = {
  documents: Record<string, DocMeta>;
};

const docs = [
  {
    key: "executive_research_brief",
    title: "Executive research brief",
    blurb: "Two-page brief with observed municipal statistics, HC3 estimates, and separately labeled hypothetical scenarios.",
  },
  {
    key: "main_working_paper",
    title: "Main working paper",
    blurb: "Academic working paper covering theory, data, OLS and panel results, limitations, and bibliography.",
  },
  {
    key: "technical_appendix",
    title: "Technical appendix",
    blurb: "Data dictionary, quality and MOE summary, diagnostics, derivations, sensitivity matrix, and reproduction commands.",
  },
] as const;

export default function PublicationsPage() {
  const [meta, setMeta] = useState<PublicationsMeta | null>(null);

  useEffect(() => {
    fetch(`${base}publications_meta.json`)
      .then((response) => response.json())
      .then((payload: PublicationsMeta) => setMeta(payload))
      .catch(() => setMeta(null));
  }, []);

  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">Publications and downloads</h2>
      <p className="max-w-3xl leading-7">
        The v7.0.0 suite is generated from the verified processed ACS, BPS, CPI-U, spatial, MBTA Communities, and measurement-error outputs.
        Observed Census statistics and hypothetical simulator results are labeled separately in every document.
      </p>
      <section className="grid gap-4 md:grid-cols-3">
        {docs.map((doc) => {
          const info = meta?.documents[doc.key];
          return (
            <article key={doc.key} className="rounded-2xl border border-mist bg-white p-5">
              <h3 className="font-serif text-xl text-navy">{doc.title}</h3>
              <p className="mt-2 text-sm leading-6">{doc.blurb}</p>
              <p className="mt-2 text-sm text-navy/80">
                {info ? `${info.pages} pages` : "Page count loading from the publication metadata."}
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                <a
                  className="rounded bg-navy px-3 py-2 text-sm text-paper"
                  href={`${base}downloads/${doc.key}.pdf`}
                  target="_blank"
                  rel="noreferrer"
                >
                  Open PDF
                </a>
                <a className="rounded border border-navy px-3 py-2 text-sm text-navy" href={`${base}downloads/${doc.key}.docx`}>
                  Download DOCX
                </a>
              </div>
            </article>
          );
        })}
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5">
        <h3 className="font-serif text-xl text-navy">Downloadable datasets</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li><a className="text-brick underline" href={`${base}data/municipalities_acs2024.csv`}>ACS 2024 municipal CSV</a></li>
          <li><a className="text-brick underline" href={`${base}data/municipalities_acs2019.csv`}>ACS 2019 municipal CSV</a></li>
          <li><a className="text-brick underline" href={`${base}data/municipalities.json`}>Municipal JSON</a></li>
          <li><a className="text-brick underline" href={`${base}data/analysis.json`}>Analysis JSON</a></li>
          <li><a className="text-brick underline" href={`${base}data/data_quality_report.json`}>Data quality report</a></li>
          <li><a className="text-brick underline" href={`${base}data/ma_municipalities.geojson`}>351-municipality GeoJSON</a></li>
        </ul>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <h3 className="font-serif text-xl text-navy">Verified bibliography</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5">
          <li>Albouy, David, Gabriel Ehrlich, and Yingyi Liu. 2016. “Housing Demand, Cost-of-Living Inequality, and the Affordability Crisis.” NBER Working Paper 22816.</li>
          <li>Glaeser, Edward L., and Joseph Gyourko. 2003. “The Impact of Building Restrictions on Housing Affordability.” Federal Reserve Bank of New York Economic Policy Review 9(2): 21–39.</li>
          <li>Glaeser, Edward L., Joseph Gyourko, and Raven Saks. 2005. “Why Is Manhattan So Expensive? Regulation and the Rise in Housing Prices.” Journal of Law and Economics 48(2): 331–370.</li>
          <li>Glaeser, Edward L., and Joseph Gyourko. 2018. “The Economic Implications of Housing Supply.” Journal of Economic Perspectives 32(1): 3–30.</li>
          <li>Molloy, Raven. 2020. “The Effect of Housing Supply Regulation on Housing Affordability: A Review.” Regional Science and Urban Economics 80: 103350.</li>
          <li>Saiz, Albert. 2010. “The Geographic Determinants of Housing Supply.” Quarterly Journal of Economics 125(3): 1253–1296.</li>
          <li>U.S. Bureau of Labor Statistics. CPI-U, U.S. city average, all items, series CUUR0000SA0.</li>
          <li>U.S. Census Bureau. American Community Survey 5-Year Estimates, 2019 and 2024.</li>
          <li>U.S. Census Bureau. Building Permits Survey annual place files, Northeast Region.</li>
        </ul>
      </section>
    </div>
  );
}
