import {ResearchFeed, ResearchNote, Sensitivity, timeline, type BrowserHeadline, type NewsProfile, type MarketFit} from "./NewsResearch";
import {MacroIntel} from "./MacroIntel";
import {ImpactForward,type ForwardResult} from "./ImpactForward";
import {LedgerHistory} from "./LedgerHistory";
import {useLiveRisk,LiveRisk,RiskStatus,riskScore} from "./LiveRisk";
import { Scenario, PairChart, type Trial } from "./Scenario";
import { Glyph } from "./Clarity";
import { diversity } from "./diversification.js";
import { Action as Shortcut, Bars, Story as LiveStory } from "./Identity";
import { Dock, Horizon, Curve, Structure as Donut } from "./Clarity";
import {
  RiskCheck,
  QuotePrice,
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
import { Fragment, useRef, useState, useEffect, useLayoutEffect, useMemo, ReactNode } from "react";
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
import { loadBook, modeKey, isSeeded, visiblePositions, portfolio, marketValuation, selectedKey, bookKey, pln } from "./portfolio.js";
import { api, authenticate } from "./services.js";
import "./styles.css";
import {
  type Trade,
  Accounts,
  Entry,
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
let pendingEventId = "";
let pendingEventRevision = "";
window.addEventListener("clarity-analyze-asset", (e) => { pendingQuestion = String((e as CustomEvent<string>).detail); location.hash = "ai"; });
type EventReceipt = {id:string;revision?:string};
type TurnView = { question: string; body: ReactNode; recall?: string; pending?: boolean; eventReceipt?:EventReceipt };
type Threads = { active: TurnView[]; past: TurnView[][] };
type ChatQuote = {price_usd?:number;source?:string;observed_at?:string;status?:string};
const chatUsd=new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"});

function ChatSources({sources}:{sources:Record<string,unknown>}) {
  const quotes=new Map<string,ChatQuote>();
  const fundamentals=new Map<string,{source?:string;observed_at?:string;metrics?:Record<string,{value?:number;unit?:string}>}>();
  for(const [ticker,row] of Object.entries((sources.notowania as Record<string,ChatQuote>|undefined)??{})) {
    if(row.status==="success"&&typeof row.price_usd==="number"&&Number.isFinite(row.price_usd))quotes.set(ticker,row);
  }
  for(const [key,value] of Object.entries(sources)) {
    if(key.startsWith("tool_quotes_")&&value&&typeof value==="object") {
      for(const [ticker,row] of Object.entries((value as {quotes?:Record<string,ChatQuote>}).quotes??{})) {
        if(row.status==="success"&&typeof row.price_usd==="number"&&Number.isFinite(row.price_usd))quotes.set(ticker,row);
      }
    }
    if(key.startsWith("tool_fundamentals_")&&value&&typeof value==="object") {
      for(const [ticker,row] of Object.entries(value)) {
        if(["success","partial"].includes(row?.status)&&row.metrics&&row.observed_at)fundamentals.set(ticker,row);
      }
    }
  }
  if(!quotes.size&&!fundamentals.size)return null;
  return <details><summary>Dane źródłowe</summary>{[...quotes].map(([ticker,row])=><p key={ticker}>{ticker} · {chatUsd.format(row.price_usd!)} · {row.source} · {row.observed_at ? new Date(row.observed_at).toLocaleString("pl-PL") : "Czas niedostępny"}</p>)}{[...fundamentals].map(([ticker,row])=><div key={ticker}><p><strong>{ticker}</strong> · {row.source} · koniec okresu {row.observed_at}</p>{Object.entries({revenue:"Przychody",net_income:"Zysk netto",operating_margin:"Marża operacyjna",operating_cash_flow:"Przepływy operacyjne",free_cash_flow:"Wolne przepływy",cash_flow_after_productive_assets:"Przepływy operacyjne po zakupie aktywów produkcyjnych"}).map(([key,label])=>{const metric=row.metrics?.[key];return typeof metric?.value==="number"&&Number.isFinite(metric.value)&&(metric.unit==="USD"||metric.unit==="fraction")?<p key={key}>{label} · {metric.unit==="USD"?chatUsd.format(metric.value):pct(metric.value)}</p>:null})}</div>)}</details>;
}

function ChatAnswer({result}: {result: {answer?: string; status?: string; sources?: Record<string, unknown>;diagnostics?:{outcome?:string;tools?:{tool:string;status:string}[];elapsed_ms?:number}}}) {
  const quotes = result.sources?.notowania as Record<string,{price_usd?:number;source?:string;observed_at?:string;status?:string}> | undefined;
  const quote = result.status === "verified_data" && quotes ? Object.entries(quotes)[0] : undefined;
  if (quote && typeof quote[1].price_usd === "number") {
    const [ticker, data] = quote;
    const at = data.observed_at ? new Date(data.observed_at) : null;
    return <section className="clarityQuoteReply"><div className="clarityQuoteTop"><span>{ticker} · USD</span><span className="clarityQuoteState">{data.status==="success"?"Notowanie rynkowe":"Ostatnie notowanie"}</span></div><strong>{new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(data.price_usd!)}</strong><div className="clarityQuoteMeta"><span>{data.source??"Źródło nieznane"}</span><span>{at&&!isNaN(at.getTime())?at.toLocaleString("pl-PL",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"}):"Czas niedostępny"}</span></div></section>;
  }
  const outcome=result.diagnostics?.outcome;
  const calls=result.diagnostics?.tools??[];
  const event=result.sources?.zdarzenie as {source?:string;published?:string}|undefined;
  const names:Record<string,string>={history:"Historia",fundamentals:"Fundamenty",portfolio_risk:"Ryzyko",macro:"Makroekonomia",news:"Wiadomości",lookthrough:"Skład ETF",quotes:"Notowania",relationships:"Powiązania",asset_intelligence:"Profil instrumentu",event_research:"Analiza zdarzeń",calendar:"Kalendarz"};
  const caption=outcome==="fallback"?"Dane i reguły Clarity · bez interpretacji modelu":outcome==="safety_abstention"?"Interpretacja wstrzymana":outcome==="partial_synthesis"?"Niepełna odpowiedź AI · wymaga weryfikacji":result.status==="missing"||result.status==="provider_unavailable"?"Brak danych lub połączenia z modelem":result.status==="unverified_interpretation"?"Interpretacja AI · wymaga weryfikacji":"Wynik narzędzi Clarity";
  const inline = (line:string) => line.split(/(\*\*[^*]+\*\*)/g).map((part,i)=>part.startsWith("**")&&part.endsWith("**")?<strong key={i}>{part.slice(2,-2)}</strong>:part);
  return <div className="clarityAnswerText">{(result.answer||"Model nie zwrócił poprawnej odpowiedzi.").split(/\n+/).filter(line=>line.trim()).map((line,i)=>{const heading=line.match(/^#{1,4}\s+(.+)$/);const bullet=line.match(/^\s*[-*•]\s+(.+)$/);return heading?<h3 key={i}>{inline(heading[1])}</h3>:bullet?<div className="clarityAnswerBullet" key={i}><span aria-hidden="true">•</span><span>{inline(bullet[1])}</span></div>:<p key={i}>{inline(line)}</p>})}{(outcome==="completed_synthesis"||outcome==="partial_synthesis")&&result.sources&&<ChatSources sources={result.sources}/>}<small>{caption}</small>{event?.source&&<small>Źródło wiadomości · {event.source}</small>}{!!calls.length&&<details><summary>Przebieg analizy · {calls.length}</summary>{calls.map((call,i)=><p key={i}>{names[call.tool]??call.tool} · {call.status}</p>)}</details>}</div>;
}
function Conversation({
  p,
  threads,
  update,
  trial,
}: {
  p: Position;
  threads: Threads;
  update: React.Dispatch<React.SetStateAction<Threads>>;
  trial?: Trial;
}) {
  const [eventContext,setEventContext] = useState(pendingEventId||threads.active.at(-1)?.eventReceipt?.id||"");
  const [eventRevision,setEventRevision] = useState(pendingEventRevision||threads.active.at(-1)?.eventReceipt?.revision||"");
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
    pendingEventId = "";
    pendingEventRevision = "";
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
    update({
      active: past[i] || [],
      past: [
        ...(turns.length ? [turns] : []),
        ...past.filter((_, j) => i !== j),
      ].slice(0, 12),
    });
    setDraft("");
    setContext("");
    setEventContext(past[i]?.at(-1)?.eventReceipt?.id??"");
    setEventRevision(past[i]?.at(-1)?.eventReceipt?.revision??"");
    history.current?.close();
  }
  const busy = turns.some(t => t.pending);
  async function ask(question: string) {
    const q = question.trim();
    if (!q || busy) return;
    setDraft("");
    setContext("");
    const pending = {question:q,pending:true,body:<p role="status">Clarity AI analizuje pytanie…</p>};
    update(current => ({...current,active:[...current.active,pending].slice(-50)}));
    let body: ReactNode;
    let recall: string | undefined;
    let eventReceipt:EventReceipt|undefined;
    try {
      const selectedTrial = context==="trial" ? trial : undefined;
      const scope = selectedTrial
        ? "Scenariusz warunkowy. Aktywo "+selectedTrial.id+", kwota "+selectedTrial.amount+" USD, finansowanie: "+({additional:"nowe środki",cash:"gotówka",rebalance:"proporcjonalne przeniesienie"}[selectedTrial.funding])+". "
        : context ? "Wybrane aktywo "+context+". " : "";
      const result = await api("live/chat", {
        question:scope+q,revision:"browser",visible_positions:visiblePositions(p),
        ...(eventContext && !context && (/^omów wiadomość:/i.test(q)||/^(dlaczego|rozwiń|co to|jakie skutki|jak wpłynie to)/i.test(q)) ? {event_id:eventContext,...(eventRevision?{event_revision:eventRevision}:{})} : {}),
        ...(selectedTrial && Number.isFinite(selectedTrial.amount) && selectedTrial.amount>0 && selectedTrial.amount<=1e12 ? {simulation:{asset_id:selectedTrial.id,amount_usd:selectedTrial.amount,funding:selectedTrial.funding}} : {}),
        previous:turns.slice(-4).map(t=>t.question.slice(0,600)),
        prior_thesis:turns.at(-1)?.recall,
      });
      const event=result.sources?.zdarzenie;
      if(event&&typeof event.id==="string"){
        eventReceipt={id:event.id,revision:typeof event.revision==="string"?event.revision:undefined};
        setEventContext(eventReceipt.id);
        setEventRevision(eventReceipt.revision??"");
      }else if(eventContext && !context && (/^omów wiadomość:/i.test(q)||/^(dlaczego|rozwiń|co to|jakie skutki|jak wpłynie to)/i.test(q)) && result.diagnostics?.mode==="EVENT_ANALYSIS"){
        eventReceipt={id:eventContext,revision:eventRevision||undefined};
      }else{
        setEventContext("");setEventRevision("");
      }
      if (result.status==="unverified_interpretation" && result.answer) {
        recall=JSON.stringify({thesis:result.answer.slice(0,450),sources:Object.keys(result.sources??{}).slice(0,6)}).slice(0,850);
      }
      body = <ChatAnswer result={result}/>;
    } catch (e) {
      body = <p role="alert">{e instanceof Error ? e.message : "Brak połączenia z AI."}</p>;
    }
    // A reply may finish after navigation or a switch to another portfolio.
    // Replace only the original pending turn, never another book's conversation.
    update(current => current.active.includes(pending)
      ? {...current,active:current.active.map(t => t === pending ? {question:q,body,recall,eventReceipt} : t)}
      : current);
  }
  return (
    <div className="dialogue">
            <style>{`
              .dialogue { position:relative; isolation:isolate; }
              .dialogue .stream .bubble{display:block!important;box-sizing:border-box;width:fit-content!important;max-width:85%!important;margin:16px 0 14px auto!important;padding:12px 16px!important;border-radius:20px 20px 5px 20px!important;background:#152b3c!important;border:1px solid #263d50!important;box-shadow:none!important;color:#e8f0f7!important;font-size:16px!important;font-weight:400!important;line-height:1.55!important;white-space:pre-wrap;overflow-wrap:anywhere;text-align:left!important}
              .dialogue .stream .bubble::before,.dialogue .stream .bubble::after{content:none!important;display:none!important}
              .dialogue .reply{padding:12px 0!important;line-height:1.65}
              .dialogue .reply>div:first-child{font-size:13px;font-weight:600;letter-spacing:.01em;margin-bottom:12px}
              .clarityQuoteReply{display:grid;gap:12px;padding:17px;border:1px solid #263e52;border-radius:16px;background:linear-gradient(145deg,#102637,#0a1927);min-width:0}
              .clarityQuoteTop,.clarityQuoteMeta{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:12px;color:#a8bed0}
              .clarityQuoteTop>span:first-child{font-weight:650;color:#d9e8f5}
              .clarityQuoteState{font-size:11px;color:#9bbbd5}
              .clarityQuoteReply>strong{font-size:32px;line-height:1.15;letter-spacing:-.045em;font-weight:620;font-variant-numeric:tabular-nums;color:#f2f7fc}
              .clarityQuoteMeta{border-top:1px solid #263e52;padding-top:10px}
              .dialogue .reply .clarityAnswerText{font-size:17px!important;line-height:1.65!important;color:#e0eaf3;overflow-wrap:anywhere;background:transparent;border:0;padding:0;letter-spacing:0}
              .dialogue .reply .clarityAnswerText p{font-size:inherit!important;line-height:inherit!important;margin:0 0 14px;white-space:pre-wrap}.clarityAnswerText h3{font-size:19px;font-weight:650;line-height:1.45;margin:20px 0 8px;color:#f0f5fa}.clarityAnswerText strong{font-weight:650;color:#f0f5fa}.clarityAnswerBullet{display:grid;grid-template-columns:12px minmax(0,1fr);gap:8px;margin:6px 0;padding-left:4px}
              .clarityAnswerText small{display:block;color:#9aafc1;font-size:12px;margin-top:12px}
              .dialogue .stream .reply .clarityAnswerText,.dialogue .stream .reply .clarityAnswerText p,.dialogue .stream .reply .clarityAnswerBullet{font-size:17px!important;line-height:1.7!important;font-weight:400;letter-spacing:0!important}
              .dialogue .stream .reply .clarityAnswerText h3{font-size:19px!important;line-height:1.45!important}
              .dialogue .stream .reply .clarityAnswerText small{font-size:12px!important;line-height:1.5!important}
              .dialogue .stream .bubble{font-size:16px!important;line-height:1.55!important}
              .dialogue .stream .reply>div:first-child{font-size:15px!important}

              .dialogue .stream { background:transparent; }
              .dialogue > .clarityAmbient { position:absolute; inset:0 -12px; overflow:hidden; pointer-events:none; z-index:-1; mask-image:linear-gradient(to bottom,transparent,#000 12%,#000 85%,transparent); }
              .dialogue .stream:has(.clarityWelcome) { justify-content:flex-start; align-content:start; }
            `}</style>
            <div className="clarityAmbient" aria-hidden="true"><svg viewBox="0 0 360 720" width="100%" height="100%" preserveAspectRatio="xMidYMid slice"><defs><radialGradient id="clarityAmbientGlow" cx="85%" cy="76%" r="65%"><stop offset="0" stopColor="#154c72" stopOpacity=".48"/><stop offset="1" stopColor="#154c72" stopOpacity="0"/></radialGradient><linearGradient id="clarityFiber" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stopColor="#21628e" stopOpacity="0"/><stop offset=".55" stopColor="#489acb" stopOpacity=".22"/><stop offset="1" stopColor="#7bc7ed" stopOpacity=".06"/></linearGradient></defs><rect width="360" height="720" fill="url(#clarityAmbientGlow)"/><g fill="none" stroke="url(#clarityFiber)" strokeWidth=".8">{Array.from({length:24},(_,i)=><path key={i} d={`M ${-130+i*8} 760 C ${40+i*7} ${580-i*3}, ${370+i*4} ${690-i*12}, ${420+i*3} ${170+i*9}`}/>)}</g><g fill="#8bc9e9" opacity=".18"><circle cx="302" cy="480" r="1.8"/><circle cx="245" cy="590" r="1.4"/><circle cx="336" cy="350" r="1.5"/><circle cx="182" cy="650" r="1.2"/></g></svg></div>
      <div className="chatHead">
        <i className="brandmark" />
        <b>Clarity AI</b>
        <button
          aria-label="Historia rozmów"
          onClick={() => history.current?.showModal()}
        >
          <Icon d="M3 11a9 9 0 1 1 2 7M3 5v6h6M12 6v6l4 2" />
        </button>
        <button aria-label="Nowa rozmowa" disabled={busy} onClick={() => switchTo()}>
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
          <button key={i} className="assetSelect" disabled={busy} onClick={() => switchTo(i)}>
            {x[0].question}
          </button>
        ))}
        {!past.length && !turns.length && <p>Tu pojawią się Twoje rozmowy.</p>}
      </dialog>
      <div ref={scroll} className="stream" role="log">


        {!turns.length ? (
          <div className="welcome clarityWelcome" style={{position:"relative",margin:"0 auto auto",paddingTop:28,justifyContent:"flex-start",minHeight:0}}>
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

              </article>
            </div>
          ))
        )}
      </div>
      <div className="inputBase">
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
            maxLength={1200}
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
            <select
              aria-label="Kontekst"
              value={context}
              onChange={(e) => {setContext(e.target.value); setEventContext("");}}
            >
              <option value="">{eventContext?"Wydarzenie":"Ogólne pytanie / portfel"}</option>
              {trial && <option value="trial">Symulacja · {trial.id}</option>}
              {catalog.map((x) => (
                <option key={x.id}>{x.id}</option>
              ))}
            </select>
            <button aria-label="Wyślij" disabled={!draft.trim()}>
              ↑
            </button>
          </div>
        </form>
        <small>Dane według dostępności · interpretacja AI</small>
      </div>
    </div>
  );
}
function useMarketValuation(p: Position) {
  const ids = [...new Set(["NVDA","AAPL","BTC",...p.instruments.filter((_,i)=>p.units[i]>0).map(x=>x.id)])].sort().join(",");
  const [quotes, setQuotes] = useState<Record<string,{price_usd:number|null;status:string;observed_at?:string}>>({});
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try { const rows:typeof quotes={}; const batch=ids.split(","); for(let i=0;i<batch.length;i+=50){Object.assign(rows,(await api("live/dashboard-quotes?ids="+encodeURIComponent(batch.slice(i,i+50).join(",")))).quotes);} if(active) setQuotes(rows); }
      catch { if(active) setQuotes({}); }
      finally { if(active) timer=setTimeout(refresh,300000); }
    }
    if(p.mode==="demo") {setQuotes({});return;}
    void refresh();
    return () => {active=false;clearTimeout(timer);};
  }, [ids,p.mode]);
  const held = p.instruments.map((asset,i)=>({id:asset.id,quantity:p.units[i]})).filter(x=>x.quantity>0);
  const marks = p.mode==="demo" ? Object.fromEntries(p.instruments.map(x=>[x.id,{price_usd:x.price/4,status:"demo"}])) : quotes;
  const {value,complete,stale,demo,weights,capitalHhi}=marketValuation(held,marks);
  const example = p.mode==="demo" && value ? Object.fromEntries(held.map(x=>[x.id,x.quantity*marks[x.id].price_usd!/value])) : null;
  const displayWeights = example ?? weights;
  const formatted = value===null ? "—" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(value);
  return {held, complete, stale, demo, formatted, quotes, weights:displayWeights, capitalHhi:example ? sum(Object.values(example).map(w=>w*w)) : capitalHhi};
}
function Home({ p,risk,trades }: { p: Position;risk:ReturnType<typeof useLiveRisk>;trades:Trade[] }) {
  const [hide, toggle] = useState(false);
  const { r } = model(p);
  const {held, complete, stale, demo, formatted, quotes,capitalHhi} = useMarketValuation(p);
  const div = capitalHhi===null ? null : Math.round(100*(1-capitalHhi));
  const score = p.mode==="demo"?diversity(p.w).score:riskScore(risk);
  const [low, mid, high] = scenarios(r.daily, 63);
  const rangePosition = high > low ? Math.max(0, Math.min(100, (mid-low)/(high-low)*100)) : 50;
  const order = active(p.w).sort((a, b) => p.w[b] - p.w[a]);
  return (
    <div className="focus">
      <style>{`
        .focus .clarityHomeValue,.focus .clarityHomeMetrics>button {background:radial-gradient(ellipse at 85% 0%,rgba(37,87,139,.10),transparent 72%),linear-gradient(155deg,#0b1c2b,#07131f)!important;border:1px solid #1c3042!important;border-radius:14px!important;box-shadow:inset 0 1px 0 #ffffff06!important;font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums;}
        .focus .clarityHomeValue {padding:15px 13px!important;min-height:96px;}
        .focus .clarityHomeValue>button {font-size:12px!important;font-weight:500!important;color:#b9cddd;line-height:1.4;}
        .focus .clarityHomeValue>button>strong {font-size:clamp(25px,7vw,34px)!important;font-weight:600!important;letter-spacing:-.04em;color:#edf5fb;line-height:1.2;margin:5px 0;}
        .clarityHomeValue .valueDecimals {font-size:.76em;font-weight:500;color:#b9cddd;}
        .focus .clarityHomeValue>button>span {font-size:11px!important;font-weight:500!important;}
        .focus .clarityHomeMetrics {gap:7px!important;}
        .focus .clarityHomeMetrics>button {display:grid!important;grid-template-columns:minmax(0,1fr);grid-template-rows:28px 36px 26px 26px;align-items:center!important;justify-items:center!important;text-align:center!important;gap:3px!important;padding:9px 5px!important;min-width:0;min-height:136px;}
        .focus .clarityHomeMetrics .metricLabel {font-size:clamp(10px,2.8vw,12px);font-weight:500;color:#c5d5e2;line-height:1.15;text-align:center;}
        .focus .clarityHomeMetrics>button>strong {font-size:clamp(21px,6vw,28px)!important;font-weight:600!important;letter-spacing:-.04em;line-height:1;}
        .focus .clarityHomeMetrics>button small {font-size:10px!important;font-weight:400!important;color:#a6bfce;line-height:1.25;}
        .focus .clarityHomeMetrics>button>* {justify-self:center!important;align-self:center!important;margin-inline:auto!important;text-align:center!important;}
        .focus .clarityHomeMetrics>button>strong,.focus .clarityHomeMetrics>button>small,.focus .clarityHomeMetrics .metricLabel {width:100%;}
        .homeDial {width:86%;max-width:96px;height:26px;overflow:hidden;}
        .homeDial svg {margin-inline:auto!important;}
        .homeDial svg {width:100%;height:100%;display:block;}
        .homeSegments {display:flex;gap:2px;width:86%;height:7px;}
        .homeSegments>i {flex:1;background:#233e50;border-radius:2px;overflow:hidden;}
        .homeSegments>i>i {display:block;height:100%;background:#38d5b1;}
        .homeRange {position:relative;width:84%;height:4px;border-radius:3px;background:#36566b;}
        .homeRange>i {position:absolute;top:50%;width:8px;height:8px;border-radius:50%;background:#dcebf5;transform:translate(-50%,-50%);box-shadow:0 0 0 2px #102635;}
        .focus .clarityHomeMetrics>button:focus-visible {outline:2px solid #70b9e8;outline-offset:2px;}
      `}</style>
      <Horizon
        caption="Twój portfel dziś"
        title={p.mode==="demo"?"Przykładowa wycena portfela":"Wycena rynkowa Twoich pozycji"}
      />
      <article className="compact clarityHomeValue">
        <button
          onClick={() => toggle(!hide)}
          aria-label="Ukryj lub pokaż wartość"
        >
          Wartość aktywów
          <strong>{hide ? "••••••" : <>{formatted === "—" ? formatted : formatted.slice(0,-3)}<span className="valueDecimals">{formatted === "—" ? "" : formatted.slice(-3)}</span></>}</strong>
          {!hide && <small>{!held.length ? "Brak pozycji" : !complete ? "Brak pełnych notowań" : demo ? "Wycena przykładowa · USD" : stale ? "Ostatnie dostępne notowania" : "Notowania dostawców · USD"}</small>}
        </button>
        {!hide && complete && !demo && held.length>0 && <small>{held.map(x=>quotes[x.id]?.observed_at).filter(Boolean).sort()[0]?.slice(0,16).replace("T"," ")} UTC</small>}
      </article>
      <div className="three clarityHomeMetrics">
        <button onClick={() => go("analysis")}>
          <span className="metricLabel">Rozproszenie</span>
          <strong>{div??"—"}<small> /100</small></strong><div className="homeDial"><svg viewBox="0 0 110 64" aria-hidden="true"><defs><linearGradient id="homeDialGradient"><stop stopColor="#168d9c"/><stop offset="1" stopColor="#38d5b1"/></linearGradient></defs><path d="M8 55 A47 47 0 0 1 102 55" fill="none" stroke="#284658" strokeWidth="6" strokeLinecap="round"/><path d="M8 55 A47 47 0 0 1 102 55" fill="none" stroke="url(#homeDialGradient)" strokeWidth="6" strokeLinecap="round" pathLength="100" strokeDasharray={`${Math.max(0,Math.min(100,div??0))} 100`}/></svg></div>
          <small>{div===null?"Brak danych USD":p.mode==="demo"?"1 − HHI · demo":"1 − HHI · USD"}</small>
        </button>
        <button onClick={() => go("analysis")}>
          <span className="metricLabel">Dywersyfikacja</span><strong>{score ?? "—"}<small className="metricUnit"> /100</small></strong>
          <span className="homeSegments" role="meter" aria-label="Dywersyfikacja" aria-valuemin={0} aria-valuemax={100} aria-valuenow={score ?? undefined}>{Array.from({length:10},(_,i)=><i key={i}><i style={{width:`${Math.max(0,Math.min(100,((score??0)-i*10)*10))}%`}}/></i>)}</span><small>{p.mode==="demo"?"Model demo":risk.status==="success"?"Historia USD":risk.status==="loading"?"Pobieranie…":"Brak danych"}</small>
        </button>
        <button onClick={() => go("sim")}>
          <span className="metricLabel">Symulacja kwartalna · demo</span>
          <strong style={{ color: mid < 0 ? "#ff8282" : "#38d5b1" }}>
            {signed(mid)}
          </strong>
          <span className="homeRange" aria-hidden="true"><i style={{left:`${rangePosition}%`}}/></span>
          <small>
            Zakres P10–90
            <br />
            {Math.round(low * 100)}% do {Math.round(high * 100)}%
          </small>
        </button>
      </div>
      {p.mode!=="demo"&&<RiskStatus report={risk}/>}
      <h2>
        <button onClick={() => go("events")}>
          {p.mode==="demo"?"Kluczowe wydarzenia rynkowe":"Kluczowe wydarzenia dla Twojego portfela"} <span>›</span>
        </button>
      </h2>
      <Feed p={p} limit={2} />
      <Shortcut
        title="Scenariusze dla portfela"
        note="Sprawdź wpływ zmiany alokacji"
        open={() => go("sim")}
      />
      <h2>Notowania rynkowe</h2>
      {order.map((i) => (
        <Asset key={i} i={i} p={p} />
      ))}
      <LedgerHistory key={JSON.stringify(trades)} trades={trades} mode={p.mode}/>
      <details open={p.mode==="demo"}><summary>Modele demonstracyjne · dane syntetyczne</summary><Mix w={p.w} /><Pulse w={p.w} /></details>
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
  analysis = false,risk,
}: {
  p: Position;risk:ReturnType<typeof useLiveRisk>;
  analysis?: boolean;
}) {
  const {formatted,complete,stale,demo,held,weights,capitalHhi} = useMarketValuation(p);
  const data = diversity(p.w);
  const score=p.mode==="demo"?data.score:riskScore(risk);
  const largest = Object.keys(weights).length ? Math.max(...Object.values(weights)) : null;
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
          <h2>Clarity Diversification Score</h2>
          <div>
            {score === null ? "—" : <Dial value={score} />}
            <span>
              <span className="facts">
                <span>Efektywne pozycje · {capitalHhi? (1/capitalHhi).toFixed(2):"—"}</span>
                <span>Największa waga · {largest===null?"—":pct(largest)}</span>
                <span>{p.mode==="demo"?"Scoring demo · pokrycie "+pct(data.coverage):<RiskStatus report={risk}/>}</span>
              </span>
            </span>
          </div>
        </article>
      ) : (
        <>
          <div className="total">
            Wartość aktywów
            <strong>{formatted}</strong>
            <small>{!held.length ? "Brak pozycji" : !complete ? "Brak pełnych notowań" : demo ? "Wycena przykładowa · USD" : stale ? "Ostatnie dostępne notowania" : "Notowania dostawców · USD"}</small>
          </div>
          <small>Struktura na podstawie aktualnych notowań USD, bez gotówki i rozwinięcia składu ETF.</small>
        </>
      )}
      <Donut weights={weights}/>
      {analysis ? (
        <>
          <Bars weights={weights} />
          <MacroIntel/>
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
            note={"Największa waga · " + (largest===null?"—":pct(largest))}
            open={() => go("breakdown")}
          />
        </>
      )}
    </div>
  );
}
function KnowledgeView({p}:{p:Position}) {
  const {weights}=useMarketValuation(p);
  return <Knowledge p={p} weights={weights}/>;
}
function LiveStructure({p}:{p:Position}) {
  const {weights}=useMarketValuation(p);
  return <Donut weights={weights}/>;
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
  const {quotes,complete,stale,demo,formatted,held} = useMarketValuation(p);
  const averageUSD=(i:number)=>{
    const rows=trades.filter(t=>t.id===p.instruments[i].id);
    if(!rows.length||rows.some(t=>t.kind!=="trade"||t.currency!=="USD"||!Number.isFinite(t.price)||!Number.isFinite(t.quantity)))return null;
    let units=0,cost=0;
    for(const t of rows){if(t.quantity>0){units+=t.quantity;cost+=t.quantity*(t.price??0)+(t.fee??0);}else if(units>0&&units+t.quantity>=-1e-8){cost+=t.quantity*cost/units;units+=t.quantity;}else return null;}
    return units>0&&Math.abs(units-p.units[i])<1e-8?cost/units:null;
  };
  const marketValue = (i:number) => {const q=quotes[p.instruments[i].id];return q?.price_usd!=null&&Number.isFinite(q.price_usd)&&q.price_usd>0?p.units[i]*q.price_usd:null;};
  const money = (n:number|null) => n===null?"—":new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(n);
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
              {a.isin} · notowanie <QuotePrice id={a.id}/> · masz {p.units[idx]} szt.
            </small>
            <Entry key={a.id} id={a.id} trades={trades} save={save} />
          </>
        )}
      </>
    );
  return (
    <>
      <Accounts name={book} select={switchBook} />
      <section className="holdingDashboard">
      <style>{`
      .holdingDashboard{display:grid;gap:12px;min-width:0}
      .holdingDashboard .holdingTotal,.holdingDashboard .holdingCard{background:linear-gradient(150deg,#102435,#0a1927);border:1px solid #26394b;border-radius:16px;padding:14px;min-width:0}
      .holdingDashboard .holdingTotal h2{font-size:30px;letter-spacing:-.04em;margin:8px 0;font-weight:620}
      .holdingDashboard .holdingTop{display:grid!important;grid-template-columns:38px minmax(0,1fr) minmax(0,1fr);gap:10px;align-items:center;width:100%;text-align:left}
      .holdingDashboard .holdingIdentity,.holdingDashboard .holdingValue{display:block!important;min-width:0;width:100%!important;max-width:none!important}
      .holdingDashboard .holdingIdentity b,.holdingDashboard .holdingValue b{display:block;font-size:15px;white-space:nowrap;letter-spacing:-.025em;font-variant-numeric:tabular-nums}
      .holdingDashboard .holdingIdentity small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
      .holdingDashboard .holdingValue{text-align:right}
      .holdingDashboard small{font-size:11px;color:#9eb2c8;line-height:1.45}
      .holdingDashboard .holdingValue small{display:block;white-space:nowrap}
      .holdingDashboard .holdingFacts{display:grid;grid-template-columns:1fr 1fr;gap:10px;border-top:1px solid #26394b;margin-top:12px;padding-top:12px}
      .holdingDashboard .holdingFacts div{min-width:0;display:grid;gap:4px}
      .holdingDashboard .holdingFacts b{font-size:13px;font-weight:600;overflow-wrap:normal}
      .holdingDashboard .holdingActions{display:flex;justify-content:space-between;gap:8px;margin-top:12px}
      .holdingDashboard .holdingActions button{font-size:12px;color:#9ac8ff;min-height:36px;border:1px solid #29445c;border-radius:9px;padding:6px 10px;background:#142b40}
      .holdingDashboard .holdingSectionTitle{display:flex;justify-content:space-between;align-items:center;margin-top:8px}
      `}</style>
      <div className="holdingTotal"><small>Wartość aktywów · USD</small><h2>{formatted}</h2><small>{!held.length?"Brak pozycji":!complete?"Oczekiwanie na komplet notowań":demo?"Wycena przykładowa · USD":stale?"Ostatnie dostępne notowania":"Notowania dostawców"}</small></div>
      <button className="primary" onClick={()=>go("search")}>+ Dodaj transakcję</button>
      <div className="holdingSectionTitle"><b>Twoje pozycje</b><small>{held.length} aktywa</small></div>
      {held.length ? active(p.units).map(i=>(
        <article className="holdingCard" key={i}>
          <div className="holdingTop"><Mark id={p.instruments[i].id}/><div className="holdingIdentity"><b>{p.instruments[i].id}</b><small>{catalog[i]?.name||p.instruments[i].id}</small></div><div className="holdingValue"><b>{money(marketValue(i))}</b><small><QuotePrice id={p.instruments[i].id}/> / szt.</small></div></div>
          <div className="holdingFacts"><div><small>Posiadane jednostki</small><b>{p.units[i]}</b></div><div><small>Średni koszt · USD</small><b>{money(averageUSD(i))}</b></div></div>
          <div className="holdingActions">{catalog[i]&&<button onClick={()=>go("profile"+i)}>Profil aktywa ›</button>}<button onClick={()=>{pendingAsset=i;go("search")}}>Dodaj operację</button></div>
        </article>
      )):<p>Brak pozycji.</p>}
      </section>
      <History p={p} trades={trades} save={save} />
      <details style={{background:"#102233",border:"1px solid #26394b",borderRadius:14,padding:14,margin:"12px 0"}}><summary>Kopie zapasowe portfela</summary>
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
      </details>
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
          const positions=visiblePositions(p);
          const real=api("live/dashboard-risk",{visible_positions:positions}).then((x)=>{
            if(x.status!=="success" || !x.metrics)return "Brak pełnych aktualnych danych do wyliczenia ryzyka USD.";
            const m=x.metrics;
            return "Ryzyko na danych dostawców · "+x.observations+" obserwacji · "+x.as_of+" · "+x.annualization+" sesji/rok\n"+
              "Zmienność roczna "+pct(m.volatility)+" · ryzyko spadków "+pct(m.downside)+
              " · HHI "+(m.capital_hhi?.toFixed(4)??"—")+" · dywersyfikacja "+(m.diversification_score??"—")+"/100\n"+
              "Pearson · "+x.assets.join(" / ")+"\n"+
              m.correlation.map((row:number[])=>row.map(v=>v?.toFixed(2)??"—").join("   ")).join("\n")+"\n"+
              "Źródła: "+[...new Set(Object.values(x.sources).map((v:any)=>v.source))].join(", ");
          }).catch(()=>"Brak połączenia z API rzeczywistych danych.");
          const demo=ids.length?api("risk/advanced", {
            weights: req.weights,
            returns: market.map((row) => ids.map((i) => row[i])),
          }).then(x=>
            "Porównanie · model syntetyczny demo\nZmienność "+pct(x.volatility)+
            " · ryzyko spadków "+pct(x.downside)+
            " · wskaźnik dywersyfikacji "+(x.diversification_ratio?.toFixed(2)??"—")+
            "\nSpearman · "+req.assets.join(" / ")+"\n"+
            x.spearman.map((row:number[])=>row.map(v=>v?.toFixed(2)??"—").join("   ")).join("\n")
          ).catch(()=>"Brak połączenia z API porównania demo.") : Promise.resolve("Brak pozycji modelowych do porównania demo.");
          return (await Promise.all([real,demo])).join("\n\n");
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
const semanticStatus=(item:BrowserHeadline)=>item.assessment_status==="insufficient_evidence"?"Ocena wpływu nieukończona":item.semantic?"Hipotezy AI · wymagają weryfikacji":({failed:"Analiza AI nie powiodła się",waiting_model:"Model niedostępny · zaplanowano ponowienie",retry:"Zaplanowano ponowienie",pending:"W kolejce do analizy",running:"Analiza w toku",legacy_unprocessed:"Wpis archiwalny bez analizy",superseded:"Zastąpiono nowszą wersją",stale:"Upłynął czas na analizę"}[item.analysis_status??""]??"Brak analizy AI");
const newsScore = (score?:number|null) => score == null ? "Nieustalona" : `${score}/100`;
const newsPortfolioReason = (reason?:string) => ({
  no_portfolio:"Ocena portfelowa wymaga pozycji.", valuation_unavailable:"Ocena portfelowa wymaga pełnej wyceny pozycji.",
  no_documented_link:"Brak udokumentowanego powiązania z pozycjami.",
  headline_only:"Źródło udostępnia tylko nagłówek.", insufficient_scale_evidence:"Brak podstaw do oceny znaczenia."
}[reason??""]??"");
let pendingNewsId = "";

type CalendarRelease={id:string;title:string;scheduled_at?:string;scheduled_date?:string;source:string};
type UpcomingCalendar={status:string;source:string;items:CalendarRelease[];last_success?:string;last_verified_items?:CalendarRelease[];tentative_items?:{id:string;title:string;scheduled_date:string;scheduled_end_date:string;scheduled_at?:string}[]};
const calendarDate=(event:CalendarRelease)=>event.scheduled_at?new Date(event.scheduled_at).toLocaleString("pl-PL"):`${event.scheduled_date} · Godzina nieustalona`;
function useBrowserNews(p:Position, enabled=true, includeForward=false) {
  const snapshot = JSON.stringify({visible_positions:visiblePositions(p),demo:p.mode==="demo",...(includeForward?{include_forward:true}:{})});
  const [state,setState]=useState<{scope:string;items:BrowserHeadline[];error:string;profile?:NewsProfile;upcoming?:UpcomingCalendar;bea?:UpcomingCalendar;ecb?:UpcomingCalendar;fomc?:UpcomingCalendar;forward?:ForwardResult}>({scope:"",items:[],error:""});
  useEffect(()=>{
    if(!enabled)return;
    let alive=true, timer:ReturnType<typeof setTimeout>;
    async function load(){
      try {
        const r=await api("live/dashboard-news",JSON.parse(snapshot));
        const now=Date.now();
        const items:BrowserHeadline[]=Array.isArray(r.items)?r.items
          .filter((x:BrowserHeadline)=>Number.isFinite(Date.parse(x.effective_publication??x.published))&&Date.parse(x.effective_publication??x.published)<=now&&now-Date.parse(x.effective_publication??x.published)<=7*86400000)
          .map((x:BrowserHeadline)=>({...x,symbols:x.symbols??[],scenarios:x.scenarios??[]}))
: [];
        const notices=[];
        if(r.scheduler?.polling_enabled===false)notices.push("Automatyczne pobieranie wyłączone w konfiguracji backendu.");
        if(r.scheduler?.local_model_configured===false)notices.push("Brak konfiguracji lokalnego modelu newsów.");
        if(r.coverage_limited)notices.push("Pokrycie źródeł jest częściowe.");
        const flow=r.feed_diagnostics;
        if(flow && flow.fresh_assessed===0 && flow.fresh_pending===0){
          if(flow.fresh_events===0)notices.push("Brak nowych wydarzeń w archiwum z ostatnich 24 godzin.");
          else if(flow.fresh_linked===0)notices.push("Nowe doniesienia nie mają potwierdzonego związku z portfelem.");
          else notices.push("Nowe doniesienia nie mają wystarczających dowodów do oceny wpływu.");
        }
        if(r.feed_status==="unresolved"){
          const unresolved=r.unresolved_analysis??{};
          if(unresolved.pending||unresolved.running||unresolved.retry)notices.push("Trwa analiza kolejnych wydarzeń.");
          if(unresolved.failed||unresolved.waiting_model)notices.push("Część analiz jest niedostępna.");
          if(!notices.length)notices.push("Dostępne doniesienia wymagają potwierdzenia.");
        }
        if(r.status==="no_portfolio"&&items.length)notices.push("Wydarzenia ogólnorynkowe. Dodaj pozycje, aby otrzymać ocenę portfelową.");
        const pending:BrowserHeadline[]=Array.isArray(r.unassessed_items)?r.unassessed_items.filter((x:BrowserHeadline)=>{const stamp=Date.parse(x.effective_publication??x.published);return Number.isFinite(stamp)&&stamp<=now&&now-stamp<=7*86400000&&!items.some(y=>y.id===x.id)}).map((x:BrowserHeadline)=>({...x,symbols:x.symbols??[],scenarios:x.scenarios??[]})):[];
        if(alive)setState({scope:snapshot,items:[...items,...pending],profile:r.portfolio_profile,upcoming:r.upcoming,bea:r.upcoming_bea,ecb:r.upcoming_ecb,fomc:r.upcoming_fomc,forward:r.forward,error:notices.join(" ")});
      }catch{if(alive)setState({scope:snapshot,items:[],error:"Oczekiwanie na połączenie z serwerem wiadomości."})}
      finally{if(alive)timer=setTimeout(load,60000)}
    }
    void load();
    return()=>{alive=false;clearTimeout(timer)};
  },[snapshot,enabled]);
  return state.scope===snapshot?{...state,loading:false}:{items:[],error:"",loading:enabled,profile:undefined,upcoming:undefined,bea:undefined,ecb:undefined,fomc:undefined,forward:undefined};
}
function Feed({ p, limit = 3 }: Props & { limit?: number }) {
  const {items:archive,error,loading}=useBrowserNews(p);
  const items=archive.filter(x=>timeline(x)!=="historical");
  return (
    <>
      {p.mode==="demo"&&<small>Przykładowy portfel · analiza ilustracyjna</small>}{error&&<small role="status">{error}</small>}
      {loading?<small role="status">Pobieranie wiadomości…</small>:!items.length&&!error&&<button className="card full" onClick={()=>go("impact")}>Brak nowych doniesień z ostatniej doby · Otwórz archiwum</button>}
      {items.slice(0, limit).map((e) => (
        <button key={e.id} className="story row full"
          onClick={() => {pendingNewsId=e.id;go("impact")}}>
          <NewsCover url={e.image_url} category={e.category} wide={false}/>
          <span>
            <b>{e.ai_impact?.title??e.title}</b>
            <small>Powiązane pozycje · {pct(e.exposure??NaN)}</small>
            <small>{timeline(e)==="developing"?"Aktualizacja · ":""}{e.source} · {new Date(e.effective_publication??e.published).toLocaleString("pl-PL")}</small>
          </span>
          {e.assessment_status==="insufficient_evidence"?<em aria-label="Ocena wpływu nieukończona">W toku</em>:<em data-high={(e.impact_v2?.portfolio_score??e.impact_v2?.significance_score??0)>=75}
              aria-label={(e.impact_v2?.portfolio_score!=null?"Istotność dla portfela: ":"Znaczenie zdarzenia: ")+newsScore(e.impact_v2?.portfolio_score??e.impact_v2?.significance_score)}>
            {newsScore(e.impact_v2?.portfolio_score??e.impact_v2?.significance_score)}
          </em>}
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
          Przykład syntetyczny · {["Makro", "Wyniki", "Krypto"][index]} · {e.time}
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
function NewsCover({url,category,wide=true}:{url?:string;category:string;wide?:boolean}){
  const [failed,fail]=useState(false);
  useEffect(()=>fail(false),[url]);
  let safe=false;
  try {
    const parsed=new URL(url??"");
    const approved=["ecb.europa.eu","federalreserve.gov","sec.gov","reuters.com","bloomberg.com","wsj.net","cnbc.com","yimg.com","marketwatch.com","marketaux.com","i.insider.com","ichef.bbci.co.uk"];
    safe=parsed.protocol==="https:"&&!parsed.username&&!parsed.password&&!parsed.port&&approved.some(host=>parsed.hostname===host||parsed.hostname.endsWith("."+host));
  }catch{/* unknown URL uses local illustration */}
  const [index,label] = /crypto/i.test(category)?[5,"Kryptowaluty"]:/earn|result|guidance/i.test(category)?[4,"Wyniki spółek"]:/rate|macro|inflation|monetary|fiscal/i.test(category)?[3,"Gospodarka"]:/regulat|policy/i.test(category)?[null,"Regulacje"]:[null,"Rynek"];
  return safe&&!failed?<span className={wide?"visual wide":"visual"}><img src={url} alt="Zdjęcie ze źródła wiadomości" referrerPolicy="no-referrer" loading="lazy" onError={()=>fail(true)} style={{width:"100%",height:"100%",objectFit:"cover"}}/></span>:<span role="img" aria-label={"Ilustracja: "+label} style={{position:"relative",display:"block"}}>{index==null?<span className={wide?"visual wide":"visual"} style={{background:"linear-gradient(145deg,#244c64,#10202f)"}}/>:<Artwork index={index} wide={wide}/>}<small style={{position:"absolute",left:4,bottom:4,padding:"2px 4px",borderRadius:4,background:"#091925",fontSize:wide?11:9}}>{wide?"Ilustracja · ":""}{label}</small></span>;
}
function EventStress({event,p}:Props & {event:BrowserHeadline}) {
  const [change, setChange] = useState("");
  const [note, setNote] = useState("");
  const [asset, setAsset] = useState("");
  const holdings = visiblePositions(p);
  const linked = (event.impact_v2?.affected_assets ?? []).filter(row => row.asset_id in holdings);
  if (!event.revision || !linked.length) return <p>Scenariusz liczbowy wymaga powiązanej pozycji i dostępnych danych o portfelu.</p>;
  const selected = linked.some(row => row.asset_id === asset) ? asset : linked[0].asset_id;
  return <details><summary>Test warunkowy · Monte Carlo</summary>
    <p>Po jednorazowej zmianie kursu symulacja wykorzystuje wspólne historyczne ścieżki zwrotu portfela. Horyzont wynosi pięć sesji.</p>
    <label>Powiązane aktywo <select value={selected} onChange={e=>setAsset(e.target.value)}>{linked.map(row=><option key={row.asset_id} value={row.asset_id}>{row.ticker}</option>)}</select></label>
    <label>Założona zmiana kursu (%) <input type="number" min="-99.99" max="100" step="0.01" value={change} onChange={e=>setChange(e.target.value)}/></label>
    <label>Uzasadnienie założenia <input maxLength={500} value={note} onChange={e=>setNote(e.target.value)}/></label>
    <Action name="Oblicz scenariusz" run={async()=>{
      const shock = Number(change) / 100;
      if (change.trim()==="" || !Number.isFinite(shock) || shock<=-1 || shock>1 || note.trim().length<15) return "Wpisz zmianę większą niż −100% i nie większą niż 100% oraz co najmniej 15 znaków uzasadnienia.";
      const data = await api("live/dashboard-news-scenario", {event_id:event.id,revision:event.revision,visible_positions:holdings,shocks:{[selected]:shock},assumption_note:note.trim(),horizon:5});
      if (data.status!=="hypothetical_conditional") return "Do obliczenia brakuje aktualnej wyceny lub zgodnej historii cen w USD.";
      return <table><thead><tr><th>Percentyl</th><th>Bazowy</th><th>Warunkowy</th></tr></thead><tbody>{["p10","p50","p90"].map(key=><tr key={key}><th>{key.toUpperCase()}</th><td>{pct(data.baseline.percentiles[key])}</td><td>{pct(data.conditional.percentiles[key])}</td></tr>)}</tbody></table>;
    }}/>
  </details>;
}

function News({p,ai=false,forwardView=false}:Props & {ai?:boolean;alerts?:boolean;forwardView?:boolean}) {
  const {items,error,loading,profile,upcoming,bea,ecb,fomc,forward}=useBrowserNews(p,!ai,forwardView);
  const [selected,select]=useState<string>(()=>{const id=pendingNewsId;pendingNewsId="";return id});
  const [draft,setDraft]=useState("");
  const [answer,setAnswer]=useState("");
  const [busy,setBusy]=useState(false);
  const [chatOpen,setChatOpen]=useState(false);
  const [lastQuestion,setLastQuestion]=useState("");
  useEffect(()=>{if(!chatOpen)return;const close=(e:KeyboardEvent)=>{if(e.key==="Escape")setChatOpen(false)};window.addEventListener("keydown",close);return()=>window.removeEventListener("keydown",close)},[chatOpen]);
  const event=items.find(x=>x.id===selected);
  useEffect(()=>{if(event)window.scrollTo(0,0)},[event?.id]);
  const calendars=[upcoming,bea,ecb];
  const releases=calendars.flatMap(calendar=>calendar?.items??[])
    .sort((a,b)=>(a.scheduled_at??a.scheduled_date??"").localeCompare(b.scheduled_at??b.scheduled_date??""));
  async function ask(){if(!draft.trim()||busy)return;setLastQuestion(draft.trim());setBusy(true);setAnswer("");try{const r=await api("live/chat",{question:draft.trim(),revision:"browser",visible_positions:visiblePositions(p),...(event?{event_id:event.id,event_revision:event.revision}:{})});setAnswer(r.answer??"Model nie zwrócił odpowiedzi.")}catch(e){setAnswer(e instanceof Error?e.message:"Brak połączenia z AI")}finally{setBusy(false)}}
  if(event && !ai)return <div className={forwardView?"focus impact-history":"focus"}>
    <button className="card full" onClick={()=>select("")}>‹ Wszystkie wydarzenia</button>
    <div className="eventCover">
      <NewsCover url={event.image_url} category={event.category}/>
      <small>{event.source} · {new Date(event.published).toLocaleString("pl-PL")}</small>
      <h1>{event.ai_impact?.title??event.title}</h1>
    </div>
    <p>{event.impact_v2?.rationale ?? "Nagłówek źródłowy. " + semanticStatus(event)}</p>
    <ResearchNote item={event}/>{event.assessment_status==="insufficient_evidence"&&<p role="status">Ocena wpływu nieukończona. Dane o powiązaniach nie są prognozą reakcji rynku.</p>}
    <details><summary>Jak wyliczono wpływ?</summary><p><b>Istotność dla portfela · {event.assessment_status==="insufficient_evidence"?"Ocena nieukończona":newsScore(event.impact_v2?.portfolio_score)}</b> {newsPortfolioReason(event.impact_v2?.portfolio_score_reason)}</p><p>Stopnie znaczenia zdarzenia otrzymują 25, 50, 75 lub 100 punktów. Ocena portfelowa uwzględnia bieżący udział pozycji i siłę udokumentowanych powiązań. Oba wyniki są wskaźnikami heurystycznymi. Stopę zwrotu pokazuje osobny scenariusz warunkowy. {event.lookthrough_exposure!=null&&event.lookthrough_exposure>0?"Udział kapitału przez znane składy ETF: "+pct(event.lookthrough_exposure)+".":""}</p><p>{semanticStatus(event)}. {event.article_count??1} artykuł(y). Niezależność źródeł wymaga potwierdzenia. {event.possible_conflicting_events?.length?"Wykryto potencjalnie rozbieżne doniesienia.":""}</p>{event.article_evidence?.map(a=><p key={a.article_id}>{a.source} · {a.url?<a href={a.url} target="_blank" rel="noopener noreferrer">{a.title}</a>:a.title} ({a.content_status==="excerpt"?"fragment":"nagłówek"})</p>)}{event.semantic?.claims.map((c,i)=><p key={i}>{c.kind==="hypothesis"?"Hipoteza":"Cytat źródłowy"} · {c.statement} — {event.article_evidence?.find(a=>a.article_id===c.article_id)?.source??"źródło"}{c.kind==="hypothesis"?" · dowód: "+c.quote:""}</p>)}</details>
    {!!event.impact_v2?.affected_assets?.length&&<><h2>Powiązane aktywa</h2>{event.impact_v2.affected_assets.map(a=><p key={a.ticker}><b>{a.ticker}</b> · {a.weight==null?"Ekspozycja nieznana":pct(a.weight)} · {a.reason}</p>)}</>}<h2>Kierunek wpływu</h2><p>Nieustalony · hipotezy dotyczą mechanizmów, nie stopy zwrotu portfela.</p>
    <h2>Historyczne reakcje</h2>
    <Action name="Sprawdź zweryfikowane analogie" run={async()=>{const r:import("./Live").Detail=await api("live/dashboard-news",{event_id:event.id,visible_positions:visiblePositions(p),demo:p.mode==="demo"});const rows=Object.entries(r.context?.historical_data??{}).flatMap(([asset,h])=>Object.entries(h).filter(([,v])=>v.median!=null&&v.count>0).map(([days,v])=><p key={asset+days}>{asset} · {days} sesji · mediana {pct(v.median!)} · {v.count} obserwacji · względem {v.benchmark}</p>));return rows.length?rows:"Brak zweryfikowanych analogii dla tego kontekstu."}}/>
    <Action name="Sprawdź historyczną wrażliwość portfela względem SPY" run={async()=>{const r=await api("live/dashboard-news",{event_id:event.id,visible_positions:visiblePositions(p),demo:p.mode==="demo"});return <Sensitivity fit={r.context?.market_sensitivity as MarketFit|undefined}/>}}/>
    <h2>Scenariusze jakościowe dla portfela</h2><Fork scenarios={event.scenarios}/>
    <EventStress key={event.id} event={event} p={p}/>
    <button className="primary" onClick={()=>{pendingQuestion="Omów wiadomość: "+event.title;pendingEventId=event.id;pendingEventRevision=event.revision??"";go("ai")}}>Omów wydarzenie w Clarity AI</button>
    
  </div>;
  return <div className="focus">
    {forwardView&&<ImpactForward feed={forward} error={error} scope={JSON.stringify(visiblePositions(p))} demo={p.mode==="demo"} onAsk={item=>{
      pendingQuestion="Omów nadchodzące wydarzenie "+item.source+": "+item.original_title;
      pendingEventId="";
      pendingEventRevision="";
      go("ai");
    }}/>}
    {!ai&&!forwardView&&<><section style={{position:"relative",overflow:"hidden",padding:"22px 18px",borderRadius:16,border:"1px solid #244357",background:"radial-gradient(ellipse at 95% 0%, #174d70 0%, transparent 65%), linear-gradient(135deg,#102b40,#091c2a)",marginBottom:14}}>
      <svg aria-hidden="true" viewBox="0 0 120 90" style={{position:"absolute",right:0,top:0,width:120,height:90,opacity:.32}}><g fill="none" stroke="#75c5fa" strokeWidth="1"><circle cx="100" cy="12" r="30"/><circle cx="100" cy="12" r="49"/><circle cx="100" cy="12" r="68"/><path d="M25 67 L45 53 L60 59 L79 31 L99 38 L119 14"/></g></svg>
      <small style={{color:"#a0c9e6",letterSpacing:".08em",fontSize:10,fontWeight:600}}>CLARITY · MARKET INTELLIGENCE</small>
      <h2 style={{position:"relative",fontSize:23,lineHeight:1.2,letterSpacing:"-.025em",margin:"10px 0 6px",maxWidth:250}}>Wydarzenia, które mają znaczenie</h2>
      <p style={{fontSize:12,color:"#a6bfce",margin:0}}>{p.mode==="demo"?"Przykładowy portfel · analiza ilustracyjna":"W kontekście Twojego portfela"}</p>
    </section>{error&&<p role="status">{error}</p>}
    {loading?<p role="status">Pobieranie wiadomości…</p>:<ResearchFeed items={items} profile={profile} open={select} cover={x=><NewsCover url={x.image_url} category={x.category} wide={false}/>}/>}
    <button className="card full" aria-label="Otwórz Clarity AI" onClick={()=>setChatOpen(true)}>✦ Zapytaj Clarity AI o wydarzenia</button>

    <h2>Najbliższe publikacje · 14 dni</h2>
    <small>Oficjalne harmonogramy BLS, BEA i banków centralnych.</small>
    {calendars.map(calendar=>calendar?.status==="stale"&&<Fragment key={calendar.source}>
      <p role="status">Harmonogram {calendar.source} wymaga odświeżenia.</p>
      {calendar.last_verified_items?.map(e=><div key={e.id} className="card"><b>{e.title}</b><small>{calendarDate(e)} · Termin wymaga ponownego potwierdzenia</small></div>)}
    </Fragment>)}
    {calendars.map(calendar=>calendar?.status==="unavailable"&&<p key={calendar.source} role="status">Kalendarz {calendar.source} jest niedostępny.</p>)}
    {!releases.length&&calendars.some(calendar=>calendar?.status==="success")&&<p>Brak zaplanowanych publikacji w dostępnych harmonogramach.</p>}
    {releases.map(e=><button key={e.id} className="card full" onClick={()=>{pendingQuestion="Omów nadchodzące wydarzenie "+e.source+": "+e.title;pendingEventId="";pendingEventRevision="";go("ai")}}><b>{e.title}</b><small>{e.source} · {calendarDate(e)} · Zaplanowane</small></button>)}
    {upcoming?.status==="success"&&upcoming.tentative_items?.filter(e=>e.scheduled_at).map(e=><div key={e.id} className="card"><b>{e.title}</b><small>{new Date(e.scheduled_at!).toLocaleString("pl-PL")} · Termin wstępny</small></div>)}
    {fomc?.status==="success"&&<><h3>FOMC · terminy wstępne</h3>{fomc.tentative_items?.length?fomc.tentative_items.map(e=><div key={e.id} className="card"><b>{e.title}</b><small>{e.scheduled_date} – {e.scheduled_end_date} · niepotwierdzony termin, godzina nieustalona</small></div>):<small>Brak terminów posiedzeń FOMC w tym oknie.</small>}</>}
    </>}
    {ai?<>    <article className="card"><div style={{display:"flex",alignItems:"center",justifyContent:"space-between"}}><h2>✦ Clarity AI</h2>{!ai&&<button aria-label="Zamknij chat" onClick={()=>setChatOpen(false)}>×</button>}</div><p className="muted">{event?"Kontekst: "+(event.ai_impact?.title??event.title):"Zapytaj o wpływ wydarzeń na Twój portfel."}</p>{answer&&<p role="status" style={{whiteSpace:"pre-wrap"}}>{answer}</p>}<form onSubmit={e=>{e.preventDefault();void ask()}}><textarea aria-label="Pytanie do Clarity AI" placeholder="Co to oznacza dla moich inwestycji?" rows={2} maxLength={600} value={draft} onChange={e=>setDraft(e.target.value)}/><button className="primary" disabled={busy||!draft.trim()}>{busy?"Analizowanie…":"Zapytaj Clarity AI ↑"}</button></form></article></>:chatOpen&&<div role="dialog" aria-modal="true" aria-label="Clarity AI" style={{position:"fixed",inset:0,zIndex:100,display:"flex",justifyContent:"flex-end",alignItems:"flex-end",background:"#020a13aa"}} onClick={()=>setChatOpen(false)}>
      <section onClick={e=>e.stopPropagation()} style={{width:"min(100%,440px)",height:"min(76dvh,680px)",display:"flex",flexDirection:"column",overflow:"hidden",background:"#091925",border:"1px solid #294052",borderRadius:"22px 22px 0 0",boxShadow:"0 -12px 60px #0005"}}>
        <header style={{display:"flex",alignItems:"center",gap:12,padding:"18px 20px",borderBottom:"1px solid #203443"}}><span style={{display:"grid",placeItems:"center",width:38,height:38,borderRadius:12,background:"#163c57",color:"#a4d9ff",fontSize:23}}>✦</span><div style={{flex:1}}><strong style={{fontSize:16}}>Clarity AI</strong><div style={{fontSize:11,color:"#9db6c9",marginTop:3}}>Asystent wydarzeń rynkowych</div></div><button type="button" aria-label="Zamknij chat" onClick={()=>setChatOpen(false)} style={{width:36,height:36,border:0,background:"transparent",fontSize:24,color:"#b9cedd"}}>×</button></header>
        <div style={{flex:1,minHeight:0,overflowY:"auto",padding:"22px 20px",display:"flex",flexDirection:"column",gap:16}}>
          {!lastQuestion?<><h2 style={{fontSize:23,letterSpacing:"-.03em",margin:"8px 0 0"}}>Zrozum, co porusza rynek.</h2><p style={{fontSize:13,lineHeight:1.6,color:"#a6bfce",margin:0}}>Zapytaj o znaczenie wydarzeń dla Twoich inwestycji.</p>{["Które wydarzenia są najważniejsze dla mojego portfela?","Jakie ryzyka wynikają z ostatnich wiadomości?","Co może oznaczać obecna sytuacja rynkowa?"].map(q=><button key={q} type="button" onClick={()=>setDraft(q)} style={{display:"flex",justifyContent:"space-between",gap:12,textAlign:"left",background:"#102635",border:"1px solid #263e50",borderRadius:12,padding:"12px 14px",fontSize:13,color:"#d7e5ef"}}>{q}<span aria-hidden="true">↗</span></button>)}</>:<><div style={{alignSelf:"flex-end",maxWidth:"90%",background:"#183b54",borderRadius:"16px 16px 4px 16px",padding:"12px 15px",fontSize:14,lineHeight:1.5}}>{lastQuestion}</div><div role="status" style={{whiteSpace:"pre-wrap",fontSize:14,lineHeight:1.7,color:"#dbe8f0"}}>{busy?"Analizuję dostępne informacje…":answer}</div></>}
        </div>
        <form onSubmit={e=>{e.preventDefault();void ask()}} style={{padding:"12px 16px calc(16px + env(safe-area-inset-bottom))",borderTop:"1px solid #203443",margin:0}}><div style={{display:"flex",alignItems:"flex-end",gap:8,background:"#102635",border:"1px solid #345166",borderRadius:18,padding:8}}><textarea aria-label="Pytanie do Clarity AI" placeholder="Zapytaj o wydarzenia…" rows={2} maxLength={600} value={draft} onChange={e=>setDraft(e.target.value)} style={{flex:1,minWidth:0,resize:"none",border:0,background:"transparent",margin:0,padding:"8px",fontSize:14}}/><button type="submit" aria-label="Wyślij pytanie" disabled={busy||!draft.trim()} style={{flexShrink:0,width:38,height:38,borderRadius:"50%",border:0,background:"#2784bd",color:"white",fontSize:22,padding:0}}>↑</button></div><small style={{display:"block",textAlign:"center",fontSize:10,color:"#8299ab",marginTop:8}}>Interpretacja informacji, nie prognoza cen.</small></form>
      </section></div>}


  </div>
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
  useLayoutEffect(() => {
    const normalize = () => {
      if (location.hash === "#live") location.replace("#home");
    };
    normalize();
    window.addEventListener("hashchange", normalize);
    return () => window.removeEventListener("hashchange", normalize);
  }, []);
  return <DemoApp />;
}
function DemoApp() {
  const [threads, updateThreads] = useState<Threads>({ active: [], past: [] });
  const [trial, remember] = useState<Trial>();

  const [page, route] = useState(location.hash === "#live" ? "home" : location.hash.slice(1) || "home");
  const [error, warn] = useState("");
  const [book, setBook] = useState(selectedBook);
  const [loaded, setLoaded] = useState<{trades:Trade[];mode:string}|null>(() => {
    try { return loadBook(book); } catch { return null; }
  });
  const trades = loaded?.trades ?? null;
  const mode = loaded?.mode ?? "demo";
  useLayoutEffect(() => {
    const change = () => {
      route(location.hash === "#live" ? "home" : location.hash.slice(1) || "home");
      warn("");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const p = useMemo(() => portfolio(trades || [], Date.now(), mode), [trades,mode]);
  useLayoutEffect(() => {
    updateThreads({ active: [], past: [] });
    remember(undefined);
  }, [book]);
  function switchBook(name: string) {
    try {
      const next = loadBook(name);
      localStorage.setItem(selectedKey, name);
      setBook(name);
      setLoaded(next);
      warn("");
    } catch {
      warn("Nie udało się odczytać tego portfela.");
    }
  }
  const risk=useLiveRisk(p,book,["home","portfolio","analysis","breakdown","risk","correlations","metrics"].includes(page));
  const inbox = useInbox(book, p.w, p.mode==="demo"&&!!p.modelTotal);
  function save(t: Trade[]) {
    try {
      portfolio(t);
      const nextMode = mode === "demo" || isSeeded(t) ? "demo" : "local";
      if(nextMode==="demo") localStorage.setItem(modeKey(book),"demo");
      localStorage.setItem(bookKey(book), JSON.stringify(t));
      setLoaded({trades:t,mode:nextMode});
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
  const screens: Record<string, [string, ReactNode]> = {
    home: ["Clarity", <Home p={p} risk={risk} trades={trades} />],
    portfolio: ["Portfel", <Overview p={p} risk={risk} />],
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
    analysis: ["Analiza portfela", <Overview p={p} risk={risk} analysis />],
    breakdown: [
      "Dywersyfikacja",
      <>
        <LiveStructure p={p}/>
        {p.mode!=="demo"&&<LiveRisk report={risk}/>}
        <details open={p.mode==="demo"}><summary>Modele demonstracyjne · dane syntetyczne</summary><Mix w={p.w} /><Analyze p={p}/></details>
      </>,
    ],
    risk: ["Ryzyko", <>{p.mode==="demo"?<Atlas w={p.w} initial={4}/>:<LiveRisk report={risk}/>}<Shortcut title="Test odporności portfela" note="Scenariusze stresowe" open={()=>go("stress")}/></>],
    correlations: ["Korelacje", <>{p.mode==="demo"?<Atlas w={p.w} initial={5}/>:<LiveRisk report={risk} correlations/>}<Shortcut title="Pełna analiza" note="Modele ryzyka, skład i dane historyczne" open={()=>go("metrics")}/></>],
    metrics: [
      "Analiza",
      <>
        <button className="card full" onClick={() => go("research")}>
          Research Lab · testy historyczne →
        </button>
        <button className="card full" onClick={() => go("knowledge")}>
          Profil aktywa i skład ETF →
        </button>
        {p.mode!=="demo"&&<LiveRisk report={risk}/>}
        <details open={p.mode==="demo"}><summary>Modele demonstracyjne · dane syntetyczne</summary><Atlas w={p.w} /><Quant w={p.w} /><Analyze p={p} /></details>
      </>,
    ],
    stress: ["Stres cenowy", <Stress w={p.w} positions={visiblePositions(p)} />],
    research: ["Badania", <Research />],
    sim: [
      "Symulator",
      <Scenario
        p={p}
        initial={pendingAsset}
        discuss={(t) => {
          remember(t);
          pendingQuestion = "Omów symulację zakupu " + t.id;
          go("ai");
        }}
      />,
    ],
    ai: [
      "Clarity AI",
      <Conversation
        p={p}
        threads={threads}
        update={updateThreads}
        trial={trial}
      />,
    ],
    events: ["Wydarzenia", <News p={p} />],
    impact: ["Wpływ na portfel", <News p={p} forwardView />],
    notifications: [
      "Powiadomienia",
      <>
        {inbox.view}
        <News p={p} alerts />
      </>,
    ],
    knowledge: ["Rejestr", <KnowledgeView p={p} />],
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
      {(
        <div className="demo">
          {p.mode==="demo" ? "Portfel demonstracyjny · przykładowe pozycje, nie dane rzeczywiste" : "Portfel lokalny · dane dostawców według dostępności"}
        </div>
      )}
      {page !== "ai" && p.total > p.modelTotal && (
        <p className="card">
          Narzędzia oznaczone jako demo nie obejmują wszystkich instrumentów. Analizy na danych dostawców korzystają z pełnych, potwierdzonych pozycji albo odmawiają obliczenia.
        </p>
      )}
      {error && (
        <p role="alert" className="red">
          {error}
        </p>
      )}
      <section className="surface" data-page={page} key={page}>
        {p.mode==="demo" && page==="home" && <button className="card full" onClick={()=>go("positions")}>Utwórz nowy portfel lokalny →</button>}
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

import "./research-news.css";
