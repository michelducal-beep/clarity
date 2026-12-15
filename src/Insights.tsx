import { Action, Bars, Mark, Pairs, Story, media } from "./Identity";
import { Band } from "./ImpactPanel";
import type { Detail } from "./Live";
import { useState } from "react";
import type { Book, Report, Item } from "./Live";
import { api } from "./services.js";
import "./insights.css";

const pct = (v: number | null | undefined) =>
  v == null ? "—" : (v * 100).toFixed(2) + "%";
const money = (v: number | null) =>
  v == null
    ? "—"
    : v.toLocaleString("en-US", { style: "currency", currency: "USD" });
const signed = (v: number) => (v > 0 ? "+" : "") + v.toFixed(2);
export type Replay = {
  count: number;
  median?: number;
  low?: number;
  high?: number;
  worst?: WindowReturn;
  best?: WindowReturn;
};
type WindowReturn = { start: string; end: string; change: number };
export type Summary = {
  as_of: string;
  observations: number;
  replay?: Replay;
  metrics?: {
    exposures?: Record<string, Record<string, number>>;
    diversification_score: number | null;
    drawdown: number;
    stress_score: number | null;
    volatility: number;
    capital_hhi: number;
  };
};

export function Quarter({
  summary,
  open,
}: {
  summary?: Summary;
  open: () => void;
}) {
  const r = summary?.replay;
  return (
    <article>
      <b>Historyczne wyniki · 90 dni</b>
      {r?.median != null ? (
        <>
          <div className="quartiles">
            {[
              ["25%", r.low],
              ["Mediana", r.median],
              ["75%", r.high],
            ].map(([label, v]) => (
              <div key={label}>
                {label}
                <strong>{pct(Number(v))}</strong>
              </div>
            ))}
          </div>
          {[r.worst, r.best].map(
            (x, i) =>
              x && (
                <p key={i}>
                  {i ? "Najlepszy" : "Najsłabszy"} okres ·{" "}
                  <b>{pct(x.change)}</b>
                  <small>
                    {x.start} – {x.end}
                  </small>
                </p>
              ),
          )}
          <small>
            {r.count} nakładających się okien do {summary?.as_of}. Środkowa
            połowa wyników mieściła się między podanymi kwartylami. Okna są
            zależne. Stałe wagi, bez kosztów i gotówki.
          </small>
        </>
      ) : (
        <>
          <small>
            Potrzeba co najmniej 30 okien po 90 dni.{" "}
            {r ? "Dostępne okna · " + r.count : "Brak aktualnego raportu."}
          </small>
          <button className="full" onClick={open}>
            Sprawdź analizę ryzyka ›
          </button>
        </>
      )}
    </article>
  );
}

export function FutureLab({
  book,
  summary,
  navigate,
}: {
  book: Book;
  summary?: Summary;
  navigate: (n: number) => void;
}) {
  const entries = Object.entries(book.weights).sort((a, b) => b[1] - a[1]);
  const [asset, choose] = useState(entries[0]?.[0] ?? "");
  const [shock, set] = useState(-10),
    [rest, change] = useState(0);
  const w = book.weights[asset] ?? 0;
  const invested = book.holdings.reduce((s, h) => s + (h.value_usd ?? 0), 0);
  const delta = (shock * w + rest * (1 - w)) / 100;
  return (
    <div className="lab">
      <div className="segments">
        <button onClick={() => navigate(6)}>Symulator</button>
        <button aria-pressed>Test stresu</button>
        <button onClick={() => navigate(10)}>Scenariusze</button>
        <button onClick={() => navigate(9)}>Alokacja</button>
      </div>
      <p>Sprawdź, jak jednoczesna zmiana cen wpłynęłaby na obecną wycenę.</p>
      {book.status === "success" &&
      entries.length > 0 &&
      book.total_usd != null ? (
        <article>
          <b>
            <Mark id={asset} />
            Test odporności
          </b>
          <label>
            Pozycja
            <select value={asset} onChange={(e) => choose(e.target.value)}>
              {entries.map(([id, weight]) => (
                <option key={id} value={id}>
                  {id} · {pct(weight)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Zmiana ceny {asset} · {shock}%
            <input
              aria-label="Zmiana ceny pozycji"
              type="range"
              min="-100"
              max="100"
              value={shock}
              onChange={(e) => set(+e.target.value)}
            />
          </label>
          {entries.length > 1 && (
            <label>
              Pozostałe pozycje · {rest}%
              <input
                aria-label="Zmiana pozostałych pozycji"
                type="range"
                min="-100"
                max="100"
                value={rest}
                onChange={(e) => change(+e.target.value)}
              />
            </label>
          )}
          <div aria-live="polite">
            <small>Wartość po zmianie</small>
            <strong className="wealth">
              {money(book.total_usd + invested * delta)}
            </strong>
            <b className={delta < 0 ? "adverse" : delta > 0 ? "favorable" : ""}>
              {money(invested * delta)} ·{" "}
              {pct(
                book.total_usd > 0 ? (invested * delta) / book.total_usd : null,
              )}
            </b>
          </div>
          <small>
            Test warunkowy. Ustawiasz zmianę cen w USD. Gotówka pozostaje bez
            zmian. Bez realizacji transakcji.
          </small>
          <button
            onClick={() => {
              set(0);
              change(0);
            }}
          >
            Wyzeruj zmiany
          </button>
        </article>
      ) : (
        <small>Test wymaga wycenionych pozycji.</small>
      )}
      <Quarter summary={summary} open={() => navigate(2)} />
      <button className="actionRow" onClick={() => navigate(9)}>
        Porównaj alokacje ›
      </button>
      <button className="actionRow" onClick={() => navigate(2)}>
        Ryzyko i dane makroekonomiczne ›
      </button>
      <button className="actionRow" onClick={() => navigate(3)}>
        Reakcje na wydarzenia ›
      </button>
    </div>
  );
}

export function Comparison({ report }: { report: Report }) {
  const before = report.metrics,
    after = report.after?.metrics;
  if (!before || !after || report.status !== "success") return null;
  const measures: [
    string,
    number | null,
    number | null,
    number,
    number,
    string,
  ][] = [
    [
      "Dywersyfikacja",
      before.diversification_score,
      after.diversification_score,
      1,
      1,
      "pkt",
    ],
    ["Koncentracja HHI", before.capital_hhi, after.capital_hhi, 100, -1, "pp."],
    ["Zmienność roczna", before.volatility, after.volatility, 100, -1, "pp."],
    ["Maks. obsunięcie", before.drawdown, after.drawdown, 100, 1, "pp."],
  ];
  const change = after.volatility - before.volatility;
  return (
    <>
      <article className="compare">
        <b>Wpływ na portfel</b>
        <small>
          Zmiana po symulacji · {report.observations} wspólnych zwrotów
        </small>
        <div className="impactCompare">
          {before.diversification_score != null &&
            after.diversification_score != null && (
              <div>
                <svg
                  viewBox="0 0 150 112"
                  role="img"
                  aria-label="Dywersyfikacja po symulacji"
                >
                  {["#1b3853", "#1197ff"].map((c, i) => (
                    <path
                      key={c}
                      d="M17 84 A60 60 0 1 1 133 84"
                      pathLength="100"
                      strokeDasharray={
                        i ? after.diversification_score + " 100" : undefined
                      }
                      stroke={c}
                      strokeWidth="11"
                      fill="none"
                    />
                  ))}
                  <text
                    x="75"
                    y="65"
                    textAnchor="middle"
                    fill="white"
                    fontSize="21"
                  >
                    {after.diversification_score.toFixed(1)}
                  </text>
                  <text
                    x="75"
                    y="83"
                    textAnchor="middle"
                    fill="#aacadd"
                    fontSize="10"
                  >
                    na 100
                  </text>
                </svg>
                <small>Dywersyfikacja po zmianie</small>
              </div>
            )}
          <div>
            {measures.map(([title, a, b, scale, sign, unit]) => {
              if (a == null || b == null) return null;
              const d = (b - a) * scale;
              return (
                <div key={title} className="difference">
                  <span>{title}</span>
                  <b
                    className={
                      Math.abs(d) < 0.005
                        ? ""
                        : d * sign > 0
                          ? "favorable"
                          : "adverse"
                    }
                  >
                    {Math.abs(d) < 0.005 ? "bez zmian" : signed(d) + " " + unit}
                  </b>
                </div>
              );
            })}
          </div>
        </div>
      </article>
      <article className="takeaway">
        <b>Wniosek</b>
        <p>
          Przy nowych wagach historyczna zmienność roczna{" "}
          {Math.abs(change) < 0.00005
            ? "pozostała na podobnym poziomie."
            : (change > 0 ? "wzrosła" : "spadła") +
              " z " +
              pct(before.volatility) +
              " do " +
              pct(after.volatility) +
              "."}
        </p>
        <small>Te same daty i stałe wagi. Wyniki nie prognozują zysku.</small>
      </article>
    </>
  );
}

type Reply = {
  tools?: {
    event?: Detail["context"] & {
      title: string;
      summary: string;
      scenarios: string[];
    };
    simulation?: Report;
  };
  answer: string | null;
  sources: Record<string, Record<string, unknown>>;
};
export type Turn = Reply & {
  question: string;
  weights: Record<string, number>;
  snapshot: string;
  stamp: string;
  asset?: string;
  eventId?: string;
};
const names: Record<string, string> = {
  portfel: "Portfel USD",
  wagi: "Wagi bez gotówki",
  historia: "Analiza historyczna",
  at: "Wycena",
  total_usd: "Wartość USD",
  positions: "Pozycje",
  title: "Tytuł",
  source: "Źródło",
  exposure: "Ekspozycja",
  published: "Publikacja",
  as_of: "Stan na",
  observations: "Obserwacje",
  low: "Dolny kwartyl",
  high: "Górny kwartyl",
  median: "Mediana",
  count: "Liczba okien",
  start: "Początek",
  end: "Koniec",
  change: "Zmiana",
  replay: "Okna historyczne",
  best: "Najlepszy okres",
  worst: "Najsłabszy okres",
  metrics: "Miary",
  volatility: "Zmienność",
  drawdown: "Obsunięcie",
  capital_hhi: "HHI",
  stress_score: "Stres",
  diversification_score: "Dywersyfikacja",
};
function Evidence({
  data,
  weights = false,
}: {
  data: Record<string, unknown>;
  weights?: boolean;
}) {
  return (
    <>
      {Object.entries(data).map(([k, v]) =>
        v && typeof v === "object" ? (
          <div key={k}>
            <b>{Object.hasOwn(names, k) ? names[k] : k}</b>
            <Evidence data={v as Record<string, unknown>} />
          </div>
        ) : (
          <p key={k}>
            {Object.hasOwn(names, k) ? names[k] : k} ·{" "}
            {v == null
              ? "—"
              : typeof v === "number"
                ? weights ||
                  [
                    "volatility",
                    "drawdown",
                    "exposure",
                    "change",
                    "low",
                    "high",
                    "median",
                  ].includes(k)
                  ? pct(v)
                  : Number(v.toFixed(5))
                : String(v)}
          </p>
        ),
      )}
    </>
  );
}
export function Chat({
  book,
  news,
  turns,
  update,
  run,
  focus,
  selected,
  simulation,
  history,
  remember,
  navigate,
  openResult,
}: {
  book: Book;
  news: Item[];
  turns: Turn[];
  update: (x: Turn[]) => void;
  run: (f: () => Promise<void>) => void;
  focus: string;
  selected: string;
  simulation?: Report;
  history: Turn[][];
  remember: (h: Turn[][]) => void;
  navigate: (n: number, id?: string) => void;
  openResult: (id: string, r: Report) => void;
}) {
  const initial = news.find((x) => x.id === focus);
  const [context, changeContext] = useState(
    initial
      ? "event:" + focus
      : focus === "@simulation"
        ? "simulate"
        : "portfolio",
  );
  const [draft, write] = useState(
    initial
      ? "Jak to wydarzenie wpływa na moje pozycje?"
      : focus === "@simulation"
        ? "Jak zmieni się ryzyko portfela?"
        : "",
  );
  const lead = Object.entries(book.weights).sort((a, b) => b[1] - a[1])[0];
  const funding = focus === "@simulation" ? simulation?.funding : "additional";
  const [asset, setAsset] = useState(selected || lead?.[0] || "");
  const [amount, amountChanged] = useState(
    String(simulation?.amount_usd ?? ""),
  );
  const [progress, setProgress] = useState(false);
  const eventId = context.startsWith("event:") ? context.slice(6) : undefined;
  const holding = context.startsWith("asset:") ? context.slice(6) : undefined;
  const purchase = context === "simulate";
  const snapshot = JSON.stringify([book.as_of, book.weights]);
  function switchTo(thread: Turn[]) {
    document.querySelector(".threads details")?.removeAttribute("open");
    remember(
      [
        ...(turns.length ? [turns] : []),
        ...history.filter((t) => t !== thread),
      ].slice(0, 8),
    );
    update(thread);
    write("");
    changeContext("portfolio");
  }
  function ask(question: string) {
    run(async () => {
      setProgress(true);
      try {
        const result: Reply = await api("live/chat", {
          question,
          revision: book.revision,
          event_id: eventId,
          holding,
          simulation: purchase
            ? {
                asset_id: asset,
                amount_usd: Number(amount),
                funding: funding ?? "additional",
              }
            : undefined,
          previous: turns
            .slice(-2)
            .flatMap((t) => [t.question, t.answer ?? ""])
            .map((x) => x.slice(0, 600)),
        });
        update(
          [
            ...turns,
            {
              question,
              ...result,
              snapshot,
              stamp: book.as_of,
              asset: purchase ? asset : holding,
              eventId,
              weights: book.status === "success" ? book.weights : {},
            },
          ].slice(-12),
        );
        write("");
        requestAnimationFrame(() =>
          Array.from(document.querySelectorAll(".answers"))
            .at(-1)
            ?.scrollIntoView({ block: "start" }),
        );
      } finally {
        setProgress(false);
      }
    });
  }
  return (
    <div className="conversation">
      <div className="threads">
        <details>
          <summary>Historia ({history.length})</summary>
          {history.map((thread, i) => (
            <button key={i} onClick={() => switchTo(thread)}>
              {thread[0].question}
            </button>
          ))}
          {!history.length && (
            <small>Rozmowy są dostępne w tej karcie do zmiany księgi.</small>
          )}
        </details>
        <button onClick={() => switchTo([])}>＋ Nowa rozmowa</button>
      </div>
      {!turns.length && (
        <>
          <article className="today">
            <small>Twój portfel · {book.holdings.length} pozycji</small>
            <strong className="wealth">
              {money(book.status === "success" ? book.total_usd : null)}
            </strong>
            {lead && book.status === "success" && (
              <button onClick={() => changeContext("asset:" + lead[0])}>
                <Mark id={lead[0]} />
                Największy udział · {lead[0]}　{pct(lead[1])}
              </button>
            )}
          </article>
          <h2>Co warto sprawdzić?</h2>
          <Action
            icon={2}
            title="Koncentracja ryzyka"
            note={
              lead
                ? "Jak " + lead[0] + " wpływa na portfel?"
                : "Jakich danych brakuje?"
            }
            open={() => {
              changeContext(lead ? "asset:" + lead[0] : "portfolio");
              write(
                lead
                  ? "Co oznacza udział " + lead[0] + " dla koncentracji?"
                  : "Jakich danych brakuje?",
              );
            }}
          />
          {asset && (
            <Action
              icon={1}
              title="Symulacja zakupu"
              note={"Porównaj wagi przed i po · " + asset}
              open={() => {
                changeContext("simulate");
                write("Jak zmienią się wagi i zmienność?");
              }}
            />
          )}
          {news.slice(0, 2).map((x) => (
            <Story
              key={x.id}
              x={x}
              open={() => {
                changeContext("event:" + x.id);
                write("Jak to wydarzenie może wpłynąć na portfel?");
              }}
            />
          ))}
        </>
      )}
      {turns.map((t, i) => (
        <article className="answers" key={i}>
          <small>
            {t.snapshot !== snapshot ? "Poprzednia wycena" : "Stan portfela"} ·{" "}
            {new Date(t.stamp).toLocaleString("pl")}
          </small>
          <b>{t.question}</b>
          {t.asset && (
            <div>
              <Mark id={t.asset} />
              {t.asset}
            </div>
          )}
          {t.answer ? (
            <p>{t.answer}</p>
          ) : (
            <small>Ollama nie zwróciła odpowiedzi · tylko dane silnika</small>
          )}
          {t.answer && <small>Ollama · interpretacja do weryfikacji</small>}
          {t.tools?.simulation ? (
            <>
              <section className="simResult">
                <Comparison report={t.tools.simulation} />
                {t.tools.simulation.proposed && (
                  <Pairs a={t.weights} b={t.tools.simulation.proposed} />
                )}
              </section>
              {t.tools.simulation.status !== "success" && (
                <small>
                  Brak pełnych danych ryzyka · {t.tools.simulation.status}
                </small>
              )}
              {t.snapshot === snapshot && (
                <button
                  onClick={() => openResult(t.asset!, t.tools!.simulation!)}
                >
                  Otwórz symulację ›
                </button>
              )}
            </>
          ) : t.tools?.event ? (
            <>
              <b>
                {media(t.tools.event.title)}
                {t.tools.event.title}
              </b>
              <p>{t.tools.event.summary}</p>
              {t.tools.event.scenarios.map((v, i) => (
                <div className="condition" key={i}>
                  {v}
                </div>
              ))}
              <Band context={t.tools.event} />
              <button onClick={() => navigate(3, t.eventId)}>
                Wpływ wydarzenia ›
              </button>
            </>
          ) : (
            <Bars weights={t.weights} />
          )}
          <details>
            <summary>Dane z chwili pytania</summary>
            {Object.entries(t.sources).map(([key, data]) => (
              <div key={key}>
                <b>{Object.hasOwn(names, key) ? names[key] : key}</b>
                <Evidence data={data} weights={key === "wagi"} />
              </div>
            ))}
          </details>
          <button onClick={() => navigate(2)}>Analiza portfela ›</button>
          <button onClick={() => navigate(11)}>Future Lab ›</button>
          <button onClick={() => write("Jakie ograniczenia mają te wyniki?")}>
            Jakie są ograniczenia? ›
          </button>
        </article>
      ))}
      {turns.length > 0 && (
        <button onClick={() => update([])}>Wyczyść rozmowę</button>
      )}
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          if (draft.trim()) ask(draft.trim());
        }}
      >
        <select
          aria-label="Kontekst"
          value={context}
          onChange={(e) => changeContext(e.target.value)}
        >
          <option value="portfolio">Mój portfel</option>
          {Object.keys(book.weights).map((id) => (
            <option key={id} value={"asset:" + id}>
              {id}
            </option>
          ))}
          {news.map((x) => (
            <option key={x.id} value={"event:" + x.id}>
              {x.title}
            </option>
          ))}
          {asset && (
            <option value="simulate">
              Symulacja ·{" "}
              {funding === "cash"
                ? "gotówka"
                : funding === "rebalance"
                  ? "przesunięcie"
                  : "nowe środki"}
            </option>
          )}
        </select>
        {purchase && (
          <div className="order">
            <select
              aria-label="Pozycja do symulacji"
              value={asset}
              onChange={(e) => setAsset(e.target.value)}
            >
              {Array.from(
                new Set(
                  [...Object.keys(book.weights), selected].filter(Boolean),
                ),
              ).map((id) => (
                <option key={id}>{id}</option>
              ))}
            </select>
            <input
              aria-label="Kwota USD"
              placeholder="Kwota USD"
              type="number"
              step="any"
              min=".01"
              required
              value={amount}
              onChange={(e) => amountChanged(e.target.value)}
            />
          </div>
        )}
        <textarea
          aria-label="Zapytaj o portfel"
          rows={2}
          placeholder="Zapytaj o swój portfel…"
          value={draft}
          required
          maxLength={600}
          onChange={(e) => write(e.target.value)}
        />
        <button
          className="primary"
          aria-label="Zapytaj Clarity AI"
          disabled={!draft.trim()}
        >
          ↑
        </button>
        <small aria-live="polite">
          {progress
            ? "Oczekuję na wynik serwera…"
            : purchase
              ? "Przeliczenie może zużyć limit historii cen."
              : "Lokalnie · Ollama · ostatnie 2 wymiany"}
        </small>
      </form>
    </div>
  );
}

export function Breakdown({ report, mode }: { report: Report; mode: number }) {
  const [primary, select] = useState("");
  const m = report.metrics;
  if (!m) return null;
  const first = report.assets.includes(primary) ? primary : report.assets[0];
  const index = report.assets.indexOf(first);
  if (mode === 3) {
    if (report.assets.length < 2)
      return (
        <article>
          Do porównania korelacji potrzeba co najmniej dwóch różnych aktywów i
          wspólnej historii.
        </article>
      );
    return (
      <article>
        <label>
          Porównaj z instrumentem
          <select value={first} onChange={(e) => select(e.target.value)}>
            {report.assets.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
        </label>
        <small>
          Korelacja Pearsona · {report.observations} wspólnych zwrotów do{" "}
          {report.as_of}. Druga kolumna obejmuje najsłabsze 10% okresów
          portfela, jeśli próba wystarcza.
        </small>
        <div className="corr">
          <b>Pozycja</b>
          <span>Całość</span>
          <span>Stres</span>
        </div>
        {report.assets.map(
          (id, j) =>
            j !== index && (
              <div className="corr" key={id}>
                <b>{id}</b>
                <span>{m.correlation[index]?.[j]?.toFixed(2) ?? "—"}</span>
                <span>
                  {m.stress_correlations?.[index]?.[j]?.toFixed(2) ?? "—"}
                </span>
              </div>
            ),
        )}
        <small>
          Brak współczynnika oznacza zbyt mało danych lub zerową zmienność.
          Korelacje mogą się zmieniać.
        </small>
      </article>
    );
  }
  if (mode === 2)
    return (
      <article>
        <b>Ryzyko historyczne</b>
        {[
          ["Zmienność roczna", m.volatility],
          ["Maksymalne obsunięcie", m.drawdown],
          ["VaR 95% · okres", m.var_95],
          ["ES 95% · okres", m.es],
        ].map(([k, v]) => (
          <div key={k} className="difference">
            <span>{k}</span>
            <b>{pct(v as number)}</b>
          </div>
        ))}
        <small>
          Miary części zainwestowanej. {report.observations} zwrotów do{" "}
          {report.as_of}.
        </small>
      </article>
    );
  const sections =
    mode === 0 ? ["sector"] : ["sector", "country", "kind", "currency"];
  const titles: Record<string, string> = {
    sector: "Ekspozycja sektorowa",
    country: "Kraj",
    kind: "Klasa aktywów",
    currency: "Waluta notowania",
  };
  return (
    <>
      {sections.map((field) => {
        const entries = Object.entries(m.exposures?.[field] ?? {}).sort(
          (a, b) => b[1] - a[1],
        );
        if (!entries.length) return null;
        const coverage = entries.reduce(
          (s, [k, w]) => s + (k === "unknown" ? 0 : w),
          0,
        );
        return (
          <article key={field}>
            <b>{titles[field]}</b>
            <small>Pokrycie {pct(coverage)}</small>
            {entries.map(([name, value]) => (
              <div className="exposure" key={name}>
                <span>{name === "unknown" ? "Brak danych" : name}</span>
                <div>
                  <i style={{ width: pct(value) }} />
                </div>
                <b>{pct(value)}</b>
              </div>
            ))}
          </article>
        );
      })}
      {mode === 1 && (
        <article>
          <b>Koncentracja kapitału</b>
          <p>Efektywna liczba pozycji · {m.effective_holdings.toFixed(2)}</p>
          <p>HHI · {m.capital_hhi.toFixed(3)}</p>
          <small>
            Efektywna liczba to odwrotność sumy kwadratów udziałów. Zależy od
            wag, podczas gdy ocena dywersyfikacji uwzględnia też korelacje.
          </small>
        </article>
      )}
      {m.contributions && (
        <article>
          <b>Wkład do zmienności rocznej</b>
          {report.assets.map((name, i) => (
            <div className="difference" key={name}>
              <span>{name}</span>
              <b>{signed(100 * m.contributions![i])} pp.</b>
            </div>
          ))}
          <small>
            Ujemny wkład może częściowo równoważyć ryzyko innych pozycji.
          </small>
        </article>
      )}
    </>
  );
}

export function MiniHistory({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const base = Math.min(...values),
    range = Math.max(...values) - base;
  return (
    <svg
      role="img"
      aria-label="Względny przebieg cen w ostatnich wspólnych okresach"
      width="72"
      height="32"
      viewBox="0 0 72 32"
    >
      <polyline
        fill="none"
        stroke={values.at(-1)! >= values[0] ? "#00e7b5" : "#ff858d"}
        strokeWidth="2"
        points={values
          .map((v, i) =>
            [
              1 + (i * 70) / (values.length - 1),
              range ? 29 - (26 * (v - base)) / range : 16,
            ].join(","),
          )
          .join(" ")}
      />
    </svg>
  );
}

export function ReactionRange({
  path,
}: {
  path: { median: number[]; band_10_90: number[][] };
}) {
  const [cursor, move] = useState<number>();
  const [low, high] = path.band_10_90,
    mid = path.median,
    n = mid.length;
  if (
    n < 2 ||
    low?.length !== n ||
    high?.length !== n ||
    !mid.every(
      (v, i) =>
        [low[i], v, high[i]].every(Number.isFinite) &&
        low[i] <= v &&
        v <= high[i],
    )
  )
    return <small>Brak pełnego przedziału.</small>;
  const min = Math.min(0, ...low),
    max = Math.max(0, ...high);
  const x = (i: number) => 4 + (292 * i) / (n - 1),
    y = (v: number) =>
      max === min ? 60 : 108 - ((v - min) * 96) / (max - min);
  const points = (values: number[]) => values.map((v, i) => x(i) + "," + y(v));
  const i = Math.min(n - 1, cursor ?? n - 1);
  return (
    <div className="reaction">
      <svg
        viewBox="0 0 300 126"
        role="img"
        aria-label="Mediana i zakres od 10. do 90. percentyla nadwyżki względem benchmarku"
      >
        <path
          d={"M4 " + y(0) + "H296"}
          stroke="#7ea2c8"
          strokeDasharray="3 4"
        />
        <polygon
          points={[...points(low), ...points(high).reverse()].join(" ")}
          fill="#177bc9"
          fillOpacity=".42"
        />
        <polyline
          points={points(mid).join(" ")}
          fill="none"
          stroke="#e9faff"
          strokeWidth="2"
        />
        <path d={"M" + x(i) + " 8V112"} stroke="#66caff" />
        <circle cx={x(i)} cy={y(mid[i])} r="3" fill="#00d9fa" />
      </svg>
      <input
        type="range"
        min="0"
        max={n - 1}
        aria-label="Okres od wydarzenia"
        value={i}
        onChange={(e) => move(+e.target.value)}
      />
      <output>
        D+{i} · mediana {signed(mid[i] * 100)} pp.
      </output>
      <small>
        P10–P90 · {signed(low[i] * 100)} do {signed(high[i] * 100)} pp. względem
        benchmarku. Tylko pełne ścieżki.
      </small>
    </div>
  );
}
