import {BacktestPaths} from "./Stories"
import { useState } from "react";
import { api } from "./services.js";
type Metrics = {
  mae: number;
  rmse: number;
  direction: number;
  precision: number | null;
  recall: number | null;
  f1: number | null;
  coverage?: number;
  count: number;
};
type Report = {
  status: string;
  source: string;
  count: number;
  test_size?: number;
  walk?: Metrics;
  zero: Metrics;
  fixed: Metrics | null;
  mapping: Metrics | null;
  regimes: Record<string, Partial<Metrics>>;
  sensitivity: Record<string, number>;
};
const fmt = (n: number | null | undefined) =>
  n == null
    ? "—"
    : (100 * n).toLocaleString("pl-PL", { maximumFractionDigits: 2 }) + "%";
export function Research() {
  const [result, set] = useState<Report | null>(null),
    [busy, toggle] = useState(false),
    [message, notify] = useState(""),
    [custom, change] = useState(false);
  return (
    <>
      <h1>Research Lab</h1>
      <p>
        Jak dobrze mediana podobnych zdarzeń opisuje zwrot ponad benchmark?
        Testujemy ostatnie 30% uporządkowanych zdarzeń, korzystając wyłącznie z
        wyników znanych przed każdą obserwacją.
      </p>
      <form
        onChange={() => {
          set(null);
          notify("");
        }}
        onSubmit={async (e) => {
          e.preventDefault();
          const values = new FormData(e.currentTarget);
          toggle(true);
          set(null);
          notify("");
          try {
            const file = values.get("upload");
            if (custom && file instanceof File && file.size) {
              if (file.size > 10000000) throw Error("Plik przekracza 10 MB.");
              const content = await file.text();
              const csv = file.name.toLowerCase().endsWith(".csv");
              const batch = csv ? { content } : JSON.parse(content);
              if (!csv && !Array.isArray(batch.rows))
                throw Error("Wymagana tablica rows.");
              const imported = await api(
                csv ? "research-lab/csv" : "research-lab/import",
                batch,
              );
              notify("Zapisano zdarzeń: " + imported.stored);
            }
            const h = values.get("horizon");
            set(
              await api("research-lab/" + (custom ? "report" : "demo"), {
                category: values.get("category") || "earnings",
                asset: values.get("asset") || "NVDA",
                benchmark: values.get("benchmark") || "SPY",
                currency: values.get("currency") || "PLN",
                k: Number(values.get("k")),
                horizon: h === "1h" ? h : Number(h),
              }),
            );
          } catch (err) {
            notify(
              err instanceof Error && err.name === "Error"
                ? err.message
                : "Sprawdź połączenie z API i poprawność danych.",
            );
          } finally {
            toggle(false);
          }
        }}
      >
        <fieldset
          disabled={busy}
          style={{ padding: 0, border: 0, minWidth: 0 }}
        >
          <label>
            Próba
            <select
              value={custom ? "custom" : "demo"}
              onChange={(e) => change(e.target.value === "custom")}
            >
              <option value="demo">Syntetyczna · NVDA / SPY</option>
              <option value="custom">Zaimportowane zdarzenia</option>
            </select>
          </label>
          {custom ? (
            <>
              <p>
                Opcjonalny import aktualizuje rekordy o tym samym
                identyfikatorze w obrębie grupy. Format opisuje
                docs/research.md. Pozostaw puste, aby użyć bazy.
              </p>
              <label>
                Import JSON lub CSV
                <input type="file" name="upload" accept=".json,.csv" />
              </label>
              {Object.entries({
                category: ["Kategoria", "earnings"],
                asset: ["Aktywo", "NVDA"],
                benchmark: ["Benchmark", "SPY"],
                currency: ["Waluta", "PLN"],
              }).map(([name, [label, v]]) => (
                <label key={name}>
                  {label}
                  <input required name={name} defaultValue={v} />
                </label>
              ))}
            </>
          ) : (
            <p className="muted">
              120 sztucznych zdarzeń · wyniki testują mechanikę, bez wniosków o
              skuteczności rynkowej.
            </p>
          )}
          <label>
            Horyzont
            <select name="horizon" defaultValue="5">
              <option value="1h">Godzina</option>
              <option value="1">Sesja</option>
              <option value="5">5 sesji</option>
              <option value="20">20 sesji</option>
            </select>
          </label>
          <label>
            Maksymalna liczba analogii
            <input
              name="k"
              type="number"
              min={10}
              max={100}
              defaultValue={20}
              required
            />
          </label>
          <button className="primary">
            {busy ? "Testowanie…" : "Uruchom test historyczny"}
          </button>
        </fieldset>
      </form>
      <p role="status">{message}</p>
      {result && (
        <div aria-live="polite"><BacktestPaths data={result}/>
          <h2>
            {result.source === "synthetic"
              ? "Dane syntetyczne"
              : "Dane z importu"}{" "}
            · {result.count} ocen
          </h2>
          {!result.walk ? (
            <p>
              Za mało danych. Potrzeba co najmniej 10 wcześniejszych reakcji i
              10 ocen poza próbą.
            </p>
          ) : (
            <>
              <p>
                Pokrycie próby testowej · {result.count} / {result.test_size}
              </p>
              <table>
                <thead>
                  <tr>
                    <th>Model</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>Znak</th>
                  </tr>
                </thead>
                <tbody>
                  {(
                    [
                      ["Kroczący", result.walk],
                      ["Stały", result.fixed],
                      ["Zero", result.zero],
                    ] as const
                  ).map(([name, m]) => (
                    <tr key={name}>
                      <td>{name}</td>
                      <td>{fmt(m?.mae)}</td>
                      <td>{fmt(m?.rmse)}</td>
                      <td>{fmt(m?.direction)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="muted">
                MAE i RMSE to błędy zwrotu. Mniejsze wartości oznaczają mniejszy
                błąd. Model stały używa mediany sprzed okresu testowego. Zero
                zakłada brak reakcji ponad benchmark.
              </p>
              <h2>Pokrycie przedziału P10–P90</h2>
              <strong>{fmt(result.walk.coverage)}</strong>
              <p>
                Odsetek reakcji wewnątrz historycznego zakresu. Brak kalibracji
                prawdopodobieństw.
              </p>
              <h2>Klasyfikacja</h2>
              <table>
                <thead>
                  <tr>
                    <th>Cel</th>
                    <th>Precyzja</th>
                    <th>Czułość</th>
                    <th>F1</th>
                  </tr>
                </thead>
                <tbody>
                  {(
                    [
                      ["Zwrot > 0", result.walk],
                      ["Aktywa", result.mapping],
                    ] as const
                  ).map(([label, m]) => (
                    <tr key={label}>
                      <td>{label}</td>
                      <td>{fmt(m?.precision)}</td>
                      <td>{fmt(m?.recall)}</td>
                      <td>{fmt(m?.f1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h2>Wrażliwość MAE na liczbę analogii</h2>
              {Object.entries(result.sensitivity).map(([n, v]) => (
                <p className="row" key={n}>
                  Do {n} zdarzeń<b>{fmt(v)}</b>
                </p>
              ))}
              <h2>MAE według warunków rynku</h2>
              {Object.entries(result.regimes).map(([name, m]) => (
                <p className="row" key={name}>
                  {name} · {m.count} ocen<b>{fmt(m.mae)}</b>
                </p>
              ))}
              <button
                className="full card"
                onClick={() => {
                  const a = document.createElement("a");
                  a.href = URL.createObjectURL(
                    new Blob([JSON.stringify(result, null, 2)], {
                      type: "application/json",
                    }),
                  );
                  a.download = "clarity-research.json";
                  a.click();
                  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
                }}
              >
                Eksportuj raport JSON
              </button>
            </>
          )}
        </div>
      )}
    </>
  );
}
