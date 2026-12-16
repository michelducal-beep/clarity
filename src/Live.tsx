import {Info,Bar,liveKeys} from "./Explain";
import { Action, Mark, Story, Bars, Pairs, identity, media } from "./Identity";
import { ImpactPanel } from "./ImpactPanel";
import {
  Chat,
  Breakdown,
  MiniHistory,
  ReactionRange,
  Comparison,
  FutureLab,
  Quarter,
  type Summary,
  type Replay,
  type Turn,
} from "./Insights";
import { Dock, Glyph, Horizon, Curve, Structure } from "./Clarity";
import { Factory } from "./Factory";
import { useEffect, useRef, useState } from "react";
import {
  api,
  connect,
  privateUrl,
  localServer,
  token,
  connectPush,
} from "./services.js";
import { Fork } from "./Stories";
import "./live.css";

type Listing = {
  id: string;
  ticker: string;
  name: string;
  exchange: string;
  currency: string;
};
type Quote = {
  asset_id: string;
  status: string;
  price_usd: number | null;
  market: string;
  source: string;
  observed_at: string;
  fx_at?: string;
  error?: string;
};
type Holding = {
  name?: string;
  ticker?: string;
  asset_id: string;
  quantity: number;
  cost_usd: number;
  average_cost_usd: number;
  value_usd: number | null;
  unrealized_usd: number | null;
};
export type Book = {
  revision: string;
  as_of: string;
  total_usd: number | null;
  cash_usd: number;
  dividends_usd: number;
  fees_usd: number;
  net_flows_usd: number;
  realized_usd: number;
  unrealized_usd: number | null;
  status: string;
  twr: number | null;
  mwr: number | null;
  holdings: Holding[];
  quotes: Record<string, Quote>;
  weights: Record<string, number>;
  nav: { at: string; value: number }[];
  trades: {
    uid: string;
    parent_id?: string;
    cost_percent?: string;
    broker_ref?: string;
    asset_id: string;
    at: string;
    kind: string;
    quantity: string;
    price?: string;
    currency: string;
    fee: string;
    fx_usd: string;
  }[];
};
type Metric = {
  exposures?: Record<string, Record<string, number>>;
  fear: { score: number | null; components: Record<string, number | null> };
  factor_risk: number[];
  half_volatility: number[];
  stress_correlations: (number | null)[][] | null;
  volatility: number;
  diversification_score: number | null;
  stress_score: number | null;
  drawdown: number;
  capital_hhi: number;
  regime: {
    latest: { trend: string; volatility: string; reference: number } | null;
  };
  concentration: Record<
    string,
    {
      coverage: number;
      largest: string | null;
      weight: number | null;
      test_outside: string | null;
    }
  >;
  var_95: number;
  es: number;
  sharpe_zero: number | null;
  sortino_zero: number | null;
  sentiment_proxy: number | null;
  effective_holdings: number;
  contributions: number[] | null;
  correlation: (number | null)[][];
};
export type Report = {
  amount_usd?: number;
  funding?: string;
  replay?: Replay;
  pressure?: {
    status: string;
    score: number | null;
    equal: number | null;
    coverage: number;
    components: {
      price: number | null;
      news: number | null;
      macro: number | null;
    };
    news: { count: number; sources: number };
    history: { day: string; value: number }[];
  };
  screen?: {
    status: string;
    tested: number;
    targets: Record<string, string>;
    items: {
      asset: string;
      delta: number;
      daily_vol_delta: number;
      gaps: string[];
    }[];
  };
  status: string;
  as_of: string;
  observations: number;
  assets: string[];
  metrics?: Metric;
  charts: {
    index: number[];
    dates: string[];
    stress: (number | null)[];
    sentiment: (number | null)[];
  };
  sources: Record<
    string,
    {
      source: string;
      symbol: string;
      last: string;
      stale: boolean;
      median_turnover_usd: number | null;
    }
  >;
  individual: Record<
    string,
    {
      recent_index?: number[];
      volatility: number;
      drawdown: number;
      stress_score: number | null;
    }
  >;
  after?: { metrics: Metric };
  sensitivity?: { leader: string; shift: number; metrics: Metric };
  proposed?: Record<string, number>;
};
export type Item = {
  evidence?:Record<string,{evidence?:string;depth?:number}>;
  importance?: number | null;
  category: string;
  id: string;
  title: string;
  published: string;
  source: string;
  exposure: number | null;
  direct: number | null;
  indirect: number | null;
  url?: string;
  scenarios: string[];
  stale: boolean;
  symbols: string[];
};
type Alert = { uid: string; read: boolean; title: string; importance: number };
type Rules = {
  enabled: boolean;
  minimum: number;
  quiet_from: number;
  quiet_until: number;
  daily_limit: number;
};
type Profile = {
  status: string;
  observed_at: string;
  source: string;
  metrics: Record<string, { value: number; unit: string }>;
};
export type Detail = {
  extraction?: { evidence: string; event_type: string };
  cached?: boolean;
  local_summary?: string;
  status: string;
  analysis?: {
    summary: string;
    mechanisms: string[];
    scenarios: { title: string; conditions: string }[];
    missing_data: string[];
  };
  context: {
    observed_reactions?: {
      asset: string;
      benchmark: string;
      horizon: number;
      count: number;
      median: number | null;
    }[];
    historical_data: Record<
      string,
      Record<
        string,
        {
          count: number;
          benchmark: string;
          median?: number;
          path_count?: number;
          excess_path?: { median: number[]; band_10_90: number[][] };
        }
      >
    >;
  };
};

const date = (s: string) => (s ? new Date(s).toLocaleString("pl") : "—");
const money = (n: number | null) =>
  n == null
    ? "—"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: n !== 0 && Math.abs(n) < 1 ? 10 : 2,
      }).format(n);
const pct = (n: number | null | undefined) =>
  n == null ? "—" : (n * 100).toFixed(2) + "%";
const score = (n: number | null) => (n == null ? "—" : n.toFixed(1));
const labels: Record<string, string> = {
  inactive: "Instrument nieaktywny",
  listing_changed: "Zmiana symbolu, odśwież cenę",
  invalid: "Nieobsługiwany instrument lub waluta historii",
  out_of_order: "Odrzucono starsze notowanie",
  success: "Dane dostępne",
  partial: "Niepełne dane",
  partial_data: "Dane częściowe",
  stale: "Nieaktualne",
  stale_data: "Archiwum",
  no_matches: "Brak wyników",
  missing: "Brak ceny",
  rate_limited: "Limit zapytań",
  invalid_response: "Błędna odpowiedź",
  provider_unavailable: "Dostawca niedostępny",
  insufficient_evidence: "Za mało danych",
  open: "Sesja otwarta",
  closed: "Rynek zamknięty",
  continuous: "Rynek 24/7",
  unknown: "Stan sesji nieznany",
  unverified_interpretation: "Interpretacja AI do weryfikacji",
  buy: "Kupno",
  sell: "Sprzedaż",
  withdraw: "Wypłata",
  deposit: "Wpłata",
  dividend: "Dywidenda",
  spinoff: "Wydzielenie spółki",
  exchange: "Pełna wymiana akcji",
  split: "Split / scalenie",
};
function QuoteLine({ q }: { q?: Quote }) {
  if (!q) return <small>Brak notowania</small>;
  return (
    <p className={q.status === "success" ? "muted" : "warn"}>
      {money(q.price_usd)} · {labels[q.status]} {q.error && labels[q.error]}
      <br />
      {q.source} · {date(q.observed_at)} · {labels[q.market]}
      {q.fx_at && " · FX " + date(q.fx_at)}
    </p>
  );
}
function Line({ values, dates }: { values: number[]; dates: string[] }) {
  if (values.length < 2) return <small>Wykres wymaga dwóch obserwacji.</small>;
  const lo = Math.min(...values),
    hi = Math.max(...values);
  return (
    <>
      <svg
        role="img"
        aria-label={"Minimum " + lo + " maksimum " + hi}
        viewBox="0 0 310 96"
      >
        <polyline
          fill="none"
          stroke="#77baff"
          strokeWidth="2"
          points={values
            .map((v, i) =>
              [
                (i * 308) / (values.length - 1) + 1,
                90 - (84 * (v - lo)) / (hi - lo || 1),
              ].join(","),
            )
            .join(" ")}
        />
      </svg>
      <div className="row">
        <small>{dates[0].slice(0, 10)}</small>
        <small>{dates.at(-1)?.slice(0, 10)}</small>
      </div>
    </>
  );
}
type Comparison = {
  status: string;
  benchmark: string;
  beta: number | null;
  correlation: number | null;
  excess_fraction: number | null;
  observations: number;
  dates: string[];
  portfolio_index: number[];
  benchmark_index: number[];
};
function Reference({
  asset,
  run,
}: {
  asset?: string;
  run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const [result, set] = useState<Comparison>();
  return (
    <details>
      <summary>Porównanie z rynkiem</summary>
      <small>
        Wspólne daty w USD · stałe wagi bez gotówki i przepływów. Pobranie
        historii zużywa limit.
      </small>
      <div className="row">
        {["SPY", "BTC", "ETH"].map((k) => (
          <button
            type="button"
            key={k}
            onClick={() =>
              run(async () => {
                set(undefined);
                set(
                  await api(
                    "live/benchmark?benchmark=" +
                      k +
                      (asset ? "&asset_id=" + encodeURIComponent(asset) : ""),
                  ),
                );
              })
            }
          >
            Porównaj z {k}
          </button>
        ))}
      </div>
      {result && (
        <>
          <b>
            {result.benchmark} · {labels[result.status] || "Brak porównania"}
          </b>
          {result.observations > 0 && (
            <>
              <p>
                Beta {result.beta?.toFixed(2) ?? "—"} · korelacja{" "}
                {result.correlation?.toFixed(2) ?? "—"} · różnica zwrotów{" "}
                {pct(result.excess_fraction)}
              </p>
              <small>
                {asset || "Portfel"} · {result.observations} zwrotów · baza 100
              </small>
              <Line values={result.portfolio_index} dates={result.dates} />
              <small>{result.benchmark} · baza 100 · osobna skala</small>
              <Line values={result.benchmark_index} dates={result.dates} />
            </>
          )}
        </>
      )}
    </details>
  );
}
type Macro = {
  status: string;
  coverage: number;
  curve_10y_2y_pp?: number;
  cpi_yoy_fraction?: number;
  series: Record<
    string,
    { status: string; observed?: string; value?: number; unit?: string }
  >;
};

function Gauge({
  value,
  metrics,
}: {
  value: number | null;
  metrics?: Summary["metrics"];
}) {
  return (
    <article>
      <b>Clarity Diversification Score <Info id="live" value={score(value)}/></b>
      <div className={metrics ? "factorGauge" : ""}>
        <svg
          viewBox="0 0 220 119"
          className="meter"
          role="img"
          aria-label={"Dywersyfikacja " + score(value)}
        >
          {["#1b334d", "#06dfaa"].map((c, i) => (
            <path
              key={c}
              d="M18 105 A92 92 0 0 1 202 105"
              fill="none"
              stroke={c}
              strokeWidth="17"
              pathLength="100"
              strokeDasharray={i ? (value ?? 0) + " 100" : undefined}
            />
          ))}
          <text x="110" y="95" textAnchor="middle" fill="white" fontSize="22">
            {score(value)} / 100
          </text>
        </svg>
        {metrics && (
          <div>
            <small>
              Efektywna liczba pozycji{" "}
              <b>
                {metrics.capital_hhi > 0
                  ? (1 / metrics.capital_hhi).toFixed(1)
                  : "—"}
              </b>
            </small>
            <small>
              Wahania roczne <b>{pct(metrics.volatility)}</b>
            </small>
            <small>
              Spadek od szczytu <b>{pct(metrics.drawdown)}</b>
            </small>
          </div>
        )}
      </div>
    </article>
  );
}
function Analytics({ report: r }: { report: Report }) {
  const m = r.metrics,
    after = r.after?.metrics;
  if (!m) return <p>{labels[r.status] || "Brak wspólnej historii USD"}</p>;
  const metrics: [string, (v: Metric) => string][] = [
    ["Zmienność roczna", (v) => pct(v.volatility)],
    ["VaR 95% · 1 okres", (v) => pct(v.var_95)],
    ["ES 95% · 1 okres", (v) => pct(v.es)],
    ["Sharpe · próg 0%", (v) => score(v.sharpe_zero)],
    ["Sortino · próg 0%", (v) => score(v.sortino_zero)],
    ["Dywersyfikacja / 100", (v) => score(v.diversification_score)],
    ["Koncentracja HHI", (v) => v.capital_hhi.toFixed(3)],
    ["Efektywne pozycje", (v) => score(v.effective_holdings)],
    ["Obsunięcie", (v) => pct(v.drawdown)],
    ["Stres cenowy / 100", (v) => score(v.stress_score)],
    ["Presja spadkowa / 100", (v) => score(v.fear.score)],
    ["Sentyment cenowy / 100", (v) => score(v.sentiment_proxy)],
  ];
  return (
    <>
      <h2>
        {labels[r.status]} · {r.as_of}
      </h2>
      <p>
        {r.observations} wspólnych zwrotów · historyczny indeks od 100 przy
        stałych wagach, bez przepływów
      </p>
      <Line values={r.charts.index} dates={r.charts.dates} />
      <small>Miary eksperymentalne. Ceny nie mierzą emocji inwestorów.</small>
      {r.pressure &&
        (r.pressure.status === "invalid_weights" ? (
          <p>Sprawdź wagi presji w konfiguracji.</p>
        ) : (
          <article>
            <h2>
              Presja w portfelu ·{" "}
              {r.pressure.score == null
                ? "brak pokrycia"
                : score(r.pressure.score) + " / 100"}
            </h2>
            <p>
              Pokrycie {pct(r.pressure.coverage)} · wariant równoważony{" "}
              {score(r.pressure.equal)}
            </p>
            <p>
              Ceny {score(r.pressure.components.price)} · wiadomości{" "}
              {score(r.pressure.components.news)} · makro USA{" "}
              {score(r.pressure.components.macro)}
            </p>
            <small>
              7 dni · {r.pressure.news.count} nagłówków z oceną, źródła{" "}
              {r.pressure.news.sources}. Minimum 5 nagłówków i 2 źródła. Makro
              wymaga dwóch serii z VIX, spreadu kredytowego i NFCI.
            </small>
            {r.pressure.history.length >= 2 && (
              <Line
                dates={r.pressure.history.map((x) => x.day)}
                values={r.pressure.history.map((x) => x.value)}
              />
            )}
            <small>
              Eksperymentalna skala 0–100. Wyżej oznacza silniejszą presję.
              Historia od rozpoczęcia pomiarów, przy porównywalnym zestawie
              źródeł. Bez ekstrapolacji na cały rynek.
            </small>
          </article>
        ))}
      <details>
        <summary>Skąd wynika presja spadkowa?</summary>
        <p>
          Każdy składnik ma 25% wagi. Wyższy wynik oznacza większą presję.
          Wymagane 81 zwrotów.
        </p>
        {Object.entries({
          downside: "Ryzyko spadków",
          breadth: "Waga tracących pozycji",
          momentum: "Słabość trendu",
          drawdown: "Głębokość obsunięcia",
        }).map(([k, label]) => (
          <p key={k}>
            {label} · {score(m.fear.components[k])}
          </p>
        ))}
      </details>
      {metrics.map(([k, f],i) => (
        <p className="row" key={k}>
          <Info id={liveKeys[i]} value={f(m)}>{k} ⓘ</Info>
          <b>
            {f(m)}
            {after && " → " + f(after)}
          </b>
        </p>
      ))}
      <details>
        <summary>Jak czytać dywersyfikację?</summary>
        <p>
          Im wyższy wynik, tym mniej kapitału przypada na silnie powiązane pary.
          Jedna pozycja daje 0. Dwie równe, nieskorelowane pozycje dają 50,
          jeżeli także w spadkach ich korelacja wynosi zero.
        </p>
        <p>
          Pełna próba ma wagę 70%, a dni spadku portfela 30%. Gdy brakuje 20
          takich dni lub korelacji, używamy dostępnej pełnej próby. Silna
          korelacja ujemna także obniża wynik. Oceniaj go wraz ze zmiennością i
          obsunięciem.
        </p>
      </details>
      <details>
        <summary>Koncentracja i warunki rynkowe</summary>
        {m.regime.latest ? (
          <p>
            Trend z 60 obserwacji ·{" "}
            {m.regime.latest.trend === "up"
              ? "wzrostowy"
              : m.regime.latest.trend === "down"
                ? "spadkowy"
                : "płaski"}
            . Zmienność ·{" "}
            {m.regime.latest.volatility === "high"
              ? "wysoka"
              : m.regime.latest.volatility === "low"
                ? "niska"
                : "typowa"}
            . Próba porównawcza · {m.regime.latest.reference} okien.
          </p>
        ) : (
          <small>Za mało danych o warunkach rynkowych.</small>
        )}
        {(["sector", "country", "currency", "kind"] as const).map(
          (field, i) => {
            const c = m.concentration[field];
            return (
              <p key={field}>
                {["Sektor", "Kraj", "Waluta notowania", "Klasa aktywów"][i]} ·{" "}
                {c.largest ?? "brak danych"} {pct(c.weight)}
                <small>
                  Pokrycie {pct(c.coverage)}{" "}
                  {c.test_outside &&
                    "· Ponad połowa kapitału w jednej grupie. Porównaj symulację poza tą grupą."}
                </small>
              </p>
            );
          },
        )}
      </details>
      {r.proposed && (
        <article>
          <h2>Ekspozycja po symulacji</h2>
          {Object.entries(r.proposed).map(([id, w]) => (
            <p key={id}>
              {id} · {pct(w)}
            </p>
          ))}
          <small>Wagi części zainwestowanej. Bez kosztów i podatków.</small>
        </article>
      )}
      <details>
        <summary>Historia stresu i sentymentu</summary>
        {(["stress", "sentiment"] as const).map((key) => {
          const values = r.charts[key].filter((v): v is number => v != null);
          return (
            <div key={key}>
              <h2>{key === "stress" ? "Stres" : "Sentyment"} · 0–100</h2>
              <Line
                values={values}
                dates={r.charts.dates.slice(-values.length)}
              />
            </div>
          );
        })}
        <small>
          Rangi na podstawie cen. Skala wykresów dopasowana do próby.
        </small>
      </details>
      <details>
        <summary>Instrumenty i źródła historii</summary>
        {Object.entries(r.sources).map(([id, v]) => (
          <p key={id}>
            {id} · {v.source} · {v.symbol} · {v.last} {v.stale && "· Archiwum"}
            <small>
              Zmienność {pct(r.individual[id].volatility)} · obsunięcie{" "}
              {pct(r.individual[id].drawdown)} · stres{" "}
              {score(r.individual[id].stress_score)} · mediana dziennego obrotu
              z 20 sesji {money(v.median_turnover_usd)}
            </small>
          </p>
        ))}
        <small>Daty wspólne, godziny zamknięcia mogą się różnić.</small>
      </details>
      <details>
        <summary>Stabilność i czynniki statystyczne</summary>
        <p>
          Zmienność roczna w kolejnych połowach próby ·{" "}
          {m.half_volatility.map((x) => pct(x)).join(" → ")}
        </p>
        <p>
          Udział w wariancji według składowych PCA ·{" "}
          {m.factor_risk.map((x) => pct(x)).join(" · ") || "brak"}
        </p>
        <p>Korelacje w dolnych 10% zwrotów portfela · {r.assets.join(" / ")}</p>
        {m.stress_correlations?.map((row, i) => (
          <p key={i}>
            {r.assets[i]} · {row.map((x) => x?.toFixed(2) ?? "—").join(" / ")}
          </p>
        )) ?? "Potrzeba 20 obserwacji stresowych."}
      </details>
      {r.screen?.status === "success" && (
        <details>
          <summary>
            Alternatywne ekspozycje · {r.screen.tested} porównań
          </summary>
          <p>
            Dominujące ekspozycje powyżej 50% ·{" "}
            {Object.values(r.screen.targets).join(", ") || "brak"}
          </p>
          <p>
            Przesunięcie 5% proporcjonalnie z portfela. Tylko lokalne historie
            ze wspólnymi datami. Wzrost punktacji nie gwarantuje zysku.
          </p>
          {r.screen.items.map((x) => (
            <p key={x.asset}>
              {x.asset} · +{x.delta.toFixed(2)} pkt · zmiana dziennej zmienności{" "}
              {pct(x.daily_vol_delta)}
            </p>
          ))}
          {!r.screen.items.length && (
            <p>Brak potwierdzonej poprawy w dostępnej próbie.</p>
          )}
        </details>
      )}
      {r.sensitivity && (
        <article>
          <h2>Test koncentracji</h2>
          Co gdyby przenieść {pct(r.sensitivity.shift)} portfela z{" "}
          {r.sensitivity.leader} po równo na pozostałe pozycje?
          <p>
            Zmienność {pct(m.volatility)} →{" "}
            {pct(r.sensitivity.metrics.volatility)}
          </p>
          <p>
            Dywersyfikacja {score(m.diversification_score)} →{" "}
            {score(r.sensitivity.metrics.diversification_score)}
          </p>
          <small>
            Wynik historyczny bez kosztów i podatków. To test wrażliwości.
          </small>
        </article>
      )}
      <details>
        <summary>Wkład do zmienności i korelacje</summary>
        {r.assets.map((k, i) => (
          <div key={k}>
            <b>
              {k} · {pct(m.contributions?.[i])}
            </b>
            {r.assets.map(
              (j, l) =>
                i !== l && (
                  <p key={j}>
                    {j} · {m.correlation[i][l]?.toFixed(3) ?? "—"}
                  </p>
                ),
            )}
          </div>
        ))}
      </details>
    </>
  );
}
const tabs = [
  "Portfel",
  "Aktywa",
  "Analiza portfela",
  "Wpływ",
  "Alerty",
  "Clarity",
  "Symulator",
  "Clarity AI",
  "Ustawienia",
  "Optymalizacja",
  "Scenariusze",
  "Future Lab",
];
const dock = [5, 0, 3, 6, 7];
export function Live({
  version,
  expired,
}: {
  version: React.ReactNode;
  expired: boolean;
}) {
  const [searchOpen, searching] = useState(false);
  const [mode, analysis] = useState(0);
  const [simulation, simulate] = useState<Report>();
  const [offset, page] = useState(0);
  const [online, setOnline] = useState(navigator.onLine);
  const [connected, setConnected] = useState(false);
  const [book, setBook] = useState<Book>(),
    [tab, go] = useState(5),
    [busy, wait] = useState(false),
    [message, say] = useState("");
  const [results, list] = useState<Listing[]>([]),
    [selected, choose] = useState(""),
    [quote, price] = useState<Quote>(),
    [op, kind] = useState("buy");
  const [stress, inspect] = useState<{
    status: string;
    source?: string;
    last_date?: string;
    observations?: number;
    price_stress?: { score: number | null };
    historical_reactions?: Record<
      string,
      { count: number; median_pct?: number }
    >;
  }>();
  const [profile, show] = useState<Profile>(),
    [report, display] = useState<Report>(),
    [news, feed] = useState<Item[]>([]),
    [rules, change] = useState<Rules>(),
    [alerts, inbox] = useState<Alert[]>([]);
  type Usage = {
    cost?: { status: string; month?: string; reserved_month?: string };
    day: { calls: number };
    month: {
      calls: number;
      input_tokens: number;
      output_tokens: number;
      metered_responses: number;
    };
    limits: { DAY: number | null; MONTH: number | null; invalid?: boolean };
  };
  const [usage, showUsage] = useState<Record<string, Usage>>({});
  const [macro, showMacro] = useState<Macro>();
  const [detail, describe] = useState<{ id: string; data: Detail }>();
  const pending = useRef<
    { signature: string; uid: string; at: string } | undefined
  >(undefined);
  const [reference, setReference] = useState("");
  const [currency, fx] = useState("USD");
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    say("");
    try {
      await fn();
    } catch (e) {
      say(
        e instanceof Error && e.name === "Error"
          ? e.message
          : "Brak połączenia z prywatnym API. Ostatnie dane mogą być nieaktualne.",
      );
    } finally {
      wait(false);
    }
  }
  const loopback = ["127.0.0.1", "localhost"].includes(location.hostname);
  const [host, setHost] = useState("");
  const [info, setInfo] = useState<{ storage: string; providers: string[] }>();
  useEffect(() => {
    const disconnected = () => {
      setOnline(false);
      setConnected(false);
    };
    const reconnect = () => {
      setOnline(true);
      if (token || loopback) run(() => load());
    };
    window.addEventListener("online", reconnect);
    window.addEventListener("offline", disconnected);
    return () => {
      window.removeEventListener("online", reconnect);
      window.removeEventListener("offline", disconnected);
    };
  }, [busy, info]);
  async function load(refresh = false) {
    const b = await api(
      refresh ? "live/refresh" : "live/portfolio",
      refresh ? {} : undefined,
    );
    setBook(b);
    page(0);
    setConnected(true);
    if (!info) setInfo(await api("status"));
    display(undefined);
    simulate(undefined);
    feed([]);
    describe(undefined);
  }
  useEffect(() => {
    if (token || loopback) run(() => load());
  }, []);
  useEffect(() => {
    if (!book || busy) return;
    let disposed = false;
    const timer = setInterval(async () => {
      try {
        const next = await api("live/portfolio");
        if (disposed) return;
        setConnected(true);
        if (
          next.total_usd !== book.total_usd ||
          next.status !== book.status ||
          JSON.stringify(next.weights) !== JSON.stringify(book.weights) ||
          next.revision !== book.revision
        ) {
          if (next.revision !== book.revision) page(0);
          setBook(next);
          display(undefined);
          simulate(undefined);
          feed([]);
          describe(undefined);
        }
        if (
          quote?.status === "success" &&
          (Date.now() - Date.parse(quote.observed_at) >
            (quote.market === "closed"
              ? 96 * 3600000
              : quote.market === "continuous"
                ? 900000
                : 1800000) ||
            (quote.fx_at && Date.now() - Date.parse(quote.fx_at) > 3600000))
        )
          price({ ...quote, status: "stale" });
      } catch {
        if (!disposed) {
          setConnected(false);
          say("Brak łączności. Wycena wymaga ponownego sprawdzenia.");
          setBook({ ...book, status: "stale" });
          display(undefined);
          simulate(undefined);
          price(undefined);
        }
      }
    }, 60000);
    return () => {
      disposed = true;
      clearInterval(timer);
    };
  }, [book, busy, quote]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [cached, setCached] = useState<{ key: string; history: Summary }>();
  const key = book?.revision + JSON.stringify(book?.weights);
  const summary =
    book?.status !== "success"
      ? undefined
      : report?.status === "success" && !report.proposed
        ? report
        : cached?.key === key
          ? cached.history
          : undefined;
  useEffect(() => {
    setTurns([]);
  }, [book?.revision]);
  const [focus, focusEvent] = useState("");
  const [archiveError, archiveFailed] = useState(false);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [tab]);
  useEffect(() => {
    if (!book || busy || !online) return;
    let disposed = false;
    async function read() {
      try {
        const r = await api("live/news");
        if (disposed || r.revision !== book?.revision) return;
        if (
          r.weights &&
          book?.status === "success" &&
          JSON.stringify(r.weights) !== JSON.stringify(book.weights)
        )
          return;
        setCached(r.history ? { key, history: r.history } : undefined);
        feed(r.items);
        archiveFailed(false);
      } catch {
        if (!disposed) archiveFailed(true);
      }
    }
    void read();
    const timer = setInterval(() => {
      if (!document.hidden) void read();
    }, 60000);
    return () => {
      disposed = true;
      clearInterval(timer);
    };
  }, [book, busy, online]);
  function navigate(i: number, event = "") {
    if (i === 2) analysis(0);
    if (i === 6) searching(false);
    focusEvent(event);
    go(i);
    say("");
    if (i === 4) run(() => notifications());
  }
  async function pick(id: string) {
    searching(false);
    setReference("");
    choose(id);
    price(undefined);
    inspect(undefined);
    show(undefined);
    simulate(undefined);
    if (tab !== 6) go(1);
    price(await api("live/quote?asset_id=" + encodeURIComponent(id)));
  }
  async function notifications(path = "live/alerts", body?: unknown) {
    const data = await api(path, body);
    change(data.rules);
    inbox(data.items);
  }
  const cash = op === "deposit" || op === "withdraw";
  const funded =
    !!book && book.status === "success" && book.holdings.length > 0;
  const reorg = op === "exchange" || op === "spinoff";
  const submit = async (form: HTMLFormElement) => {
    const data = new FormData(form);
    const raw = Object.fromEntries(data.entries());
    if (!raw.nav_before_usd) delete raw.nav_before_usd;
    const signature = JSON.stringify([selected, op, raw]);
    if (!pending.current || pending.current.signature !== signature)
      pending.current = {
        signature,
        uid: crypto.randomUUID(),
        at: new Date().toISOString(),
      };
    const t = {
      ...raw,
      asset_id: cash ? "CASH" : selected,
      kind: op,
      uid: pending.current.uid,
      at: raw.at ? new Date(String(raw.at)).toISOString() : pending.current.at,
    };
    if (
      reorg &&
      !window.confirm(
        "Potwierdź zgodność z wyciągiem brokera. " +
          raw.parent_id +
          " → " +
          selected +
          " · otrzymano " +
          raw.quantity +
          " · przeniesienie kosztu " +
          raw.cost_percent +
          "%",
      )
    )
      return;
    await api("live/trades", t);
    pending.current = undefined;
    go(0);
    setBook(undefined);
    choose("");
    price(undefined);
    try {
      await load();
      say("Operacja zapisana. Odśwież ceny, aby sprawdzić wycenę.");
    } catch {
      say("Zapis potwierdzony. Połącz ponownie, bez powtarzania operacji.");
    }
  };
  const last = book?.nav.at(-1),
    day = book?.nav
      .slice()
      .reverse()
      .find(
        (v) =>
          last &&
          Date.parse(last.at) - Date.parse(v.at) >= 86400000 &&
          Date.parse(last.at) - Date.parse(v.at) < 90000000,
      );
  const daily =
    day &&
    last &&
    day.value > 0 &&
    book?.status === "success" &&
    last.value === book.total_usd
      ? last.value / day.value - 1
      : null;
  const div = summary?.metrics?.diversification_score;
  const sec = summary?.metrics?.exposures?.sector;
  const beforeSector = simulation?.metrics?.exposures?.sector,
    afterSector = simulation?.after?.metrics.exposures?.sector;
  const bySector =
    beforeSector &&
    afterSector &&
    !beforeSector.unknown &&
    !afterSector.unknown;
  const [fund, setFund] = useState("additional");
  const [saved, save] = useState<string[]>([]);
  const [history, remember] = useState<Turn[][]>([]);
  useEffect(() => {
    remember([]);
    save([]);
  }, [book?.revision]);
  const focused = tab === 3 && !!focus;
  const [tools, menu] = useState(false);
  useEffect(() => menu(false), [tab, focus]);
  return (
    <div className="live" data-view={book ? tab : -1}>
      <header>
        <span>
          {(!book || tab === 5) && <i className="brandmark" />}
          {book && (tab === 2 || focused) && (
            <button
              aria-label={focused ? "Wszystkie wydarzenia" : "Portfel"}
              onClick={() => navigate(focused ? 3 : 0)}
            >
              ‹
            </button>
          )}
          {book && tab === 6 && <Glyph index={3} />}
          {focused ? "Wpływ na portfel" : book ? tabs[tab] : "Clarity"}
        </span>
        {(book && [0, 2, 6].includes(tab)) || focused ? (
          <div>
            {tab === 6 ? (
              <button className="future" onClick={() => navigate(11)}>
                Future Lab ›
              </button>
            ) : (
              <>
                {focused ? (
                  <button
                    aria-label="Zapisz w sesji"
                    aria-pressed={saved.includes(focus)}
                    onClick={() =>
                      save(
                        saved.includes(focus)
                          ? saved.filter((v) => v !== focus)
                          : [...saved, focus],
                      )
                    }
                  >
                    {saved.includes(focus) ? "★" : "☆"}
                  </button>
                ) : (
                  <button aria-label="Aktywa" onClick={() => navigate(1)}>
                    ⊕
                  </button>
                )}
                <button
                  aria-label="Menu"
                  aria-expanded={tools}
                  onClick={() => menu(!tools)}
                >
                  •••
                </button>
              </>
            )}
          </div>
        ) : book ? (
          <div>
            {[1, 4, 8].map((n, i) => (
              <button
                key={n}
                disabled={busy}
                aria-label={tabs[n]}
                onClick={() => navigate(n)}
              >
                <Glyph index={5 + i} />
              </button>
            ))}
          </div>
        ) : (
          null
        )}
      </header>
      {tools && (
        <div className="segments">
          {[1, 4, 8].map((i) => (
            <button key={i} onClick={() => navigate(i)}>
              {tabs[i]}
            </button>
          ))}
        </div>
      )}
      {!book && (
        <Horizon
          caption="Prywatny portfel USD"
          title="Twoje inwestycje w jednym miejscu."
        />
      )}
      {!online && (
        <p role="status">
          Offline · dane mogą być nieaktualne. Po powrocie sieci sprawdzimy
          księgę.
        </p>
      )}
      {!book ? loopback ? (
        <article><p role="status">{busy ? "Łączenie z Clarity…" : "Połącz z lokalnym serwerem Clarity."}</p><button disabled={busy} onClick={() => run(() => load())}>Ponów połączenie</button></article>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const secret = e.currentTarget.querySelector<HTMLInputElement>(
              "input[type=password]",
            )!.value;
            run(async () => {
              await connect(host, secret);
              await load();
            });
          }}
        >
          <h2>Zaloguj się do Clarity</h2>
          {expired && (
            <p role="alert">
              Nie udało się potwierdzić dostępu. Sprawdź kod sesji.
            </p>
          )}
          <small>
            Użyj prywatnego kodu dostępu z serwera Clarity. Odświeżenie strony
            kończy sesję.
          </small>
          {!localServer() && (
            <>
              <label>
                Adres HTTPS z Tailscale
                <input
                  type="url"
                  required
                  placeholder="https://clarity.twojasiec.ts.net"
                  value={host}
                  onChange={(e) => setHost(e.target.value.trim())}
                />
              </label>
              <small>
                Sprawdź nazwę urządzenia i sieci przed podaniem tokenu. Jeśli
                przeglądarka blokuje połączenie, otwórz aplikację bezpośrednio
                na serwerze.
              </small>
              {privateUrl(host) && (
                <a href={privateUrl(host)} rel="noreferrer">
                  Otwórz prywatne HTTPS →
                </a>
              )}
            </>
          )}
          <label>
            Kod dostępu
            <input autoComplete="off" type="password" required />
          </label>
          <button className="primary" disabled={busy}>
            Otwórz portfel USD
          </button>
        </form>
      ) : (
        <>
          {tab === 8 && !loopback && (
            <button className="actionRow" onClick={() => location.reload()}>
              Wyloguj się
            </button>
          )}
          {tab === 8 && info && (
            <details>
              <summary>
                API v1 · {info.storage} ·{" "}
                {connected ? "połączono" : "utracono połączenie"}
              </summary>
              <p>
                Konfiguracja serwera (bez testu dostawców) ·{" "}
                {info.providers
                  .map((x) => x.replace(/_API_KEY|_MODEL|_USER_AGENT/g, ""))
                  .join(", ") || "brak kluczy"}
              </p>
              <p>Wycena księgi · {date(book.as_of)}</p>
              <Diagnostics run={run} />
              <Factory run={run} />
            </details>
          )}
          <Dock
            disabled={busy}
            active={
              tab === 11
                ? 3
                : tab === 10
                  ? 2
                  : [1, 2, 9].includes(tab)
                    ? 1
                    : dock.indexOf(tab)
            }
            open={(i) => navigate(dock[i])}
          />
          <fieldset disabled={busy}>
            {tab === 5 && (
              <>
                <Horizon
                  caption="Twój portfel dziś"
                  title={
                    !book.holdings.length
                      ? "Dodaj pierwszą inwestycję"
                      : book.status === "success"
                        ? book.twr == null
                          ? "Brak danych do oceny"
                          : book.twr > 0
                            ? "Dodatni wynik w badanym okresie."
                            : book.twr < 0
                              ? "Ujemny wynik w badanym okresie."
                              : "Wynik bez zmian."
                        : "Wycena wymaga aktualizacji"
                  }
                />
                <article className="snapshot">
                  <button onClick={() => navigate(0)}>
                    Wartość portfela
                    <strong className="wealth" data-long={money(book.total_usd).length>11}>{money(book.total_usd)}</strong>
                    <small className="returns">
                      <span
                        className={(daily ?? 0) < 0 ? "adverse" : "favorable"}
                      >
                        {pct(daily)} 1D
                      </span>{" "}
                      <span
                        className={
                          (book.twr ?? 0) < 0 ? "adverse" : "favorable"
                        }
                      >
                        {pct(book.twr)} TWR
                      </span>
                    </small>
                  </button>
                  {book.nav.length > 1 && <Curve data={book.nav} mini />}
                </article>
                <div className="tiles refined">
                  <button className="tileInfo" onClick={()=>navigate(2)}>Rozproszenie
                    <svg viewBox="0 0 100 58" role="img" aria-label="Rozproszenie kapitału">
                      <path d="M8 50 A42 42 0 0 1 92 50" fill="none" stroke="#1b334d" strokeWidth="8"/>
                      <path d="M8 50 A42 42 0 0 1 92 50" fill="none" stroke="#06dfaa" strokeWidth="8" pathLength="100" strokeDasharray={(funded ? Math.max(0,100*(1-Object.values(book.weights).reduce((sum,w)=>sum+w*w,0))) : 0)+" 100"}/>
                      <text x="50" y="46" textAnchor="middle" fill="currentColor" fontSize="18">{funded ? Math.round(100*(1-Object.values(book.weights).reduce((sum,w)=>sum+w*w,0))) : "—"}</text>
                    </svg><small>1 − HHI</small>
                  </button>
                  <button className="tileInfo" onClick={()=>navigate(2)}>Dywersyfikacja<strong>{div==null?"—":+div.toFixed(1)}</strong><Bar value={div??null}/><small>na 100</small></button>
                  <button className="tileInfo" onClick={()=>navigate(10)}>Symulacja kwartalna<strong>—</strong><small>Brak zweryfikowanej prognozy</small></button>
                </div>
                <small className="tension">
                  Napięcie rynku <Info id="stress" value={score(summary?.metrics?.stress_score??null)}/> ·{" "}
                  {score(summary?.metrics?.stress_score ?? null)} / 100{" "}
                  {summary && " · " + summary.as_of}
                </small>
                <h2><button onClick={()=>navigate(3)}>Kluczowe wydarzenia dla Twojego portfela ›</button></h2>
                {news
                  .filter((x) => x.exposure != null && x.exposure > 0)
                  .sort((a, b) => (b.exposure ?? 0) - (a.exposure ?? 0))
                  .slice(0, 2)
                  .map((x) => (
                    <Story holdings={book.holdings} key={x.id} x={x} open={() => navigate(3, x.id)} />
                  ))}
                {archiveError ? (
                  <small>Nie udało się odczytać archiwum.</small>
                ) : (
                  !news.some((x) => x.exposure) && (
                    <small>Brak wydarzeń z potwierdzoną ekspozycją.</small>
                  )
                )}
                <Action
                  title={
                    book.holdings.length
                      ? "Scenariusze dla portfela"
                      : "Znajdź aktywo"
                  }
                  note={
                    book.holdings.length
                      ? "Sprawdź możliwe kierunki zmian"
                      : "Wybierz pierwszą pozycję"
                  }
                  open={() => navigate(book.holdings.length ? 10 : 1)}
                />
                <h2>Notowania rynkowe</h2>
                {book.holdings.map(h=><article key={h.asset_id}><button className="row full" onClick={()=>run(()=>pick(h.asset_id))}><b><Mark id={h.asset_id}/>{h.ticker||h.asset_id}</b>{money(book.quotes[h.asset_id]?.price_usd??null)}</button><QuoteLine q={book.quotes[h.asset_id]}/></article>)}
                {!book.holdings.length && <Action title="Szukaj aktywów" note="Akcje i kryptowaluty" open={()=>navigate(1)}/>}
              </>
            )}
            {tab === 10 && (
              <>
                <h2>Perspektywa kwartalna</h2>
                <Quarter summary={summary} open={() => navigate(2)} />
                <p>
                  Brak zweryfikowanej prognozy na 3 miesiące. Poniższe warianty
                  dotyczą wydarzeń i nie określają horyzontu ani
                  prawdopodobieństwa.
                </p>
                {news
                  .filter((x) => x.exposure && !x.stale && x.scenarios.length)
                  .map((x) => (
                    <article key={x.id}>
                      <button
                        className="full"
                        onClick={() => navigate(3, x.id)}
                      >
                        {x.title} ›
                      </button>
                      <small>
                        {x.source} · {date(x.published)} · {pct(x.exposure)}
                      </small>
                      <Fork scenarios={x.scenarios} />
                    </article>
                  ))}
                {!news.some(
                  (x) => x.exposure && !x.stale && x.scenarios.length,
                ) && <small>Brak aktualnych scenariuszy dla pozycji.</small>}
                <button className="actionRow" onClick={() => navigate(6)}>
                  Sprawdź zmianę alokacji ›
                </button>
              </>
            )}
            {[0, 1, 9].includes(tab) && (
              <div className="segments">
                {["Przegląd", "Pozycje", "Ryzyko", "Optymalizacja"].map(
                  (t, i) => (
                    <button
                      key={t}
                      aria-pressed={tab === (i === 3 ? 9 : i)}
                      onClick={() => navigate(i === 3 ? 9 : i)}
                    >
                      {t}
                    </button>
                  ),
                )}
              </div>
            )}
            {tab === 9 && (
              <>
                <h2>Koncentracja portfela</h2>
                <Structure weights={book.weights} />
                {report?.sensitivity && report.metrics && !report.proposed ? (
                  <article>
                    <b>
                      Zmniejszenie udziału {report.sensitivity.leader} o{" "}
                      {pct(report.sensitivity.shift)} portfela
                    </b>
                    <p>
                      Zmienność roczna {pct(report.metrics.volatility)} →{" "}
                      {pct(report.sensitivity.metrics.volatility)}
                    </p>
                    <p>
                      Dywersyfikacja{" "}
                      {score(report.metrics.diversification_score)} →{" "}
                      {score(report.sensitivity.metrics.diversification_score)}
                    </p>
                    <small>
                      {labels[report.status]} · {report.as_of} · Historyczny
                      test przesunięcia wagi. Bez kosztów i podatków. Wynik nie
                      wyznacza optymalnego składu.
                    </small>
                  </article>
                ) : (
                  <small>
                    Porównanie wymaga analizy ryzyka, wspólnej historii i
                    nadwyżki największej pozycji względem równych wag.
                  </small>
                )}
                <button className="actionRow" onClick={() => navigate(2)}>
                  Analiza ryzyka ›
                </button>
                <button className="actionRow" onClick={() => navigate(6)}>
                  Symuluj zmianę alokacji ›
                </button>
              </>
            )}
            {tab === 0 && (
              <>
                <small>Wartość portfela</small>
                <h1 className="wealth">{money(book.total_usd)}</h1>
                <div className="period">
                  {book.status === "success" ? (
                    <b
                      className={(book.twr ?? 0) < 0 ? "adverse" : "favorable"}
                    >
                      {pct(book.twr)} TWR
                    </b>
                  ) : (
                    labels[book.status]
                  )}
                </div>
                <Curve data={book.nav} />
                <Structure weights={book.weights} sectors={sec} />
                <h2>Wnioski i działania</h2>
                <Action
                  title="Analiza portfela"
                  note="Struktura, ryzyko i odporność portfela"
                  open={() => navigate(2)}
                />
                <Action
                  icon={1}
                  title="Optymalizacja portfela"
                  note="Porównaj wpływ zmiany wag"
                  open={() => navigate(9)}
                />
                <Action
                  icon={2}
                  title="Sprawdź koncentrację"
                  note="Porównaj alokacje w symulatorze"
                  open={() => navigate(6)}
                />
                <small>
                  {labels[book.status]} · gotówka {money(book.cash_usd)}
                </small>
                {book.nav.length > 0 && <h2>Historia wycen USD</h2>}
                <button
                  className="primary"
                  onClick={() => run(() => load(true))}
                >
                  Odśwież ceny z API
                </button>
                <small>
                  Dane na żądanie · pamięć 5 min · opóźnienie źródła nieznane.
                  Odświeżenie może zużyć limit API.
                </small>
                <Audit key={"audit" + book.revision} run={run} />
                <History key={book.revision} run={run} />
                <p>
                  Wynik zrealizowany {money(book.realized_usd)} ·
                  niezrealizowany {money(book.unrealized_usd)}
                </p>
                <p>
                  TWR {pct(book.twr)} · XIRR {pct(book.mwr)}
                </p>
                {!book.holdings.length && (
                  <p>
                    Portfel rynkowy jest pusty. Wybierz Aktywa i dodaj własny
                    zakup.
                  </p>
                )}
                {book.holdings.map((h) => (
                  <article key={h.asset_id}>
                    <button
                      className="row full"
                      onClick={() => run(() => pick(h.asset_id))}
                    >
                      <b>
                        <Mark id={h.asset_id} />
                        {h.asset_id} →
                      </b>
                      {money(h.value_usd)}
                    </button>
                    <small>
                      {h.quantity} szt. · koszt {money(h.cost_usd)} · średnio{" "}
                      {money(h.average_cost_usd)} · wynik{" "}
                      {money(h.unrealized_usd)} · udział bez gotówki{" "}
                      {pct(book.weights[h.asset_id])}
                    </small>
                    <QuoteLine q={book.quotes[h.asset_id]} />
                  </article>
                ))}
                <p>
                  Dywidendy netto {money(book.dividends_usd)} · prowizje{" "}
                  {money(book.fees_usd)} · wpłaty netto{" "}
                  {money(book.net_flows_usd)}
                </p>
                <details>
                  <summary>Operacje · {book.trades.length}</summary>
                  {book.trades.length > 50 && (
                    <div className="row">
                      <button
                        disabled={offset === 0}
                        onClick={() => page(Math.max(0, offset - 50))}
                      >
                        Nowsze
                      </button>
                      <small>
                        {offset + 1}–{Math.min(book.trades.length, offset + 50)}
                      </small>
                      <button
                        disabled={offset + 50 >= book.trades.length}
                        onClick={() => page(offset + 50)}
                      >
                        Starsze
                      </button>
                    </div>
                  )}
                  {[...book.trades]
                    .reverse()
                    .slice(offset, offset + 50)
                    .map((t) => (
                      <div key={JSON.stringify(t)}>
                        {labels[t.kind]} · {t.parent_id && t.parent_id + " → "}
                        {t.asset_id}{" "}
                        {t.broker_ref &&
                          " · " +
                            t.broker_ref +
                            " · " +
                            t.cost_percent +
                            "% kosztu"}{" "}
                        · {t.quantity} {t.price && " × " + t.price} {t.currency}{" "}
                        · prowizja {t.fee} · FX {t.fx_usd}
                        <br />
                        <small>{date(t.at)}</small>
                        <details>
                          <summary>Korekta lub anulowanie</summary>
                          <form
                            onSubmit={(e) => {
                              e.preventDefault();
                              const d = new FormData(e.currentTarget);
                              const cancel = d.get("action") === "cancel";
                              if (
                                !window.confirm(
                                  cancel
                                    ? "Anulować operację i przeliczyć całą księgę?"
                                    : "Zapisać korektę i przeliczyć całą księgę?",
                                )
                              )
                                return;
                              const replacement = {
                                ...t,
                                ...Object.fromEntries(
                                  Array.from(d.entries()).filter(
                                    ([k]) => k !== "reason" && k !== "action",
                                  ),
                                ),
                              };
                              run(async () => {
                                await api("live/corrections", {
                                  before: t,
                                  replacement: cancel ? null : replacement,
                                  reason: d.get("reason"),
                                });
                                await load();
                                say("Przeliczono księgę.");
                              });
                            }}
                          >
                            <label>
                              Operacja
                              <select name="action">
                                <option value="edit">Koryguj</option>
                                <option value="cancel">Anuluj wpis</option>
                              </select>
                            </label>
                            {Object.entries({
                              cost_percent: "Przenoszony koszt (%)",
                              quantity: "Ilość lub kwota",
                              price: "Cena",
                              fee: "Prowizja",
                              fx_usd: "Kurs USD",
                              at: "Czas ISO z przesunięciem UTC",
                              nav_before_usd: "NAV przed przepływem",
                            }).map(([k, label]) => {
                              const value = t[k as keyof typeof t];
                              return (
                                value != null && (
                                  <label key={k}>
                                    {label}
                                    <input
                                      required
                                      name={k}
                                      defaultValue={value}
                                    />
                                  </label>
                                )
                              );
                            })}
                            <label>
                              Powód
                              <input
                                name="reason"
                                required
                                minLength={3}
                                maxLength={250}
                              />
                            </label>
                            <button>Zatwierdź zmianę</button>
                          </form>
                        </details>
                      </div>
                    ))}
                </details>
              </>
            )}
            {tab === 11 && (
              <FutureLab
                key={key}
                book={book}
                summary={summary}
                navigate={navigate}
              />
            )}
            {tab === 1 && book.holdings.length > 0 && (
              <article className="positions">
                <b>Twoje pozycje</b>
                {book.holdings.map((h) => {
                  const line = report?.individual?.[h.asset_id]?.recent_index;
                  return (
                    <button
                      key={h.asset_id}
                      onClick={() => run(() => pick(h.asset_id))}
                    >
                      <div className="row">
                        <b>
                          <Mark id={h.asset_id} />
                          {h.ticker || h.asset_id}
                        </b>
                        {line && <MiniHistory values={line} />}
                        <b>{money(h.value_usd)}</b>
                      </div>
                      <small>
                        {h.name} · {h.quantity} szt. ·{" "}
                        {pct(book.weights[h.asset_id])}
                      </small>
                      <small>
                        Cena {money(book.quotes[h.asset_id]?.price_usd ?? null)}{" "}
                        · wynik {money(h.unrealized_usd)}
                      </small>
                    </button>
                  );
                })}
                {report?.metrics && (
                  <small>
                    Miniwykresy · do 21 wspólnych okresów do {report.as_of}
                  </small>
                )}
              </article>
            )}
            {(tab === 1 || tab === 6) && (
              <>
                {tab === 6 && (
                  <>
                    <small>
                      Sprawdź, co zmieni inwestycja w Twoim portfelu.
                    </small>
                    <div className="segments">
                      <button
                        aria-pressed={fund !== "rebalance"}
                        onClick={() => {
                          setFund("additional");
                          simulate(undefined);
                        }}
                      >
                        Nowa inwestycja
                      </button>
                      <button
                        aria-pressed={fund === "rebalance"}
                        onClick={() => {
                          setFund("rebalance");
                          simulate(undefined);
                        }}
                      >
                        Zmiana alokacji
                      </button>
                      <button onClick={() => navigate(11)}>Scenariusz</button>
                    </div>
                    <b>Wybierz aktywo</b>
                  </>
                )}
                {tab === 6 && selected && (
                  <button
                    className="actionRow"
                    onClick={() => searching(!searchOpen)}
                    aria-expanded={searchOpen}
                  >
                    {" "}
                    <Mark id={selected} />
                    {identity(selected)?.ticker ?? selected} ·{" "}
                    {identity(selected)?.name ??
                      results.find((a) => a.id === selected)?.name}{" "}
                    <small>Zmień aktywo</small> {searchOpen ? "⌃" : "⌄"}
                  </button>
                )}
                {(tab === 1 || searchOpen || !selected) && (
                  <>
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        const d = new FormData(e.currentTarget);
                        run(async () => {
                          list([]);
                          const r = await api(
                            "live/search?q=" +
                              encodeURIComponent(String(d.get("q"))) +
                              "&kind=" +
                              d.get("kind"),
                          );
                          list(r.items);
                          if (!r.items.length)
                            say(labels[r.status] || "Brak wyników");
                        });
                      }}
                    >
                      <label>
                        Instrument
                        <input
                          required
                          name="q"
                          maxLength={80}
                          placeholder="np. NVDA lub Bitcoin"
                        />
                      </label>
                      <select name="kind" aria-label="Źródło katalogu">
                        <option value="registry">Mój katalog i SEC</option>
                        <option value="sec">Wyszukaj w SEC · USA</option>
                        <option value="equity">Akcje · Twelve Data</option>
                        <option value="crypto">Krypto · CoinGecko</option>
                      </select>
                      <button className="primary">Znajdź instrument</button>
                    </form>
                    <div className="scroll">
                      {results.map((a) => (
                        <button
                          className="full"
                          key={a.id}
                          onClick={() => run(() => pick(a.id))}
                        >
                          <Mark id={a.id} />
                          {a.name} · {a.ticker} · {a.exchange} · {a.currency}
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {selected && (
                  <>
                    {tab === 1 && (
                      <h2>
                        <Mark id={selected} />
                        {selected}
                      </h2>
                    )}
                    {tab !== 6 && <QuoteLine q={quote} />}
                    {funded && (
                      <form
                        key={"simulation-" + selected}
                        className="sim-input"
                        onChange={() => {
                          if (simulation?.proposed) simulate(undefined);
                        }}
                        onSubmit={(e) => {
                          e.preventDefault();
                          const d = new FormData(e.currentTarget);
                          run(async () => {
                            simulate(undefined);
                            simulate(
                              await api("live/simulate", {
                                asset_id: selected,
                                amount_usd: Number(d.get("amount")),
                                funding: d.get("funding"),
                              }),
                            );
                          });
                        }}
                      >
                        <b>Kwota inwestycji · USD</b>
                        <input
                          aria-label="Kwota symulacji USD"
                          type="number"
                          step="any"
                          min=".01"
                          name="amount"
                          defaultValue={simulation?.amount_usd}
                          required
                          placeholder="Kwota USD"
                        />
                        <select
                          name="funding"
                          value={fund}
                          onChange={(e) => setFund(e.target.value)}
                          aria-label="Finansowanie"
                        >
                          <option value="additional">Nowe środki</option>
                          <option value="cash">Gotówka</option>
                          <option value="rebalance">Przesunięcie</option>
                        </select>
                        <button
                          className="primary"
                          aria-label="Porównaj przed i po · bez zapisu"
                        >
                          Porównaj
                        </button>
                      </form>
                    )}
                    {simulation?.proposed && (
                      <>
                        <section className="simResult">
                          <Comparison report={simulation} />
                          <Pairs
                            a={bySector ? beforeSector : book.weights}
                            b={bySector ? afterSector : simulation.proposed}
                          />
                        </section>
                        <article>
                          <b>Struktura portfela</b>
                          <small>Obecnie / Po symulacji · bez gotówki</small>
                          {Object.entries(simulation.proposed).map(
                            ([id, w]) => (
                              <div key={id} className="paired">
                                <div className="row">
                                  {id}
                                  <span>
                                    {pct(book.weights[id] ?? 0)} → {pct(w)}
                                  </span>
                                </div>
                                <i
                                  style={{ width: pct(book.weights[id] ?? 0) }}
                                />
                                <i style={{ width: pct(w) }} />
                              </div>
                            ),
                          )}
                        </article>
                        {simulation.after && (
                          <Gauge
                            value={
                              simulation.after.metrics.diversification_score
                            }
                          />
                        )}
                        <button
                          className="actionRow"
                          onClick={() => navigate(7, "@simulation")}
                        >
                          Omów symulację w Clarity AI ›
                        </button>
                        <Analytics report={simulation} />
                      </>
                    )}
                    {tab === 6 && <QuoteLine q={quote} />}
                    <Events
                      key={"events" + selected}
                      asset={selected}
                      run={run}
                    />
                    <Reference key={selected} asset={selected} run={run} />
                    <button
                      className="card full"
                      onClick={() =>
                        run(async () =>
                          show(
                            await api(
                              "live/profile?asset_id=" +
                                encodeURIComponent(selected),
                            ),
                          ),
                        )
                      }
                    >
                      Profil i źródła
                    </button>
                    <button
                      className="card full"
                      onClick={() =>
                        run(async () => {
                          inspect(undefined);
                          inspect(
                            await api(
                              "live/stress?asset_id=" +
                                encodeURIComponent(selected),
                            ),
                          );
                        })
                      }
                    >
                      Porównaj historyczne okresy stresu
                    </button>
                    {stress && (
                      <article>
                        <b>
                          {labels[stress.status]} · stres instrumentu{" "}
                          {score(stress.price_stress?.score ?? null)}
                        </b>
                        <small>
                          {stress.source} {stress.last_date} · liczba cen{" "}
                          {stress.observations ?? "—"}
                        </small>
                        <p>
                          Średnia rang zmienności, obsunięcia i straty względem
                          252 poprzednich obserwacji. Potrzeba 273 cen.
                        </p>
                        {Object.entries(stress.historical_reactions || {}).map(
                          ([h, v]) => (
                            <p key={h}>
                              {h} sesji · n={v.count} · mediana{" "}
                              {v.median_pct == null
                                ? "za mała próba"
                                : v.median_pct.toFixed(2) + "%"}
                            </p>
                          ),
                        )}
                        <small>
                          Poziomy zbliżone o maksymalnie 10 punktów. Mediana
                          zwrotów wymaga 10 przypadków. Podobieństwo cen nie
                          oznacza wspólnej przyczyny.
                        </small>
                      </article>
                    )}
                    {profile && (
                      <>
                        <small>
                          {labels[profile.status]} · {profile.source} ·{" "}
                          {profile.observed_at}
                        </small>
                        {Object.entries(profile.metrics || {}).map(([k, v]) => (
                          <p key={k}>
                            {k} · {v.value} {v.unit}
                          </p>
                        ))}
                      </>
                    )}
                  </>
                )}
                {tab === 6 && !funded && (
                  <p>Symulacja wymaga portfela z aktualną wyceną pozycji.</p>
                )}
                {tab === 1 && (
                  <>
                    <h2>Operacja w księdze</h2>
                    <select
                      aria-label="Rodzaj operacji"
                      value={op}
                      onChange={(e) => kind(e.target.value)}
                    >
                      {[
                        "buy",
                        "sell",
                        "dividend",
                        "split",
                        "spinoff",
                        "exchange",
                        "deposit",
                        "withdraw",
                      ].map((x) => (
                        <option key={x} value={x}>
                          {labels[x]}
                        </option>
                      ))}
                    </select>
                    {(selected || cash) && (
                      <form
                        key={selected + op}
                        onSubmit={(e) => {
                          e.preventDefault();
                          const form = e.currentTarget;
                          run(() => submit(form));
                        }}
                      >
                        <label>
                          {cash || op === "dividend"
                            ? "Kwota"
                            : op === "split"
                              ? "Nowe jednostki za jedną starą (np. 2 lub 0.5)"
                              : "Jednostki"}
                          <input
                            name="quantity"
                            type="number"
                            step="any"
                            min="0.000000000001"
                            required
                          />
                        </label>
                        {reorg && (
                          <>
                            <p>
                              Wybierz w wyszukiwarce instrument otrzymany. Wpisz
                              łączną liczbę nowych jednostek. Tylko rozliczenia
                              bez gotówki i podatków.
                            </p>
                            <label>
                              Pozycja źródłowa
                              <select name="parent_id" required defaultValue="">
                                <option value="">Wybierz</option>
                                {book.holdings
                                  .filter((h) => h.asset_id !== selected)
                                  .map((h) => (
                                    <option key={h.asset_id}>
                                      {h.asset_id}
                                    </option>
                                  ))}
                              </select>
                            </label>
                            <label>
                              Przeniesiony koszt nabycia (%)
                              <input
                                type="number"
                                step="any"
                                min="0.000000000001"
                                max={op === "exchange" ? 100 : 99.999999999999}
                                required
                                readOnly={op === "exchange"}
                                defaultValue={
                                  op === "exchange" ? 100 : undefined
                                }
                                name="cost_percent"
                              />
                            </label>
                            <label>
                              Unikalny identyfikator wpisu u brokera
                              <input
                                name="broker_ref"
                                required
                                pattern="([a-zA-Z0-9._:]|-){1,80}"
                              />
                            </label>
                          </>
                        )}
                        {!cash &&
                          !reorg &&
                          op !== "split" &&
                          op !== "dividend" && (
                            <label>
                              Cena wykonania
                              <input
                                name="price"
                                type="number"
                                step="any"
                                min="0.000000000001"
                                required
                              />
                            </label>
                          )}
                        {!reorg && op !== "split" && (
                          <>
                            <label>
                              Waluta transakcji
                              <input
                                name="currency"
                                value={currency}
                                onChange={(e) => {
                                  setReference("");
                                  fx(e.target.value.toUpperCase());
                                }}
                                pattern="[A-Z]{3}"
                                required
                              />
                            </label>
                            <label>
                              USD za jednostkę waluty w dniu operacji
                              <input
                                name="fx_usd"
                                type="number"
                                step="any"
                                min="0.000000000001"
                                key={currency}
                                defaultValue={currency === "USD" ? "1" : ""}
                                readOnly={currency === "USD"}
                                required
                              />
                            </label>
                            {currency !== "USD" && (
                              <>
                                <button
                                  type="button"
                                  onClick={(e) => {
                                    const form = e.currentTarget.form!;
                                    const stamp = String(
                                      new FormData(form).get("at") || "",
                                    );
                                    setReference("");
                                    run(async () => {
                                      const when = stamp
                                        ? new Date(stamp)
                                        : new Date();
                                      const r = await api(
                                        "live/fx?" +
                                          new URLSearchParams({
                                            currency,
                                            at: when.toISOString(),
                                          }),
                                      );
                                      setReference(
                                        r.status === "success"
                                          ? r.symbol +
                                              " · " +
                                              r.session +
                                              " · " +
                                              r.fx_usd +
                                              " USD. Użyj kursu wykonania, jeśli go znasz."
                                          : labels[r.status] || "Brak kursu",
                                      );
                                    });
                                  }}
                                >
                                  Sprawdź poprzednie zamknięcie FX · EODHD
                                </button>
                                <small>{reference}</small>
                              </>
                            )}
                            {!cash && (
                              <label>
                                Prowizja w walucie transakcji
                                <input
                                  name="fee"
                                  type="number"
                                  step="any"
                                  min="0"
                                  defaultValue="0"
                                  required
                                />
                              </label>
                            )}
                          </>
                        )}
                        {(cash || op === "buy") && (
                          <label>
                            Wartość portfela USD przed przepływem · opcjonalna
                            do TWR
                            <input
                              name="nav_before_usd"
                              type="number"
                              step="any"
                              min="0"
                            />
                          </label>
                        )}
                        <label>
                          Data lokalna · domyślnie teraz
                          <input
                            type="datetime-local"
                            name="at"
                            onChange={() => setReference("")}
                          />
                        </label>
                        <small>
                          Brakująca gotówka przy kupnie zostanie dopisana jako
                          wpłata. Zapis dotyczy tylko tej księgi.
                        </small>
                        <button className="primary">
                          Zapisz · {cash ? "CASH" : selected}
                        </button>
                      </form>
                    )}
                  </>
                )}
              </>
            )}
            {tab === 2 && (
              <>
                <div className="segments analysis">
                  {["Przegląd", "Dywersyfikacja", "Ryzyko", "Korelacje"].map(
                    (label, i) => (
                      <button
                        key={label}
                        aria-pressed={i === mode}
                        onClick={() => analysis(i)}
                      >
                        {label}
                      </button>
                    ),
                  )}
                </div>
                {mode < 2 && (
                  <>
                    {summary?.metrics && (
                      <Gauge
                        value={summary.metrics.diversification_score}
                        metrics={summary.metrics}
                      />
                    )}
                    {mode === 0 && (
                      <>
                        <Structure weights={book.weights} sectors={sec} />
                        <Bars weights={book.weights} />
                        <Action
                          title="Test odporności portfela"
                          note="Sprawdź wpływ stresu rynkowego"
                          icon={3}
                          open={() => navigate(11)}
                        />
                      </>
                    )}
                    <details>
                      <summary>Jak liczymy dywersyfikację?</summary>
                      <small>
                        Wynik uwzględnia wagi i korelacje bezwzględne. Gdy próba
                        wystarcza, 30% oceny pochodzi z sesji spadkowych.
                      </small>
                    </details>
                  </>
                )}
                {report?.metrics && (
                  <>
                    <small>
                      {labels[report.status] || report.status} · {report.as_of}
                    </small>
                    <Breakdown report={report} mode={mode} />
                  </>
                )}
                {!funded ? (
                  <p>
                    Potrzebne otwarte pozycje i aktualne wyceny. Odśwież ceny w
                    Portfelu.
                  </p>
                ) : (
                  <button
                    className="primary"
                    onClick={() =>
                      run(async () => {
                        display(undefined);
                        display(await api("live/risk", {}));
                      })
                    }
                  >
                    Pobierz historię i oblicz
                  </button>
                )}
                {funded && (
                  <Reference key={JSON.stringify(book.weights)} run={run} />
                )}
                <details>
                  <summary>Warunki makroekonomiczne · FRED</summary>
                  <small>
                    Aktualne publikacje mogą zawierać rewizje. Odświeżenie
                    zużywa limit.
                  </small>
                  <button
                    onClick={() =>
                      run(async () => showMacro(await api("live/macro")))
                    }
                  >
                    Odczytaj zapisane
                  </button>
                  <button
                    onClick={() =>
                      run(async () => showMacro(await api("live/macro", {})))
                    }
                  >
                    Odśwież FRED
                  </button>
                  {macro && (
                    <>
                      <p>
                        {labels[macro.status]} · pokrycie {pct(macro.coverage)}
                      </p>
                      <p>
                        CPI rok do roku {pct(macro.cpi_yoy_fraction)} · 10Y − 2Y{" "}
                        {macro.curve_10y_2y_pp?.toFixed(2) ?? "—"} pp.
                      </p>
                      {Object.entries(macro.series).map(([k, x]) => (
                        <small key={k}>
                          {k} · {x.value ?? "—"}{" "}
                          {x.unit === "percent" ? "%" : ""} · {x.observed} ·{" "}
                          {x.status === "missing"
                            ? "Brak danych"
                            : labels[x.status]}
                        </small>
                      ))}
                    </>
                  )}
                </details>
                {report && (
                  <>
                    {mode === 2 || !report.metrics ? (
                      <Analytics report={report} />
                    ) : (
                      <details>
                        <summary>
                          Pełny raport · {report.observations} wspólnych zwrotów
                        </summary>
                        <Analytics report={report} />
                      </details>
                    )}
                  </>
                )}
              </>
            )}

            {tab === 7 && (
              <Chat
                book={book}
                news={news}
                turns={turns}
                focus={focus}
                selected={selected}
                simulation={simulation}
                history={history}
                remember={remember}
                navigate={navigate}
                openResult={(id, r) => {
                  choose(id);
                  price(undefined);
                  setFund(r.funding ?? "additional");
                  inspect(undefined);
                  show(undefined);
                  setReference("");
                  simulate(r);
                  navigate(6);
                }}
                update={setTurns}
                run={run}
              />
            )}
            {(tab === 3 || tab === 7) && (
              <>
                {!focus && (
                  <>
                    {" "}
                    <h2>
                      {tab === 7
                        ? "Wybierz wydarzenie do analizy"
                        : "Wiadomości i ekspozycja"}
                    </h2>
                  </>
                )}{" "}
                {focused &&
                  news
                    .filter((x) => x.id === focus)
                    .map((x) => (
                      <ImpactPanel
                        key={x.id + key}
                        x={x}
                        book={book}
                        chat={() => navigate(7, x.id)}
                      />
                    ))}
                {!focus &&
                  news
                    .filter((x) => saved.includes(x.id))
                    .map((x) => (
                      <button key={x.id} onClick={() => navigate(3, x.id)}>
                        ★ {x.title}
                      </button>
                    ))}
                {!news.length && (
                  <p>
                    {archiveError
                      ? "Archiwum niedostępne"
                      : "Brak zapisanych wiadomości"}
                  </p>
                )}
                {!focus && (
                  <>
                    {" "}
                    <details>
                      <summary>Odśwież źródło</summary>
                      <button
                        className="primary"
                        onClick={() =>
                          run(async () => {
                            feed([]);
                            describe(undefined);
                            const r = await api("live/news", {});
                            feed(r.items);
                            say(labels[r.status] || r.status);
                          })
                        }
                      >
                        Pobierz wiadomości
                      </button>
                    </details>
                    <small>
                      Ekspozycja to udział powiązanych aktywów. Scenariusze są
                      hipotezami.
                    </small>
                  </>
                )}{" "}
                {news
                  .filter(
                    (x) =>
                      !focus ||
                      x.id === focus ||
                      !news.some((y) => y.id === focus),
                  )
                  .map((x) => {
                    const d = detail?.id === x.id ? detail.data : null;
                    return (
                      <article
                        className={focused ? "impactDetail" : ""}
                        key={x.id}
                      >
                        <small>
                          {x.source} · {date(x.published)}{" "}
                          {x.stale && "· Archiwum"}
                        </small>
                        {!focused ? (
                          <Story holdings={book.holdings} x={x} open={() => navigate(3, x.id)} />
                        ) : (
                          <h2>Szczegóły i źródła</h2>
                        )}
                        <p>
                          {x.symbols.join(", ")} · {pct(x.exposure)}
                        </p>
                        <small>
                          Bezpośrednio {pct(x.direct)} · pośrednio{" "}
                          {pct(x.indirect)}
                        </small>
                        {x.url?.startsWith("https://") && (
                          <a
                            href={x.url}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            Źródło ↗
                          </a>
                        )}
                        {!focused && <Fork scenarios={x.scenarios} />}
                        {(["context", "local", "claude"] as const).map(
                          (mode, i) => (
                            <button
                              key={mode}
                              className={
                                mode === "local" ? "primary" : "card full"
                              }
                              onClick={() => {
                                if (
                                  mode === "claude" &&
                                  !confirm(
                                    "Wysłać nagłówek i publiczne instrumenty do Anthropic? Jeśli włączono udostępnianie agregatów, dołączone będą statystyki historyczne i makro. To pojedyncze żądanie może być płatne.",
                                  )
                                )
                                  return;
                                run(async () => {
                                  describe(undefined);
                                  describe({
                                    id: x.id,
                                    data: await api("live/explain", {
                                      uid: x.id,
                                      mode,
                                      consent: mode === "claude",
                                    }),
                                  });
                                });
                              }}
                            >
                              {
                                [
                                  "Reakcje historyczne",
                                  "Analiza lokalna",
                                  "Analiza Claude ↗",
                                ][i]
                              }
                            </button>
                          ),
                        )}
                        {d && (
                          <>
                            <p>{labels[d.status] || d.status}</p>
                            <p>{d.local_summary}</p>
                            {d.analysis && <p>{d.analysis.summary}</p>}
                            {d.extraction && (
                              <blockquote>
                                „{d.extraction.evidence}”
                                <small>
                                  {d.extraction.event_type} · analiza tekstu
                                  {d.cached ? " · z pamięci" : ""}
                                </small>
                              </blockquote>
                            )}
                            {d.analysis && (
                              <details>
                                <summary>
                                  Rozwiń analizę · bez nowego zapytania
                                </summary>
                                {d.analysis?.mechanisms.map((line, i) => (
                                  <p key={i}>{line}</p>
                                ))}
                                {d.analysis?.scenarios.map((x) => (
                                  <p key={x.title}>
                                    <b>{x.title}</b> {x.conditions}
                                  </p>
                                ))}
                                {d.analysis?.missing_data.map((line, i) => (
                                  <small key={i}>{line}</small>
                                ))}
                              </details>
                            )}
                            {!!d.context.observed_reactions?.length && (
                              <details>
                                <summary>Automatyczne obserwacje</summary>
                                <small>
                                  Różnica zwrotów względem benchmarku. Mediana
                                  od pięciu różnych dat wejścia. Dane bez
                                  niezależnej weryfikacji.
                                </small>
                                {d.context.observed_reactions.map((x, i) => (
                                  <p key={i}>
                                    {x.asset} względem {x.benchmark} ·{" "}
                                    {x.horizon} sesji · n={x.count} ·{" "}
                                    {pct(x.median)}
                                  </p>
                                ))}
                              </details>
                            )}
                            {!Object.keys(d.context.historical_data).length && (
                              <small>Brak danych historycznych.</small>
                            )}
                            {Object.entries(d.context.historical_data).map(
                              ([k, v]) => (
                                <div key={k}>
                                  {k}
                                  <EventStudy
                                    asset={k}
                                    category={x.category}
                                    run={run}
                                  />
                                  {Object.entries(v).map(([h, m]) => (
                                    <div key={h}>
                                      {h} · n={m.count} · mediana{" "}
                                      {pct(m.median)} · {m.benchmark}
                                      {m.excess_path && (
                                        <details>
                                          <summary>
                                            Przebieg nadwyżki · {m.path_count}{" "}
                                            ścieżek
                                          </summary>
                                          <ReactionRange path={m.excess_path} />
                                        </details>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              ),
                            )}
                          </>
                        )}
                      </article>
                    );
                  })}
              </>
            )}
            {tab === 4 && rules && (
              <>
                <details>
                  <summary>Zużycie API i limity</summary>
                  <small>
                    Próby wysłania zapytań w tej bazie od wprowadzenia
                    liczników. Dzień i miesiąc UTC. Koszt zależy od
                    konfiguracji.
                  </small>
                  <button
                    onClick={() =>
                      run(async () =>
                        showUsage((await api("live/usage")).providers),
                      )
                    }
                  >
                    Sprawdź liczniki
                  </button>
                  {Object.entries(usage).map(([name, v]) => (
                    <p key={name}>
                      <b>{name}</b>
                      {v.limits.invalid ? (
                        " · błędny limit, blokada"
                      ) : (
                        <>
                          {" "}
                          · dzień {v.day.calls}/{v.limits.DAY ?? "—"} · miesiąc{" "}
                          {v.month.calls}/{v.limits.MONTH ?? "—"}
                        </>
                      )}
                      {name === "Claude" && (
                        <small>
                          Tokeny wejścia / wyjścia w miesiącu{" "}
                          {v.month.input_tokens} / {v.month.output_tokens} ·
                          odpowiedzi z pomiarem {v.month.metered_responses}
                          {v.cost?.month
                            ? " · szacunek z rezerwą " + v.cost.month + " USD"
                            : " · koszt nieznany"}
                        </small>
                      )}
                    </p>
                  ))}
                </details>
                <details>
                  <summary>Powiadomienia na urządzeniu</summary>
                  <small>
                    Włącz także alerty poniżej. Na iPhonie otwórz aplikację z
                    ekranu początkowego. Wymaga prywatnego HTTPS.
                  </small>
                  <button
                    onClick={() =>
                      run(async () => {
                        const key = await api("live/push/key");
                        const ok = await connectPush(
                          key.public_key,
                          (sub: { endpoint: string }) =>
                            api("live/push/subscribe", {
                              endpoint: sub.endpoint,
                            }),
                        );
                        say(
                          ok
                            ? "Urządzenie zarejestrowane."
                            : "Brak zgody na powiadomienia.",
                        );
                      })
                    }
                  >
                    Zarejestruj urządzenie
                  </button>
                  <button
                    onClick={() =>
                      run(async () => {
                        const sub = await (
                          await navigator.serviceWorker.ready
                        ).pushManager.getSubscription();
                        if (sub) {
                          await api("live/push/unsubscribe", {
                            endpoint: sub.endpoint,
                          });
                          await sub.unsubscribe();
                        }
                        say("Wyłączono na urządzeniu.");
                      })
                    }
                  >
                    Wyłącz na urządzeniu
                  </button>
                </details>
                <h2>Alerty w aplikacji</h2>
                <small>
                  Sprawdzane przy pobieraniu wiadomości. Godziny ciszy w UTC.
                </small>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    run(() => notifications("live/alerts", rules));
                  }}
                >
                  <label>
                    <input
                      type="checkbox"
                      checked={rules.enabled}
                      onChange={(e) =>
                        change({ ...rules, enabled: e.target.checked })
                      }
                    />{" "}
                    Włącz alerty
                  </label>
                  {(
                    [
                      "minimum",
                      "quiet_from",
                      "quiet_until",
                      "daily_limit",
                    ] as const
                  ).map((key, i) => (
                    <label key={key}>
                      {
                        [
                          "Próg ważności",
                          "Cisza od",
                          "Cisza do",
                          "Limit dzienny",
                        ][i]
                      }
                      <input
                        type="number"
                        min={i === 3 ? 1 : 0}
                        max={[1, 23, 23, 20][i]}
                        step={i ? 1 : 0.01}
                        required
                        value={rules[key]}
                        onChange={(e) =>
                          change({ ...rules, [key]: Number(e.target.value) })
                        }
                      />
                    </label>
                  ))}
                  <button className="primary">Zapisz ustawienia</button>
                </form>
                {!alerts.length && <p>Brak alertów.</p>}
                {alerts.map((x) => (
                  <article key={x.uid}>
                    {media(x.title)}
                    {x.title} · {pct(x.importance)}
                    {!x.read && (
                      <button
                        className="card full"
                        onClick={() =>
                          run(() =>
                            notifications("live/alerts/" + x.uid + "/read", {}),
                          )
                        }
                      >
                        Oznacz jako przeczytane
                      </button>
                    )}
                  </article>
                ))}
              </>
            )}
          </fieldset>
        </>
      )}
      {(!book || tab === 8) && version}
      {(busy || message) && (
        <p role="status">{busy ? "Pobieranie danych…" : message}</p>
      )}
    </div>
  );
}

type DailyPoint = {
  at: string;
  value: number;
  net: number;
  profit: number;
  twr: number | null;
};
function History({ run }: { run: (fn: () => Promise<void>) => Promise<void> }) {
  const [data, setData] = useState<{
    points: DailyPoint[];
    missing: number;
    unavailable: string[];
    first: string;
  }>();
  const [field, metric] = useState<"value" | "net" | "profit" | "twr">("value");
  const [period, choose] = useState("MAX");
  const points = data?.points ?? [];
  const end = points.at(-1)?.at;
  const ranges: Record<string, DailyPoint[]> = {};
  if (end && points.length > 1) {
    const last = Date.parse(end);
    for (const [label, days] of Object.entries({
      "1D": 1,
      "1W": 7,
      "1M": 30,
      "3M": 90,
      "6M": 180,
      YTD: (last - Date.parse(end.slice(0, 4) + "-01-01")) / 86400000,
      "1Y": 365,
    })) {
      const start = last - days * 86400000;
      const selection = points.filter((p) => Date.parse(p.at) >= start);
      if (selection.length >= 2 && Date.parse(selection[0].at) === start)
        ranges[label] = selection;
    }
    ranges[data?.first === points[0].at ? "ALL" : "MAX"] = points;
  }
  const current = ranges[period] ?? points;
  return (
    <details>
      <summary>Historia dzienna USD</summary>
      <p>Do 366 dni · EODHD i CoinGecko · pobranie zużywa limit API.</p>
      <button
        onClick={() => run(async () => setData(await api("live/history", {})))}
      >
        Przelicz historię
      </button>
      {data && (
        <>
          <p>
            {points.length} wycen · pominięte dni bez kompletu cen (w tym
            weekendy) {data.missing}
          </p>
          {data.unavailable.length > 0 && (
            <p role="status">
              Brak aktualnych danych · {data.unavailable.join(", ")}
            </p>
          )}
          {points.length > 1 && (
            <>
              <div>
                {Object.keys(ranges).map((k) => (
                  <button
                    key={k}
                    aria-pressed={ranges[k] === current}
                    onClick={() => choose(k)}
                  >
                    {k}
                  </button>
                ))}
              </div>
              <label>
                Miara od początku księgi
                <select
                  value={field}
                  onChange={(e) => metric(e.target.value as typeof field)}
                >
                  <option value="value">Wartość USD</option>
                  <option value="net">Wpłaty netto USD</option>
                  <option value="profit">Wynik USD</option>
                  <option value="twr">TWR %</option>
                </select>
              </label>
              {current.some((p) => p[field] == null) ? (
                <p>Brak wycen sprzed przepływów do obliczenia TWR.</p>
              ) : (
                <>
                  <strong>
                    {field === "twr"
                      ? current.at(-1)!.twr!.toFixed(2) + "%"
                      : money(current.at(-1)![field])}
                  </strong>
                  <Line
                    values={current.map((p) => p[field]!)}
                    dates={current.map((p) => p.at)}
                  />
                </>
              )}
              <small>
                Oś obejmuje tylko dostępne obserwacje. Kursy transakcji pochodzą
                z księgi. Uzgodnij splity i dywidendy przed interpretacją.
              </small>
            </>
          )}
        </>
      )}
    </details>
  );
}

function Events({
  asset,
  run,
}: {
  asset: string;
  run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const [data, show] = useState<{
    status: string;
    missing: string[];
    items: {
      kind: string;
      date: string;
      payment?: string;
      ratio?: string;
      amount?: string;
      currency?: string;
      observed: string;
      adjusted?: boolean;
    }[];
  }>();
  return (
    <details>
      <summary>Zdarzenia spółki</summary>
      <p>
        EODHD · wybrane akcje USD. Uzgodnij z wyciągiem brokera. Zdarzenia nie
        zmieniają księgi. Przejęcia i wydzielenia wymagają ręcznego rozliczenia.
      </p>
      <button
        onClick={() =>
          run(async () =>
            show(
              await api(
                "live/actions?asset_id=" + encodeURIComponent(asset),
                {},
              ),
            ),
          )
        }
      >
        Pobierz kalendarz · do 3 zapytań
      </button>
      {data && (
        <>
          <p>
            {data.status === "invalid"
              ? "Brak mapowania EODHD"
              : data.missing.length
                ? "Nie odświeżono · " + data.missing.join(", ")
                : "Zdarzenia · " + data.items.length}
          </p>
          {data.items.map((r) => (
            <p key={r.kind + r.date}>
              {r.date} ·{" "}
              {r.kind === "earnings"
                ? "Publikacja wyników"
                : r.kind === "splits"
                  ? "Split " + r.ratio
                  : "Ex-dividend " +
                    r.amount +
                    " " +
                    r.currency +
                    (r.adjusted ? " (skorygowana)" : "") +
                    " · wypłata " +
                    (r.payment || "brak daty")}
              <br />
              <small>Pobrano {date(r.observed)}</small>
            </p>
          ))}
        </>
      )}
    </details>
  );
}

function Diagnostics({
  run,
}: {
  run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const [checks, show] = useState<
    {
      name: string;
      configured: boolean;
      checked?: string;
      validated?: boolean;
    }[]
  >([]);
  return (
    <>
      <button onClick={() => run(async () => show(await api("integrations")))}>
        Sprawdź stan integracji
      </button>
      <small>
        Test odpyta wybraną usługę i może zużyć limit. Dla AI sprawdza tylko
        dostępność modelu.
      </small>
      {checks.map((c) => (
        <p key={c.name}>
          {c.name} ·{" "}
          {!c.configured
            ? "Brak konfiguracji"
            : c.validated === true
              ? "Potwierdzono"
              : c.validated === false
                ? "Nie potwierdzono"
                : "Brak testu"}{" "}
          {c.checked && date(c.checked)}
          {c.configured && (
            <button
              onClick={() =>
                run(async () =>
                  show(
                    await api(
                      "integrations/test/" + encodeURIComponent(c.name),
                      {},
                    ),
                  ),
                )
              }
            >
              Testuj {c.name}
            </button>
          )}
        </p>
      ))}
    </>
  );
}

type AuditRow = {
  uid: string;
  state: string;
  reason: string | null;
  at: string;
  trade: Book["trades"][number];
};
function Audit({ run }: { run: (fn: () => Promise<void>) => Promise<void> }) {
  const [data, show] = useState<{
    current: AuditRow[];
    previous: AuditRow[];
  }>();
  return (
    <details>
      <summary>Dziennik zmian</summary>
      <button onClick={() => run(async () => show(await api("live/journal")))}>
        Pobierz ostatnie wpisy i wersje
      </button>
      {data &&
        [...data.current, ...data.previous].map(
          ({ uid, state, reason, at, trade }, i) => (
            <article key={i}>
              <strong>
                {state === "active"
                  ? "Aktywna"
                  : state === "cancelled"
                    ? "Anulowana"
                    : "Zastąpiona"}{" "}
                · {trade.asset_id}
              </strong>
              <p>
                {labels[trade.kind]} · {trade.quantity}{" "}
                {trade.price && " × " + trade.price} {trade.currency} · FX{" "}
                {trade.fx_usd} · prowizja {trade.fee}
              </p>
              <small>
                Operacja {date(trade.at)} · {uid}
              </small>
              <small>
                {state === "superseded" ? "Zastąpiono" : "Zapisano"}{" "}
                {at ? date(at) : "—"} · {reason || "wpis początkowy"}
              </small>
            </article>
          ),
        )}
    </details>
  );
}

function EventStudy({
  asset,
  category,
  run,
}: {
  asset: string;
  category: string;
  run: (fn: () => Promise<void>) => Promise<void>;
}) {
  const [result, set] = useState<{
    status: string;
    benchmark: string;
    count: number;
    candidates: number;
    horizon: number;
    caar: number[];
    interval: number[];
  }>();
  return (
    <details>
      <summary>Badanie reakcji · {asset}</summary>
      <p>
        Analiza retrospektywna całego archiwum, także po publikacji tego
        nagłówka. Odrębna od analogii znanych w chwili publikacji.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const n = new FormData(e.currentTarget).get("sessions");
          run(async () =>
            set(
              await api(
                "live/factory/study?" +
                  new URLSearchParams({ asset, category, horizon: String(n) }),
              ),
            ),
          );
        }}
      >
        <label>
          Wspólne obserwacje
          <select name="sessions" defaultValue="5">
            {[1, 5, 10, 20, 60].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <button>Oblicz reakcję z archiwum</button>
      </form>
      {result && (
        <>
          <p>
            {result.benchmark} · {result.horizon} obserwacji · próba{" "}
            {result.count} z {result.candidates}
          </p>
          {result.status === "descriptive_only" ? (
            <>
              <Line
                dates={result.caar.map((_, i) => "D+" + (i + 1))}
                values={result.caar.map((x) => 100 * x)}
              />
              <p>
                Średnia skumulowana nadwyżka względem modelu{" "}
                {pct(result.caar.at(-1))} · przedział bootstrap 95%{" "}
                {result.interval.map((x) => pct(x)).join(" – ")}
              </p>
              <small>
                Model liniowy na 120 wcześniejszych zwrotach. Wynik opisowy, bez
                korekty na wiele porównań. Nie dowodzi przyczynowości.
              </small>
            </>
          ) : (
            <small>
              Minimum 10 rozłącznych okien i pełna historia instrumentu oraz
              benchmarku.
            </small>
          )}
        </>
      )}
    </details>
  );
}
