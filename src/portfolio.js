import { catalog, sum } from "./risk.js";
export const key = "clarity.trades.v2";
export const selectedKey = key + ".selected";
export const bookKey = (name) => (name ? key + ".book." + name : key);
export const modeKey = (name) => "clarity.portfolio.mode.v1:" + name;
export const demoSeed = [
  {id:"NVDA",kind:"trade",quantity:100,price:130,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"},
  {id:"AAPL",kind:"trade",quantity:40,price:222.5,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"},
  {id:"BTC",kind:"trade",quantity:0.1,price:95000,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"}
];
// Old browser installations may already have saved the automatically seeded rows.
// An edited demo remains demo; only a separate, explicitly created book is local.
export function isSeeded(trades) {
  return trades.some(t => demoSeed.some(seed => Object.entries(seed).every(([k,v])=>t[k]===v)));
}
export function loadBook(name = "") {
  const saved = localStorage.getItem(bookKey(name));
  const legacy = !name && saved === null && localStorage.getItem("clarity.demo.positions.v1") !== null;
  const fresh = !name && saved === null && !legacy;
  const trades = fresh ? demoSeed.map(t=>({...t})) : read(name);
  return {trades, mode: fresh || legacy || isSeeded(trades) || localStorage.getItem(modeKey(name)) === "demo" ? "demo" : "local"};
}
export function visiblePositions(p) {
  if (p.mode === "demo") return {};
  return Object.fromEntries(p.instruments.map((a,i)=>[a.id,p.units[i]]).filter(([,units])=>typeof units==="number"&&units>0));
}
export const pln = (n) =>
  new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN" }).format(
    n,
  );
const fields = [
  "at",
  "kind",
  "id",
  "quantity",
  "price",
  "currency",
  "fx",
  "fee",
  "nav",
  "funding",
];
const dayMs = 86400000;
function check(ok, message) {
  if (!ok) throw new Error(message);
}
function finite(n, min, max) {
  return Number.isFinite(n) && n >= min && n <= max;
}

// Cash flow sign from the investor's perspective. No ambiguous multiple roots.
export function xirr(flows) {
  const days = new Map();
  for (const [ms, amount] of flows) {
    if (!Number.isFinite(ms) || !Number.isFinite(amount)) return null;
    const day = Math.floor(ms / dayMs);
    days.set(day, (days.get(day) || 0) + amount);
  }
  const entries = [...days.entries()]
    .filter(([, n]) => Math.abs(n) > 1e-8)
    .sort(([a], [b]) => a - b);
  if (entries.length < 2 || entries[0][1] >= 0 || entries.at(-1)[1] <= 0)
    return null;
  let positive = false;
  for (const [, n] of entries) {
    if (n > 0) positive = true;
    else if (positive) return null;
  }
  const start = entries[0][0],
    end = entries.at(-1)[0];
  // Scale the discounted sum by a positive constant so no exponent is positive.
  const value = (r) =>
    sum(
      entries.map(
        ([d, n]) => n * Math.exp(((r > 0 ? start - d : end - d) * r) / 365),
      ),
    );
  let lo = -18,
    hi = 14;
  if (value(lo) < 0 || value(hi) > 0) return null;
  for (let j = 0; j < 90; j++) {
    const mid = (lo + hi) / 2;
    if (value(mid) > 0) lo = mid;
    else hi = mid;
  }
  return Math.expm1((lo + hi) / 2);
}

// Only mark instrument weights as current when every held instrument has
// a verified USD quote. A stale/demo price may explain a labeled valuation
// but must not drive live concentration or attribution.
export function marketValuation(held, quotes) {
  const values = held.map(x => {
    const quote = quotes[x.id];
    const v = x.quantity * quote?.price_usd;
    return quote && ["success","stale","demo"].includes(quote.status) &&
      Number.isFinite(quote.price_usd) && quote.price_usd > 0 &&
      Number.isFinite(v) && v > 0 ? v : null;
  });
  const sumValue = values.every(v => v !== null) ? values.reduce((a,b)=>a+b,0) : null;
  const value = Number.isFinite(sumValue) ? sumValue : null;
  const stale = held.some(x => quotes[x.id]?.status === "stale");
  const demo = held.some(x => quotes[x.id]?.status === "demo");
  const weights = value && held.every(x=>quotes[x.id]?.status==="success")
    ? Object.fromEntries(held.map((x,i)=>[x.id,values[i]/value]))
    : {};
  const capitalHhi = Object.keys(weights).length ? sum(Object.values(weights).map(w=>w*w)) : null;
  return {value,complete:value!==null,stale,demo,weights,capitalHhi};
}

export function portfolio(trades, now = Date.now(), mode = "local") {
  check(
    Array.isArray(trades) && trades.length <= 10000,
    "Maksymalnie 10 000 operacji.",
  );
  const instruments = catalog.map(({id, price}) => ({id, price, at: "", source: "demo"}));
  const indices = new Map(instruments.map((a,i) => [a.id,i]));
  const units = catalog.map(() => 0),
    cost = catalog.map(() => 0),
    flows = [],
    timeline = [];
  let cash = 0,
    realized = 0,
    dividends = 0,
    fees = 0,
    net = 0,
    previous = 0,
    dated = true;
  let growth = 1,
    base = 0,
    covered = true,
    hasFlow = false;
  for (const [index, t] of trades.entries()) {
    const valid = (ok, reason) =>
      check(ok, "Operacja " + (index + 1) + " · " + reason);
    valid(
      t &&
        typeof t === "object" &&
        !Array.isArray(t) &&
        Object.keys(t).every((k) => fields.includes(k)),
      "Nieprawidłowe kolumny.",
    );
    const legacy = t.kind === undefined;
    const kind = legacy ? "trade" : t.kind;
    let i = indices.get(t.id) ?? -1;
    const external = typeof t.id === "string" && /^(USR|SEC):[a-zA-Z0-9._: -]{1,96}$/.test(t.id);
    if (external && i < 0 && kind === "trade") {
      valid(instruments.length < catalog.length + 500, "Limit 500 dodatkowych instrumentów.");
      i = instruments.length;
      indices.set(t.id, i);
      instruments.push({id:t.id, price:0, at:"", source:""});
      units.push(0);
      cost.push(0);
    }
    valid(!external || !legacy, "Podaj cenę i datę transakcji.");
    const q = t.quantity,
      fx = t.fx === undefined ? 1 : t.fx,
      fee = t.fee === undefined ? 0 : t.fee;
    valid(
      ["cash", "trade", "dividend", "mark"].includes(kind) &&
        (kind === "cash" ? t.id === "CASH" : i >= 0),
      "Brak instrumentu lub nieprawidłowy typ.",
    );
    valid(
      !legacy ||
        Object.keys(t).every((k) => ["quantity", "id", "at"].includes(k)),
      "Wymagany typ operacji.",
    );
    valid(
      finite(q, -1e9, 1e9) && q !== 0 && Number(q.toFixed(6)) === q,
      "Podaj niezerową ilość z maks. 6 miejscami po przecinku.",
    );
    const undated = legacy && (t.at === undefined || t.at === "Import");
    const ms = undated ? 0 : Date.parse(t.at);
    valid(
      undated ||
        (Number.isFinite(ms) &&
          ms > 0 &&
          new Date(ms).toISOString() === t.at &&
          ms <= now),
      "Podaj datę UTC z przeszłości.",
    );
    valid(ms >= previous, "Zachowaj kolejność od najstarszej operacji.");
    previous = ms;
    dated = dated && !undated;
    valid(
      legacy ||
        (["PLN", "EUR", "USD"].includes(t.currency) &&
          (t.currency === "PLN" ? fx === 1 : t.fx !== undefined)),
      "Dla waluty obcej podaj kurs do PLN.",
    );
    valid(
      finite(fx, 1e-8, 1e5) && finite(fee, 0, 1e9),
      "Nieprawidłowy kurs lub prowizja.",
    );
    valid(
      t.nav === undefined || finite(t.nav, 0, 1e15),
      "Nieprawidłowa wycena.",
    );
    valid(
      t.funding === undefined ||
        (kind === "trade" && q > 0 && ["cash", "auto"].includes(t.funding)),
      "Nieprawidłowy sposób finansowania.",
    );
    valid(
      kind === "trade" || kind === "mark" || t.price === undefined,
      "Cena dotyczy tylko transakcji.",
    );
    const before = units.some((x) => x > 0) ? t.nav : cash;
    let flow = 0;
    if (kind === "mark") {
      valid(external && units[i] > 0 && q === 1 && !fee && t.nav === undefined &&
        finite(t.price, 1e-8, 1e9), "Wycena wymaga otwartej pozycji i dodatniej ceny.");
      instruments[i] = {id:t.id, price:t.price * fx, at:t.at, source:"mark"};
    } else if (kind === "cash") {
      valid(!fee, "Wpisz kwotę przepływu netto.");
      flow = q * fx;
      cash += flow;
    } else if (kind === "dividend") {
      valid(
        q > fee && units[i] > 0,
        "Wymagana otwarta pozycja i dodatnia kwota netto.",
      );
      dividends += (q - fee) * fx;
      cash += (q - fee) * fx;
    } else {
      const price = legacy ? catalog[i].price : t.price;
      valid(finite(price, 1e-8, 1e9), "Podaj dodatnią cenę jednostkową.");
      const next = Number((units[i] + q).toFixed(6));
      valid(
        next >= 0 && next <= 1e9,
        "Sprzedaż przekracza pozycję lub przekroczono limit jednostek.",
      );
      const amount = (price * q + fee) * fx;
      if (q > 0) {
        if (amount > cash && t.funding !== "cash") {
          flow = amount - cash;
          cash += flow;
        }
        cost[i] += amount;
      } else {
        const released = cost[i] * (-q / units[i]);
        realized += -amount - released;
        cost[i] = next ? cost[i] - released : 0;
      }
      cash -= amount;
      units[i] = next;
      if (external) instruments[i] = {id:t.id, price:price * fx, at:t.at, source:"trade"};
    }
    fees += fee * fx;
    valid(
      cash >= -1e-8 && cash <= 1e15 && sum(cost) <= 1e15,
      "Brak gotówki albo przekroczono limit wartości.",
    );
    cash = Math.max(0, cash);
    if (flow) {
      if (before === undefined || before + flow < 0) covered = false;
      else {
        if (base > 0) growth *= before / base;
        else if (before > 1e-8) covered = false;
        base = before + flow;
      }
      hasFlow = true;
      net += flow;
      flows.push([ms, -flow]);
    }
    timeline.push({ cash, flow });
  }
  const values = units.map((n, i) => n * instruments[i].price);
  check(
    values.every((v) => Number.isFinite(v) && v >= 0),
    "Brak poprawnej ceny.",
  );
  const modeled = values.slice(0, catalog.length);
  const modelTotal = sum(modeled);
  const total = sum(values),
    equity = total + cash;
  const twr =
    hasFlow && covered && dated && (base > 0 || equity === 0)
      ? growth * (base ? equity / base : 1) - 1
      : null;
  const mwr = dated ? xirr([...flows, [now, equity]]) : null;
  return {
    mode,
    units,
    values,
    total,
    instruments, modelTotal,
    w: modelTotal ? modeled.map((x) => x / modelTotal) : [0.25, 0.55, 0, 0, 0, 0.2],
    cash,
    net,
    realized,
    unrealized: total - sum(cost),
    dividends,
    fees,
    equity,
    cost,
    timeline,
    twr: Number.isFinite(twr) ? twr : null,
    mwr,
  };
}

export function read(name = "") {
  const data = JSON.parse(
    localStorage.getItem(bookKey(name)) ??
      (!name ? localStorage.getItem("clarity.demo.positions.v1") : null) ??
      "[]",
  );
  portfolio(data);
  return data.map((t) => ({ ...t, at: t.at ?? "Import" }));
}

export function toCSV(trades) {
  portfolio(trades);
  return [
    fields.join(","),
    ...trades.map((t) => fields.map((k) => t[k] ?? "").join(",")),
  ].join("\r\n");
}
export function fromCSV(text) {
  const lines = text
    .replace(/^\uFEFF/, "")
    .trimEnd()
    .split(/\r?\n/);
  const columns = lines.shift().split(",");
  check(
    columns.length === fields.length && columns.join(",") === fields.join(","),
    "Pobierz wzór CSV i zachowaj nagłówek.",
  );
  check(
    lines.length > 0 && lines.length <= 10000,
    "Oczekiwano 1–10 000 operacji.",
  );
  const trades = lines.map((line, i) => {
    const cells = line.split(",");
    check(
      cells.length === fields.length,
      "Błędna liczba kolumn w wierszu " + (i + 2),
    );
    const t = {};
    for (const [j, key] of fields.entries()) {
      const cell = cells[j];
      if (!cell) continue;
      if (["quantity", "price", "fx", "fee", "nav"].includes(key)) {
        check(
          /^-?\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i.test(cell),
          "Błędna liczba w wierszu " + (i + 2),
        );
        t[key] = Number(cell);
      } else t[key] = cell;
    }
    check(t.at, "Brak daty w wierszu " + (i + 2));
    return t;
  });
  portfolio(trades);
  return trades;
}

// Reuse the validated cash/flow ledger. Only exact completed-day price and FX
// observations are eligible. No current prices, adjusted closes or forward fill.
export function historicalLedgerNAV(trades,marks,now=Date.now()) {
  const ledger=portfolio(trades, now);
  if (!trades.length || trades.some(t=>!t.kind||!Number.isFinite(Date.parse(t.at))))
    return {status:"insufficient_evidence",points:[],missing:[],reason:"dated_transactions_required"};
  const today=Math.floor(now/dayMs)*dayMs, first=Math.floor(Date.parse(trades[0].at)/dayMs)*dayMs;
  const start=Math.max(first,today-366*dayMs);
  let index=0,cash=0,net=0;
  const units={}, points=[],missing=[];
  for(let day=start;day<today;day+=dayMs) {
    while(index<trades.length&&Date.parse(trades[index].at)<day+dayMs) {
      const t=trades[index], line=ledger.timeline[index++];
      if(t.kind==="trade")units[t.id]=Number(((units[t.id]??0)+t.quantity).toFixed(6));
      cash=line.cash;net+=line.flow;
    }
    const at=new Date(day).toISOString().slice(0,10), fx=marks.fx?.[at];
    const held=Object.entries(units).filter(([,n])=>n>0);
    const absent=held.filter(([id])=>!Number.isFinite(marks.series?.[id]?.[at])||marks.series[id][at]<=0).map(([id])=>id);
    const validFX=Number.isFinite(fx)&&fx>0;
    if(absent.length||(!validFX&&held.length)) {
      missing.push({at,assets:absent,fxMissing:!validFX});continue;
    }
    const invested=held.reduce((total,[id,n])=>total+n*marks.series[id][at],0);
    const value=held.length?cash+invested*fx:cash;
    if(!Number.isFinite(value)){missing.push({at,assets:[],fxMissing:!validFX});continue;}
    points.push({at,value,net,profit:value-net,usd:validFX?value/fx:null});
  }
  const last=points.at(-1);
  // XIRR is computed only to the last observed NAV, including dated cash
  // flows through that day. Unverified intraday flow-adjusted TWR is omitted.
  const flows=last?trades.flatMap((t,i)=>Date.parse(t.at)<Date.parse(last.at)+dayMs&&ledger.timeline[i].flow?[[Date.parse(t.at),-ledger.timeline[i].flow]]:[]):[];
  const mwr=last?xirr([...flows,[Date.parse(last.at)+dayMs-1,last.value]]):null;
  return {status:points.length?(missing.length||marks.status!=="success"?"partial":"success"):"insufficient_evidence",points,missing,mwr,twr:null};
}
