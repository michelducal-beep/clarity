import "./entry.css";
import { useState, useRef } from "react";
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
  const modal = useRef<HTMLDialogElement>(null);
  const [problem, feedback] = useState("");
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
      <button className="book-add" onClick={() => {
        feedback("");
        modal.current?.showModal();
      }}>+ Nowy</button>
      <dialog className="book-sheet" ref={modal} aria-labelledby="book-title">
        <form onSubmit={e => {
          e.preventDefault();
          const label = String(new FormData(e.currentTarget).get("name") || "").trim();
          if (!/^[\p{L}\p{N} _-]{1,40}$/u.test(label) || !label || label === "Główny") {
            feedback("Użyj liter, cyfr, spacji, łącznika lub podkreślenia.");
            return;
          }
          try {
            if (localStorage.getItem(bookKey(label)) !== null) {
              feedback("Portfel o tej nazwie już istnieje.");
              return;
            }
            localStorage.setItem(bookKey(label), "[]");
            modal.current?.close();
            e.currentTarget.reset();
            select(label);
          } catch {
            feedback("Zapis portfela nie powiódł się.");
          }
        }}>
          <h2 id="book-title">Nowy portfel</h2>
          <label>Nazwa portfela
            <input name="name" required maxLength={40} autoComplete="off" placeholder="np. Długoterminowy" />
          </label>
          {problem && <p className="red" role="alert">{problem}</p>}
          <button className="primary">Utwórz portfel</button>
          <button type="button" className="full" onClick={() => modal.current?.close()}>Anuluj</button>
        </form>
      </dialog>
    </div>
  );
}

const usd = (plnValue: number) =>
  new Intl.NumberFormat("pl-PL", {style: "currency", currency: "USD"}).format(plnValue / 4);

// Decimal division avoids losing a micro-unit to binary rounding (0.3 / 0.1).
function unitsFor(value: string, price: string) {
  function decimal(raw: string) {
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(raw) || raw.length > 32) return;
    return [BigInt(raw.replace(".", "")), 10n ** BigInt(raw.split(".")[1]?.length || 0)];
  }
  const a = decimal(value), b = decimal(price);
  if (!a || !b || !b[0]) return 0;
  return Number((a[0] * b[1] * 1000000n) / (a[1] * b[0])) / 1e6;
}

export function Entry({ id, trades, save }: Omit<Ledger, "p"> & {id: string}) {
  const asset = catalog.find((a) => a.id === id);
  const [op, set] = useState("buy");
  const [currency, change] = useState("PLN");
  const [amount, byAmount] = useState(false);
  const [value, enter] = useState("");
  const [price, quote] = useState(asset ? String(asset.price) : "");
  const [commission, charge] = useState("");
  const [exchange, convert] = useState("");
  const [strict, restrict] = useState(false);
  const mark = op === "mark", trade = op === "buy" || op === "sell";
  const cash = op === "in" || op === "out";
  const fee = cash || mark ? 0 : Number(commission);
  const fx = currency === "PLN" ? 1 : Number(exchange);
  const quantity = mark ? 1 : trade && amount ? unitsFor(value, price) : Number(value);
  const gross = quantity * (trade || mark ? Number(price) : 1);
  const net = gross + (op === "buy" ? fee : -fee);
  const ready = net > 0 && Number.isFinite(net) && quantity > 0;
  const money = (n: number) => new Intl.NumberFormat("pl-PL", {
    style:"currency", currency, maximumFractionDigits: 6,
  }).format(n);
  function settle(next: string) {
    if (currency === next) return;
    change(next);
    convert("");
    charge("");
    quote(asset && next === "PLN" ? String(asset.price) : "");
    if (amount || !trade) enter("");
  }
  function toggle(next: boolean) {
    if (next === amount) return;
    if (next) settle("USD");
    enter(next ? "" : quantity > 0 ? String(quantity) : "");
    byAmount(next);
  }
  return (
    <form className="deal"
      onSubmit={(e) => {
        e.preventDefault();
        const data = new FormData(e.currentTarget);
        const time = String(data.get("date") || "");
        const t: Trade = {
          at: time ? new Date(time).toISOString() : new Date().toISOString(),
          kind: mark ? "mark" : cash ? "cash" : trade ? "trade" : "dividend",
          id: cash ? "CASH" : id,
          quantity: quantity * (op === "out" || op === "sell" ? -1 : 1),
          currency, fx, fee,
        };
        if (trade || mark) t.price = Number(price);
        if (op === "buy") t.funding = strict ? "cash" : "auto";
        if (data.get("nav")) t.nav = Number(data.get("nav"));
        save([...trades, t]);
      }}
    >
      <div className="deal-pair">
        <label>Operacja
          <select value={op} onChange={(e) => {
            set(e.target.value);
            enter("");
            charge("");
            byAmount(false);
            restrict(false);
          }}>
            <option value="buy">Kupno</option>
            <option value="sell">Sprzedaż</option>
            <option value="dividend">Dywidenda</option>
            {!asset && <option value="mark">Wycena ręczna</option>}
            <option value="in">Wpłata</option>
            <option value="out">Wypłata</option>
          </select>
        </label>
        <label>Waluta rozliczenia
          <select value={currency} onChange={(e) => settle(e.target.value)}>
            {["USD", "PLN", "EUR"].map(c => <option key={c}>{c}</option>)}
          </select>
        </label>
      </div>
      {trade && <div className="deal-modes" role="group" aria-label="Sposób rozliczenia">
        <button type="button" aria-pressed={amount} onClick={() => toggle(true)}>Kwota {amount ? currency : "USD"}</button>
        <button type="button" aria-pressed={!amount} onClick={() => toggle(false)}>Jednostki</button>
      </div>}
      {!mark && <label className="deal-amount">
        {trade && !amount ? "Ilość jednostek" : "Kwota łączna"}
        <span>
          <input name="qty" type="number" min=".000001" step={amount ? "any" : ".000001"}
            required inputMode="decimal" placeholder="0,00" value={value}
            onChange={e => enter(e.target.value)} />
          <b aria-hidden="true">{trade && !amount ? "szt." : currency}</b>
        </span>
      </label>}
      {(trade || mark) && <label>Cena jednostki ({currency})
        <input name="price" type="number" min=".00000001" step="any"
          required inputMode="decimal" value={price} placeholder="0,00" onChange={e => quote(e.target.value)} />
      </label>}
      {currency !== "PLN" && <label>Kurs PLN za 1 {currency}
        <input name="fx" type="number" min=".00000001" step="any" inputMode="decimal"
          required placeholder="Wpisz kurs z rozliczenia" value={exchange} onChange={e => convert(e.target.value)} />
      </label>}
      <div key={op}>
        <label>Data lokalna · domyślnie teraz
          <input type="datetime-local" name="date" />
        </label>
        {!cash && !mark && <label>Prowizja ({currency})
          <input name="fee" type="number" min="0" step="any" inputMode="decimal"
            placeholder="0,00" value={commission} onChange={e => charge(e.target.value)} />
        </label>}
        {op === "buy" && <>
          <label className="deal-check">
            <input name="strict" type="checkbox" checked={strict} onChange={e => restrict(e.target.checked)} />
            Tylko dostępna gotówka
          </label>
          {!strict && <small>Brakująca kwota zostanie zapisana jako wpłata.</small>}
        </>}
        {(op === "buy" || cash) && (
          <details>
            <summary>Wycena dla TWR</summary>
            <label>Cały portfel tuż przed przepływem (PLN)
              <input type="number" step="any" name="nav" min="0" inputMode="decimal" />
            </label>
            <small>Wymagana do TWR, jeśli masz otwarte pozycje i operacja zmienia wpłacony kapitał.</small>
          </details>
        )}
      </div>
      <div className="deal-summary" aria-live="polite">
        {trade && <div><span>Jednostki</span><strong>{quantity > 0 ? quantity.toLocaleString("pl-PL",{maximumFractionDigits:6}) : "—"}</strong></div>}
        {fee > 0 && <div><span>Prowizja</span><strong>{money(fee)}</strong></div>}
        <div><span>{op === "buy" ? "Koszt z prowizją" : op === "sell" || op === "dividend" ? "Wpływ netto" : mark ? "Wycena za szt." : "Kwota"}</span>
          <strong>{ready ? money(net) : "—"}</strong>
        </div>
        {ready && fx > 0 && <div><span>{currency === "PLN" ? "USD · demo 4 PLN/USD" : "W księdze"}</span>
          <strong>{currency === "PLN" ? usd(net) : pln(net * fx)}</strong>
        </div>}
        {amount && <small>Kwota przed prowizją. Jednostki zaokrąglamy w dół do sześciu miejsc. Zapisujemy faktyczną wartość.</small>}
        {amount && value && price && !quantity && <small role="alert">Sprawdź kwotę i cenę. Minimum 0,000001 szt. Podaj liczby bez wykładnika.</small>}
        {gross > 0 && net <= 0 && <small role="alert">Prowizja wyczerpuje kwotę. Sprawdź dane.</small>}
      </div>
      <button className="primary" disabled={!ready || fx <= 0}>
        Zapisz transakcję · {cash ? "Gotówka" : id}
      </button>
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
      <h1>{usd(p.equity)}</h1>
      <small>{pln(p.equity)} · kurs demo 4 PLN/USD</small>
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
        <summary>Narzędzia · Import i eksport CSV</summary>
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
