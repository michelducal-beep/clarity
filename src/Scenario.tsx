import {visiblePositions} from "./portfolio.js";
import {Info} from "./Explain";
import { api } from "./services.js";
import { useState, useMemo, useRef } from "react";
import { Mark, registry } from "./Identity";
import { QuotePrice, usd, Compare, RiskCheck, type Position } from "./Market";
import { catalog, stats, allocate, market, scenarios } from "./risk.js";
import { diversity } from "./diversification.js";
import { Future } from "./Quant";
import sec from "../backend/sec.json";

const pc = (n: number) => (n * 100).toFixed(1).replace(".", ",") + "%";
const delta = (x: number) =>
  (x > 0 ? "+" : "") + x.toFixed(1).replace(".", ",");
const labels = ["Sektory", "Aktywa", "Regiony", "Ryzyko", "Koncentracja"];
function groups(w: number[], mode: number): Record<string, number> {
  const d = diversity(w);
  if (mode === 0 || mode === 2) {
    const g = d.breakdown[mode === 0 ? 0 : 1];
    return {
      ...g.groups,
      ...(g.coverage < 0.99999 ? { Pozostałe: 1 - g.coverage } : {}),
    };
  }
  const parts = d.risk.parts.map(Math.abs),
    gross = parts.reduce((s: number, n: number) => s + n, 0);
  const biggest = Math.max(...w);
  if (mode === 4) return { Największa: biggest, Reszta: 1 - biggest };
  return Object.fromEntries(
    w.map((v, i) => [catalog[i].id, mode === 3 ? parts[i] / gross : v]),
  );
}
export function PairChart({
  before,
  after,
}: {
  before: number[];
  after: number[];
}) {
  const [mode, set] = useState(0);
  const [a, b] = useMemo(
    () => [groups(before, mode), groups(after, mode)],
    [before, after, mode],
  );
  const names = Array.from(new Set([...Object.keys(a), ...Object.keys(b)]))
    .filter((n) => a[n] || b[n])
    .sort((x, y) => (a[y] || 0) - (a[x] || 0));
  const peak = Math.max(...Object.values(a), ...Object.values(b), 0.01);
  return (
    <article className="panel pair">
      <div className="pairHead">
        <select
          aria-label="Przekrój struktury"
          value={mode}
          onChange={(e) => set(+e.target.value)}
        >
          {labels.map((n, i) => (
            <option value={i} key={n}>
              {i ? n : "Struktura portfela"}
            </option>
          ))}
        </select>
        <small>
          <i />
          Teraz　
          <i />
          Po zmianie
        </small>
      </div>
      <div className="columns">
        {names.map((n) => (
          <div key={n}>
            {[a, b].map((o, j) => (
              <div key={j} style={{ height: ((o[n] || 0) / peak) * 100 + "%" }}>
                <span>{Math.round((o[n] || 0) * 100)}%</span>
              </div>
            ))}
            <b>{n}</b>
          </div>
        ))}
      </div>
      {mode === 3 && (
        <small>Udział w sumie bezwzględnych wkładów w ryzyko.</small>
      )}
      {mode === 0 && names.includes("Pozostałe") && (
        <small className="coverage">Pozostałe · brak klasyfikacji</small>
      )}
    </article>
  );
}
function Paths({ before, after }: { before: number[]; after: number[] }) {
  const [days, pick] = useState(63),
    [shock, set] = useState(0);
  const data = useMemo(
    () =>
      [before, after].map((w) => {
        const r = stats(w).daily;
        return Array.from({ length: 10 }, (_, i) =>
          (i ? scenarios(r, Math.round((days * i) / 9)) : [0, 0, 0]).map(
            (x) => (1 + x) * (1 - shock / 100) - 1,
          ),
        );
      }),
    [days, before, after, shock],
  );
  const all = data.flat(2),
    lo = Math.min(...all, 0),
    hi = Math.max(...all, 0);
  const y = (v: number) => 128 - (116 * (v - lo)) / (hi - lo || 1);
  const line = (k: number, j: number) =>
    data[k].map((v, i) => [10 + 34 * i, y(v[j])].join(","));
  return (
    <article className="panel paths">
      <h2>Future Lab</h2>
      <div className="dual">
        <select
          aria-label="Scenariusz"
          value={shock}
          onChange={(e) => set(+e.target.value)}
        >
          {[0, 5, 10, 20].map((x) => (
            <option key={x} value={x}>
              {x ? "Szok −" + x + "%" : "Scenariusz bazowy"}
            </option>
          ))}
        </select>
        <select
          aria-label="Horyzont"
          value={days}
          onChange={(e) => pick(+e.target.value)}
        >
          {[21, 63, 252].map((n) => (
            <option value={n} key={n}>
              {n} sesji
            </option>
          ))}
        </select>
      </div>
      <svg
        viewBox="0 0 328 152"
        role="img"
        aria-label="Mediany obu wariantów i zakres P10–P90 po zmianie"
      >
        <path
          d={"M10 " + y(0) + "h306"}
          stroke="#516983"
          strokeDasharray="3 4"
        />
        <polygon
          points={[...line(1, 0), ...line(1, 2).reverse()].join(" ")}
          fill="#0b83dd44"
        />
        {[0, 1].map((k) => (
          <polyline
            key={k}
            points={line(k, 1).join(" ")}
            stroke={k ? "#1be6ba" : "#83bfff"}
            strokeWidth={2.5}
            fill="none"
          />
        ))}
        <g fill="#c5dbef" fontSize="11">
          <text x="10" y="146">
            Start
          </text>
          <text x="316" y="146" textAnchor="end">
            {days} sesji
          </text>
          <text x="10" y="11">
            {pc(hi)}
          </text>
          <text x="10" y="126">
            {pc(lo)}
          </text>
        </g>
      </svg>
      {data.map((v, i) => (
        <div key={i} className="spread">
          <b style={{ color: i ? "#1be6ba" : "#83bfff" }}>
            {i ? "Po zmianie" : "Obecnie"}
          </b>
          <span>{pc(v[9][1])}</span>
          <small>
            {pc(v[9][0])} do {pc(v[9][2])}
          </small>
        </div>
      ))}
      <small>
        Mediana i zakres P10–P90. Pasmo dotyczy wariantu po zmianie. 1000
        symulacji z bloków po 20 sesji, bez opłat i podatków. Szok obejmuje cały
        koszyk na początku okresu. Dane syntetyczne, bez prognozy cen.
      </small>
    </article>
  );
}
type Funding = "additional" | "cash" | "rebalance";
type SimulationRequest = {visible_positions: Record<string,number>; simulation: {asset_id:string;amount_usd:number;funding:Funding}};
type SimulationReport = {
  status:string;reason?:string;total_usd:number;observations?:number;as_of?:string;
  metrics?:Record<string,number|null>;after?:{metrics:Record<string,number|null>};
  sources?:Record<string,{source?:string}>;
};
function RealSimulation({payload}:{payload:SimulationRequest}) {
  const [result,setResult]=useState<SimulationReport>(),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const valid=Number.isFinite(payload.simulation.amount_usd) && payload.simulation.amount_usd>0 && payload.simulation.amount_usd<=1e12;
  const messages:Record<string,string>={
    cash_usd_unverified:"Brak potwierdzonego salda gotówki w USD.",
    insufficient_funds:"Kwota przeniesienia przekracza wycenę portfela.",
    incomplete_valuation:"Brak pełnej bieżącej wyceny portfela.",
    unknown_or_inactive_listing:"Instrument niedostępny lub nieaktywny.",
    candidate_quote_unavailable:"Brak potwierdzonej ceny wybranego instrumentu.",
  };
  async function check() {
    setBusy(true);setError("");setResult(undefined);
    try {setResult(await api("live/dashboard-simulation",payload))}
    catch(e){setError(e instanceof Error?e.message:"Brak połączenia z API.")}
    finally{setBusy(false)}
  }
  const metrics:[string,string,"pct"|"hhi"|"score"][]=[["Zmienność roczna","volatility","pct"],["Koncentracja HHI","capital_hhi","hhi"],["Dywersyfikacja","diversification_score","score"]];
  const format=(v:unknown,kind:string)=>typeof v==="number"&&Number.isFinite(v)?kind==="pct"?pc(v):v.toFixed(kind==="hhi"?4:1):"—";
  return <section>
    <button className="primary" disabled={!valid||busy||!Object.keys(payload.visible_positions).length} onClick={check}>{busy?"Pobieranie danych…":"Sprawdź na danych dostawców"}</button>
    {error&&<p role="alert">{error}</p>}
    {result&&<div role="status">
      <b>Symulacja na danych dostawców</b>
      {result.status==="success"&&result.after?.metrics?
        <>
          <p>Wycena przed zmianą: {new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(result.total_usd)} · {result.observations} obserwacji · {result.as_of}</p>
          {metrics.map(([label,key,percent])=><p key={key}>{label} · {format(result.metrics?.[key],percent)} → {format(result.after?.metrics[key],percent)}</p>)}
          <small>{Array.from(new Set(Object.values(result.sources??{}).map(v=>v.source).filter(Boolean))).join(", ")} · Porównanie historyczne, bez kosztów i podatków. Nie zapisuje transakcji.</small>
        </>:<p>{messages[result.reason??""]??(result.status==="stale"?"Historia nieaktualna.":"Brak wystarczających danych do porównania.")}</p>}
    </div>}
  </section>;
}
type Analytics = {
  status:string;reason?:string;as_of?:string;observations?:number;
  sources?:Record<string,{source?:string}>;
  weights?:Record<string,number>;target?:Record<string,number>;
  metrics?:Record<string,number|null>;after?:{metrics:Record<string,number|null>};
  history?:{month:number;real:number[][];real_extended?:number[][]}[];paths?:number;
  solver?:{turnover:number;gross_trade_fraction:number;constraints:{min_weight:number;max_weight:number;max_turnover:number|null};maximum_constraint_violation:number;in_sample_improvement:boolean};
  cost_bps?:number|null;estimated_cost_fraction?:number|null;
};
function BrowserAnalytics({positions,kind}:{positions:Record<string,number>;kind:"optimization"|"future"}) {
  const [result,setResult]=useState<Analytics>(),[busy,setBusy]=useState(false),[error,setError]=useState("");
  const [min,setMin]=useState("0"),[max,setMax]=useState("100"),[turnover,setTurnover]=useState(""),[cost,setCost]=useState("");
  const valid=min!==""&&max!==""&&Number(min)>=0&&Number(max)<=100&&Number(min)<=Number(max)&&([turnover,cost].every(v=>v===""||Number.isFinite(Number(v)))&&(turnover===""||Number(turnover)>=0&&Number(turnover)<=100)&&(cost===""||Number(cost)>=0&&Number(cost)<=1000));
  const future=kind==="future", title=future?"Future Lab · dane dostawców":"Minimalna wariancja · dane dostawców";
  const currency=(n:number)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0}).format(n);
  async function check() {
    setBusy(true);setError("");setResult(undefined);
    try {setResult(await api("live/dashboard-"+kind,{visible_positions:positions,...(!future?{min_weight:Number(min)/100,max_weight:Number(max)/100,max_turnover:turnover===""?null:Number(turnover)/100,cost_bps:cost===""?null:Number(cost)}:{})}))}
    catch(e){setError(e instanceof Error?e.message:"Brak połączenia z API.")}
    finally{setBusy(false)}
  }
  return <section>
    {!future&&<details><summary>Ograniczenia i koszt transakcji</summary><small>Procent wartości instrumentów; obrót netto = połowa sumy zmian wag. Koszt w punktach bazowych od obrotu brutto. Puste pole oznacza brak założenia.</small>
      <label>Minimalna waga (%)<input type="number" min="0" max="100" step="1" value={min} disabled={busy} onChange={e=>{setMin(e.target.value);setResult(undefined)}}/></label>
      <label>Maksymalna waga (%)<input type="number" min="0" max="100" step="1" value={max} disabled={busy} onChange={e=>{setMax(e.target.value);setResult(undefined)}}/></label>
      <label>Maksymalny obrót netto (%)<input type="number" min="0" max="100" step="1" value={turnover} disabled={busy} onChange={e=>{setTurnover(e.target.value);setResult(undefined)}} placeholder="Bez limitu"/></label>
      <label>Koszt od obrotu brutto (pb)<input type="number" min="0" max="1000" step="1" value={cost} disabled={busy} onChange={e=>{setCost(e.target.value);setResult(undefined)}} placeholder="Nie podano"/></label>
    </details>}
    <button className="card full" disabled={busy||!Object.keys(positions).length||(!future&&!valid)} onClick={check}>{busy?"Pobieranie danych…":title}</button>
    {error&&<p role="alert">{error}</p>}
    {result&&<div role="status">
      <b>{future?"Porównanie historycznych ścieżek":"Wariant minimalnej wariancji"}</b>
      {result.status==="success"?
        <>
          <p>{result.observations} obserwacji · {result.as_of} · {Array.from(new Set(Object.values(result.sources??{}).map(v=>v.source).filter(Boolean))).join(", ")}</p>
          {future?
            <>
              <small>3 miesiące · {result.paths} wspólnych ścieżek · {result.history?.at(-1)?.real_extended?"P05 / P10 / mediana / P90 / P95":"P10 / mediana / P90"} · USD</small>
              {(result.history?.at(-1)?.real_extended??result.history?.at(-1)?.real)?.map((row,i)=><p key={i}>{i?"Równe wagi":"Bieżące wagi"} · {row.map(currency).join(" / ")}</p>)}
              <small>Losowanie bloków historii, przywracanie wag co miesiąc, bez wpłat, opłat i podatków. Zakres nie jest skalibrowaną prognozą.</small>
            </>:
            <>
              <p>Zmienność roczna · {pc(result.metrics?.volatility??NaN)} → {pc(result.after?.metrics.volatility??NaN)}</p>
              {Object.entries(result.target??{}).map(([id,w])=><p key={id}>{id} · {pc(result.weights?.[id]??0)} → {pc(w)}</p>)}
              {result.solver&&<><p>Obrót netto: {pc(result.solver.turnover)} · brutto: {pc(result.solver.gross_trade_fraction)}</p><p>Waga: {pc(result.solver.constraints.min_weight)} – {pc(result.solver.constraints.max_weight)} · maks. obrót: {result.solver.constraints.max_turnover==null?"bez limitu":pc(result.solver.constraints.max_turnover)}</p></>}
              <small>Minimum wariancji na próbie historycznej, obecne instrumenty, brak krótkiej sprzedaży, podatków i celu zwrotu. {result.estimated_cost_fraction==null?"Koszty nieznane.":"Szacowany koszt jednorazowy: "+pc(result.estimated_cost_fraction)+" wartości aktywów."} Nie jest rekomendacją transakcji.</small>
            </>}
        </>:<p>{result.reason==="at_least_two_assets"?"Wymagane co najmniej dwa wycenione instrumenty.":result.status==="stale"?"Historia nieaktualna.":result.reason?.includes("feasible")?"Brak rozwiązania spełniającego zadane ograniczenia.":"Brak wystarczających danych historycznych."}</p>}
    </div>}
  </section>;
}
export type Trial = {
  before: number[];
  after: number[];
  note: string;
  id: string;
  amount: number;
  funding: Funding;
};
export function Scenario({
  p,
  initial,
  discuss,
}: {
  p: Position;
  initial: number;
  discuss: (trial: Trial) => void;
}) {
  const [index, choose] = useState(initial),
    [source, fund] = useState(0),
    [lab, show] = useState(false),
    [draft, edit] = useState("10000"),
    [query, search] = useState("");
  const [expanded, expand] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const asset = catalog[index],
    id = asset.id,
    base = (p.modelTotal || 124580) / 4;
  const limit =
    source === 1
      ? p.modelTotal
        ? p.cash / 4
        : 0
      : source === 2
        ? base
        : 99 * base;
  const entered = Number(draft);
  const amount = Math.max(0, Math.min(limit, entered || 0));
  const funding:Funding = (["additional","cash","rebalance"] as const)[source];
  const simulationPayload:SimulationRequest = {
    visible_positions:visiblePositions(p),
    simulation:{asset_id:id,amount_usd:entered,funding}
  };
  const weight = amount / (base + (source === 2 ? 0 : amount));
  const next = useMemo(() => allocate(p.w, id, weight), [p.w, id, weight]);
  const [a, b] = useMemo(() => [diversity(p.w), diversity(next)], [p.w, next]);
  const score = (b.score ?? 0) - (a.score ?? 0);
  const concentration = 100 * (b.capital - a.capital),
    risk = 100 * (b.risk.vol - a.risk.vol);
  const tech = (g: ReturnType<typeof diversity>) =>
    Number(Reflect.get(g.breakdown[0].groups, "Technologia") || 0);
  const changes: [string, number, number][] = [
    ["Dywersyfikacja", score, 1],
    ["Koncentracja", concentration, -1],
    ["Zmienność", risk, -1],
    ["Technologia", 100 * (tech(b) - tech(a)), 0],
  ];
  const note = !amount
    ? "Wpisz kwotę, by porównać warianty."
    : id +
      " " +
      (p.w[index]
        ? "zmienia udział z " + pc(p.w[index]) + " do " + pc(next[index])
        : "wchodzi do portfela z wagą " + pc(next[index])) +
      ". " +
      (score
        ? "Dywersyfikacja " +
          (score > 0 ? "rośnie" : "spada") +
          " o " +
          Math.abs(score) +
          " pkt. "
        : "Ocena dywersyfikacji bez zmian. ") +
      "Zmienność " +
      pc(a.risk.vol) +
      " → " +
      pc(b.risk.vol) +
      ".";
  const q = query.trim().toLowerCase();
  const hits = useMemo(() => {
    const seen = new Set<string>();
    return [
      ...registry.map((x) => ({ ticker: x.ticker, name: x.name })),
      ...sec.profiles,
    ]
      .filter(
        (x, i, arr) =>
          !catalog.some((c) => c.id === x.ticker) &&
          (x.name + " " + x.ticker).toLowerCase().includes(q) &&
          !seen.has(x.ticker) &&
          seen.add(x.ticker),
      )
      .slice(0, 24);
  }, [q]);
  const corr = (daily: number[]) => {
    const x = market.map((row) => row[index]),
      mean = (v: number[]) => v.reduce((m, n) => m + n, 0) / v.length;
    const u = mean(x),
      v = mean(daily),
      dot = (a: number[], b: number[]) =>
        a.reduce((s, n, i) => s + n * b[i], 0);
    const l = x.map((n) => n - u),
      r = daily.map((n) => n - v);
    return dot(l, r) / Math.sqrt(dot(l, l) * dot(r, r));
  };
  function switchSource(i: number) {
    fund(i);
    show(false);
    if (i === 1) edit(String(Math.min(+draft, p.cash / 4)));
    else if (!amount) edit("10000");
  }
  return (
    <div className="scenario">
      <div className="simTitle">
        <h1>
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
          >
            <path d="M8 3h8M10 3v7L3 21h18l-7-11V3M7 15h10" />
            <path fill="currentColor" d="M7 16h10l3 5H4z" />
          </svg>
          Symulator
        </h1>
        <button onClick={() => show(!lab)}>Future Lab</button>
      </div>
      <p>Sprawdź, co zmieni nowa inwestycja w Twoim portfelu.</p>
      <div className="tabs">
        {["Nowa inwestycja", "Zmiana alokacji", "Scenariusz"].map((n, i) => (
          <button
            key={n}
            aria-pressed={i === (lab ? 2 : source === 2 ? 1 : 0)}
            onClick={() =>
              i === 2 ? show(true) : switchSource(i === 1 ? 2 : 0)
            }
          >
            {n}
          </button>
        ))}
      </div>
      <div className="simgrid">
        <div>
          <b>Wybierz aktywo</b>
          <button
            className="assetSelect"
            onClick={() => {
              search("");
              dialog.current?.showModal();
            }}
          >
            <Mark id={id} />
            <span>
              {id} · {asset.name}
            </span>
            <small>
              <QuotePrice id={asset.id}/>
              <br />
              
            </small>
            ⌄
          </button>
          <dialog ref={dialog} aria-label="Wyszukaj aktywo" className="finder">
            <div className="spread">
              <h2>Wybierz aktywo</h2>
              <button
                aria-label="Zamknij"
                onClick={() => dialog.current?.close()}
              >
                ×
              </button>
            </div>
            <input
              placeholder="Nazwa lub symbol"
              aria-label="Wyszukaj aktywo"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
            <small>Notowania USD · analiza ryzyka modelowa</small>
            {catalog.map(
              (x, i) =>
                (x.name + " " + x.id).toLowerCase().includes(q) && (
                  <button
                    key={x.id}
                    className="assetSelect"
                    onClick={() => {
                      choose(i);
                      dialog.current?.close();
                    }}
                  >
                    <Mark id={x.id} />
                    <span>
                      {x.name}
                      <small>{x.id}</small>
                    </span>
                    
                    <small>
                      <QuotePrice id={x.id}/>
                      <br />
                      
                    </small>
                  </button>
                ),
            )}
            <p>Inne instrumenty · bez historii w demo</p>
            {hits.map((x) => (
              <div className="catalogRow" key={x.ticker}>
                <Mark id={x.ticker} />
                {x.ticker} · {x.name}
              </div>
            ))}
            {!hits.length &&
              !catalog.some((x) =>
                (x.name + " " + x.id).toLowerCase().includes(q),
              ) && <p>Brak wyników</p>}
          </dialog>
          <div className="spread">
            <b>Kwota inwestycji</b>
            <select
              aria-label="Źródło kapitału"
              value={source}
              onChange={(e) => switchSource(+e.target.value)}
            >
              <option value={0}>Nowe środki</option>
              <option value={1} disabled={!p.cash || !p.modelTotal}>
                Gotówka · {usd(p.cash)}
              </option>
              <option value={2}>Przeniesienie</option>
            </select>
          </div>
          <div className="amount">
            <input
              type="number"
              aria-label="Kwota inwestycji"
              inputMode="decimal"
              step="any"
              min={0}
              max={1e12}
              value={draft}
              onChange={(e) => edit(e.target.value)}
              onBlur={() => {if(Number.isFinite(entered)) edit(String(+entered.toFixed(2)))}}
            />
            <b>USD</b>
          </div>
          {(+draft > limit || +draft < 0) && (
            <small role="alert">Model demo stosuje limit · {usd(amount * 4)}. API sprawdza wpisaną kwotę USD.</small>
          )}
          {source === 2 && (
            <label>
              Przeniesienie proporcjonalne · {pc(weight)}
              <input
                type="range"
                min="0"
                max="100"
                step=".1"
                value={weight * 100}
                onChange={(e) =>
                  edit(((base * +e.target.value) / 100).toFixed(2))
                }
              />
            </label>
          )}
          {lab ? (
            <Paths before={p.w} after={next} />
          ) : (
            <article className="panel outcome">
              <div className="spread">
                <h2>Wpływ na portfel</h2>
                <small>Model demo</small>
              </div>
              <div className="results">
                <div className="scoreArc">
                  <svg viewBox="0 0 120 86">
                    {[0, 1].map((i) => (
                      <path
                        key={i}
                        d="M10 77 A54 54 0 1 1 110 77"
                        pathLength="100"
                        strokeDasharray={(i ? (b.score ?? 0) : 100) + " 100"}
                        stroke={i ? "#10e5b1" : "#19334a"}
                        strokeWidth="10"
                        fill="none"
                      />
                    ))}
                  </svg>
                  <strong>
                    {b.score ?? "—"}
                    <small>/100</small>
                  </strong>
                  <small>Dywersyfikacja</small>
                </div>
                <div>
                  {changes.map(([n, v, sign], i) => (
                    <div key={n} className="delta">
                      <span>{i<3?<Info id={(["div","hhi","vol"] as const)[i]} value={"Zmiana "+delta(v)+(i?" pp":" pkt")}>{n} ⓘ</Info>:n}</span>
                      <b
                        style={{
                          color:
                            Math.abs(v) < 0.05 || !sign
                              ? "#a6d8ff"
                              : v * sign > 0
                                ? "#13ebba"
                                : "#ff8489",
                        }}
                      >
                        {delta(v)} {i ? "pp" : "pkt"}
                      </b>
                    </div>
                  ))}
                </div>
              </div>
            </article>
          )}
        </div>
        <div>
          <PairChart before={p.w} after={next} />
          <button
            className="panel insight"
            onClick={() =>
              discuss({ before: p.w, after: next, id, amount:entered, funding, note })
            }
          >
            <svg
              viewBox="0 0 24 24"
              stroke="currentColor"
              fill="none"
              strokeWidth="1.7"
            >
              <path d="M9 17c0-3-4-4-4-9a7 7 0 0 1 14 0c0 5-4 6-4 9ZM9 20h6m-5 3h4" />
            </svg>
            <span>
              <b>Wniosek</b>
              {note}
              <small>Omów w Clarity AI ›</small>
            </span>
          </button>
          <details onToggle={(e) => expand(e.currentTarget.open)}>
            <summary>Ryzyko i korelacje</summary>
            <p>
              <Info id="corr" value={corr(b.risk.daily).toFixed(2)}>Korelacja ⓘ</Info> {id} z portfelem · {corr(a.risk.daily).toFixed(2)} →{" "}
              {corr(b.risk.daily).toFixed(2)}
            </p>
            <p>
              <Info id="risk" value={pc(b.risk.parts[index])}>Wkład ⓘ</Info> {id} w zmienność · {pc(a.risk.parts[index])} →{" "}
              {pc(b.risk.parts[index])}
            </p>
            <small>
              Koncentracja to suma kwadratów udziałów (HHI). 504 sesje
              syntetyczne · pp oznacza punkty procentowe. Wagi dotyczą
              instrumentów bez gotówki. Symulacja nie zapisuje transakcji.
            </small>
            <Compare w={p.w} next={next} />
            {expanded && <><RiskCheck w={next} id={id} /><RealSimulation key={JSON.stringify(simulationPayload)} payload={simulationPayload}/><BrowserAnalytics key={JSON.stringify(simulationPayload.visible_positions)+"opt"} positions={simulationPayload.visible_positions} kind="optimization"/></>}
            <button
              className="primary"
              onClick={() => (location.hash = "profile" + index)}
            >
              Historia {id}
            </button>
          </details>
          <details>
            <summary>Zaawansowane ustawienia Future Lab</summary>
            <BrowserAnalytics key={JSON.stringify(simulationPayload.visible_positions)+"future"} positions={simulationPayload.visible_positions} kind="future"/>
            <Future w={next} total={(base + (source === 2 ? 0 : amount)) * 4} />
          </details>
        </div>
      </div>
    </div>
  );
}
