import { diversity } from "./diversification.js";
import { Action as Shortcut, Bars } from "./Identity";
import { Dock, Horizon, Curve, Structure as Donut } from "./Clarity";
import {
  RiskCheck,
  Asset,
  Mark,
  Mix,
  Spark,
  Strip,
  Trend,
  Compare,
  usd,
} from "./Market";
import { Stress, Pulse } from "./Stress";
import { Atlas } from "./Atlas";
import { Fork, Artwork, ImpactMap, HistoryBand } from "./Stories";
import { Knowledge } from "./Knowledge";
import { useInbox } from "./Alerts";
import { Center } from "./Center";
import { Quant, Future } from "./Quant";
import { Research } from "./Research";
import sec from "../backend/sec.json";
import { useState, useLayoutEffect, useMemo, ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  beta,
  catalog,
  stats,
  allocate,
  scenarios,
  sum,
  market,
} from "./risk.js";
import { read, portfolio, selectedKey, bookKey, pln } from "./portfolio.js";
import { api, authenticate } from "./services.js";
import "./styles.css";
import {
  type Trade,
  Accounts,
  Entry,
  Results,
  History,
  selectedBook,
} from "./Ledger";
type Position = ReturnType<typeof portfolio>;
type Props = { p: Position };
const pct = (x: number) =>
  Number.isFinite(x) ? (100 * x).toFixed(2).replace(".", ",") + "%" : "—";
const routes = ["home", "portfolio", "impact", "sim", "ai"];
const go = (page: string) => (location.hash = page);
const active = (w: number[]) => w.flatMap((x, i) => (x > 0 ? [i] : []));
function Icon({ d }: { d: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={d} />
    </svg>
  );
}
function Action({
  name,
  run,
}: {
  name: string;
  run: () => Promise<ReactNode>;
}) {
  const [result, set] = useState<ReactNode>(""),
    [busy, wait] = useState(false);
  return (
    <>
      <button
        className="card full"
        disabled={busy}
        onClick={async () => {
          wait(true);
          try {
            set(await run());
          } catch (e) {
            set(
              e instanceof Error && e.name === "Error"
                ? e.message
                : "Brak połączenia z API. Sprawdź serwer Clarity.",
            );
          } finally {
            wait(false);
          }
        }}
      >
        {busy ? "Pobieranie…" : name}
      </button>
      <div className="output" role="status">
        {result}
      </div>
    </>
  );
}
function model(p: Position) {
  const r = stats(p.w),
    daily = r.daily.slice(-63),
    value = p.modelTotal || 124580;
  const path = [1];
  daily.forEach((x) => path.push(path.at(-1)! * (1 + x)));
  const nav = path.map((v, i) => ({
    at: new Date(
      Date.UTC(2026, 0, 1 + i + Math.floor(i / 5) * 2),
    ).toISOString(),
    value: (value * v) / path.at(-1)! / 4,
  }));
  const weights = Object.fromEntries(
    active(p.w).map((i) => [catalog[i].id, p.w[i]]),
  );
  return {
    r,
    nav,
    weights,
    value,
    change: path.at(-1)! - 1,
    div: Math.round(100 * (1 - 1 / r.effective)),
  };
}
const signed = (v: number) => (v > 0 ? "+" : "") + pct(v);
function Dial({ value }: { value: number }) {
  return (
    <div className="arc">
      <svg viewBox="0 0 110 62">
        <path
          d="M7 56A48 48 0 0 1 103 56"
          fill="none"
          stroke="#1b344c"
          strokeWidth="11"
        />
        <path
          d="M7 56A48 48 0 0 1 103 56"
          pathLength="100"
          strokeDasharray={value + " 100"}
          fill="none"
          stroke="#04e7b0"
          strokeWidth="11"
        />
      </svg>
      <b>
        {value}
        <small>/100</small>
      </b>
    </div>
  );
}
let pendingQuestion = "";
function Conversation({ p }: { p: Position }) {
  const [draft, setDraft] = useState(pendingQuestion);
  useLayoutEffect(() => {
    pendingQuestion = "";
  }, []);
  const [history, save] = useState<{ q: string; a: string }[]>([]);
  const { r, weights, change } = model(p);
  const top = Object.entries(weights).sort((a, b) => b[1] - a[1])[0];
  function ask(q: string) {
    if (!q.trim()) return;
    const event =
      events.find((e) => q.includes(e.title)) ??
      (/nvidia|nvda/i.test(q)
        ? events[1]
        : /btc/i.test(q)
          ? events[2]
          : events[0]);
    const a = /wydarz|fed|nvidia|nvda|btc/i.test(q)
      ? event.title +
        ". " +
        event.summary +
        " Łączna waga powiązanych pozycji wynosi " +
        pct(exposure(p, event).share) +
        ". To zakres ekspozycji, nie prognoza zmiany ceny."
      : /ryzyk|zmienno/i.test(q)
        ? "Roczna zmienność modelowa wynosi " +
          pct(r.vol) +
          ". Oszacowanie opiera się na 504 syntetycznych sesjach przy stałych wagach."
        : /koncentr|największ|dywersy/i.test(q) && top
          ? "Największą pozycją jest " +
            top[0] +
            " (" +
            pct(top[1]) +
            "). Efektywna liczba pozycji wynosi " +
            r.effective.toFixed(2) +
            "."
          : /wynik|kwartał/i.test(q)
            ? "Wynik modelu za 63 sesje to " +
              signed(change) +
              ". Obliczenie pomija przepływy gotówkowe."
            : "W podglądzie mogę obliczyć koncentrację, zmienność i wynik albo opisać wydarzenie. Dowolny tekst możesz przeanalizować po połączeniu z Ollama.";
    save((old) => [...old, { q, a }]);
    setDraft("");
    requestAnimationFrame(() =>
      document.getElementById("prompt")?.scrollIntoView({ block: "center" }),
    );
  }
  return (
    <div className="conversation">
      <small>Portfel demo · obliczenia lokalne bez modelu AI</small>
      {!history.length && <h1>Co chcesz sprawdzić w swoim portfelu?</h1>}
      <div aria-live="polite">
        {history.map(({ q, a }, i) => (
          <div key={i}>
            <p>{q}</p>
            <article>{a}</article>
          </div>
        ))}
      </div>
      <div className="prompts">
        {[
          "Największa pozycja",
          "Ryzyko",
          "Wynik za kwartał",
          "Decyzja Fed",
        ].map((q) => (
          <button key={q} onClick={() => ask(q)}>
            {q}
          </button>
        ))}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(draft);
        }}
      >
        <input
          id="prompt"
          aria-label="Pytanie"
          placeholder="Zapytaj o portfel…"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
        <button disabled={!draft.trim()} aria-label="Wyślij">
          ↑
        </button>
      </form>
      {history.length > 0 && (
        <button onClick={() => save([])}>Nowa rozmowa</button>
      )}
      <details>
        <summary>Analiza tekstu · Ollama</summary>
        <News p={p} ai />
      </details>
    </div>
  );
}
function Allocation({ current, next }: { current: number[]; next: number[] }) {
  const rows = active(next.map((v, i) => v + current[i]));
  return (
    <article className="allocation">
      <h2>Struktura portfela</h2>
      <small>
        ● Obecnie　<span>● Po symulacji</span>
      </small>
      <div>
        {rows.map((i) => (
          <div key={i}>
            {[current[i], next[i]].map((v, j) => (
              <div key={j} style={{ height: Math.max(1, v * 100) + "%" }}>
                <small>{Math.round(v * 100)}%</small>
              </div>
            ))}
            <b>{catalog[i].id}</b>
          </div>
        ))}
      </div>
    </article>
  );
}
function Home({ p }: { p: Position }) {
  const [hide, toggle] = useState(false);
  const { r, change, nav, value, div } = model(p);
  const score = diversity(p.w).score;
  const [low, mid, high] = scenarios(r.daily, 63);
  const order = active(p.w).sort((a, b) => p.w[b] - p.w[a]);
  return (
    <div className="focus">
      <Horizon
        caption="Twój portfel dziś"
        title={
          change > 0
            ? "Wzrost wartości w ostatnim kwartale"
            : change < 0
              ? "Spadek wartości w ostatnim kwartale"
              : "Wartość bez zmian"
        }
      />
      <article className="compact">
        <button
          onClick={() => toggle(!hide)}
          aria-label="Ukryj lub pokaż wartość"
        >
          {p.modelTotal ? "Pozycje demo" : "Wartość portfela"}
          <strong>{hide ? "••••••" : usd(value)}</strong>
          {!hide && (
            <span>
              {[r.daily.at(-1)!, change].map((x, i) => (
                <span key={i} style={{ color: x < 0 ? "#ff787d" : "#00ebaf" }}>
                  {signed(x)} <small>({i ? "3M" : "1D"}) </small>
                </span>
              ))}
            </span>
          )}
        </button>
        {!hide && <Curve data={nav} mini />}
      </article>
      <div className="three">
        <button onClick={() => go("analysis")}>
          Ocena rozproszenia
          <Dial value={div} />
          <small>1 − HHI</small>
        </button>
        <button onClick={() => go("analysis")}>
          Dywersyfikacja<strong>{score ?? "—"}</strong>
          <meter max={100} value={score ?? 0} aria-label="Dywersyfikacja" />
          na 100
        </button>
        <button onClick={() => go("sim")}>
          Symulacja kwartalna
          <strong style={{ color: mid < 0 ? "#ff8282" : "#00ebaf" }}>
            {signed(mid)}
          </strong>
          <small>
            P10 – P90
            <br />
            {Math.round(low * 100)}% do {Math.round(high * 100)}%
          </small>
        </button>
      </div>
      <h2>
        <button onClick={() => go("impact")}>
          Kluczowe wydarzenia dla Twojego portfela <span>›</span>
        </button>
      </h2>
      <Feed p={p} limit={2} />
      <Shortcut
        title="Scenariusze dla portfela"
        note="Sprawdź wpływ zmiany alokacji"
        open={() => go("sim")}
      />
      <h2>Notowania demo</h2>
      {order.map((i) => (
        <Asset key={i} i={i} p={p} />
      ))}
      <Mix w={p.w} />
      <Pulse w={p.w} />
      <div className="quick">
        {["Transakcja", "Badania", "Analiza"].map((x, i) => (
          <button
            key={x}
            onClick={() => go(["search", "research", "analysis"][i])}
          >
            {x}
          </button>
        ))}
      </div>
    </div>
  );
}
function Overview({
  p,
  analysis = false,
}: {
  p: Position;
  analysis?: boolean;
}) {
  const { r, nav, value, weights, change, div } = model(p);
  const data = diversity(p.w),
    sector = data.breakdown[0];
  const sectors = {
    ...sector.groups,
    ...(sector.coverage < 0.999 ? { unknown: 1 - sector.coverage } : {}),
  };
  return (
    <div className="focus">
      <div className="tabs">
        {(analysis
          ? ["Przegląd", "Dywersyfikacja", "Ryzyko", "Korelacje"]
          : ["Przegląd", "Pozycje", "Ryzyko", "Optymalizacja"]
        ).map((x, i) => (
          <button
            key={x}
            aria-pressed={!i}
            onClick={() =>
              go(
                (analysis
                  ? ["analysis", "breakdown", "stress", "metrics"]
                  : ["portfolio", "positions", "stress", "sim"])[i],
              )
            }
          >
            {x}
          </button>
        ))}
      </div>
      {analysis ? (
        <article className="rating">
          <h2>Clarity Diversification Score</h2>
          <div>
            {data.score === null ? "—" : <Dial value={data.score} />}
            <span>
              Efektywna liczba pozycji <b>{r.effective.toFixed(2)}</b>
              <br />
              Pokrycie modelu · {pct(data.coverage)}
            </span>
          </div>
        </article>
      ) : (
        <>
          <div className="total">
            {p.modelTotal ? "Pozycje demo" : "Wartość portfela"}
            <small>β {beta(r.daily).toFixed(2)}</small>
            <strong>{usd(value)}</strong>
            <b style={{ color: change < 0 ? "#ff7777" : "#00ebaf" }}>
              {signed(change)} (3M)
            </b>
          </div>
          <Curve data={nav} />
        </>
      )}
      <Donut weights={weights} sectors={analysis ? sectors : undefined} />
      {analysis ? (
        <>
          <Bars weights={weights} />
          <Shortcut
            title="Test odporności portfela"
            note="Sprawdź zachowanie w stresie"
            open={() => go("stress")}
          />
        </>
      ) : (
        <>
          <h2>Wnioski i działania</h2>
          <Shortcut
            title="Analiza portfela"
            note="Struktura, ryzyko i odporność"
            open={() => go("analysis")}
          />
          <Shortcut
            icon={1}
            title="Optymalizacja portfela"
            note="Porównaj warianty alokacji"
            open={() => go("sim")}
          />
          <Shortcut
            icon={2}
            title="Koncentracja pozycji"
            note={"Największa waga · " + pct(Math.max(...p.w))}
            open={() => go("breakdown")}
          />
        </>
      )}
    </div>
  );
}
let pendingAsset = 0;
window.addEventListener("pickasset", (e) => {
  pendingAsset = (e as CustomEvent<number>).detail;
});
function Book({
  p,
  trades,
  save,
  search,
  book,
  switchBook,
}: {
  book: string;
  switchBook: (v: string) => void;
  trades: Trade[];
  save: (t: Trade[]) => void;
  search: boolean;
} & Props) {
  const [query, filter] = useState(""),
    [idx, choose] = useState(pendingAsset);
  const [category, group] = useState("Wszystkie");
  const [recent, remember] = useState<number[]>(() => {
    try {
      return JSON.parse(sessionStorage.getItem("recent") || "[]").filter(
        (n: number) => catalog[n],
      );
    } catch {
      return [];
    }
  });
  function selectAsset(i: number) {
    pick("");
    choose(i);
    pendingAsset = i;
    const list = [i, ...recent.filter((j) => i !== j)].slice(0, 4);
    remember(list);
    try {
      sessionStorage.setItem("recent", JSON.stringify(list));
    } catch {}
    requestAnimationFrame(() =>
      document.querySelector(".deal")?.scrollIntoView({ block: "start" }),
    );
  }
  const [external, pick] = useState("");
  const [found, show] = useState<{ id: string; name: string }[]>([]);
  const [notice, notify] = useState("");
  const a = catalog[idx];
  const q = query.trim().toLowerCase();
  const matches = catalog.filter(
    (x) =>
      (category === "Wszystkie" ||
        category ===
          (x.id === "BTC"
            ? "Krypto"
            : x.id === "NVDA" || x.id === "AAPL"
              ? "Akcje"
              : "Fundusze")) &&
      [x.name, x.id, x.isin].some((v) => v?.toLowerCase().includes(q)),
  );
  const profiles = sec.profiles.filter((x) =>
    [x.name, x.ticker, String(x.cik)].some((v) => v.toLowerCase().includes(q)),
  );

  if (search)
    return (
      <>
        <input
          aria-label="Szukaj"
          placeholder="Nazwa, ticker lub ISIN"
          value={query}
          onChange={(e) => {
            const term = e.target.value.toLowerCase().trim();
            pick("");
            filter(term);
            const i = catalog.findIndex((x) =>
              [x.id, x.name, x.isin].some((v) =>
                v?.toLowerCase().includes(term),
              ),
            );
            if (i >= 0) choose(i);
          }}
        />
        <div className="filterbar">
          {["Wszystkie", "Akcje", "Fundusze", "Krypto"].map((c) => (
            <button
              key={c}
              aria-pressed={c === category}
              onClick={() => group(c)}
            >
              {c}
            </button>
          ))}
        </div>
        {!q && recent.length > 0 && (
          <div className="filterbar">
            <small>Ostatnie</small>
            {recent.map((i) => (
              <button
                key={i}
                onClick={() => {
                  group("Wszystkie");
                  selectAsset(i);
                }}
              >
                {catalog[i].id}
              </button>
            ))}
          </div>
        )}
        {catalog.map(
          (x, i) =>
            matches.includes(x) && (
              <div className="pickasset" key={x.id}>
                <Asset i={i} p={p} onChoose={() => selectAsset(i)} />
                <button
                  aria-label={"Wybierz " + x.id}
                  aria-pressed={!external && idx === i}
                  onClick={() => selectAsset(i)}
                >
                  ＋
                </button>
              </div>
            ),
        )}
        {!matches.length && <p>Brak instrumentu w portfelu demo.</p>}
        <details key={q} open={!!q && !matches.length}>
          <summary>Katalog SEC · {profiles.length} wyników</summary>
          <small>
            Stan z {sec.retrieved} · dane identyfikacyjne bez notowań
          </small>
          <div style={{ maxHeight: 225, overflowY: "auto" }}>
            {profiles.map((x) => (
              <p className="asset" key={x.cik}>
                <b>{x.ticker}</b> · {x.name}
                <br />
                <small>
                  {x.exchange} · CIK {x.cik}
                </small>
                {!["1045810", "320193"].includes(String(x.cik)) && (
                  <button
                    className="full"
                    onClick={() =>
                      pick("SEC:" + x.cik + ":" + x.exchange + ":" + x.ticker)
                    }
                  >
                    Wybierz {x.ticker} · cena własna
                  </button>
                )}
              </p>
            ))}
          </div>
        </details>
        <details open={!!external || undefined}>
          <summary>Własne instrumenty i wyceny</summary>
          <p>
            Wycena według ostatniej transakcji lub wpisu ręcznego. Wybierz
            pozycję z historii albo przeszukaj rejestr serwera.
          </p>
          {p.instruments.slice(catalog.length).map((x) => (
            <button className="full card" key={x.id} onClick={() => pick(x.id)}>
              {x.id}
            </button>
          ))}
          <button
            className="full card"
            onClick={async () => {
              notify("Szukam…");
              show([]);
              try {
                const result = await api(
                  "knowledge/registry?q=" + encodeURIComponent(query.trim()),
                );
                const items = result.items.filter((x: { id: string }) =>
                  /^(USR|SEC):[a-zA-Z0-9._: -]{1,96}$/.test(x.id),
                );
                show(items);
                notify(
                  items.length
                    ? "Wyniki dla " + (query || "całego rejestru")
                    : "Brak dodatkowych instrumentów.",
                );
              } catch (e) {
                notify(e instanceof Error ? e.message : "Sprawdź połączenie.");
              }
            }}
          >
            Szukaj w rejestrze serwera
          </button>
          <small role="status">{notice}</small>
          {found.map((x) => (
            <button key={x.id} className="full card" onClick={() => pick(x.id)}>
              {x.name} · {x.id}
            </button>
          ))}
        </details>
        {external && (
          <>
            <h2 style={{ overflowWrap: "anywhere" }}>{external}</h2>
            <button className="full" onClick={() => pick("")}>
              Wróć do instrumentów demo
            </button>
            <Entry key={external} id={external} trades={trades} save={save} />
          </>
        )}
        {!external && matches.includes(a) && (
          <>
            <h2>
              {a.id} · {a.exchange} · {a.currency}
            </h2>
            <small>
              {a.isin} · cena demo {pln(a.price)} · masz {p.units[idx]} szt.
            </small>
            <Entry key={a.id} id={a.id} trades={trades} save={save} />
          </>
        )}
      </>
    );
  return (
    <>
      <Accounts name={book} select={switchBook} />
      <Results p={p} />
      <button className="primary" onClick={() => go("search")}>
        + Dodaj transakcję
      </button>
      {p.total > 0 && <Strip w={p.values.map((v: number) => v / p.total)} />}
      {p.total ? (
        active(p.values).map((i) => (
          <div
            key={i}
            className="row asset"
            style={{ flexWrap: "wrap", overflowWrap: "anywhere" }}
          >
            <Mark id={p.instruments[i].id} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <b>{p.instruments[i].id}</b> {catalog[i]?.name}
              <p>{p.units[i]} szt.</p>
              <small>Śr. {pln(p.cost[i] / p.units[i])}</small>
            </div>
            <div>
              <b>{usd(p.values[i])}</b>
              <br />
              <small>{pct(p.values[i] / p.total)}</small>
              <br />
              <small className={p.values[i] >= p.cost[i] ? "green" : "red"}>
                {usd(p.values[i] - p.cost[i])}
              </small>
            </div>
            {catalog[i] && (
              <button
                aria-label={"Profil " + catalog[i].id}
                onClick={() => go("profile" + i)}
              >
                <Spark i={i} />
              </button>
            )}
            {i >= catalog.length ? (
              <small>
                {p.instruments[i].source === "mark"
                  ? "Wycena ręczna"
                  : "Cena transakcji"}{" "}
                · {pln(p.instruments[i].price)} ·{" "}
                {new Date(p.instruments[i].at).toLocaleString("pl")}
                <button className="full" onClick={() => go("search")}>
                  Operacje i wyceny
                </button>
              </small>
            ) : (
              <button
                onClick={() =>
                  save([
                    ...trades,
                    {
                      id: p.instruments[i].id,
                      quantity: -p.units[i],
                      kind: "trade",
                      currency: "PLN",
                      price: p.instruments[i].price,
                      at: new Date().toISOString(),
                    },
                  ])
                }
              >
                Zamknij
              </button>
            )}
          </div>
        ))
      ) : (
        <p>Brak pozycji. Analiza korzysta z przykładowego portfela.</p>
      )}
      <History p={p} trades={trades} save={save} />
      <Action
        name="Zapisz kopię na serwerze"
        run={async () => {
          const r = await api("snapshots?book=" + encodeURIComponent(book), {
            trades,
          });
          return "Kopia nr " + r.id;
        }}
      />
      <Action
        name="Odtwórz ostatnią kopię"
        run={async () => {
          const r = await api("snapshots?book=" + encodeURIComponent(book));
          if (!r.trades) return "Brak kopii";
          if (confirm("Zastąpić lokalny portfel kopią z serwera?"))
            save(r.trades);
          return "";
        }}
      />
    </>
  );
}
function Structure({ w }: { w: number[] }) {
  return (
    <>
      {active(w).map((i) => (
        <div key={i} className="asset">
          <div className="row">
            {catalog[i].id}
            <span>{pct(w[i])}</span>
          </div>
          <div className="bar">
            <i style={{ width: w[i] * 100 + "%" }} />
          </div>
        </div>
      ))}
    </>
  );
}
function Analyze({ p }: { p: Position }) {
  const r = stats(p.w),
    ids = active(p.w);
  const [window, change] = useState(504);
  const matrix = stats(p.w, market.slice(-window)).corr;
  const req = {
    assets: ids.map((i) => catalog[i].id),
    weights: ids.map((i) => p.w[i]),
  };
  return (
    <>
      <div className="card">
        <small>Efektywna liczba pozycji · 1 / HHI</small>
        <h1>{r.effective.toFixed(2)}</h1>Miara koncentracji kapitału pomija
        korelacje i wspólne składniki funduszy.
      </div>
      <Structure w={p.w} />
      <h2>Zmienność roczna · {pct(r.vol)}</h2>
      <small>Wkład do zmienności · punkty procentowe</small>
      {ids.map((i) => (
        <p className="row" key={i}>
          {catalog[i].id}
          <b>{(100 * r.parts[i]).toFixed(2)} pp</b>
        </p>
      ))}
      <p>Beta względem SPY · {beta(r.daily).toFixed(2)}</p>
      <small>
        Wrażliwość na syntetyczny czynnik rynku USA. Wartość 1 oznacza
        jednostkową ekspozycję w badanej próbie.
      </small>
      <Action
        name="Wspólny skład SPY i VWCE"
        run={async () => {
          const x = await api("overlap");
          return x.overlap == null
            ? "Brak kompletnych składów na wspólny dzień."
            : x.date + " · " + pct(x.overlap) + " · " + x.sources.join(", ");
        }}
      />
      <h2>Korelacja Pearsona</h2>
      <select
        aria-label="Okno analizy"
        value={window}
        onChange={(e) => change(+e.target.value)}
      >
        {[30, 90, 252, 504].map((n) => (
          <option key={n} value={n}>
            {n} sesji
          </option>
        ))}
      </select>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              <th />
              {ids.map((i) => (
                <th key={i}>{catalog[i].id}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ids.map((i) => (
              <tr key={i}>
                <th>{catalog[i].id}</th>
                {ids.map((j) => (
                  <td
                    key={j}
                    style={{
                      background:
                        "rgba(126,148,250," +
                        Math.abs(matrix[i][j]) * 0.38 +
                        ")",
                    }}
                  >
                    {matrix[i][j].toFixed(2)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Kowariancja z próby × 252. Korelacja nie dowodzi zależności
        przyczynowej.
      </p>
      <Action
        name="Porównaj z Ledoit–Wolf · API"
        run={async () => {
          const x = await api("risk/advanced", {
            weights: req.weights,
            returns: market.map((row) => ids.map((i) => row[i])),
          });
          return (
            "Zmienność " +
            pct(x.volatility) +
            " · ryzyko spadków " +
            pct(x.downside) +
            " · wskaźnik dywersyfikacji " +
            (x.diversification_ratio?.toFixed(2) ?? "—") +
            "\nSpearman · " +
            req.assets.join(" / ") +
            "\n" +
            x.spearman
              .map((row: number[]) =>
                row.map((v) => v?.toFixed(2) ?? "—").join("   "),
              )
              .join("\n")
          );
        }}
      />
      <Action
        name="Historia EODHD · analiza w PLN"
        run={async () => {
          const x = await api("research", {
            ...req,
            units: p.modelTotal ? ids.map((i) => p.units[i]) : undefined,
          });
          return (
            "EODHD · " +
            x.start +
            " – " +
            x.end +
            " · " +
            x.result.observations +
            " sesji · zmienność " +
            pct(x.result.volatility) +
            (x.valuation
              ? " · wycena na koniec okresu " + pln(x.valuation)
              : " · wagi demo")
          );
        }}
      />
      <button className="primary" onClick={() => go("sim")}>
        Symulator aktywa →
      </button>
    </>
  );
}
function Sim({ p }: { p: Position }) {
  const [id, choose] = useState(catalog[pendingAsset]?.id || "GLD"),
    [weight, adjust] = useState(10),
    [days, horizon] = useState(63);
  const [funding, fund] = useState(true);
  const [draft, setDraft] = useState<string | null>(null);
  const base = (p.modelTotal || 124580) / 4;
  const maxAmount = base * (funding ? 99 : 1);
  const next = allocate(p.w, id, weight / 100);
  const amount = (base * weight) / (funding ? 100 - weight : 100);
  const rows = useMemo(
    () =>
      [p.w, next].map((w) => {
        const r = stats(w);
        return [
          pct(r.vol),
          r.effective.toFixed(2),
          ...scenarios(r.daily, days).map(pct),
        ];
      }),
    [p, weight, id, days],
  );
  return (
    <>
      <div className="tabs">
        {["Nowa inwestycja", "Zmiana alokacji", "Future Lab"].map((x, i) => (
          <button
            key={x}
            aria-pressed={i === +!funding}
            onClick={() => {
              if (i === 2) {
                document.getElementById("future")?.scrollIntoView();
                return;
              }
              fund(!i);
              setDraft(null);
              adjust(Math.min(weight, 99));
            }}
          >
            {x}
          </button>
        ))}
      </div>
      <label>
        Wybierz aktywo
        <div className="pick">
          <Mark id={id} />
          <select value={id} onChange={(e) => choose(e.target.value)}>
            {catalog.map((a) => (
              <option key={a.id} value={a.id}>
                {a.id} · {a.name}
              </option>
            ))}
          </select>
        </div>
      </label>
      <label>
        Kwota modelowa · USD
        <input
          type="number"
          step="any"
          min="0"
          max={maxAmount}
          value={draft ?? amount.toFixed(2)}
          onBlur={() => setDraft(null)}
          onChange={(e) => {
            setDraft(e.target.value);
            const n = Math.min(maxAmount, Math.max(0, +e.target.value));
            adjust((100 * n) / (base + (funding ? n : 0)));
          }}
        />
      </label>
      {draft !== null && (+draft < 0 || +draft > maxAmount) && (
        <small role="alert">
          Zakres symulacji od 0 do {usd(maxAmount * 4)}. Zastosowano wartość
          graniczną.
        </small>
      )}
      <label>
        Alokacja · {+weight.toFixed(2)}% · {usd(amount * 4)}
        <input
          type="range"
          min="0"
          max={funding ? 99 : 100}
          step="any"
          value={weight}
          onChange={(e) => {
            setDraft(null);
            adjust(+e.target.value);
          }}
        />
      </label>
      <small>
        {funding
          ? "Udział dopłaty po inwestycji"
          : "Część obecnego kapitału przenoszona proporcjonalnie"}{" "}
        · bez zapisu transakcji
      </small>
      <article className="rating">
        <h2>Wpływ na portfel</h2>
        <div>
          <Dial value={Math.round(100 * (1 - 1 / stats(next).effective))} />
          <span>
            Rozproszenie (1 − HHI)
            <br />
            Zmienność roczna
            <br />
            {rows[0][0]} → {rows[1][0]}
          </span>
        </div>
      </article>
      <Allocation current={p.w} next={next} />
      <Compare w={p.w} next={next} />
      <RiskCheck w={next} id={id} />
      <h2 id="future">Future Lab</h2>
      <select
        aria-label="Horyzont"
        value={days}
        onChange={(e) => horizon(+e.target.value)}
      >
        {[21, 63, 252].map((d) => (
          <option key={d} value={d}>
            {d} sesji
          </option>
        ))}
      </select>
      <table>
        <thead>
          <tr>
            <th>Miara</th>
            <th>Teraz</th>
            <th>Po zmianie</th>
          </tr>
        </thead>
        <tbody>
          {[
            "Zmienność roczna",
            "Pozycje efektywne",
            "Zwrot · P10",
            "Mediana",
            "Zwrot · P90",
          ].map((l, i) => (
            <tr key={l}>
              <td>{l}</td>
              <td>{rows[0][i]}</td>
              <td>{rows[1][i]}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted">
        1000 ścieżek z losowanych bloków po 20 sesji. Percentyle na danych
        syntetycznych, bez kosztów i podatków. To nie jest prognoza.
      </p>
      <h2>Nowa struktura</h2>
      <Structure w={next} />
      <Future w={next} total={(base + (funding ? amount : 0)) * 4} />
    </>
  );
}
const events = [
  {
    title: "Decyzja Fed w sprawie stóp",
    time: "20:00",
    summary:
      "W scenariuszu testowym Fed utrzymuje stopy. Komunikat dotyczy rynku akcji i złota.",
    ids: ["SPY", "GLD"],
    via: ["NVDA", "AAPL"],
    cases: [
      "Jeśli rentowności wzrosną, wyceny akcji mogą znaleźć się pod presją.",
      "Jeśli warunki finansowania się poprawią, presja może osłabnąć.",
    ],
  },
  {
    title: "Wyniki kwartalne NVIDIA",
    time: "16:30",
    summary: "Spółka prezentuje wyniki i plany inwestycji w centra danych.",
    ids: ["NVDA"],
    via: ["SPY", "VWCE"],
    cases: [
      "Jeśli marże wzrosną, reakcja może być dodatnia.",
      "Jeśli koszty przekroczą oczekiwania, reakcja może być ujemna.",
    ],
  },
  {
    title: "Zmiana płynności rynku BTC",
    time: "09:15",
    summary: "Przykład spadku głębokości rynku bitcoina.",
    ids: ["BTC"],
    via: [],
    cases: [
      "Jeśli płynność wróci, wahania mogą się zmniejszyć.",
      "Jeśli zleceń ubędzie, wahania mogą się nasilić.",
    ],
  },
];
function exposure(p: Position, e: (typeof events)[number]) {
  const links = catalog.map((a) =>
    e.ids.includes(a.id) ? 1 : e.via.includes(a.id) ? 0.5 : 0,
  );
  return {
    links,
    score: Math.round(100 * sum(links.map((x, i) => x * p.w[i]))),
    share: sum(p.w.filter((_: number, i: number) => links[i])),
  };
}
function Feed({ p, limit = 3 }: Props & { limit?: number }) {
  return (
    <>
      {events.slice(0, limit).map((e, i) => (
        <button
          key={i}
          className="story row full"
          onClick={() => go("event" + i)}
        >
          <Artwork index={i} />
          <span>
            <b>{e.title}</b>
            <small>Ekspozycja · {pct(exposure(p, e).share)}</small>
            <small>
              {e.time} ·{" "}
              {active(p.w).filter((k) => exposure(p, e).links[k]).length} z{" "}
              {active(p.w).length} pozycji
            </small>
          </span>
          <em>{exposure(p, e).score}/100</em>
        </button>
      ))}
    </>
  );
}
function EventView({ p, index }: Props & { index: number }) {
  const e = events[index],
    r = exposure(p, e);
  return (
    <>
      <div className="eventCover">
        <Artwork index={index} wide />
        <small>
          {["Makro", "Wyniki", "Krypto"][index]} · {e.time}
        </small>
        <h1>{e.title}</h1>
      </div>
      <p>{e.summary}</p>
      <div className="eventStats">
        <span>
          Pozycje
          <b>
            {active(p.w).filter((k) => r.links[k]).length} z{" "}
            {active(p.w).length}
          </b>
        </span>
        <span>
          Ekspozycja<b>{pct(r.share)}</b>
        </span>
        <span>
          Znaczenie<b>{r.score}/100</b>
        </span>
      </div>
      <details>
        <summary>Jak wyliczono wpływ?</summary>
        <ImpactMap links={r.links} w={p.w} score={r.score} />
      </details>
      <h2>Historyczne reakcje portfela</h2>
      <small>
        Brak zweryfikowanej serii reakcji portfela. Analogie dotyczą instrumentu
        względem benchmarku.
      </small>
      <Action
        name="Sprawdź zaimportowane analogie"
        run={async () => {
          const x = await api("analogues/" + index);
          return (
            <>
              <HistoryBand data={x} />
              {x.asset +
                " względem " +
                x.benchmark +
                " · 5 sesji · " +
                x.count +
                " zdarzeń · " +
                (x.median == null
                  ? "brak wystarczających danych"
                  : "mediana " +
                    pct(x.median) +
                    " · P10–P90 " +
                    x.range_10_90.map(pct).join(" do "))}
            </>
          );
        }}
      />
      <h2>Scenariusze jakościowe dla portfela</h2>
      <Fork scenarios={e.cases} />
      <button
        className="primary"
        onClick={() => {
          pendingQuestion = e.title;
          go("ai");
        }}
      >
        Omów wydarzenie w Clarity AI
      </button>
      <Action
        name="Zbadaj próbę syntetyczną · API"
        run={async () => {
          const x = await api("studies/" + index);
          return (
            <>
              <HistoryBand data={x} />
              {x.asset +
                " / " +
                x.benchmark +
                " · 5 sesji · " +
                x.count +
                " zdarzeń · " +
                (x.median == null
                  ? "brak podstaw do estymacji"
                  : "mediana ponad benchmark " +
                    pct(x.median) +
                    " · P10–P90 " +
                    x.range_10_90.map(pct).join(" do ")) +
                " · dane symulowane"}
            </>
          );
        }}
      />
    </>
  );
}
type Headline = {
  id: string;
  group: string;
  category: string;
  quality: string;
  acquired: string;
  scenarios: string[];
  title: string;
  source: string;
  url: string;
  published: string;
  share: number;
  score: number;
  evidence: Record<
    string,
    { kind: string; evidence: string; fraction?: number }
  >;
};
function News({
  p,
  alerts = false,
  ai = false,
}: Props & { ai?: boolean; alerts?: boolean }) {
  const [article, write] = useState("");
  const [published, setPublished] = useState<string>();
  const [items, show] = useState<Headline[]>([]);
  return (
    <>
      {!ai && (
        <>
          {" "}
          <Feed p={p} />
          <h2>
            {alerts
              ? "Archiwum · powiązane wiadomości"
              : "Wiadomości zewnętrzne"}
          </h2>
          {(alerts
            ? ["notifications"]
            : ["feed", "ecb", "news/source/fed", "news/source/sec"]
          ).map((source) => (
            <Action
              key={source}
              name={
                source === "notifications"
                  ? "Pokaż powiadomienia z serwera"
                  : "Pobierz wiadomości · " +
                    (source === "feed"
                      ? "Marketaux"
                      : source.split("/").pop()?.toUpperCase())
              }
              run={async () => {
                show([]);
                const x = await api(source, { weights: p.w });
                show(x);
                window.dispatchEvent(
                  new CustomEvent("clarity-update", { detail: x }),
                );
                return x.length ? "" : "Brak wiadomości";
              }}
            />
          ))}
          {!!items.length && (
            <p className="muted">
              Znaczenie uwzględnia wagi pozycji. Dla połączeń pośrednich
              stosujemy połowę wagi i znany udział w funduszu. Brak prognozy
              kierunku.
            </p>
          )}
          {items.map((a, i) => (
            <article key={a.id || i} className="card scenario">
              <small>
                {a.source} · {new Date(a.published).toLocaleString("pl")}
              </small>
              <h2>{a.title}</h2>
              <small>
                {a.category} ·{" "}
                {a.quality === "official"
                  ? "kanał urzędowy"
                  : "źródło do weryfikacji"}
                {a.group &&
                items.filter((item) => item.group === a.group).length > 1
                  ? " · podobne nagłówki " +
                    items.filter((item) => item.group === a.group).length
                  : ""}
              </small>
              {a.scenarios && (
                <details>
                  <summary>Scenariusze warunkowe</summary>
                  <Fork scenarios={a.scenarios} />
                  <small>
                    Reakcja i pewność nieoszacowane. Scenariusze według
                    kategorii.
                  </small>
                </details>
              )}
              {a.id && Object.keys(a.evidence).length > 0 && (
                <Action
                  name="Porównaj z archiwum badań"
                  run={async () => {
                    const rows: Record<
                      string,
                      { count: number; median?: number; benchmark?: string }
                    > = await api("news/history/" + a.id);
                    return (
                      Object.entries(rows)
                        .map(
                          ([id, r]) =>
                            id +
                            " · " +
                            r.count +
                            " analogii · " +
                            (r.median == null
                              ? "za mało danych"
                              : "mediana ponad " +
                                r.benchmark +
                                " · 5 sesji · " +
                                pct(r.median)),
                        )
                        .join("\n") || "Brak analogii"
                    );
                  }}
                />
              )}
              {Object.keys(a.evidence).length ? (
                <>
                  <p>
                    Powiązane pozycje · {pct(a.share)} · {a.score}/100
                  </p>
                  {Object.entries(a.evidence).map(([id, e]) => (
                    <p key={id}>
                      {id} · {e.kind === "direct" ? "wzmianka" : e.evidence}
                      {e.fraction != null ? " · udział " + pct(e.fraction) : ""}
                    </p>
                  ))}
                </>
              ) : (
                <p>Brak potwierdzonych powiązań</p>
              )}
              {/^https:\/\//i.test(a.url) && (
                <a target="_blank" rel="noopener noreferrer" href={a.url}>
                  Źródło ↗
                </a>
              )}
              <button
                className="full"
                onClick={() => {
                  setPublished(a.published);
                  write(a.title);
                  document.querySelector("textarea")?.focus();
                }}
              >
                Przenieś do analizy lokalnej ↓
              </button>
            </article>
          ))}
          <Action
            name="Stopa efektywna Fed · FRED"
            run={async () => {
              const x = await api("fred");
              return x.date + " · DFF " + x.percent + "%";
            }}
          />
        </>
      )}
      <label>
        Tekst do analizy lokalnej
        <textarea
          maxLength={16000}
          placeholder="Wklej treść lub wybierz nagłówek"
          value={article}
          onChange={(e) => {
            setPublished(undefined);
            write(e.target.value);
          }}
        />
      </label>
      <Action
        key={article + published}
        name="Analizuj lokalnie · Ollama"
        run={async () => {
          if (!article.trim()) return "Wprowadź tekst";
          const response = await api("news/extract", {
            text: article,
            as_of: published,
          });
          const x = response.result;
          return (
            "Niezweryfikowany wynik AI · " +
            response.prompt +
            " · fragmenty kontekstu " +
            response.context_count +
            " · " +
            response.elapsed_ms +
            " ms" +
            (response.cached ? " · z pamięci" : "") +
            "\n" +
            x.summary +
            "\n" +
            x.event_type +
            " · " +
            (x.mentioned_assets.join(", ") || "brak aktywów") +
            "\n" +
            x.evidence
          );
        }}
      />
    </>
  );
}
function ImportData() {
  const [path, choose] = useState("graph");
  const [file, select] = useState<File | null>(null);
  return (
    <details>
      <summary>Import danych badawczych</summary>
      <p>
        Wybierz zweryfikowany plik JSON zgodny z docs/integrations.md. Import
        aktualizuje rekordy o tych samych identyfikatorach.
      </p>
      <label>
        Typ danych
        <select
          value={path}
          onChange={(e) => {
            choose(e.target.value);
            select(null);
          }}
        >
          <option value="knowledge/registry">Instrumenty</option>
          <option value="graph">Relacje aktywów</option>
          <option value="holdings">Skład ETF</option>
          <option value="outcomes">Wyniki wydarzeń</option>
        </select>
      </label>
      <input
        key={path}
        aria-label="Plik danych"
        type="file"
        accept=".json,application/json"
        onChange={(e) => select(e.target.files?.[0] ?? null)}
      />
      <Action
        key={path + (file?.name ?? "")}
        name="Importuj do bazy"
        run={async () => {
          if (!file || file.size > 10000000) return "Wybierz plik do 10 MB.";
          let payload;
          try {
            payload = JSON.parse(await file.text());
          } catch {
            return "Niepoprawny JSON";
          }
          if (!payload || typeof payload !== "object")
            return "Sprawdź strukturę pliku";
          const x = await api(path, payload);
          return "Zapisano rekordów: " + x.stored;
        }}
      />
    </details>
  );
}
function Version() {
  const local = document.querySelector<HTMLMetaElement>(
    'meta[name="clarity-build"]',
  )?.content;
  const [message, setMessage] = useState("");
  const [checking, setChecking] = useState(false);
  async function check() {
    setChecking(true);
    try {
      const response = await fetch("./version.json", {
        cache: "no-store",
        credentials: "same-origin",
        redirect: "error",
        signal: AbortSignal.timeout(8000),
      });
      if (!response.ok) throw Error();
      const { version } = await response.json();
      if (
        typeof version !== "string" ||
        !/^(?:lokalna|[a-f0-9]{12})\/[a-f0-9]{12}$/.test(version)
      )
        throw Error();
      if (version === local)
        setMessage("Uruchomiona wersja jest zgodna z serwerem.");
      else {
        setMessage(
          "Serwer ma inną wersję " +
            version +
            ". Zapisz pracę, zamknij wszystkie karty Clarity i ponownie otwórz aplikację.",
        );
        if ("serviceWorker" in navigator)
          navigator.serviceWorker
            .getRegistration()
            .then((r) => r?.update())
            .catch(() => {});
      }
    } catch {
      setMessage(
        "Nie udało się potwierdzić wersji serwera. Sprawdź połączenie.",
      );
    } finally {
      setChecking(false);
    }
  }
  return (
    <details>
      <summary>Wersja aplikacji</summary>
      <p>Commit / identyfikator plików</p>
      <code>{local || "brak danych"}</code>
      <button className="card full" disabled={checking} onClick={check}>
        Sprawdź wersję serwera
      </button>
      <p role="status">{message}</p>
    </details>
  );
}
function Settings() {
  const [value, set] = useState("");
  return (
    <>
      <p>
        Portfel pozostaje w tej przeglądarce do ręcznego zapisania kopii. Serwer
        Clarity obsługuje integracje. Token sesji znika po odświeżeniu.
      </p>
      <label>
        Token prywatnego API
        <input
          type="password"
          autoComplete="off"
          value={value}
          onChange={(e) => {
            set(e.target.value);
            authenticate(e.target.value);
          }}
        />
      </label>
      <Action
        name="Sprawdź połączenie"
        run={async () => {
          const x = await api("status");
          return (
            "Serwer działa · " +
            x.storage +
            "\nSkonfigurowano: " +
            (x.providers.join(", ") || "brak dostawców")
          );
        }}
      />
      <Action
        name="Pobierz ceny USD · Twelve Data i CoinGecko"
        run={async () => {
          const x = await api("quotes");
          return (
            x
              .map(
                (a: {
                  id: string;
                  price: number;
                  source: string;
                  at: string;
                }) =>
                  a.id + " · " + a.price + " USD · " + a.source + " · " + a.at,
              )
              .join("\n") || "Brak danych"
          );
        }}
      />
      <Action
        name="Odśwież rejestr na serwerze · SEC"
        run={async () => {
          const x = await api("catalog/sec");
          return (
            x.length +
            " rekordów na serwerze. Wyszukiwarka offline korzysta z osobnej migawki."
          );
        }}
      />
      <Version />
      <Center />
      <ImportData />
      <p>
        Ceny z integracji wyświetlane są osobno. Nie zastępują cen
        demonstracyjnych.
      </p>
    </>
  );
}
import { Live } from "./Live";
function App() {
  const [live, set] = useState(location.hash === "#live");
  useLayoutEffect(() => {
    const change = () => {
      set(location.hash === "#live");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const [session, reset] = useState(0);
  useLayoutEffect(() => {
    const expired = () => reset((x) => x + 1);
    window.addEventListener("clarity-session-ended", expired);
    return () => window.removeEventListener("clarity-session-ended", expired);
  }, []);
  return live ? (
    <Live key={session} expired={session > 0} version={<Version />} />
  ) : (
    <DemoApp />
  );
}
function DemoApp() {
  const [page, route] = useState(location.hash.slice(1) || "home");
  const [error, warn] = useState("");
  const [book, setBook] = useState(selectedBook);
  const [trades, update] = useState<Trade[] | null>(() => {
    try {
      return read(book);
    } catch {
      return null;
    }
  });
  useLayoutEffect(() => {
    const change = () => {
      route(location.hash.slice(1) || "home");
      warn("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const p = useMemo(() => portfolio(trades || []), [trades]);
  function switchBook(name: string) {
    try {
      const next = read(name);
      localStorage.setItem(selectedKey, name);
      setBook(name);
      update(next);
      warn("");
    } catch {
      warn("Nie udało się odczytać tego portfela.");
    }
  }
  const inbox = useInbox(book, p.w, !!p.modelTotal);
  function save(t: Trade[]) {
    try {
      portfolio(t);
      localStorage.setItem(bookKey(book), JSON.stringify(t));
      update(t);
      warn("");
      go("portfolio");
    } catch (err) {
      warn(
        err instanceof Error && err.name === "Error"
          ? err.message
          : "Sprawdź dostęp do pamięci przeglądarki.",
      );
      window.scrollTo(0, 0);
    }
  }
  if (!trades)
    return (
      <p role="alert">
        Nie można odczytać portfela. Sprawdź dostęp do pamięci przeglądarki.
        Dane pozostały bez zmian.
      </p>
    );
  const screens: Record<string, [string, ReactNode]> = {
    home: ["Clarity", <Home p={p} />],
    portfolio: ["Portfel", <Overview p={p} />],
    positions: [
      "Portfel",
      <Book
        key={book}
        {...{ p, trades, save, book, switchBook }}
        search={false}
      />,
    ],
    search: [
      "Transakcja",
      <Book key={book} {...{ p, trades, save, book, switchBook }} search />,
    ],
    analysis: ["Analiza portfela", <Overview p={p} analysis />],
    breakdown: [
      "Dywersyfikacja",
      <>
        <Mix w={p.w} />
        <Donut weights={model(p).weights} />
        <Analyze p={p} />
      </>,
    ],
    metrics: [
      "Analiza",
      <>
        <button className="card full" onClick={() => go("research")}>
          Research Lab · testy historyczne →
        </button>
        <button className="card full" onClick={() => go("knowledge")}>
          Profil aktywa i skład ETF →
        </button>
        <Atlas w={p.w} />
        <Quant w={p.w} />
        <Analyze p={p} />
      </>,
    ],
    stress: ["Stres cenowy", <Stress w={p.w} />],
    research: ["Badania", <Research />],
    sim: ["Symulator", <Sim p={p} />],
    ai: ["Clarity AI", <Conversation p={p} />],
    impact: [
      "Wpływ na portfel",
      <>
        <EventView p={p} index={0} />
        <News p={p} />
      </>,
    ],
    notifications: [
      "Powiadomienia",
      <>
        {inbox.view}
        <News p={p} alerts />
      </>,
    ],
    knowledge: ["Rejestr", <Knowledge p={p} />],
    info: ["Integracje", <Settings />],
  };
  catalog.forEach(
    (a, i) =>
      (screens["profile" + i] = [
        a.id,
        <>
          <Asset i={i} p={p} />
          <Trend daily={market.map((r) => r[i])} end={a.price} />
          <button
            className="primary"
            onClick={() => {
              pendingAsset = i;
              go("sim");
            }}
          >
            Symuluj wpływ
          </button>
        </>,
      ]),
  );
  events.forEach(
    (_, i) =>
      (screens["event" + i] = [
        "Wpływ na portfel",
        <EventView p={p} index={i} />,
      ]),
  );
  const [title, content] = Object.hasOwn(screens, page)
    ? screens[page]
    : screens.home;
  return (
    <>
      <header>
        {page === "home" ? (
          <span className="wordmark">
            <i className="brandmark" /> Clarity
          </span>
        ) : (
          <>
            <button aria-label="Wróć" onClick={() => go(["analysis","positions"].includes(page)?"portfolio":["metrics","breakdown"].includes(page)?"analysis":page.startsWith("event")?"impact":"home")}>
              ‹
            </button>
            {title}
          </>
        )}
        <span>
          {page === "portfolio" && (
            <button aria-label="Dodaj pozycję" onClick={() => go("search")}>
              ⊕
            </button>
          )}
          {page === "home" && (
            <>
              <button aria-label="Szukaj" onClick={() => go("search")}>
                <Icon d="M17 10a7 7 0 1 1-14 0a7 7 0 1 1 14 0M15 15L21 21" />
              </button>
              <button
                className={inbox.unread ? "has-alert" : ""}
                aria-label="Powiadomienia"
                onClick={() => go("notifications")}
              >
                <Icon d="M5 17H19L17 13V9a5 5 0 0 0-10 0V13ZM10 21H14" />
              </button>
            </>
          )}
          <button aria-label="Integracje" onClick={() => go("info")}>
            <Icon d="M16 7a4 4 0 1 1-8 0a4 4 0 1 1 8 0M3 21a9 8 0 0 1 18 0Z" />
          </button>
        </span>
      </header>
      <div className="demo">
        Demo · ceny syntetyczne{" "}
        <button onClick={() => go("live")}>Portfel prywatny ›</button>
      </div>
      {p.total > p.modelTotal && (
        <p className="card">
          Portfel uwzględnia własne wyceny. Wykres, ryzyko, wpływ, alerty i
          symulacje dotyczą{" "}
          {p.modelTotal
            ? "wyłącznie pozycji demo (" +
              pct(p.modelTotal / p.total) +
              " wartości instrumentów)."
            : "portfela przykładowego."}
        </p>
      )}
      {error && (
        <p role="alert" className="red">
          {error}
        </p>
      )}
      <section className="surface" data-page={page} key={page}>
        {content}
      </section>
      <Dock
        active={
          page.startsWith("event")
            ? 2
            : [
                  "analysis",
                  "metrics",
                  "breakdown",
                  "positions",
                  "stress",
                ].includes(page)
              ? 1
              : routes.indexOf(page)
        }
        open={(i) => go(routes[i])}
      />
    </>
  );
}
import "./theme.css";
createRoot(document.getElementById("app")!).render(<App />);
if ("serviceWorker" in navigator)
  navigator.serviceWorker
    .register("./sw.js", { updateViaCache: "none" })
    .catch(() => console.warn("Tryb offline niedostępny"));

import "./precision.css";

import "./surface.css";
