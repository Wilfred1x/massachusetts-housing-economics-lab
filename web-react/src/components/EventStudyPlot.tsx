type EventRow = {
  year: number;
  coef: number;
  ci95_low: number;
  ci95_high: number;
  base?: boolean;
};

export function EventStudyPlot({
  rows,
  waldChi2,
  waldP,
  fStat,
  fP,
}: {
  rows: EventRow[];
  waldChi2: number;
  waldP: number;
  fStat: number;
  fP: number;
}) {
  const width = 640;
  const height = 320;
  const pad = { left: 58, right: 16, top: 18, bottom: 48 };
  const years = rows.map((row) => row.year);
  const minYear = Math.min(...years);
  const maxYear = Math.max(...years);
  const lows = rows.map((row) => row.ci95_low);
  const highs = rows.map((row) => row.ci95_high);
  const yMin = Math.min(-0.2, ...lows);
  const yMax = Math.max(0.2, ...highs);
  const x = (year: number) => pad.left + ((year - minYear) / (maxYear - minYear)) * (width - pad.left - pad.right);
  const y = (value: number) => pad.top + ((yMax - value) / (yMax - yMin)) * (height - pad.top - pad.bottom);
  const bandX = x(2023);
  const bandW = x(2025) - x(2023);

  return (
    <figure className="rounded-2xl border border-mist bg-white p-4">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Section 3A event-study coefficient plot" className="h-auto w-full">
        <rect x={bandX} y={pad.top} width={Math.max(bandW, 8)} height={height - pad.top - pad.bottom} fill="#f3e6c4" opacity="0.7" />
        <line x1={pad.left} x2={width - pad.right} y1={y(0)} y2={y(0)} stroke="#1b3348" strokeDasharray="4 4" />
        <line x1={x(2021)} x2={x(2021)} y1={pad.top} y2={height - pad.bottom} stroke="#8f3d2c" strokeDasharray="3 3" />
        <text x={x(2021) + 4} y={pad.top + 12} fontSize="10" fill="#8f3d2c">Jan 2021 enactment</text>
        <text x={bandX + 4} y={height - pad.bottom - 6} fontSize="10" fill="#6b5420">2023–2025 deadlines</text>
        {rows.map((row) => (
          <g key={row.year}>
            <line x1={x(row.year)} x2={x(row.year)} y1={y(row.ci95_low)} y2={y(row.ci95_high)} stroke="#1b3348" />
            <circle cx={x(row.year)} cy={y(row.coef)} r={row.base ? 5 : 3.5} fill={row.base ? "#2f5d50" : "#1b3348"} />
            <text x={x(row.year)} y={height - 28} fontSize="10" textAnchor="middle">{row.year}</text>
          </g>
        ))}
        <text x={width / 2} y={height - 8} fontSize="12" textAnchor="middle">Event Year</text>
        <text x={14} y={height / 2} fontSize="11" textAnchor="middle" transform={`rotate(-90 14 ${height / 2})`}>
          Coefficient on Section 3A × Year [asinh(5+ unit permits)]
        </text>
      </svg>
      <figcaption className="mt-2 text-sm leading-6">
        Point estimates and 95% confidence intervals. The 2020 base year is normalized to zero. The joint pre-trend test is
        Wald χ²({5}) = {waldChi2.toFixed(3)} (p={waldP.toFixed(3)}) and finite-sample F = {fStat.toFixed(3)} (p={fP.toFixed(3)}).
        The shaded window marks the staggered 2023–2025 compliance deadlines.
      </figcaption>
    </figure>
  );
}
