import { useState } from "react";
import { api } from "./services.js";
type Provider = {
  name: string;
  variable: string;
  configured: boolean;
  last_success?: string;
  updated?: string;
  remaining?: number;
  http?: number;
  validated?: boolean;
  checked?: string;
  error?: string;
  hits?: number;
  calls?: number;
};
const uses: Record<string, string> = {
  EODHD: "Historia i kursy do PLN",
  Marketaux: "Wiadomości",
  "Twelve Data": "Notowania akcji",
  CoinGecko: "Bitcoin",
  Ollama: "Ekstrakcja lokalna",
  SEC: "Katalog i raporty",
  ECB: "Komunikaty EBC",
  Fed: "Polityka pieniężna",
  FRED: "Stopa DFF",
  OpenFIGI: "Mapowanie ISIN na FIGI",
  "State Street": "Arkusz składu SPY",
  GLEIF: "Identyfikatory podmiotów",
};
export function Center() {
  const [rows, set] = useState<Provider[]>([]);
  const [busy, wait] = useState(false),
    [error, warn] = useState("");
  const [fees, prices] = useState([1, 60, 30, 0, 0, 0]);
  async function scan(name = "") {
    wait(true);
    warn("");
    try {
      set(
        await api(
          name
            ? "integrations/test/" + encodeURIComponent(name)
            : "integrations",
          name ? {} : undefined,
        ),
      );
    } catch (e) {
      warn(
        e instanceof Error && e.name === "Error"
          ? e.message
          : "Brak połączenia z API.",
      );
    } finally {
      wait(false);
    }
  }
  const [calls, minutes, days, free, price, fixed] = fees;
  const volume = Math.ceil(((calls * 1440) / Math.max(1, minutes)) * days);
  return (
    <>
      <h2>Centrum integracji</h2>
      <p className="muted">
        Dane diagnostyczne od startu API. Test wykonuje odczyty i może zużyć
        limit dostawcy. Wyniki GET pozostają w cache do 5 minut.
      </p>
      <button className="card full" disabled={busy} onClick={() => scan()}>
        Odczytaj konfigurację
      </button>
      <button className="card full" disabled={busy} onClick={() => scan("all")}>
        Testuj skonfigurowane usługi
      </button>
      {busy && (
        <div role="status" className="loading">
          Sprawdzam dostępność…
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {rows.map((x) => (
        <details key={x.name} className="asset">
          <summary>
            {x.name} ·{" "}
            {!x.configured
              ? "Brak ustawień"
              : x.error
                ? "Błąd"
                : x.validated
                  ? "Test OK"
                  : x.last_success
                    ? "Odebrano dane"
                    : "Bez testu"}
          </summary>
          <p>{uses[x.name]}</p>
          <p>Dostęp · {!x.configured ? "wymaga konfiguracji"
            : x.http === 401 || x.http === 403 ? "odmowa dostępu"
            : x.error ? "niepotwierdzony"
            : x.validated ? "potwierdzony dla testowanego zapytania"
            : "jeszcze nie sprawdzono"}</p>
          <small>
            {x.variable
              ? "Ustaw " +
                x.variable +
                " w backend/.env i uruchom ponownie API."
              : "Dostęp bez klucza dostawcy."}
          </small>
          <p>
            Ostatni sukces ·{" "}
            {x.last_success
              ? new Date(x.last_success).toLocaleString("pl")
              : "—"}
          </p>
          <p>Data danych · {x.updated || "brak informacji"}</p>
          <p>
            HTTP · {x.http ?? "—"} · pozostały limit · {x.remaining ?? "—"}
          </p>
          <p>
            Zapytania · {x.calls ?? 0} · z pamięci · {x.hits ?? 0}
          </p>
          {x.error && <p className="red">{x.error}</p>}
          {x.configured && (
            <button
              disabled={busy}
              className="card full"
              onClick={() => scan(x.name)}
            >
              Testuj {x.name}
            </button>
          )}
        </details>
      ))}
      <details>
        <summary>Kalkulator zużycia API</summary>
        <small>
          Dla jednego planu przy pracy całodobowej. Wpisz ceny we wspólnej
          walucie według własnej umowy. Koszt nie uwzględnia ponowień.
        </small>
        {[
          "Jednostki na cykl po grupowaniu",
          "Interwał w minutach",
          "Dni",
          "Jednostki w cenie",
          "Koszt dodatkowej jednostki",
          "Koszt stały za okres",
        ].map((label, i) => (
          <label key={label}>
            {label}
            <input
              type="number"
              step="any"
              min={i === 1 ? 1 : 0}
              value={fees[i]}
              onChange={(e) =>
                prices(
                  fees.map((v, j) =>
                    j === i
                      ? Math.max(
                          i === 1 ? 1 : 0,
                          Math.min(1e9, +e.target.value),
                        )
                      : v,
                  ),
                )
              }
            />
          </label>
        ))}
        <output>
          {volume.toLocaleString("pl")} jednostek · koszt{" "}
          {(fixed + Math.max(0, volume - free) * price).toFixed(2)}
        </output>
      </details>
    </>
  );
}
