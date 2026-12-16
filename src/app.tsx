import {Info, Bar, Exposure} from "./Explain";import {useId,useEffect} from "react";
import { Scenario, PairChart, type Trial } from "./Scenario";
import { Glyph } from "./Clarity";
import { diversity } from "./diversification.js";
import { Action as Shortcut, Bars, Story as LiveStory } from "./Identity";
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
import { useRef, useState, useLayoutEffect, useMemo, ReactNode } from "react";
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
  const id=useId(); return (
    <div className="arc">
      <svg aria-hidden="true" viewBox="0 0 110 62"><defs><linearGradient id={id}><stop stopColor="#00aa91"/><stop offset="1" stopColor="#42efc2"/></linearGradient></defs>
        <path
          d="M7 56A48 48 0 0 1 103 56"
          fill="none"
          stroke="#1b344c"
          strokeWidth="8"
        />
        <path
          d="M7 56A48 48 0 0 1 103 56"
          pathLength="100"
          strokeDasharray={value + " 100"}
          fill="none"
          stroke={"url(#"+id+")"}
          strokeWidth="8"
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
type TurnView = { question: string; body: ReactNode };
type Threads = { active: TurnView[]; past: TurnView[][] };
function Conversation({
  p,
  threads,
  update,
  trial,
}: {
  p: Position;
  threads: Threads;
  update: (x: Threads) => void;
  trial?: Trial;
}) {
  const [draft, setDraft] = useState(pendingQuestion),
    [context, setContext] = useState(
      pendingQuestion && trial && pendingQuestion.includes("symulację")
        ? "trial"
        : "",
    );
  const history = useRef<HTMLDialogElement>(null),
    scroll = useRef<HTMLDivElement>(null);
  const { active: turns, past } = threads;
  useLayoutEffect(() => {
    pendingQuestion = "";
    const vv = window.visualViewport;
    function size() {
      document.documentElement.style.setProperty(
        "--chat-height",
        (vv?.height ?? innerHeight) + "px",
      );
    }
    size();
    vv?.addEventListener("resize", size);
    return () => {
      vv?.removeEventListener("resize", size);
      document.documentElement.style.removeProperty("--chat-height");
    };
  }, []);
  useLayoutEffect(() => {
    if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [turns]);
  function switchTo(i = -1) {
    if (sending.current) return;
    update({
      active: past[i] || [],
      past: [
        ...(turns.length ? [turns] : []),
        ...past.filter((_, j) => i !== j),
      ].slice(0, 12),
    });
    setDraft("");
    setContext("");
    history.current?.close();
  }
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const [chatError,setChatError] = useState("");
  async function ask(question: string) {
    const q=question.trim();
    if(!q || sending.current) return;
    sending.current=true;setBusy(true);setChatError("");
    try {
      const book=await api("live/portfolio");
      const reply=await api("live/chat",{question:q,revision:book.revision,previous:turns.slice(-4).map(t=>t.question.slice(0,600))});
      if(typeof reply.answer!=="string" || !reply.answer.trim()) throw Error("Lokalny model nie zwrócił odpowiedzi. Sprawdź Ollama i konfigurację modelu.");
      update({...threads,active:[...turns,{question:q,body:<><p style={{whiteSpace:"pre-wrap"}}>{reply.answer}</p><small>Interpretacja AI · wymaga weryfikacji</small></>}].slice(-50)});
      setDraft("");setContext("");
    } catch(e) {setChatError(e instanceof Error?e.message:"Brak połączenia z lokalnym modelem.");}
    finally {sending.current=false;setBusy(false);}
  }
  return (
    <div className="dialogue">
      <div className="chatHead">
        <i className="brandmark" />
        <b>Clarity AI</b>
        <button
          aria-label="Historia rozmów"
          onClick={() => history.current?.showModal()}
        >
          <Icon d="M3 11a9 9 0 1 1 2 7M3 5v6h6M12 6v6l4 2" />
        </button>
        <button aria-label="Nowa rozmowa" onClick={() => switchTo()}>
          <Icon d="M12 4v16M4 12h16" />
        </button>
      </div>
      <dialog className="finder" ref={history}>
        <div className="spread">
          <h2>Historia rozmów</h2>
          <button onClick={() => history.current?.close()}>Zamknij</button>
        </div>
        <small>Rozmowy z bieżącej sesji</small>
        {turns.length > 0 && (
          <button
            className="assetSelect"
            onClick={() => history.current?.close()}
          >
            Teraz · {turns[0].question}
          </button>
        )}
        {past.map((x, i) => (
          <button key={i} className="assetSelect" onClick={() => switchTo(i)}>
            {x[0].question}
          </button>
        ))}
        {!past.length && !turns.length && <p>Tu pojawią się Twoje rozmowy.</p>}
      </dialog>
      <div ref={scroll} className="stream" role="log">
        {!turns.length ? (
          <div className="welcome">
            <div className="star">✦</div>
            <h1>
              W czym mogę pomóc
              <br />
              Ci dzisiaj?
            </h1>
            <div className="ideas">
              {[
                "Przeanalizuj mój portfel",
                "Co dziś wpływa na moje inwestycje?",
                "Jak mogę poprawić dywersyfikację?",
                "Sprawdź potencjalną inwestycję",
              ].map((q, i) => (
                <button key={q} onClick={() => ask(q)}>
                  <Glyph index={[1, 2, 0, 3][i]} />
                  {q}
                  <span>↗</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((t, i) => (
            <div key={i}>
              <div className="bubble">{t.question}</div>
              <article className="reply focus">
                <div>✦　Clarity AI</div>
                {t.body}
                <footer>
                  Lokalny model · kontekst rzeczywistego portfela
                </footer>
              </article>
            </div>
          ))
        )}
      </div>
      <div className="inputBase">
        {busy && <p role="status">Clarity analizuje pytanie…</p>}
        {chatError && <p role="alert">{chatError}</p>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            ask(draft);
          }}
        >
          <textarea
            id="prompt"
            rows={2}
            placeholder="Zapytaj o swój portfel…"
            value={draft}
            aria-label="Pytanie"
            maxLength={600}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (
                e.key === "Enter" &&
                !e.shiftKey &&
                !e.nativeEvent.isComposing
              ) {
                e.preventDefault();
                ask(draft);
              }
            }}
          />
          <div className="spread">
            <small>Mój rzeczywisty portfel</small>
            <button aria-label="Wyślij" disabled={busy || !draft.trim()}>
              ↑
            </button>
          </div>
        </form>
        <small>Ollama · lokalne przetwarzanie danych</small>
      </div>
    </div>
  );
}
function PreviewHome({ p }: { p: Position }) {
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
          Rozproszenie
          <Dial value={div} />
          <small>1 − HHI</small>
        </button>
        <button onClick={() => go("analysis")}>
          Dywersyfikacja<strong>{score ?? "—"}</strong>
          <meter max={100} value={score ?? 0} aria-label="Dywersyfikacja" />/
          100
        </button>
        <button onClick={() => go("sim")}>
          Symulacja kwartalna
          <strong style={{ color: mid < 0 ? "#ff8282" : "#00ebaf" }}>
            {signed(mid)}
          </strong>
          <small>
            Zakres P10–90
            <br />
            {Math.round(low * 100)}% do {Math.round(high * 100)}%
          </small>
        </button>
      </div>
      <h2>
        <button onClick={() => go("events")}>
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
      <details>
        <summary>Historia i okresy</summary>
        <Trend daily={r.daily} end={value} hide={hide} />
      </details>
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
function Home() {
  const [hide, toggle] = useState(false);
  const [book, setBook] = useState<import("./Live").Book>();
  const [news, setNews] = useState<import("./Live").Item[]>([]);
  const [failure, setFailure] = useState(false);
  useEffect(() => {
    let active = true;
    async function refresh() {
      const [portfolio, archive] = await Promise.allSettled([api("live/portfolio"),api("live/news")]);
      if (!active) return;
      if (portfolio.status === "fulfilled") {setBook(portfolio.value);setFailure(false);}
      else setFailure(true);
      if (archive.status === "fulfilled") setNews(archive.value.items ?? []);
    }
    void refresh();
    const timer = window.setInterval(refresh,60000);
    return () => {active=false;window.clearInterval(timer);};
  },[]);
  const weights = book?.weights ?? {};
  const spread = Object.keys(weights).length ? Math.round(100*(1-Object.values(weights).reduce((a,b)=>a+b*b,0))) : null;
  const value = book?.total_usd;
  return <div className="focus">
    <Horizon caption="Twój portfel dziś" title={failure?"Połączenie z serwerem niedostępne":!book?"Pobieranie portfela…":book.holdings.length?"Twój portfel inwestycyjny":"Dodaj pierwszą inwestycję"}/>
    <article className="compact">
      <button onClick={()=>toggle(!hide)} aria-label="Ukryj lub pokaż wartość">Wartość portfela
        <strong>{hide?"••••••":value==null?"—":usd(value)}</strong>
        {!hide && <small>{book?.twr==null?"Brak historii wyniku":signed(book.twr)+" TWR"} · {book?.status??"Łączenie"}</small>}
      </button>
      {!hide && book && book.nav.length>1 && <Curve data={book.nav} mini/>}
    </article>
    <div className="three refined">
      <button className="tileInfo" onClick={()=>go("analysis")}>Rozproszenie{spread==null?<strong>—</strong>:<Dial value={spread}/>}<small>1 − HHI</small></button>
      <button className="tileInfo" onClick={()=>go("analysis")}>Dywersyfikacja<strong>—</strong><small>Brak wyniku analizy</small></button>
      <button className="tileInfo" onClick={()=>go("sim")}>Symulacja kwartalna<strong>—</strong><small>Brak zweryfikowanej prognozy</small></button>
    </div>
    <h2>Kluczowe wydarzenia dla Twojego portfela</h2>
    {news.slice(0,2).map(x=><LiveStory key={x.id} x={x} holdings={book?.holdings} open={()=>{if(x.url && /^https:\/\//.test(x.url)) window.open(x.url,"_blank","noopener,noreferrer");}}/>)}
    {!news.length && <small>Brak wiadomości w archiwum serwera.</small>}
    <Shortcut title="Scenariusze dla portfela" note="Sprawdź wpływ zmiany alokacji" open={()=>go("sim")}/>
    <h2>Notowania rynkowe</h2>
    {book?.holdings.map(h=><article className="asset" key={h.asset_id}><b>{h.ticker??h.asset_id}</b> · {book.quotes[h.asset_id]?.price_usd==null?"—":usd(book.quotes[h.asset_id].price_usd!)}<small>{book.quotes[h.asset_id]?.source} · {book.quotes[h.asset_id]?.status}</small></article>)}
    <Donut weights={weights}/>
  </div>;
}
function MarketSearch() {
  const [query,setQuery]=useState("");
  const [kind,setKind]=useState("equity");
  const [items,setItems]=useState<{id:string;ticker:string;name:string}[]>([]);
  const [selected,select]=useState("");
  const [quote,setQuote]=useState<number|null>(null);
  const [notice,setNotice]=useState("");
  const [busy,setBusy]=useState(false);
  const pending=useRef<{signature:string;uid:string;at:string}|undefined>(undefined);
  async function execute(fn:()=>Promise<void>){
    setBusy(true);setNotice("");
    try{await fn();}catch(e){setNotice(e instanceof Error?e.message:"Błąd połączenia");}finally{setBusy(false);}
  }
  return <div className="focus">
    <form onSubmit={e=>{e.preventDefault();void execute(async()=>{select("");setItems([]);const result=await api("live/search?q="+encodeURIComponent(query.trim())+"&kind="+kind);setItems(result.items??[]);setNotice(result.status==="success"?"":result.status);});}}>
      <input aria-label="Szukaj" placeholder="Nazwa lub ticker" required value={query} onChange={e=>setQuery(e.target.value)}/>
      <div className="tabs">{[["equity","Akcje"],["crypto","Krypto"]].map(([id,label])=><button type="button" key={id} aria-pressed={kind===id} onClick={()=>setKind(id)}>{label}</button>)}</div>
      <button className="primary" disabled={busy}>Szukaj aktywów</button>
    </form>
    {items.map(x=><button className="asset full" key={x.id} disabled={busy} onClick={()=>void execute(async()=>{select(x.id);setQuote(null);const q=await api("live/quote?asset_id="+encodeURIComponent(x.id));setQuote(q.price_usd??null);})}><b>{x.ticker}</b> · {x.name}</button>)}
    {selected&&<article className="card"><h2>{selected}</h2><p>Notowanie: {quote==null?"—":usd(quote)}</p>
      <form key={selected} onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);void execute(async()=>{
        const raw={asset_id:selected,kind:String(d.get("kind")),quantity:String(d.get("quantity")),price:String(d.get("price")),fee:String(d.get("fee")),currency:"USD",fx_usd:1};
        const signature=JSON.stringify(raw);
        if(pending.current?.signature!==signature)pending.current={signature,uid:crypto.randomUUID(),at:new Date().toISOString()};
        await api("live/trades",{...raw,uid:pending.current.uid,at:pending.current.at});pending.current=undefined;select("");setNotice("Transakcja zapisana w księdze serwera.");go("home");
      });}}>
        <label>Operacja<select name="kind"><option value="buy">Kupno</option><option value="sell">Sprzedaż</option></select></label>
        <label>Liczba jednostek<input name="quantity" type="number" min="0.000000000001" step="any" required/></label>
        <label>Cena wykonania USD<input name="price" type="number" min="0.000000000001" step="any" required/></label>
        <label>Prowizja USD<input name="fee" type="number" min="0" step="any" defaultValue="0" required/></label>
        <button className="primary" disabled={busy}>Zapisz transakcję</button>
      </form></article>}
    <p role="status">{notice}</p>
  </div>;
}
function RealSimulator(){
  const [query,setQuery]=useState("");
  const [kind,setKind]=useState("equity");
  const [items,setItems]=useState<{id:string;ticker:string;name:string}[]>([]);
  const [selected,select]=useState("");
  const [result,setResult]=useState<import("./Live").Report>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  async function run(fn:()=>Promise<void>){setBusy(true);setError("");try{await fn()}catch(e){setError(e instanceof Error?e.message:"Brak danych")}finally{setBusy(false)}}
  return <div className="focus"><h2>Symulator inwestycji</h2><form onSubmit={e=>{e.preventDefault();void run(async()=>{select("");setResult(undefined);const r=await api("live/search?q="+encodeURIComponent(query.trim())+"&kind="+kind);setItems(r.items??[]);if(!r.items?.length)setError("Brak wyników: "+r.status)})}}><input required value={query} onChange={e=>setQuery(e.target.value)} placeholder="Nazwa lub ticker"/><select value={kind} onChange={e=>setKind(e.target.value)}><option value="equity">Akcje</option><option value="crypto">Krypto</option></select><button disabled={busy}>Szukaj</button></form>
  {items.map(x=><button className="card full" key={x.id} disabled={busy} onClick={()=>{select(x.id);setResult(undefined)}} aria-pressed={selected===x.id}>{x.ticker} · {x.name}</button>)}
  {selected&&<form key={selected} onSubmit={e=>{e.preventDefault();const d=new FormData(e.currentTarget);void run(async()=>setResult(await api("live/simulate",{asset_id:selected,amount_usd:Number(d.get("amount")),funding:d.get("funding")})))}}><h2>{selected}</h2><label>Kwota USD<input name="amount" type="number" min="0.01" step="0.01" required/></label><label>Finansowanie<select name="funding"><option value="additional">Nowe środki</option><option value="cash">Gotówka</option><option value="rebalance">Zmiana alokacji</option></select></label><button className="primary" disabled={busy}>Analizuj inwestycję</button></form>}
  {busy&&<p role="status">Obliczanie…</p>}{error&&<p role="alert">{error}</p>}
  {result&&<article className="card"><h2>Wpływ na portfel</h2><small>{result.status} · {result.observations} obserwacji</small>{result.metrics&&result.after&&<><p>Dywersyfikacja: {result.metrics.diversification_score??"—"} → {result.after.metrics.diversification_score??"—"}</p><p>Zmienność: {pct(result.metrics.volatility)} → {pct(result.after.metrics.volatility)}</p><p>Koncentracja HHI: {result.metrics.capital_hhi.toFixed(3)} → {result.after.metrics.capital_hhi.toFixed(3)}</p></>}{result.proposed&&<Donut weights={result.proposed}/>}</article>}
  </div>
}
function RealAlerts(){
  const [items,setItems]=useState<{uid:string;title:string;read:boolean}[]>([]);
  const [error,setError]=useState("");
  async function load(){try{const r=await api("live/alerts");setItems(r.items??[])}catch(e){setError(e instanceof Error?e.message:"Brak danych")}}
  useEffect(()=>{void load();const timer=window.setInterval(load,60000);return()=>window.clearInterval(timer)},[]);
  return <div className="focus"><h2>Powiadomienia</h2>{error&&<p role="alert">{error}</p>}{!items.length&&<p>Brak powiadomień.</p>}{items.map(x=><article className="card" key={x.uid}><b>{x.title}</b>{!x.read&&<button onClick={async()=>{try{await api("live/alerts/"+encodeURIComponent(x.uid)+"/read",{});await load()}catch(e){setError(e instanceof Error?e.message:"Błąd zapisu")}}}>Oznacz jako przeczytane</button>}</article>)}</div>
}
function RealPortfolio({view}:{view:string}) {
  const [book,setBook]=useState<import("./Live").Book>();
  const [report,setReport]=useState<import("./Live").Report>();
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  useEffect(()=>{let alive=true;api("live/portfolio").then(b=>{if(alive)setBook(b)}).catch(e=>{if(alive)setError(e.message)});return()=>{alive=false}},[]);
  async function analyze(){setBusy(true);setError("");try{setReport(await api("live/risk",{}))}catch(e){setError(e instanceof Error?e.message:"Brak danych")}finally{setBusy(false)}}
  const m=report?.metrics;
  const weights=book?.weights??{};
  return <div className="focus">
    <div className="tabs">{[["portfolio","Przegląd"],["positions","Pozycje"],["analysis","Analiza"],["risk","Ryzyko"],["correlations","Korelacje"]].map(([id,label])=><button key={id} aria-pressed={view===id} onClick={()=>go(id)}>{label}</button>)}</div>
    {error&&<p role="alert">{error}</p>}
    <div className="total">Wartość portfela<strong>{book?.total_usd==null?"—":usd(book.total_usd)}</strong><small>{book?.status??"Pobieranie"}</small></div>
    {book&&book.nav.length>1&&<Curve data={book.nav}/>}
    {Object.keys(weights).length>0&&<Donut weights={weights}/>}
    {view==="positions"&&<>{book?.holdings.map(h=><article className="card" key={h.asset_id}><b>{h.ticker??h.asset_id}</b><p>{h.quantity} jednostek · {h.value_usd==null?"—":usd(h.value_usd)}</p><small>{book.quotes[h.asset_id]?.source} · {book.quotes[h.asset_id]?.status}</small></article>)}<button className="primary" onClick={()=>go("search")}>Dodaj transakcję</button></>}
    {view!=="portfolio"&&view!=="positions"&&<><button className="primary" disabled={busy} onClick={()=>void analyze()}>{busy?"Obliczanie…":"Oblicz analizę portfela"}</button>{report&&<article className="card"><small>{report.status} · {report.observations} obserwacji · {report.as_of}</small>{m&&<><h2>Dywersyfikacja</h2>{m.diversification_score==null?"—":<Dial value={m.diversification_score}/>}<p>Zmienność: {pct(m.volatility)}</p><p>Maksymalne obsunięcie: {pct(m.drawdown)}</p><p>Efektywna liczba pozycji: {m.effective_holdings}</p><p>Presja rynkowa: {report.pressure?.score??"—"}</p><p>Wskaźnik strachu: {m.fear?.score??"—"}</p>{view==="correlations"&&<div style={{overflowX:"auto"}}><table><thead><tr><th>Aktywo</th>{report.assets.map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{m.correlation.map((row,i)=><tr key={i}><th>{report.assets[i]}</th>{row.map((v,j)=><td key={j}>{v==null?"—":v.toFixed(2)}</td>)}</tr>)}</tbody></table></div>}</>}</article>}</>}
    <Bars weights={weights}/>
    <Shortcut title="Analiza portfela" note="Struktura i ryzyko" open={()=>go("analysis")}/>
    <Shortcut title="Dodaj inwestycję" note="Wyszukaj aktywo" open={()=>go("search")}/>
  </div>;
}
type PreparedNews = import("./Live").Item & {ai_impact?: {title:string;summary:string;importance:number;direction:string;rationale:string}|null};
function RealNews(){
  const [items,setItems]=useState<PreparedNews[]>([]);
  const [error,setError]=useState("");
  const [detail,setDetail]=useState<import("./Live").Detail>();
  const [chosen,choose]=useState<PreparedNews>();
  const [busy,setBusy]=useState(false);
  useEffect(()=>{let alive=true;async function load(){try{const r=await api("live/news");if(alive)setItems(r.items??[])}catch(e){if(alive)setError(e instanceof Error?e.message:"Brak danych")}}void load();const timer=window.setInterval(load,60000);return()=>{alive=false;window.clearInterval(timer)}},[]);
  async function open(x:PreparedNews){choose(x);setDetail(undefined);setBusy(true);try{setDetail(await api("live/explain",{uid:x.id,mode:"context"}))}catch(e){setError(e instanceof Error?e.message:"Brak analizy")}finally{setBusy(false)}}
  const relevant=items.filter(x=>(x.exposure??0)>0).sort((a,b)=>(b.ai_impact?.importance??-1)-(a.ai_impact?.importance??-1));
  const assessed=relevant.filter(x=>x.ai_impact&&!x.stale);
  const direction=(x:PreparedNews)=>({positive:"Korzystny",negative:"Niekorzystny",mixed:"Mieszany",uncertain:"Nieustalony"}[x.ai_impact?.direction??"uncertain"]??"Nieustalony");
  const lead=relevant[0];
  return <div className="focus">{error&&<p role="alert">{error}</p>}
    {chosen?<><button onClick={()=>{choose(undefined);setDetail(undefined)}}>‹ Wydarzenia</button><article className="card"><small>{chosen.source} · {new Date(chosen.published).toLocaleString("pl-PL")}</small><h2>{chosen.ai_impact?.title??chosen.title}</h2><p>{chosen.ai_impact?.summary??"Analiza AI oczekuje na przetworzenie."}</p><div className="spread"><span>Ekspozycja <b>{pct(chosen.exposure??NaN)}</b></span><span>Istotność AI <b>{chosen.ai_impact?.importance??"—"}/100</b></span></div><meter min={0} max={1} value={chosen.exposure??0}/><p>Kierunek: {direction(chosen)}</p><p>{chosen.ai_impact?.rationale}</p></article><h2>Historyczne reakcje</h2>{busy?<p>Ładowanie…</p>:Object.entries(detail?.context?.historical_data??{}).map(([asset,horizons])=><article className="card" key={asset}><b>{asset}</b>{Object.entries(horizons).map(([h,v])=><p key={h}>{h} sesji · {v.median==null?"—":pct(v.median)} · {v.count} obserwacji</p>)}</article>)}<h2>Scenariusze warunkowe</h2>{chosen.scenarios.map((v,i)=><article className="card" key={i}>{i===0?"A":"B"} · {v}</article>)}{chosen.url&&<a href={chosen.url} target="_blank" rel="noreferrer">Oryginalne źródło</a>}</>:<>
    <article className="rating"><h2>Monitoring portfela</h2><div><Dial value={assessed.length?Math.max(...assessed.map(x=>x.ai_impact!.importance)):0}/><span><b>{assessed.length?"Najwyższa istotność AI":"Oczekiwanie na ocenę AI"}</b><small>{assessed.length} aktualnych analiz · {relevant.length} powiązanych wydarzeń</small></span></div></article>
    <div className="spread">{["positive","negative","mixed","uncertain"].map(d=><span key={d}><b>{assessed.filter(x=>x.ai_impact?.direction===d).length}</b><small>{({positive:"Korzystne",negative:"Niekorzystne",mixed:"Mieszane",uncertain:"Nieustalone"} as Record<string,string>)[d]}</small></span>)}</div>
    {lead&&<article className="card"><small>Najważniejsze wydarzenie</small><LiveStory x={{...lead,title:lead.ai_impact?.title??lead.title}} open={()=>void open(lead)}/><p>{lead.ai_impact?.summary??"Oczekiwanie na analizę AI"}</p><small>Istotność AI: {lead.ai_impact?.importance??"—"}/100 · {direction(lead)}</small></article>}
    <h2>Wydarzenia powiązane z portfelem</h2>{!relevant.length&&<p>Brak potwierdzonych powiązań z rzeczywistym portfelem.</p>}{relevant.slice(1).map(x=><LiveStory key={x.id} x={{...x,title:x.ai_impact?.title??x.title}} open={()=>void open(x)}/>)}</>}
  </div>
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
                  ? ["analysis", "breakdown", "risk", "correlations"]
                  : ["portfolio", "positions", "risk", "sim"])[i],
              )
            }
          >
            {x}
          </button>
        ))}
      </div>
      {analysis ? (
        <article className="rating">
          <h2>Clarity Diversification Score <Info id="div" value={String(data.score??"—")}/></h2>
          <div>
            {data.score === null ? "—" : <Dial value={data.score} />}
            <span>
              <span className="facts">
                <span>Efektywne pozycje · {r.effective.toFixed(2)}</span>
                <span>
                  Największa waga · {Math.round(Math.max(...p.w) * 100)}%
                </span>
                <span>Pokrycie · {pct(data.coverage)} <Info id="coverage" value={pct(data.coverage)}/></span>
              </span>
            </span>
          </div>
        </article>
      ) : (
        <>
          <div className="total">
            {p.modelTotal ? "Pozycje demo" : "Wartość portfela"}
            <small><Info id="beta" value={beta(r.daily).toFixed(2)}>β {beta(r.daily).toFixed(2)} ⓘ</Info></small>
            <strong>{usd(value)}</strong>
            <b style={{ color: change < 0 ? "#ff7777" : "#00ebaf" }}>
              {signed(change)} (3M)
            </b>
          </div>
          <Curve data={nav} />
        </>
      )}
      <Donut weights={weights} sectors={sectors} />
      {analysis ? (
        <>
          <Bars weights={weights} />
          <Shortcut
            icon={2}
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
        <small>Efektywna liczba pozycji · 1 / HHI <Info id="effective" value={r.effective.toFixed(2)}/></small>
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
      <p>Beta względem SPY · {beta(r.daily).toFixed(2)} <Info id="beta" value={beta(r.daily).toFixed(2)}/></p>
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
            <Exposure share={exposure(p,e).share} count={active(p.w).filter(k=>exposure(p,e).links[k]).length}/>
            <small>
              {e.time} ·{" "}
              {active(p.w).filter((k) => exposure(p, e).links[k]).length} z{" "}
              {active(p.w).length} pozycji
            </small>
          </span>
          <em data-high={exposure(p,e).score>=70} aria-label={"Znaczenie " + exposure(p, e).score + "/100"}>
            {exposure(p, e).score >= 70
              ? "Wysoki"
              : exposure(p, e).score >= 35
                ? "Średni"
                : "Niski"}
          </em>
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
        <span><Exposure share={r.share} count={active(p.w).filter(k=>r.links[k]).length} total={active(p.w).length}>
 {active(p.w).filter(k=>r.links[k]).map(k=><div className="linkedAsset" key={k}><Mark id={catalog[k].id}/><span>{catalog[k].name} · {catalog[k].id}<small>{r.links[k]===1?"Bezpośrednio · aktywo wskazane w wydarzeniu":"Pośrednio · powiązanie w modelu demo"}</small></span>{pct(p.w[k])}</div>)}<p>Kierunek zależy od scenariusza.</p></Exposure></span>
        <span>
          Znaczenie<b><Info id="importance" value={r.score+"/100"}>{r.score}/100 ⓘ</Info></b>
        </span>
      </div>

      <details>
        <summary>Jak wyliczono wpływ?</summary>
        <ImpactMap links={r.links} w={p.w} score={r.score} />
      </details>
      <h2>Historyczne reakcje portfela <Info id="history"/></h2>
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
        Tekst do analizy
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
        name="Przeanalizuj tekst"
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

function App() {
  return <DemoApp />;
}
export function DemoApp() {
  const [threads, updateThreads] = useState<Threads>({ active: [], past: [] });
  const [trial, remember] = useState<Trial>();

  const [page, route] = useState((location.hash === "#live" ? "home" : location.hash.slice(1) || "home"));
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
      route(location.hash === "#live" ? "home" : location.hash.slice(1) || "home");
      warn("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const p = useMemo(() => portfolio(trades || []), [trades]);
  useLayoutEffect(() => {
    updateThreads({ active: [], past: [] });
    remember(undefined);
  }, [book]);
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
      go("positions");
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
  const preview = location.hostname.endsWith(".vercel.app");
  const screens: Record<string, [string, ReactNode]> = {
    home: ["Clarity", preview ? <PreviewHome p={p}/> : <Home />],
    portfolio: ["Portfel", preview ? <Overview p={p}/> : <RealPortfolio view="portfolio"/>],
    positions: ["Portfel", <RealPortfolio view="positions"/>],
    search: ["Transakcja", <MarketSearch/>],
    analysis: ["Analiza portfela", preview ? <Overview p={p} analysis/> : <RealPortfolio view="analysis"/>],
    breakdown: ["Dywersyfikacja", <RealPortfolio view="analysis"/>],
    risk: ["Ryzyko", <RealPortfolio view="risk"/>],
    correlations: ["Korelacje", <RealPortfolio view="correlations"/>],
    metrics: ["Analiza", <RealPortfolio view="analysis"/>],
    stress: ["Ryzyko", <RealPortfolio view="risk"/>],
    research: ["Badania", <Research />],
    sim: ["Symulator", <RealSimulator/>],
    ai: [
      "Clarity AI",
      <Conversation
        p={p}
        threads={threads}
        update={updateThreads}
        trial={trial}
      />,
    ],
    events: ["Wydarzenia", preview ? <News p={p}/> : <RealNews/>],
    impact: ["Wpływ na portfel", preview ? <News p={p}/> : <RealNews/>],
    notifications: ["Powiadomienia", <RealAlerts/>],
    knowledge: ["Rejestr", <Knowledge p={p} />],
    info: [
      "Integracje",
      <>
        <Settings />
        <details>
          <summary>Źródła ilustracji</summary>
          <p>
            Zdjęcie Fed, gdy dostępne ·{" "}
            <a href="https://commons.wikimedia.org/wiki/File:Federal_Reserve.jpg">
              Dan Smith i Dontworry
            </a>{" "}
            ·{" "}
            <a href="https://creativecommons.org/licenses/by-sa/2.5/">
              CC BY-SA 2.5
            </a>
            . Kadr i gradient w interfejsie, na tej samej licencji. W trybie
            zastępczym wyświetlamy ilustrację z projektu Clarity.
          </p>
        </details>
        <details>
          <summary>Analiza tekstu</summary>
          <News p={p} ai />
        </details>
      </>,
    ],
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
      {page !== "ai" && page !== "sim" && (
        <header>
          {page === "home" ? (
            <span className="wordmark">
              <i className="brandmark" /> Clarity
            </span>
          ) : (
            <>
              <button
                aria-label="Wróć"
                onClick={() =>
                  go(
                    ["analysis", "positions"].includes(page)
                      ? "portfolio"
                      : ["metrics", "breakdown","risk","correlations"].includes(page)
                        ? "analysis"
                        : page === "events"
                          ? "home"
                          : page.startsWith("event")
                            ? "events"
                            : "home",
                  )
                }
              >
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
      )}
      {page !== "ai" && <div className="demo">Dane syntetyczne · integracja rzeczywistych danych w toku</div>}
      {page !== "ai" && p.total > p.modelTotal && (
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
                  "metrics","correlations","risk",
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

import "./polish.css";

import "./explain.css";
