import { useState } from "react";
import { catalog } from "./risk.js";
import {
  selectedKey,
  bookKey,
  pln,
  portfolio,
  toCSV,
  fromCSV,
} from "./portfolio.js";
export type Trade = {
  id: string;
  quantity: number;
  at: string;
  kind?: "trade" | "cash" | "dividend" | "mark";
  price?: number;
  currency?: string;
  fx?: number;
  fee?: number;
  nav?: number;
  funding?: "cash" | "auto";
};
type Save = (t: Trade[]) => void;
type Ledger = { trades: Trade[]; save: Save; p: ReturnType<typeof portfolio> };
export function selectedBook() {
  try {
    return localStorage.getItem(selectedKey) || "";
  } catch {
    return "";
  }
}
export function Accounts({
  name,
  select,
}: {
  name: string;
  select: (s: string) => void;
}) {
  const prefix = bookKey("");
  const names = Object.keys(localStorage)
    .filter((k) => k.startsWith(prefix + ".book."))
    .map((k) => k.slice((prefix + ".book.").length))
    .sort();
  return (
    <div className="row">
      <select
        aria-label="Wybierz portfel"
        value={name}
        onChange={(e) => select(e.target.value)}
      >
        <option value="">Główny</option>
        {names.map((n) => (
          <option key={n}>{n}</option>
        ))}
      </select>
      <button
        onClick={() => {
          const label = prompt("Nazwa nowego portfela, do 40 znaków")?.trim();
          if (!label) return;
          if (
            !/^[\p{L}\p{N} _-]{1,40}$/u.test(label) ||
            label === "Główny" ||
            names.includes(label)
          ) {
            alert(
              "Wybierz unikalną nazwę. Użyj liter, cyfr, spacji, łącznika lub podkreślenia.",
            );
            return;
          }
          try {
            localStorage.setItem(bookKey(label), "[]");
            select(label);
          } catch {
            alert("Zapis portfela nie powiódł się.");
          }
        }}
      >
        + Nowy
      </button>
    </div>
  );
}

export function Entry({
  id,
  trades,
  save,
}: {
  id: string;
  trades: Trade[];
  save: Save;
}) {
  const [op, set] = useState("buy"),
    [currency, change] = useState("PLN");
  const mark = op === "mark";
  const trade = op === "buy" || op === "sell",
    cash = op === "in" || op === "out";
  const asset = catalog.find((a) => a.id === id)!;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const time = String(data.get("date") || "");
        const at = time
          ? new Date(time).toISOString()
          : new Date().toISOString();
        const t: Trade = {
          at,
          kind: mark ? "mark" : cash ? "cash" : trade ? "trade" : "dividend",
          id: cash ? "CASH" : id,
          quantity: mark ? 1 :
            Number(data.get("qty")) * (op === "out" || op === "sell" ? -1 : 1),
          currency,
          fx: currency === "PLN" ? 1 : Number(data.get("fx")),
          fee: Number(data.get("fee") || 0),
        };
        if (trade || mark) t.price = Number(data.get("price"));
        if (op === "buy") t.funding = data.get("strict") ? "cash" : "auto";
        if (data.get("nav")) t.nav = Number(data.get("nav"));
        save([...trades, t]);
      }}
    >
      <label>
        Operacja
        <select value={op} onChange={(e) => set(e.target.value)}>
          <option value="buy">Kupno</option>
          <option value="sell">Sprzedaż</option>
          <option value="dividend">Dywidenda</option>
          {!asset && <option value="mark">Wycena ręczna</option>}
          <option value="in">Wpłata</option>
          <option value="out">Wypłata</option>
        </select>
      </label>
      <div key={op}>
        {!mark && <label>
          {trade ? "Ilość jednostek" : "Kwota łączna"}
          <input
            name="qty"
            type="number"
            min=".000001"
            step=".000001"
            required
            inputMode="decimal"
          />
        </label>}
        <label>
          Waluta rozliczenia
          <select value={currency} onChange={(e) => change(e.target.value)}>
            {["PLN", "USD", "EUR"].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </label>
        {currency !== "PLN" && (
          <label>
            Kurs PLN za 1 {currency}
            <input
              name="fx"
              key={currency}
              type="number"
              min="0.00000001"
              step="any"
              inputMode="decimal"
              required
            />
          </label>
        )}
        {(trade || mark) && (
          <label>
            Cena jednostki ({currency})
            <input
              key={currency}
              name="price"
              type="number"
              min=".00000001"
              step="any"
              required
              inputMode="decimal"
              defaultValue={currency === "PLN" ? asset?.price : undefined}
            />
          </label>
        )}
        {!cash && !mark && (
          <label>
            Prowizja ({currency})
            <input
              name="fee"
              type="number"
              min="0"
              step="any"
              inputMode="decimal"
              defaultValue={0}
            />
          </label>
        )}
        {op === "buy" && (
          <>
            <label>
              <input
                name="strict"
                type="checkbox"
                style={{
                  width: 18,
                  display: "inline",
                  verticalAlign: "middle",
                }}
              />{" "}
              Tylko dostępna gotówka
            </label>
            <small>Domyślnie brakującą kwotę księgujemy jako wpłatę.</small>
          </>
        )}
        <label>
          Data lokalna · domyślnie teraz
          <input type="datetime-local" name="date" />
        </label>
        {(op === "buy" || cash) && (
          <details>
            <summary>Wycena dla TWR</summary>
            <label>
              Cały portfel tuż przed przepływem (PLN)
              <input
                type="number"
                step="any"
                name="nav"
                min="0"
                inputMode="decimal"
              />
            </label>
            <small>
              Wymagana do TWR, jeśli masz otwarte pozycje i operacja zmienia
              wpłacony kapitał.
            </small>
          </details>
        )}
        <button className="primary">
          Zapisz transakcję · {cash ? "Gotówka" : id}
        </button>
      </div>
    </form>
  );
}
const rate = (n: number | null) =>
  n == null
    ? "—"
    : new Intl.NumberFormat("pl-PL", {
        style: "percent",
        maximumFractionDigits: 2,
      }).format(n);
export function Results({ p }: { p: Ledger["p"] }) {
  return (
    <>
      <small>Wartość portfela z gotówką · {p.instruments.length > catalog.length ? "ceny demo i własne" : "ceny demo"}</small>
      <h1>{pln(p.equity)}</h1>
      <div className="row">
        <span>Instrumenty</span>
        {pln(p.total)}
      </div>
      <div className="row">
        <span>Gotówka PLN</span>
        {pln(p.cash)}
      </div>
      <details>
        <summary>Wyniki i przepływy</summary>
        {Object.entries({
          "Wpłaty netto": p.net,
          "Wynik zrealizowany": p.realized,
          "Wynik otwarty": p.unrealized,
          "Dywidendy netto": p.dividends,
          "Prowizje w wyniku": p.fees,
          "Wynik łącznie": p.equity - p.net,
        }).map(([label, n]) => (
          <p className="row" key={label}>
            {label}
            <b>{pln(n)}</b>
          </p>
        ))}
        <p className="row">
          TWR łącznie <b>{rate(p.twr)}</b>
        </p>
        <p className="row">
          MWR · XIRR rocznie <b>{rate(p.mwr)}</b>
        </p>
        <small>
          TWR wyłącza efekt wpłat i wypłat. Kreska oznacza brak pełnych wycen
          lub dat, zbyt krótki okres albo niejednoznaczny XIRR. Ceny końcowe są
          syntetyczne. Analiza ryzyka obejmuje wyłącznie instrumenty.
        </small>
      </details>
    </>
  );
}
function describe(t: Trade) {
  if (t.kind === "mark") return "Wycena · " + t.id + " · " + t.price + " " + t.currency;
  if (t.kind === "cash")
    return (
      (t.quantity > 0 ? "Wpłata" : "Wypłata") +
      " · " +
      Math.abs(t.quantity) +
      " " +
      t.currency
    );
  if (t.kind === "dividend")
    return "Dywidenda " + t.id + " · " + t.quantity + " " + t.currency;
  return (
    (t.quantity > 0 ? "Kupno" : "Sprzedaż") +
    " " +
    t.id +
    " · " +
    Math.abs(t.quantity) +
    " szt." +
    (t.price ? " × " + t.price + " " + t.currency : " · cena demo")
  );
}
export function History({ trades, p, save }: Ledger) {
  const [limit, more] = useState(12);
  const [error, warn] = useState("");
  return (
    <>
      <h2>Historia transakcji</h2>
      {trades
        .slice(-limit)
        .reverse()
        .map((t, i) => {
          const row = p.timeline[trades.length - i - 1];
          return (
            <div className="asset" key={i}>
              <small>
                {t.at === "Import" ? t.at : new Date(t.at).toLocaleString("pl")}
              </small>
              <p>{describe(t)}</p>
              <small>
                {t.fee ? "Prowizja " + t.fee + " " + t.currency + " · " : ""}
                {t.fx && t.fx !== 1 ? "Kurs " + t.fx + " · " : ""}
                {row.flow ? "Przepływ " + pln(row.flow) + " · " : ""}Saldo{" "}
                {pln(row.cash)}
              </small>
            </div>
          );
        })}
      {limit < trades.length && (
        <button onClick={() => more(limit + 25)}>Pokaż starsze</button>
      )}
      {!!trades.length && (
        <button onClick={() => save(trades.slice(0, -1))}>
          Cofnij ostatnią transakcję
        </button>
      )}
      <details>
        <summary>Import i eksport CSV</summary>
        <p>
          Wczytanie pliku po potwierdzeniu zastępuje historię wybranego
          portfela. Zapisz najpierw kopię.
        </p>
        <button
          className="card full"
          onClick={() => {
            const url = URL.createObjectURL(
              new Blob([toCSV(trades)], { type: "text/csv;charset=utf-8" }),
            );
            const link = document.createElement("a");
            link.download = "clarity.csv";
            link.href = url;
            link.click();
            setTimeout(() => URL.revokeObjectURL(url), 5000);
          }}
        >
          {trades.length ? "Pobierz historię CSV" : "Pobierz wzór CSV"}
        </button>
        <label>
          Plik CSV · maks. 4 MB
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={async (e) => {
              const file = e.target.files?.[0];
              if (!file) return;
              e.target.value = "";
              warn("");
              try {
                if (file.size > 4000000)
                  throw Error("Przekroczono limit rozmiaru.");
                const data = fromCSV(await file.text());
                if (
                  confirm(
                    "Zastąpić bieżącą historię? Liczba operacji w pliku: " +
                      data.length,
                  )
                )
                  save(data);
              } catch (err) {
                warn(
                  err instanceof Error
                    ? err.message
                    : "Nie można wczytać pliku.",
                );
              }
            }}
          />
        </label>
        {error && <p role="alert">{error}</p>}
      </details>
    </>
  );
}
