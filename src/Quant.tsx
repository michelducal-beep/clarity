import { useState, useMemo } from "react";
import { api } from "./services.js";
import { catalog, market } from "./risk.js";
import { diversity, shift } from "./diversification.js";

const percent = (v: number | null) =>
  v == null ? "—" : (v * 100).toFixed(1) + "%";
const money = (v: number) =>
  v.toLocaleString("pl-PL", { maximumFractionDigits: 0 }) + " zł";
const labels = ["Sektor / klasa", "Region", "Waluta notowania"];
const dimensions = ["Kapitał i ryzyko", "Niezależność ruchów", "Ekspozycje"];
type Risk = {
  effective: number | null;
  drawdown: number;
  es: number;
  var: number;
  regime: number | null;
  beta: number | null;
  worst: number;
  estimates: Record<string, number>;
  realized: number;
  train: number;
  tail_days: number;
  clusters: number[][] | null;
  variance_shares: number[] | null;
  downside_corr: (number | null)[][] | null;
};
type Outcome = {
  history: { month: number; real: number[][] }[];
  paths: number;
  depleted: number[];
  seed: number;
};
function Request<T>({
  path,
  body,
  title,
  view,
}: {
  path: string;
  body: object;
  title: string;
  view: (result: T) => React.ReactNode;
}) {
  const [state, set] = useState<T | string | null>(null);
  return (
    <>
      <button
        className="card full"
        disabled={state === "Obliczanie…"}
        onClick={async () => {
          set("Obliczanie…");
          try {
            set(await api(path, body));
          } catch {
            set(
              "Brak wyniku. Sprawdź połączenie z lokalnym serwerem i parametry.",
            );
          }
        }}
      >
        {title}
      </button>
      <div role="status">
        {typeof state === "string" ? state : state && view(state)}
      </div>
    </>
  );
}
export function Quant({ w }: { w: number[] }) {
  const [weights, adjust] = useState([40, 35, 25]);
  const r = useMemo(() => diversity(w, weights), [w, weights]);
  const largest = w.indexOf(Math.max(...w));
  const ids = w.flatMap((v, i) => (v ? [i] : []));
  return (
    <section>
      <h2>Clarity Diversification Score</h2>
      <div className="card">
        <small>Eksperymentalny · dane syntetyczne</small>
        <h1>{r.score}/100</h1>
        <p>
          Pokrycie {percent(r.coverage)} · wrażliwość {r.low}–{r.high}
        </p>
        <p>
          {catalog[largest].id} obejmuje {percent(w[largest])} kapitału.
          Najsłabszy wymiar to{" "}
          {dimensions[r.values.indexOf(Math.min(...r.values))].toLowerCase()}.
        </p>
        <details>
          <summary>Składniki i wagi</summary>
          <small>
            Średnia ważona z uwzględnieniem pokrycia. Zmieniamy pojedynczo każdą
            wagę o ±20% dla zakresu wrażliwości. Więcej punktów oznacza mniejszą
            koncentrację w modelu.
          </small>
          {weights.map((x, i) => (
            <label key={i}>
              {dimensions[i]} · {Math.round(100 * r.values[i])} pkt · waga {x}
              <input
                type="range"
                min="1"
                max="100"
                value={x}
                onChange={(e) =>
                  adjust(weights.map((v, j) => (i === j ? +e.target.value : v)))
                }
              />
            </label>
          ))}
        </details>
        <details>
          <summary>Ekspozycje i wspólne pozycje</summary>
          <small>
            Uproszczony skład ETF do symulacji. Dane rzeczywiste z importu są
            liczone oddzielnie.
          </small>
          {r.breakdown.map((d, i) => (
            <div key={i}>
              <p>
                {labels[i]} · pokrycie {percent(d.coverage)}
              </p>
              <small>
                {Object.entries(d.groups)
                  .map(([k, v]) => k + " " + percent(Number(v)))
                  .join(" · ") || "Brak danych"}
              </small>
            </div>
          ))}
          <p>
            Bezpośrednio i przez ETF · NVDA {percent(r.combined[0])}, AAPL{" "}
            {percent(r.combined[1])}
          </p>
        </details>
      </div>
      <Request<Risk>
        key={w.join()}
        title="Ryzyko skrajne i porównanie modeli · API"
        path="lab/risk"
        body={{
          weights: ids.map((i) => w[i]),
          returns: market.map((row) => ids.map((i) => row[i])),
          benchmark: market.map((row) => row[1]),
        }}
        view={(x) => (
          <div className="card">
            <p>
              Obsunięcie {percent(x.drawdown)} · najgorsza sesja{" "}
              {percent(x.worst)}
            </p>
            <p>
              Strata dzienna · VaR 95% {percent(x.var)}, ES {percent(x.es)}
            </p>
            <p>
              Niezależne źródła ryzyka PCA · {x.effective?.toFixed(2) ?? "—"}
            </p>
            <p>
              Pierwsza składowa · {percent(x.variance_shares?.[0] ?? null)}{" "}
              wariancji
            </p>
            <p>
              Zmienność 21 sesji względem całej próby · ×
              {x.regime?.toFixed(2) ?? "—"}
            </p>
            {x.clusters && (
              <p>
                Najbliższa para ·{" "}
                {x.clusters[0]
                  .slice(0, 2)
                  .map((i) => catalog[ids[i]].id)
                  .join(" / ")}{" "}
                · korelacja w dniach spadku SPY ({x.tail_days}){" "}
                {x.downside_corr?.[x.clusters[0][0]][x.clusters[0][1]]?.toFixed(
                  2,
                ) ?? "—"}
              </p>
            )}
            <h2>Test na ostatnich 20% próby</h2>
            <small>
              Modele dopasowane na {x.train} sesjach. Zmienność roczna z
              pozostałych sesji {percent(x.realized)}.
            </small>
            {Object.entries(x.estimates).map(([k, v]) => (
              <p className="row" key={k}>
                {k === "sample" ? "Próba" : k}
                <b>{percent(v)}</b>
              </p>
            ))}
          </div>
        )}
      />
    </section>
  );
}

export function Future({ w, total }: { w: number[]; total: number }) {
  const [id, pick] = useState(2);
  const [cfg, set] = useState({
    target: 20,
    extra: 0,
    flow: 0,
    fee: 0.5,
    inflation: 3,
    months: 60,
    block: 20,
    rebalance: 1,
    shock: 0,
    seed: 42,
  });
  const initial = total || 124580;
  const target = shift(w, id, cfg.target / 100, cfg.extra, initial);
  const before = useMemo(() => diversity(w), [w]);
  const after = useMemo(
    () => target && diversity(target),
    [w, id, cfg.target, cfg.extra, total],
  );
  function field(
    k: keyof typeof cfg,
    label: string,
    min: number,
    max: number,
    step = 1,
  ) {
    return (
      <label>
        {label}
        <input
          type="number"
          step={step}
          min={min}
          max={max}
          defaultValue={cfg[k]}
          onBlur={(e) => {
            e.currentTarget.value = String(cfg[k]);
          }}
          onChange={(e) => {
            const value = e.currentTarget.valueAsNumber;
            if (
              Number.isFinite(value) &&
              Math.abs(value / step - Math.round(value / step)) < 1e-6
            )
              set({ ...cfg, [k]: Math.min(max, Math.max(min, value)) });
          }}
        />
      </label>
    );
  }
  return (
    <details>
      <summary>Future Lab · zmiana wagi, koszty i przepływy</summary>
      <p>
        Osobny wariant od bieżącego portfela. Kapitał początkowy{" "}
        {money(initial)}.
      </p>
      <label>
        Pozycja
        <select value={id} onChange={(e) => pick(+e.target.value)}>
          {catalog.map((a, i) => (
            <option key={i} value={i}>
              {a.id}
            </option>
          ))}
        </select>
      </label>
      {field("extra", "Nowy kapitał na pozycję (PLN)", 0, 1e9)}
      {cfg.extra === 0 ? (
        field("target", "Docelowy udział (%) · 0 usuwa pozycję", 0, 100)
      ) : (
        <p>
          Wariant po zmianie otrzymuje dodatkowy kapitał. Porównanie kwot
          obejmuje różnicę wpłat.
        </p>
      )}
      {after && target ? (
        <>
          <p>
            Udział {percent(w[id])} → {percent(target[id])}.{" "}
            {cfg.extra === 0
              ? "Pozostałe pozycje zmieniają się proporcjonalnie."
              : "Liczba jednostek innych aktywów pozostaje bez zmian."}
          </p>
          <p>
            Wynik testowy {before.score} → {after.score} · HHI{" "}
            {before.capital.toFixed(2)} → {after.capital.toFixed(2)}
          </p>
          <p>
            Zmienność {percent(before.risk.vol)} → {percent(after.risk.vol)} ·
            wkład {catalog[id].id} {percent(before.risk.parts[id])} →{" "}
            {percent(after.risk.parts[id])}
          </p>
          {before.breakdown.map((d, i) => (
            <details key={i}>
              <summary>{labels[i]} · porównanie</summary>
              {Array.from(
                new Set([
                  ...Object.keys(d.groups),
                  ...Object.keys(after.breakdown[i].groups),
                ]),
              ).map((k) => (
                <p key={k}>
                  {k} · {percent(Number(Reflect.get(d.groups, k) ?? 0))} →{" "}
                  {percent(
                    Number(Reflect.get(after.breakdown[i].groups, k) ?? 0),
                  )}
                </p>
              ))}
            </details>
          ))}
          {field("months", "Horyzont w miesiącach", 1, 360)}
          {field(
            "flow",
            "Miesięczna wpłata (+) lub wypłata (−) w PLN",
            -1e9,
            1e9,
          )}
          {field("inflation", "Roczna inflacja (%)", -20, 100, 0.1)}
          {field("fee", "Roczna opłata (%)", 0, 20, 0.1)}
          {field("shock", "Początkowy spadek wartości (%)", 0, 95)}
          {field("block", "Długość bloku · 1 losuje pojedyncze sesje", 1, 60)}
          {field("seed", "Ziarno losowania", 0, 99999999)}
          <label>
            Przywracanie wag
            <select
              value={cfg.rebalance}
              onChange={(e) => set({ ...cfg, rebalance: +e.target.value })}
            >
              {[0, 1, 3, 12].map((x, i) => (
                <option key={x} value={x}>
                  {["Nigdy", "Co miesiąc", "Co kwartał", "Co rok"][i]}
                </option>
              ))}
            </select>
          </label>
          <Request<Outcome>
            key={JSON.stringify([cfg, id, w, initial])}
            title="Porównaj symulacje · lokalne API"
            path="lab/future"
            body={{
              ...cfg,
              initial,
              weights: w,
              target,
              returns: market,
              shock: -cfg.shock / 100,
              fee: cfg.fee / 100,
              inflation: cfg.inflation / 100,
            }}
            view={(r) => (
              <div className="card">
                <small>
                  Kwoty realne w PLN · {r.paths} wspólnych ścieżek
                  syntetycznych. P10 / mediana / P90.
                </small>
                {r.history.at(-1)!.real.map((row, i) => (
                  <p key={i}>
                    {i ? "Po zmianie" : "Obecnie"} ·{" "}
                    {row.map(money).join(" / ")}
                    <br />
                    Wyczerpanie środków · {r.depleted[i]} ścieżek
                  </p>
                ))}
                <details>
                  <summary>Mediany w czasie</summary>
                  {r.history.map((h) => (
                    <p key={h.month}>
                      {h.month} mies. ·{" "}
                      {h.real.map((x) => money(x[1])).join(" → ")}
                    </p>
                  ))}
                </details>
              </div>
            )}
          />
        </>
      ) : (
        <p>Przy jednej pozycji wybierz inne aktywo jako odbiorcę kapitału.</p>
      )}
    </details>
  );
}
