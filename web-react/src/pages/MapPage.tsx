import { useEffect, useMemo, useState } from "react";
import { GeoJSON, MapContainer, TileLayer, useMap } from "react-leaflet";
import type { Layer, PathOptions } from "leaflet";
import L from "leaflet";
import { loadGeojson } from "../lib/data";
import { money, num, pct } from "../lib/format";
import type { LabBundle, Municipality } from "../lib/types";

const INDICATORS = [
  ["median_gross_rent", "Median gross rent"],
  ["rent_to_income_renter", "Rent-to-income"],
  ["rent_burden_30_rate", "Rent burden ≥30%"],
  ["permits_per_1k_units_2024", "2024 permits per 1,000 units"],
  ["rental_vacancy_rate", "Rental vacancy"],
  ["population", "Population"],
  ["median_gross_rent_cv", "ACS rent CV"],
  ["real_rent_growth", "Real rent growth"],
  ["population_density", "Population density"],
  ["distance_to_boston_miles", "Distance to Boston"],
  ["lisa_cluster", "Local Moran's I cluster"],
] as const;

type Indicator = (typeof INDICATORS)[number][0];

const STOPS = ["#2f5d50", "#7aa37a", "#e0c36a", "#d07a3a", "#8f3d2c"];

function formatLayerValue(indicator: Indicator, value: number): string {
  if (indicator === "median_gross_rent") return money(value);
  if (indicator === "rent_to_income_renter" || indicator === "rent_burden_30_rate" || indicator === "rental_vacancy_rate" || indicator === "real_rent_growth" || indicator === "median_gross_rent_cv") {
    return pct(value);
  }
  if (indicator === "population_density") return `${num(value, 0)} /sq mi`;
  if (indicator === "distance_to_boston_miles") return `${num(value, 1)} mi`;
  return num(value, 1);
}

function quintileLabels(values: number[], breaks: number[], indicator: Indicator): string[] {
  if (!values.length || breaks.length < 4) return STOPS.map(() => "No numeric values");
  const min = Math.min(...values);
  const max = Math.max(...values);
  const edges = [min, ...breaks, max];
  return STOPS.map((_, i) => `${formatLayerValue(indicator, edges[i])} – ${formatLayerValue(indicator, edges[i + 1])}`);
}

function quantileBreaks(values: number[]): number[] {
  if (!values.length) return [];
  const sorted = [...values].sort((a, b) => a - b);
  return [0.2, 0.4, 0.6, 0.8].map((q) => sorted[Math.min(sorted.length - 1, Math.floor(q * (sorted.length - 1)))]);
}

function colorScale(value: number | null, breaks: number[]): string {
  if (value === null || Number.isNaN(value) || breaks.length === 0) return "#cfc6b8";
  const idx = breaks.findIndex((cut) => value <= cut);
  return STOPS[idx === -1 ? STOPS.length - 1 : idx];
}

function FitBounds({ geo }: { geo: { features: unknown[] } }) {
  const map = useMap();
  useEffect(() => {
    const layer = L.geoJSON(geo as never);
    const bounds = layer.getBounds();
    if (bounds.isValid()) map.fitBounds(bounds, { padding: [12, 12] });
  }, [geo, map]);
  return null;
}

export default function MapPage({ lab }: { lab: LabBundle }) {
  const [geo, setGeo] = useState<Awaited<ReturnType<typeof loadGeojson>> | null>(null);
  const [indicator, setIndicator] = useState<Indicator>("median_gross_rent");
  const [selected, setSelected] = useState<string>("2502507000");
  const [compare, setCompare] = useState<string>("2501735215");
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<Indicator>("median_gross_rent");

  useEffect(() => {
    loadGeojson().then(setGeo).catch(() => setGeo(null));
  }, []);

  const byId = useMemo(() => {
    const map = new Map<string, Municipality>();
    for (const row of lab.municipalities) map.set(String(row.geoid).padStart(10, "0"), row);
    return map;
  }, [lab]);

  const values = lab.municipalities
    .map((row) => row[indicator])
    .filter((v): v is number => typeof v === "number");
  const breaks = quantileBreaks(values.length ? values : [0, 1]);
  const legendLabels = quintileLabels(values, breaks, indicator);

  const selectedTown = byId.get(selected);
  const compareTown = byId.get(compare);

  const tableRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return [...lab.municipalities]
      .filter((row) => !q || row.name.toLowerCase().includes(q) || row.county_name.toLowerCase().includes(q))
      .sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (typeof av !== "number") return 1;
        if (typeof bv !== "number") return -1;
        return bv - av;
      });
  }, [lab, query, sortKey]);

  function exportCsv() {
    const header = ["geoid", "name", "county_name", "median_gross_rent", "rent_to_income_renter", "rent_burden_30_rate"];
    const lines = [header.join(",")].concat(
      tableRows.map((row) => header.map((key) => JSON.stringify(row[key] ?? "")).join(",")),
    );
    const blob = new Blob([lines.join("\n")], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "ma_municipalities_filtered.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <h2 className="font-serif text-3xl text-navy">Map and municipal explorer</h2>
          <p className="mt-2 max-w-3xl text-sm leading-6">
            Choropleth values are ACS 2020–2024 or Census BPS observations. Gray towns have a missing value for the
            selected indicator. Click a town to open its detail card.
          </p>
        </div>
        <label className="text-sm">
          Indicator
          <select
            className="mt-1 block rounded border border-mist bg-white px-3 py-2"
            value={indicator}
            onChange={(e) => setIndicator(e.target.value as Indicator)}
          >
            {INDICATORS.map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <SpatialCards lab={lab} />
      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <div>
        <div className="h-[520px] overflow-hidden rounded-2xl border border-mist bg-white">
          {geo ? (
            <MapContainer center={[42.25, -71.8]} zoom={8} scrollWheelZoom className="h-full w-full">
              <FitBounds geo={geo} />
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />
              <GeoJSON
                key={indicator}
                data={geo as never}
                style={(feature) => {
                  const geoid = String(feature?.properties?.geoid ?? "");
                  const row = byId.get(geoid);
                  const value = row ? row[indicator] : null;
                  const lisaColors: Record<string, string> = {
                    "High-High": "#8f3d2c",
                    "Low-Low": "#2f5d50",
                    "High-Low": "#d07a3a",
                    "Low-High": "#7aa37a",
                    "Not Significant": "#cfc6b8",
                  };
                  const options: PathOptions = {
                    color: "#1b3348",
                    weight: 0.6,
                    fillOpacity: 0.82,
                    fillColor:
                      indicator === "lisa_cluster"
                        ? lisaColors[String(value ?? "")] ?? "#cfc6b8"
                        : colorScale(typeof value === "number" ? value : null, breaks),
                  };
                  return options;
                }}
                onEachFeature={(feature, layer: Layer) => {
                  const geoid = String(feature.properties?.geoid ?? "");
                  const row = byId.get(geoid);
                  layer.on("click", () => setSelected(geoid));
                  layer.bindTooltip(
                    `${row?.name ?? feature.properties?.name}: ${
                      row && typeof row[indicator] === "number" ? String(row[indicator]) : "Missing"
                    }`,
                  );
                }}
              />
            </MapContainer>
          ) : (
            <div className="p-6">Loading municipal boundaries…</div>
          )}
        </div>
        <div className="mt-2 flex flex-wrap gap-3 text-xs text-navy">
          <span className="inline-flex items-center gap-1"><i className="inline-block h-3 w-3 rounded-sm" style={{ background: "#cfc6b8" }} /> Missing</span>
          {STOPS.map((color, i) => (
            <span key={color} className="inline-flex items-center gap-1">
              <i className="inline-block h-3 w-3 rounded-sm" style={{ background: color }} />
              {legendLabels[i]}
            </span>
          ))}
        </div>
        </div>

        <aside className="space-y-4">
          <TownCard title="Selected municipality" town={selectedTown} />
          <label className="block text-sm">
            Compare with
            <select
              className="mt-1 w-full rounded border border-mist bg-white px-3 py-2"
              value={compare}
              onChange={(e) => setCompare(e.target.value)}
            >
              {lab.municipalities
                .slice()
                .sort((a, b) => a.name.localeCompare(b.name))
                .map((row) => (
                  <option key={row.geoid} value={String(row.geoid).padStart(10, "0")}>
                    {row.name}
                  </option>
                ))}
            </select>
          </label>
          <TownCard title="Comparison municipality" town={compareTown} />
        </aside>
      </div>

      <section className="rounded-2xl border border-mist bg-white p-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <h3 className="font-serif text-2xl text-navy">351-town table</h3>
          <div className="flex flex-wrap gap-2">
            <input
              className="rounded border border-mist px-3 py-2"
              placeholder="Search town or county"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <select
              className="rounded border border-mist px-3 py-2"
              value={sortKey}
              onChange={(e) => setSortKey(e.target.value as Indicator)}
            >
              {INDICATORS.map(([key, label]) => (
                <option key={key} value={key}>
                  Sort by {label}
                </option>
              ))}
            </select>
            <button className="rounded bg-navy px-3 py-2 text-paper" onClick={exportCsv} type="button">
              Export CSV
            </button>
          </div>
        </div>
        <div className="mt-4 max-h-[420px] overflow-auto">
          <table className="min-w-full text-left text-sm">
            <thead className="sticky top-0 bg-paper">
              <tr>
                <th className="px-2 py-2">Municipality</th>
                <th className="px-2 py-2">County</th>
                <th className="px-2 py-2">Rent</th>
                <th className="px-2 py-2">Rent/income</th>
                <th className="px-2 py-2">Burden ≥30%</th>
                <th className="px-2 py-2">Vacancy</th>
              </tr>
            </thead>
            <tbody>
              {tableRows.length === 0 ? (
                <tr>
                  <td className="px-2 py-4" colSpan={6}>
                    No municipalities match that search.
                  </td>
                </tr>
              ) : null}
              {tableRows.map((row) => (
                <tr
                  key={row.geoid}
                  className="cursor-pointer border-t border-mist hover:bg-paper"
                  onClick={() => setSelected(String(row.geoid).padStart(10, "0"))}
                >
                  <td className="px-2 py-2">{row.name}</td>
                  <td className="px-2 py-2">{row.county_name}</td>
                  <td className="px-2 py-2">{money(row.median_gross_rent)}</td>
                  <td className="px-2 py-2">{pct(row.rent_to_income_renter)}</td>
                  <td className="px-2 py-2">{pct(row.rent_burden_30_rate)}</td>
                  <td className="px-2 py-2">{pct(row.rental_vacancy_rate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function SpatialCards({ lab }: { lab: LabBundle }) {
  const spatial = lab.analysis.spatial as {
    moran_ln_rent?: { I: number; p_value_permutation: number };
    moran_ols_residuals?: { I: number; p_value_permutation: number };
    sar?: { rho: number; aic: number };
    sem?: { lambda: number; aic: number };
  } | undefined;
  if (!spatial) return null;
  return (
    <section className="grid gap-3 md:grid-cols-4">
      <article className="rounded-xl border border-mist bg-white p-4">
        <p className="text-xs uppercase text-navy/70">Global Moran I, ln(rent)</p>
        <p className="font-serif text-2xl text-navy">{spatial.moran_ln_rent?.I.toFixed(3)}</p>
        <p className="text-sm">Permutation p={spatial.moran_ln_rent?.p_value_permutation}</p>
      </article>
      <article className="rounded-xl border border-mist bg-white p-4">
        <p className="text-xs uppercase text-navy/70">Moran I, OLS residuals</p>
        <p className="font-serif text-2xl text-navy">{spatial.moran_ols_residuals?.I.toFixed(3)}</p>
        <p className="text-sm">HC3 SEs do not remove this spatial pattern.</p>
      </article>
      <article className="rounded-xl border border-mist bg-white p-4">
        <p className="text-xs uppercase text-navy/70">SAR rho</p>
        <p className="font-serif text-2xl text-navy">{spatial.sar?.rho.toFixed(3)}</p>
        <p className="text-sm">AIC {spatial.sar?.aic.toFixed(1)}</p>
      </article>
      <article className="rounded-xl border border-mist bg-white p-4">
        <p className="text-xs uppercase text-navy/70">SEM lambda</p>
        <p className="font-serif text-2xl text-navy">{spatial.sem?.lambda.toFixed(3)}</p>
        <p className="text-sm">AIC {spatial.sem?.aic.toFixed(1)}</p>
      </article>
    </section>
  );
}

function TownCard({ title, town }: { title: string; town?: Municipality }) {
  if (!town) return <div className="rounded-xl border border-mist bg-white p-4">Select a municipality.</div>;
  return (
    <article className="rounded-xl border border-mist bg-white p-4 shadow-card">
      <p className="text-xs uppercase tracking-wide text-navy/70">{title}</p>
      <h3 className="font-serif text-2xl text-navy">{town.name}</h3>
      <p className="text-sm text-ink/70">
        {town.county_name} · GEOID {String(town.geoid).padStart(10, "0")}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div>
          <dt>Median rent</dt>
          <dd className="font-semibold">
            {money(town.median_gross_rent)} ± {money(town.median_gross_rent_moe)}
          </dd>
        </div>
        <div>
          <dt>Median income</dt>
          <dd className="font-semibold">{money(town.median_hh_income)}</dd>
        </div>
        <div>
          <dt>Rent-to-income</dt>
          <dd className="font-semibold">{pct(town.rent_to_income_renter)}</dd>
        </div>
        <div>
          <dt>Rent burden ≥30%</dt>
          <dd className="font-semibold">{pct(town.rent_burden_30_rate)}</dd>
        </div>
        <div>
          <dt>2019 ACS rent</dt>
          <dd className="font-semibold">{money(town.median_gross_rent_earlier)}</dd>
        </div>
        <div>
          <dt>Real rent change</dt>
          <dd className="font-semibold">{pct(town.real_rent_growth)}</dd>
        </div>
        <div>
          <dt>2024 permits</dt>
          <dd className="font-semibold">{num(town.bps_2024_units_total_imputed)}</dd>
        </div>
        <div>
          <dt>Population</dt>
          <dd className="font-semibold">{num(town.population)}</dd>
        </div>
      </dl>
      <p className="mt-3 text-xs text-ink/60">
        ACS figures are 2020–2024 5-year estimates. MOEs are Census 90% margins of error. Reliability:{" "}
        {town.median_gross_rent_reliability ?? "n/a"}.
      </p>
    </article>
  );
}
