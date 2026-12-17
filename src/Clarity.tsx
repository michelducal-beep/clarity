import { useId, useState } from "react";
import "./clarity-ui.css";

const destinations = [
  ["Start", "M2 11L12 2L22 11M5 9V21H10V14H14V21H19V9"],
  ["Portfel", "M3 7H21V21H3ZM8 7V4H16V7M3 12H21M11 12V14H13V12"],
  ["Wydarzenia", "M1 12H6L10 3L14 21L18 10L20 12H23"],
  ["Symulator", "M8 3H16M10 3V10L3 21H21L14 10V3M7 15H17"],
  [
    "Clarity AI",
    "M9 19C0 18 0 4 12 4S25 18 15 19L9 22ZM8 11H9M11 11H12M14 11H15",
  ],
  ["Aktywa", "M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15L21 21"],
  ["Alerty", "M4 17H20L18 13V9a6 6 0 0 0-12 0V13ZM10 21H14"],
  ["Ustawienia", "M8 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0M4 21a8 7 0 0 1 16 0Z"],
];
export function Glyph({ index }: { index: number }) {
  return (
    <svg
      aria-hidden="true"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={destinations[index][1]} />
    </svg>
  );
}
export function Dock({
  active,
  open,
  disabled,
}: {
  active: number;
  open: (i: number) => void;
  disabled?: boolean;
}) {
  return (
    <nav className="cdock" aria-label="Nawigacja główna">
      {destinations.slice(0, 5).map(([title], i) => (
        <button
          disabled={disabled}
          key={title}
          aria-current={active === i ? "page" : undefined}
          onClick={() => open(i)}
        >
          <Glyph index={i} />
          {title}
        </button>
      ))}
    </nav>
  );
}
export function Horizon({
  title,
  caption,
}: {
  title: string;
  caption: string;
}) {
  return (
    <div className="horizon">
      <span>{caption}</span>
      <strong>{title}</strong>
    </div>
  );
}
export function Curve({
  data: all,
  mini = false,
}: {
  mini?: boolean;
  data: { at: string; value: number }[];
}) {
  const id = useId(),
    [cursor, set] = useState<number>();
  const [period, choose] = useState(0);
  const data = period
    ? all.filter(
        (x) =>
          Date.parse(x.at) >= Date.parse(all.at(-1)!.at) - 86400000 * period,
      )
    : all;
  if (all.length < 2)
    return <small>Wykres wymaga dwóch wycen tej samej wersji portfela.</small>;
  if (data.length < 2)
    return (
      <div>
        <small>W wybranym okresie brakuje drugiej wyceny.</small>
        <button onClick={() => choose(0)}>Pokaż całość</button>
      </div>
    );
  function inspect(e: React.PointerEvent<SVGSVGElement>) {
    const svg = e.currentTarget,
      matrix = svg.getScreenCTM();
    if (!matrix) return;
    const px = new DOMPoint(e.clientX, e.clientY).matrixTransform(
      matrix.inverse(),
    ).x;
    set(
      Math.round(Math.min(1, Math.max(0, (px - 2) / 316)) * (data.length - 1)),
    );
  }
  const values = data.map((d) => d.value),
    low = Math.min(...values),
    range = Math.max(...values) - low;
  const x = (i: number) => 2 + (i * 316) / (values.length - 1),
    y = (v: number) => (range ? 94 - ((v - low) / range) * 88 : 50);
  const i = Math.min(cursor ?? data.length - 1, data.length - 1);
  const path = data.map((p, j) => x(j) + "," + y(p.value)).join(" ");
  return (
    <div className={mini ? "curve" : "curve detailed"}>
      {!mini && (
        <select
          className="rangeChoice"
          aria-label="Zakres wykresu"
          value={period}
          onChange={(e) => {
            choose(+e.target.value);
            set(undefined);
          }}
        >
          {[0, 7, 30, 90, 365].map((n) => (
            <option key={n} value={n}>
              {n ? n + " dni" : "Całość"}
            </option>
          ))}
        </select>
      )}
      <svg
        viewBox={mini ? "0 0 320 104" : "0 0 374 122"}
        onPointerLeave={() => set(undefined)}
        onPointerDown={inspect}
        role="img"
        aria-label="Historia wartości w USD"
        onPointerMove={inspect}
      >
        <defs>
          <linearGradient id={id} x2="0" y2="1">
            <stop stopColor="#00e8ac" stopOpacity=".42" />
            <stop offset="1" stopColor="#00e8ac" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[10, 38, 66, 94].map((v) => (
          <path key={v} d={"M0 " + v + "h320"} stroke="#ffffff12" />
        ))}
        <polygon
          points={"2,104 " + path + " 318,104"}
          fill={"url(#" + id + ")"}
        />
        <polyline
          points={path}
          fill="none"
          stroke="#06eab1"
          strokeWidth="2.5"
        />
        {!mini && (
          <>
            {[0, 0.333, 0.667, 1].map((t) => (
              <text
                key={t}
                x="324"
                y={y(low + t * range) + 5}
                fill="#cedcea"
                fontSize="12"
              >
                {!range && t
                  ? ""
                  : new Intl.NumberFormat("en", {
                      notation: "compact",
                      maximumFractionDigits: 2,
                    }).format(low + t * range)}
              </text>
            ))}
            {[0, 0.5, 1].map((t) => (
              <text
                key={t}
                x={2 + t * 310}
                textAnchor={t === 0 ? "start" : t === 1 ? "end" : "middle"}
                y="119"
                fill="#cedcea"
                fontSize="12"
              >
                {new Date(
                  data[Math.floor(t * (data.length - 1))].at,
                ).toLocaleDateString("pl", { day: "numeric", month: "short" })}
              </text>
            ))}
          </>
        )}
        <circle cx={x(i)} cy={y(data[i].value)} r="3" fill="white" />
      </svg>
      <input
        type="range"
        min="0"
        max={data.length - 1}
        aria-label="Wybierz wycenę"
        value={i}
        onChange={(e) => set(+e.target.value)}
      />
      <output hidden={cursor === undefined}>
        {new Date(data[i].at).toLocaleString("pl")} ·{" "}
        {data[i].value.toLocaleString("en-US", {
          style: "currency",
          currency: "USD",
        })}
      </output>
    </div>
  );
}
export function Structure({
  weights,
  sectors,
}: {
  weights: Record<string, number>;
  sectors?: Record<string, number>;
}) {
  const [positions, toggle] = useState(false);
  const count = Object.values(weights).filter(w => w > 0).length;
  const classified =
    sectors && Object.keys(sectors).some((x) => x !== "unknown");
  const distribution = classified && !positions ? sectors : weights;
  const rows = Object.entries(distribution)
    .filter(([, w]) => w > 0)
    .sort((a, b) => b[1] - a[1]);
  if (!rows.length) return <small>Brak wag do prezentacji struktury.</small>;
  const slices =
    rows.length > 4
      ? [
          ...rows.slice(0, 3),
          ["Pozostałe", rows.slice(3).reduce((s, r) => s + r[1], 0)] as [
            string,
            number,
          ],
        ]
      : rows;
  const colors = ["#0787ff", "#26d4ed", "#55baff", "#789abf"];
  let offset = 0;
  return (
    <article className="mix">
      <button className="mixToggle" onClick={() => toggle(!positions)}>
        {classified && !positions
          ? "Ekspozycja sektorowa"
          : "Struktura portfela"}{" "}
        <span>›</span>
      </button>
      <div className="structure">
        <svg viewBox="0 0 120 120" aria-label="Wagi pozycji" role="img">
          {slices.map(([key, w], i) => {
            const start = offset;
            offset += 100 * w;
            return (
              <circle
                key={key}
                cx="60"
                cy="60"
                r="48"
                transform="rotate(-90 60 60)"
                fill="none"
                stroke={colors[i]}
                strokeWidth="19"
                pathLength="100"
                strokeDasharray={100 * w + " 100"}
                strokeDashoffset={-start}
              />
            );
          })}
          <text x="60" y="61" fill="white" textAnchor="middle" fontSize="24">
            {count}
          </text>
          <text x="60" y="76" fill="white" textAnchor="middle" fontSize="11">
            {count === 1 ? "aktywo" : "aktywów"}
          </text>
        </svg>
        <div>
          {slices.map(([name, w], i) => (
            <div key={name} className="row">
              <i style={{ background: colors[i] }} />
              {name === "unknown" ? "Brak klasyfikacji" : name}
              <b>{(100 * w).toFixed(1)}%</b>
            </div>
          ))}
        </div>
      </div>
      {positions && (
        <small>
          Udział w inwestycjach bez gotówki
          {!classified ? " · brak danych sektorowych" : ""}
        </small>
      )}
    </article>
  );
}
