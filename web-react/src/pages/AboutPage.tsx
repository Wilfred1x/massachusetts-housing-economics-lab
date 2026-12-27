export default function AboutPage() {
  return (
    <div className="space-y-6">
      <h2 className="font-serif text-3xl text-navy">About and changelog</h2>
      <section className="rounded-2xl border border-mist bg-white p-5 leading-7">
        <p>
          <strong>Wilfred Assolloh</strong>
          <br />
          Bunker Hill Community College
          <br />
          <a className="text-brick underline" href="mailto:wilfred.assolloh@bhcc.edu">
            wilfred.assolloh@bhcc.edu
          </a>
        </p>
        <p className="mt-4">
          AI-assisted tools were used during project development, including programming, debugging, statistical
          implementation, cross-checking numerical results, and document preparation.
        </p>
      </section>
      <section className="rounded-2xl border border-mist bg-white p-5">
        <h3 className="font-serif text-xl text-navy">Version history</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5 leading-7">
          <li>v1.0.0 — Core data pipeline, econometric engine, mathematical simulator, validation suite, and 8-route web application.</li>
          <li>v5.0.0 — Executive research brief, main working paper, technical appendix, and release metadata.</li>
          <li>v6.0.0 — Expanded municipal covariates, robustness and spatial models, Policy Lab uncertainty tools, and regenerated publications.</li>
          <li>v7.0.0 — MBTA Communities permit study, Conley spatial inference, ACS measurement-error analysis, and reframed publications.</li>
          <li>v7.0.1 — Corrected pre-trend statistic labels, aligned Conley inference across specifications, and clarified SIMEX income measures.</li>
          <li>v7.0.2 — Updated the public contact email.</li>
        </ul>
      </section>
    </div>
  );
}
