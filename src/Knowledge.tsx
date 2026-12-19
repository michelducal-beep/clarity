import { useState } from "react";
import { api } from "./services.js";
import type { portfolio } from "./portfolio.js";
type Listing = {
  id: string;
  ticker: string;
  name: string;
  exchange: string;
  currency: string;
  kind: string;
  source: string;
  collision: boolean;
  providers: Record<string, string>;
};
type Hold = {
  report_date?: string;
  effective_at?: string;
  weights: Record<string, number>;
  coverage: number;
  unmatched: string[];
  url?: string;
  fund?: string;
  skipped?: number;
};
type Overview = {
  unresolved: Record<string, number>;
  coverage: number;
  exposures: { id: string; weight: number; via: string[] }[];
  funds: string[];
  matrix: number[][];
  dates: Record<string, string>;
};
const pct = (x: number) => (x * 100).toFixed(2) + "%";
async function encode(file: File) {
  if (file.size > 4000000) throw Error("Przekroczono limit 4 MB");
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(Error("Błąd odczytu"));
    reader.readAsDataURL(file);
  });
}
export function Knowledge({ p, weights }: { p: ReturnType<typeof portfolio>;weights:Record<string,number> }) {
  const [query, filter] = useState(""),
    [found, list] = useState<Listing[]>([]);
  const [active, select] = useState("NVDA");
  const [result, display] = useState("");
  const [busy, wait] = useState(false),
    [error, warn] = useState("");
  const [preview, set] = useState<Hold | null>(null);
  const [summary, report] = useState<Overview | null>(null);
  const [file, pick] = useState<File | null>(null);
  const [percent, scale] = useState(false);
  const [basket, edit] = useState(JSON.stringify(weights));
  const [useBook, applyBook] = useState(false);
  const [date, asOf] = useState("");
  async function run(fn: () => Promise<unknown>) {
    wait(true);
    warn("");
    display("");
    try {
      const x = await fn();
      if (x != null)
        display(typeof x === "string" ? x : JSON.stringify(x, null, 2));
    } catch (e) {
      warn(
        e instanceof Error && e.name === "Error"
          ? e.message
          : "Sprawdź połączenie z API i format danych.",
      );
    } finally {
      wait(false);
    }
  }
  async function lookup() {
    const data = await api("knowledge/registry?q=" + encodeURIComponent(query));
    list(data.items);
    return data.total + " dopasowań · pokazano " + data.items.length;
  }
  return (
    <>
      <h1>Profil aktywa</h1>
      <small>
        Rejestr serwera · wymagany token w Integracjach. Ceny z własnych plików
        pozostają oddzielone od portfela demo.
      </small>
      <fieldset disabled={busy}>
        <label>
          Ticker, ISIN lub nazwa
          <input
            maxLength={100}
            value={query}
            onChange={(e) => filter(e.target.value)}
          />
        </label>
        <button className="card full" onClick={() => run(lookup)}>
          Przeszukaj rejestr
        </button>
        <div className="scroll">
          {found.map((a) => (
            <button
              key={a.id}
              onClick={() => {
                select(a.id);
                display(JSON.stringify(a, null, 2));
              }}
              className="full asset"
            >
              {a.name} · {a.ticker} · {a.exchange}{" "}
              {a.collision ? " · sprawdź giełdę" : ""}
            </button>
          ))}
        </div>
        <label>
          Identyfikator aktywa lub czynnika
          <input value={active} onChange={(e) => select(e.target.value)} />
        </label>
        <button
          className="card full"
          onClick={() =>
            run(async () => {
              const x = await api(
                "knowledge/dna/" + encodeURIComponent(active),
              );
              const paths = Object.values(x.paths) as {
                path: string[];
                evidence: string;
                confidence: number;
              }[];
              return [
                x.asset?.name || active,
                "Źródło · " + (x.asset?.source || "brak w katalogu"),
                "Relacje przychodzące · " + x.incoming.length,
                ...x.incoming.map(
                  (e: {
                    source: string;
                    relationship: string;
                    evidence: string;
                  }) =>
                    e.source +
                    " → " +
                    active +
                    " · " +
                    e.relationship +
                    " · " +
                    e.evidence,
                ),
                "Ścieżki wychodzące · " + (paths.length - 1),
                ...paths
                  .filter((t) => t.path.length > 1)
                  .map(
                    (t) =>
                      t.path.join(" → ") +
                      " · " +
                      t.evidence +
                      " · wiarygodność " +
                      pct(t.confidence),
                  ),
                "Konflikty · " + x.conflicts.length,
              ].join("\n");
            })
          }
        >
          Pokaż powiązania i dowody
        </button>
        <details>
          <summary>Szukanie dodatkowych identyfikatorów</summary>
          <small>Wyniki są kandydatami do weryfikacji.</small>
          {["sec", "gleif", "openfigi"].map((s) => (
            <button
              key={s}
              onClick={() =>
                run(() =>
                  api(
                    "knowledge/enrich/" +
                      encodeURIComponent(active) +
                      "?source=" +
                      s,
                  ),
                )
              }
            >
              {s.toUpperCase()}
            </button>
          ))}
        </details>
        <details>
          <summary>Import składu ETF</summary>
          <button
            className="card full"
            onClick={() =>
              run(async () => {
                set(null);
                set(await api("knowledge/spy"));
              })
            }
          >
            Pobierz skład SPY · State Street
          </button>
          <small>
            Używaj po sprawdzeniu warunków emitenta. Pobranie otwiera podgląd
            bez zapisu.
          </small>
          <p>
            Tabela z kolumnami ticker lub ISIN i weight. Dla JSON możesz użyć
            obiektu wag.
          </p>
          <input
            aria-label="Skład funduszu"
            type="file"
            accept=".xlsx,.json,.csv"
            onChange={(e) => {
              pick(e.target.files?.[0] ?? null);
              set(null);
            }}
          />
          <label>
            <input
              type="checkbox"
              checked={percent}
              onChange={(e) => {
                scale(e.target.checked);
                set(null);
              }}
            />{" "}
            Wagi w procentach
          </label>
          <button
            className="card full"
            onClick={() =>
              run(async () => {
                if (!file) throw Error("Wybierz plik");
                set(
                  await api("knowledge/preview", {
                    format: file.name.split(".").pop()?.toLowerCase(),
                    encoded: await encode(file),
                    percent,
                  }),
                );
              })
            }
          >
            Sprawdź skład
          </button>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              set(null);
              run(async () =>
                set(
                  await api(
                    "knowledge/nport?cik=" +
                      f.get("cik") +
                      "&accession=" +
                      f.get("accession"),
                  ),
                ),
              );
            }}
          >
            <label>
              CIK emitenta
              <input required pattern="[0-9]{1,10}" name="cik" />
            </label>
            <label>
              Numer zgłoszenia bez myślników
              <input required pattern="[0-9]{18}" name="accession" />
            </label>
            <button className="card full">Pobierz raport SEC N-PORT</button>
          </form>
          {preview && (
            <form
              key={preview.url || file?.name}
              onSubmit={(e) => {
                e.preventDefault();
                const f = new FormData(e.currentTarget);
                run(async () => {
                  const x = await api("holdings", {
                    weights: preview.weights,
                    effective_at: preview.effective_at,
                    fund: f.get("fund"),
                    observed_at: new Date(String(f.get("at"))).toISOString(),
                    verified: true,
                    partial: preview.coverage < 0.999999,
                    evidence: f.get("source"),
                  });
                  set(null);
                  return "Zapisano " + x.stored + " składników";
                });
              }}
            >
              <p>
                {preview.report_date} · Pokrycie {pct(preview.coverage)} · poza
                rejestrem {preview.unmatched.length} · pominięto{" "}
                {preview.skipped || 0}
              </p>
              <div className="scroll">
                {Object.entries(preview.weights).map(([id, v]) => (
                  <p key={id}>
                    {id} · {pct(v)}
                  </p>
                ))}
              </div>
              <label>
                ID funduszu
                <input
                  required
                  defaultValue={preview.fund === "SPY" ? "SPY" : ""}
                  name="fund"
                />
              </label>
              <label>
                Źródło
                <input
                  name="source"
                  minLength={5}
                  defaultValue={preview.url}
                  required
                />
              </label>
              <label>
                Chwila dostępności (lokalna)
                <input type="datetime-local" name="at" required />
              </label>
              <label>
                <input type="checkbox" required /> Potwierdzam źródło, datę,
                identyfikatory i wagi
              </label>
              <button className="primary">Zapisz zweryfikowany skład</button>
            </form>
          )}
        </details>
        <h2>Ekspozycja przez fundusze</h2>
        <p>{p.mode==="demo"?"Przykładowy koszyk demo (hipotetyczna alokacja).":Object.keys(weights).length?"Wagi z aktualnych potwierdzonych cen USD, bez gotówki.":"Brak kompletnych bieżących wag; możesz podać jawnie hipotetyczny koszyk ręcznie."} Data dotyczy składu funduszy.</p>
        <button className="card full" disabled={!Object.keys(weights).length} onClick={() => {edit(JSON.stringify(weights)); report(null);}}>
          Przywróć wagi {p.mode==="demo"?"przykładu":"portfela"}
        </button>
        <label>
          Wagi według ID · suma 1
          <textarea
            value={basket}
            onChange={(e) => {
              edit(e.target.value);
              report(null);
            }}
          />
        </label>
        <label>
          Stan na dzień (opcjonalnie, UTC)
          <input
            type="date"
            value={date}
            onChange={(e) => {
              asOf(e.target.value);
              report(null);
            }}
          />
        </label>
        <button
          className="card full"
          onClick={() =>
            run(async () =>
              report(
                await api("knowledge/lookthrough", {
                  weights: JSON.parse(basket),
                  as_of: date ? date + "T23:59:59Z" : null,
                }),
              ),
            )
          }
        >
          Rozwiń skład portfela
        </button>
        {summary && (
          <>
            <p>Pokrycie · {pct(summary.coverage)}</p>
            {Object.entries(summary.unresolved).map(([reason, share]) => (
              <p key={reason}>Poza analizą · {{
                cycle: "cykl funduszy", partial: "niepełny skład",
                missing: "brak składu", depth: "limit ośmiu warstw"
              }[reason]} · {pct(share)}</p>
            ))}
            {Object.entries(summary.dates).filter(([id]) => !summary.funds.includes(id))
              .map(([id, date]) => <p key={id}>Fundusz pośredni · {id} · {date}</p>)}
            <div className="scroll">
              {summary.exposures.map((x) => (
                <p key={x.id}>
                  {x.id} · {pct(x.weight)} · {x.via.join(" + ")}
                </p>
              ))}
              {summary.funds.map((f, i) => (
                <p key={f}>
                  {f} · {summary.dates[f]} ·{" "}
                  {summary.funds
                    .map((g, j) => g + " " + pct(summary.matrix[i][j]))
                    .join(" / ")}
                </p>
              ))}
            </div>
          </>
        )}
        <details>
          <summary>Analiza własnych szeregów cenowych</summary>
          <p>
            Jedna waluta i ceny skorygowane. Format w docs/knowledge.md.
            Wczytanie poprawnego pliku zapisuje raport o podanej nazwie.
          </p>
          {p.mode!=="demo" && Object.keys(weights).length>0 && <label>
            <input type="checkbox" checked={useBook} onChange={e => applyBook(e.target.checked)}/>
            Użyj bieżących wag portfela zamiast wag pliku. Wymaga pełnego zestawu serii w PLN. Wynik pokazuje historyczne zachowanie obecnego koszyka.
          </label>}
          <input
            type="file"
            aria-label="Macierz cen"
            accept=".json"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f)
                run(async () => {
                  if (f.size > 10000000) throw Error("Limit 10 MB");
                  const input = JSON.parse(await f.text());
                  if (useBook) {
                    if(!Object.keys(weights).length)throw Error("Brak bieżących potwierdzonych wag.");
                    if (input.currency !== "PLN") throw Error("Przelicz wszystkie szeregi na PLN.");
                    input.weights = weights;
                  }
                  const x = await api("knowledge/analyze", input);
                  return [
                    x.synthetic ? "Symulacja" : "Import użytkownika",
                    x.name,
                    x.start + " – " + x.end,
                    "Zmienność " + pct(x.result.volatility),
                    "Obsunięcie " + pct(x.result.drawdown),
                    "ES " + pct(x.result.es),
                    "Źródło " + x.source,
                  ].join("\n");
                });
            }}
          />
          <button
            className="card full"
            onClick={() =>
              run(
                async () =>
                  (await api("knowledge/baskets"))
                    .map(
                      (x: {
                        name: string;
                        count: number;
                        synthetic: boolean;
                      }) =>
                        x.name +
                        " · " +
                        x.count +
                        " sesji" +
                        (x.synthetic ? " · demo" : ""),
                    )
                    .join("\n") || "Brak zapisanych raportów",
              )
            }
          >
            Zapisane analizy
          </button>
        </details>
      </fieldset>
      <div role="status" className={busy ? "loading" : "output card scroll"}>
        {busy
          ? "Pobieranie…"
          : error || result || "Wynik pojawi się po wybraniu funkcji."}
      </div>
    </>
  );
}
