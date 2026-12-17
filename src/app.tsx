import { Scenario, PairChart, type Trial } from "./Scenario";
import { Glyph } from "./Clarity";
import { diversity } from "./diversification.js";
import { Action as Shortcut, Bars, Story as LiveStory } from "./Identity";
import { Dock, Horizon, Curve, Structure as Donut } from "./Clarity";
import {
  RiskCheck,
  QuotePrice,
  loadMarketQuotes,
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
import { useRef, useState, useEffect, useLayoutEffect, useMemo, ReactNode } from "react";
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
window.addEventListener("clarity-analyze-asset", (e) => { pendingQuestion = String((e as CustomEvent<string>).detail); location.hash = "ai"; });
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
  function ask(question: string) {
    const q = question.trim();
    if (!q) return;
    const { weights, r, change } = model(p);
    const top = Object.entries(weights).sort((a, b) => b[1] - a[1])[0];
    const selected = catalog.findIndex(
      (a) =>
        a.id === context ||
        q
          .toUpperCase()
          .split(/[^A-Z]+/)
          .includes(a.id),
    );
    const event =
      events.find((e) => e.title === q) ??
      (/nvidia|nvda/i.test(q)
        ? events[1]
        : /btc/i.test(q)
          ? events[2]
          : events[0]);
    const linked = exposure(p, event);
    let body: ReactNode;
    if (context === "trial" && trial)
      body = (
        <>
          <h2>
            Symulacja · {trial.id} · {usd(trial.amount * 4)}
          </h2>
          {trial.note}
          <PairChart before={trial.before} after={trial.after} />
        </>
      );
    else if (/wydarz|wpływa|fed|wyniki kwartalne|płynności/i.test(q))
      body = (
        <>
          <h2>{event.title}</h2>
          {event.summary}
          <p>
            Powiązane aktywa stanowią {pct(linked.share)} portfela. To
            ekspozycja, bez prognozy zmiany ceny.
          </p>
          <Bars
            weights={Object.fromEntries(
              active(p.w)
                .filter((i) => linked.links[i])
                .map((i) => [catalog[i].id, p.w[i]]),
            )}
          />
          <button onClick={() => go("event" + events.indexOf(event))}>
            Zobacz scenariusze ›
          </button>
        </>
      );
    else if (/inwestycj|zakup|symul|kupi/i.test(q))
      body = (
        <>
          <h2>Porównaj warianty</h2>Wybierz kwotę i źródło środków. Możesz
          wrócić z wynikiem i porównać obie struktury.
          <button
            onClick={() => {
              if (selected >= 0) pendingAsset = selected;
              go("sim");
            }}
          >
            Otwórz Symulator ›
          </button>
        </>
      );
    else if (selected >= 0)
      body = (
        <>
          <h2>{catalog[selected].name}</h2>Udział w portfelu ·{" "}
          {pct(p.w[selected])}. Zmiana za ostatnią sesję ·{" "}
          {signed(market.at(-1)![selected])}.<Spark i={selected} />
          <button onClick={() => go("profile" + selected)}>
            Profil aktywa ›
          </button>
        </>
      );
    else if (/ryzyk|zmienno/i.test(q))
      body = (
        <>
          <h2>Zmienność roczna · {pct(r.vol)}</h2>Wkład poszczególnych pozycji w
          zmienność
          <Bars
            weights={Object.fromEntries(
              active(p.w).map((i) => [catalog[i].id, Math.abs(r.parts[i])]),
            )}
          />
          <small>Wartości bezwzględne · 504 sesje</small>
        </>
      );
    else if (/histori|wynik|kwartał/i.test(q))
      body = (
        <>
          <h2>Wynik za 63 sesje · {signed(change)}</h2>
          <Curve data={model(p).nav} />
        </>
      );
    else if (/portfel|dywersy|koncentr|największ/i.test(q))
      body = (
        <>
          <h2>Największa pozycja · {top[0]}</h2>Stanowi <b>{pct(top[1])}</b>{" "}
          koszyka. Efektywna liczba pozycji wynosi {r.effective.toFixed(2)}. W
          symulatorze możesz sprawdzić, czy inna alokacja zmniejszy
          koncentrację.
          <Donut weights={weights} />
          <button onClick={() => go("analysis")}>Przejdź do analizy ›</button>
        </>
      );
    else
      body = (
        <>
          W podglądzie mogę obliczyć wynik, ryzyko lub koncentrację. Zapytaj np.
          „Jak zmienił się wynik w ostatnim kwartale?”
        </>
      );
    update({
      ...threads,
      active: [
        ...turns,
        {
          question:
            q +
            (context
              ? " · " + (context === "trial" ? "symulacja" : context)
              : ""),
          body,
        },
      ].slice(-50),
    });
    setDraft("");
    setContext("");
  }
  return (
    <div className="dialogue">
            <style>{`
              .dialogue { position:relative; isolation:isolate; }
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
                <footer>
                  Model demo · dane syntetyczne · stan z chwili pytania
                </footer>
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
              onChange={(e) => setContext(e.target.value)}
            >
              <option value="">＋ Mój portfel</option>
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
        <small>Demo · lokalne obliczenia na danych syntetycznych</small>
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
      try { const rows = await loadMarketQuotes(ids); if(active) setQuotes(rows); }
      catch { if(active) setQuotes({}); }
      finally { if(active) timer=setTimeout(refresh,300000); }
    }
    void refresh();
    return () => {active=false;clearTimeout(timer);};
  }, [ids]);
  const held = p.instruments.map((asset,i)=>({id:asset.id,quantity:p.units[i]})).filter(x=>x.quantity>0);
  const complete = held.every(x=>Number.isFinite(quotes[x.id]?.price_usd) && (quotes[x.id]?.price_usd ?? 0)>0);
  const value = complete ? held.reduce((total,x)=>total+x.quantity*(quotes[x.id].price_usd ?? 0),0) : null;
  const stale = held.some(x=>quotes[x.id]?.status==="stale");
  const demo = held.some(x=>quotes[x.id]?.status==="demo");
  const formatted = value===null ? "—" : new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(value);
  return {held, complete, stale, demo, formatted, quotes};
}
function Home({p}:{p:Position}) {
 const {held,complete,stale,demo,quotes}=useMarketValuation(p);
 const [period,setPeriod]=useState(1),[retry,reload]=useState(0),[history,setHistory]=useState<{at:string;value:number}[]>([]),[status,setStatus]=useState("loading");
 const [info,setInfo]=useState(0);const sheet=useRef<HTMLDialogElement>(null);
 const fmt=(n:number)=>new Intl.NumberFormat("pl-PL",{minimumFractionDigits:2,maximumFractionDigits:2}).format(n);
 const rows=held.map(x=>({...x,value:x.quantity*(quotes[x.id]?.price_usd??0)})).sort((a,b)=>b.value-a.value);
 const total=rows.reduce((n,x)=>n+x.value,0),valid=complete&&total>0&&!demo;
 const weights=rows.map(x=>x.value/total);
 const distribution=valid?Math.round(100*(1-weights.reduce((n,w)=>n+w*w,0))):null;
 const score=diversity(p.w).score;
 const [low,mid,high]=scenarios(model(p).r.daily,63);
 const key=JSON.stringify(held);
 useEffect(()=>{let alive=true;setHistory([]);setStatus("loading");const assets=JSON.parse(key) as {id:string;quantity:number}[];
 if(!assets.length){setStatus("empty");return;}
 Promise.all(assets.map(async x=>{const r=await fetch("/api/market-quotes?history="+encodeURIComponent(x.id)+"&days="+Math.max(7,period+3),{signal:AbortSignal.timeout(20000)});if(!r.ok)throw Error();const j=await r.json();return new Map<string,number>((j.points||[]).filter((v:{at:string;price:number})=>Number.isFinite(v.price)&&v.price>0&&Number.isFinite(Date.parse(v.at))).map((v:{at:string;price:number})=>[v.at.slice(0,10),v.price*x.quantity]));})).then(maps=>{if(!alive)return;const dates=[...maps[0].keys()].filter(d=>maps.every(m=>m.has(d))).sort();const cutoff=Date.now()-period*86400000;const points=dates.filter(d=>Date.parse(d)>=cutoff-86400000).map(d=>({at:d,value:maps.reduce((n,m)=>n+m.get(d)!,0)}));setHistory(points);setStatus(points.length>1?"ready":"missing");}).catch(()=>{if(alive)setStatus("missing")});return()=>{alive=false};},[key,period,retry]);
 const change=history.length>1?history.at(-1)!.value-history[0].value:null;
 const verdict=(n:number|null)=>n===null?"Brak danych":n<40?"Słabo":n<70?"Umiarkowanie":"Dobrze";
 const tone=(n:number|null)=>n===null?"neutral":n<40?"bad":n<70?"warn":"good";
 const metrics=[{label:"Rozkład kapitału",value:distribution===null?"—":distribution+"/100",note:verdict(distribution),tone:tone(distribution),explain:"Pokazuje, czy większość pieniędzy znajduje się w jednej pozycji.",detail:"100 × (1 − HHI), na podstawie dostępnych wycen."},{label:"Dywersyfikacja",value:score===null?"—":score+"/100",note:verdict(score)+" · demo",tone:tone(score),explain:"Sprawdza różnorodność źródeł ryzyka, nie tylko liczbę pozycji.",detail:"Wynik modelu demonstracyjnego, nie zweryfikowana ocena portfela."},{label:"Symulacja kwartalna",value:signed(mid),note:"Zakres "+signed(low)+" do "+signed(high),tone:"neutral",explain:"Przykładowy zakres zmian wartości w modelu. Nie jest obietnicą wyniku.",detail:"P10–P90 · model demo, bez potwierdzonej kalibracji."}];
 const lo=Math.min(...history.map(x=>x.value)),hi=Math.max(...history.map(x=>x.value));
 return <div className="startV2"><style>{`
 .startV2{--surface:#102233;--border:#294054;--muted:#a9bfd1;--blue:#85bcff;--good:#58d9b3;--bad:#ff929e;--warn:#f3c477;--space:8px;--radius:16px;display:grid;gap:12px;min-width:0;font-variant-numeric:tabular-nums;padding-bottom:16px}
 .startV2 .startCard{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:12px;min-width:0}
 .startV2 small{color:var(--muted);font-size:11px;line-height:1.4}
 .startV2 h2{font-size:16px;margin:0;font-weight:650}
 .startV2 .startValue{font-size:clamp(24px,7vw,34px);font-weight:620;letter-spacing:-.04em;white-space:nowrap;margin:4px 0}
 .startV2 .startValue small{font-size:.65em}
 .startV2 .startPeriods,.startV2 .startMetrics{display:grid;gap:4px;grid-template-columns:repeat(5,minmax(0,1fr))}
 .startV2 .startMetrics{grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}
 .startV2 button{min-height:44px}
 .startV2 .startPeriods button{font-size:12px;border-radius:8px;color:var(--muted)}
 .startV2 .startPeriods button[aria-pressed=true]{background:#24415d;color:#eaf4ff}
 .startV2 .startMetric{display:grid!important;grid-template-rows:32px 26px minmax(30px,auto);align-items:center;text-align:center;padding:8px 4px!important;min-width:0;width:100%;gap:3px}
 .startV2 .startMetric b{font-size:clamp(14px,4.5vw,20px);white-space:nowrap;letter-spacing:-.04em}
 .startV2 .startMetric small{font-size:10px;overflow-wrap:normal}
 .startV2 .good{color:var(--good)}.startV2 .bad{color:var(--bad)}.startV2 .warn{color:var(--warn)}
 .startV2 .startHolding{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:8px;align-items:center;padding:8px 0;border-bottom:1px solid var(--border)}
 .startV2 .startHolding>div{min-width:0;display:grid;gap:3px}
 .startV2 .startHolding b{font-size:13px;white-space:nowrap}
 .startV2 .startChart{height:64px;display:grid;place-items:center}
 .startV2 .startChart svg{width:100%;height:64px}
 .startV2 dialog{background:var(--surface);color:#eef5ff;border:1px solid var(--border);border-radius:20px;padding:20px;max-width:480px;width:calc(100% - 24px)}
 .startV2 button:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
 `}</style>
 <div><small>Twój portfel dziś</small><h2>{!held.length?"Zacznij od dodania pierwszej pozycji":valid?held.length+" pozycji · największa: "+rows[0].id+" ("+Math.round(weights[0]*100)+"%)":"Czekamy na komplet notowań Twoich pozycji"}</h2></div>
 <section className="startCard"><small>Wartość aktywów</small><div className="startValue">{complete?fmt(total).slice(0,-3):"—"}{complete&&<small>{fmt(total).slice(-3)} USD</small>}</div>
 <small>{change===null?"Zmiana okresowa niedostępna":(change>=0?"+":"")+fmt(change)+" USD · "+signed(change/history[0].value)+" · stała liczba jednostek"}</small>
 <div className="startChart">{status==="ready"?<svg viewBox="0 0 320 64" role="img" aria-label="Historyczna wartość obecnego składu portfela"><polyline fill="none" stroke="var(--blue)" strokeWidth="2" points={history.map((x,i)=>[i/(history.length-1)*320,58-(x.value-lo)/(hi-lo||1)*52].join(",")).join(" ")}/></svg>:<small>{status==="loading"?"Pobieranie historii…":status==="empty"?"Brak pozycji":<button onClick={()=>reload(retry+1)}>Brak historii · Spróbuj ponownie</button>}</small>}</div>
 <div className="startPeriods">{[1,7,30,90,365].map((n,i)=><button key={n} aria-pressed={period===n} onClick={()=>setPeriod(n)}>{["1D","1T","1M","3M","1R"][i]}</button>)}</div></section>
 <div className="startMetrics">{metrics.map((m,i)=><button className="startCard startMetric" key={m.label} aria-label={"Wyjaśnienie: "+m.label} onClick={()=>{setInfo(i);sheet.current?.showModal()}}><small>{m.label} ⓘ</small><b className={m.tone}>{m.value}</b><small className={m.tone}>{m.note}{i===2?" · demo":""}</small></button>)}</div>
 <dialog ref={sheet}><h2>{metrics[info].label}</h2><p>{metrics[info].explain}</p><details><summary>Szczegóły</summary><p>{metrics[info].detail}</p></details><button className="primary" onClick={()=>sheet.current?.close()}>Rozumiem</button></dialog>
 <section className="startCard"><h2>Co warto zrobić teraz</h2><p>{!held.length?"Dodaj aktywo, aby rozpocząć analizę.":valid&&distribution!==null&&distribution<70?"Sprawdź, jak zmiana udziału największej pozycji wpłynie na rozkład kapitału.":"Porównaj obecny skład z innym wariantem alokacji."}</p><button className="primary" onClick={()=>go(held.length?"sim":"search")}>{held.length?"Sprawdź w symulatorze":"Dodaj transakcję"}</button></section>
 <section className="startCard"><h2>Twoje pozycje</h2>{rows.slice(0,3).map(x=><div className="startHolding" key={x.id}><Mark id={x.id}/><div><b>{x.id}</b><small>{catalog.find(a=>a.id===x.id)?.name||x.id}</small></div><div style={{textAlign:"right"}}><b>{quotes[x.id]?.price_usd?fmt(x.value)+" USD":"—"}</b><small>{valid?pct(x.value/total):"—"}</small></div></div>)}<button onClick={()=>go("positions")}>Zobacz portfel ›</button></section>
 <h2>Kluczowe wydarzenia</h2><small>Przykładowe wydarzenia · wpływ niezweryfikowany</small><Feed p={p} limit={2}/><button onClick={()=>go("events")}>Zobacz wszystkie ›</button>
 <small>Dane: notowania dostawców{stale?" · ostatnie dostępne":""}. {held.map(x=>quotes[x.id]?.observed_at).filter(Boolean).sort()[0]?new Date(held.map(x=>quotes[x.id]?.observed_at).filter(Boolean).sort()[0]!).toLocaleTimeString("pl-PL",{hour:"2-digit",minute:"2-digit"}):"Brak czasu aktualizacji"}. To nie jest porada inwestycyjna.</small>
 </div>;
}
function Overview({
  p,
  analysis = false,
}: {
  p: Position;
  analysis?: boolean;
}) {
  const { r, weights } = model(p);
  const {formatted,complete,stale,held} = useMarketValuation(p);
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
          <h2>Clarity Diversification Score</h2>
          <div>
            {data.score === null ? "—" : <Dial value={data.score} />}
            <span>
              <span className="facts">
                <span>Efektywne pozycje · {r.effective.toFixed(2)}</span>
                <span>
                  Największa waga · {Math.round(Math.max(...p.w) * 100)}%
                </span>
                <span>Pokrycie · {pct(data.coverage)}</span>
              </span>
            </span>
          </div>
        </article>
      ) : (
        <>
          <div className="total">
            Wartość aktywów
            <strong>{formatted}</strong>
            <small>{!held.length ? "Brak pozycji" : !complete ? "Brak pełnych notowań" : stale ? "Ostatnie dostępne notowania" : "Notowania dostawców · USD"}</small>
          </div>
          <small>Historia i struktura modelowa nie są jeszcze zweryfikowane.</small>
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
  const {quotes,complete,formatted,held} = useMarketValuation(p);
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
      <div className="holdingTotal"><small>Wartość aktywów · USD</small><h2>{formatted}</h2><small>{complete?"Notowania dostawców":"Oczekiwanie na komplet notowań"}</small></div>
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
            <small>Ekspozycja · {pct(exposure(p, e).share)}</small>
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
function NewsCover({url,category}:{url?:string;category:string}){
  const [failed,fail]=useState(false);
  useEffect(()=>fail(false),[url]);
  const safe=typeof url==="string"&&/^https:\/\/[a-zA-Z0-9._-]+\/[^\s]+$/.test(url);
  return safe&&!failed?<span className="visual wide"><img src={url} alt="Ilustracja ze źródła wiadomości" referrerPolicy="no-referrer" onError={()=>fail(true)} style={{width:"100%",height:"100%",objectFit:"cover"}}/></span>:<Artwork index={/crypto/i.test(category)?2:/earn|result/i.test(category)?1:3} wide/>;
}
function News({p,ai=false}:Props & {ai?:boolean;alerts?:boolean}) {
  const [items,setItems]=useState<(import("./Live").Item & {image_url?:string;ai_impact?:{title:string;summary:string;importance:number;direction:string;rationale?:string}})[]>([]);
  const [error,setError]=useState("");
  const [selected,select]=useState<string>("");
  const [draft,setDraft]=useState("");
  const [answer,setAnswer]=useState("");
  const [busy,setBusy]=useState(false);
  const [chatOpen,setChatOpen]=useState(false);
  const [lastQuestion,setLastQuestion]=useState("");
  useEffect(()=>{if(!chatOpen)return;const close=(e:KeyboardEvent)=>{if(e.key==="Escape")setChatOpen(false)};window.addEventListener("keydown",close);return()=>window.removeEventListener("keydown",close)},[chatOpen]);
  useEffect(()=>{
    let alive=true;
    async function load(){try{const r=await api("live/news");if(alive){setItems(Array.isArray(r.items)?r.items.map((x:import("./Live").Item)=>({...x,symbols:x.symbols??[],scenarios:x.scenarios??[]})):[]);setError("")}}catch{if(alive)setError("Oczekiwanie na połączenie z serwerem wiadomości.")}}
    if(!ai){void load();const timer=window.setInterval(load,60000);return()=>{alive=false;window.clearInterval(timer)}}
    return()=>{alive=false};
  },[ai]);
  const ranked=items.filter(x=>x.ai_impact && x.ai_impact.importance>=25).sort((a,b)=>(b.ai_impact?.importance??-1)-(a.ai_impact?.importance??-1));
  const week=ranked.filter(x=>Date.now()-Date.parse(x.published)<=7*86400000);
  const visible=week.slice(0,12);
  const event=visible.find(x=>x.id===selected);
  async function ask(){if(!draft.trim()||busy)return;setLastQuestion(draft.trim());setBusy(true);setAnswer("");try{const book=await api("live/portfolio");const r=await api("live/chat",{question:draft.trim(),revision:book.revision,...(event?{event_id:event.id}:{})});setAnswer(r.answer??"Model nie zwrócił odpowiedzi.")}catch(e){setAnswer(e instanceof Error?e.message:"Brak połączenia z AI")}finally{setBusy(false)}}
  if(event && !ai)return <div className="focus">
    <button className="card full" onClick={()=>select("")}>‹ Wszystkie wydarzenia</button>
    <div className="eventCover">
      <NewsCover url={event.image_url} category={event.category}/>
      <small>{event.source} · {new Date(event.published).toLocaleString("pl-PL")}</small>
      <h1>{event.ai_impact?.title??event.title}</h1>
    </div>
    <p>{event.ai_impact?.summary??"Oczekiwanie na ocenę AI."}</p>
    <div className="eventStats"><span>Powiązane instrumenty<b>{event.symbols.length}</b></span><span>Ekspozycja<b>{pct(event.exposure??NaN)}</b></span><span>Istotność AI<b>{event.ai_impact?.importance??"—"}/100</b></span></div>
    <details><summary>Jak wyliczono wpływ?</summary><p>Ekspozycja wynika z rozpoznanych powiązań kapitałowych. Istotność AI jest oceną jakościową, nie prognozą ceny.</p><p>{event.ai_impact?.rationale??"Brak uzasadnienia AI."}</p></details>
    <h2>Kierunek wpływu</h2><p>{({positive:"Korzystny",negative:"Niekorzystny",mixed:"Mieszany",uncertain:"Nieustalony"} as Record<string,string>)[event.ai_impact?.direction??"uncertain"]??"Nieustalony"}</p>
    <h2>Historyczne reakcje</h2>
    <Action name="Sprawdź zweryfikowane analogie" run={async()=>{const r:import("./Live").Detail=await api("live/explain",{uid:event.id,mode:"context"});const rows=Object.entries(r.context?.historical_data??{}).flatMap(([asset,h])=>Object.entries(h).filter(([,v])=>v.median!=null&&v.count>0).map(([days,v])=><p key={asset+days}>{asset} · {days} sesji · mediana {pct(v.median!)} · {v.count} obserwacji · względem {v.benchmark}</p>));return rows.length?rows:"Brak zweryfikowanych analogii dla tego kontekstu."}}/>
    <h2>Scenariusze jakościowe dla portfela</h2><Fork scenarios={event.scenarios}/>
    <button className="primary" onClick={()=>{pendingQuestion="Omów wiadomość: "+event.title+" — "+(event.ai_impact?.summary??"");go("ai")}}>Omów wydarzenie w Clarity AI</button>
    
  </div>;
  return <div className="focus">
    {!ai&&<><section style={{position:"relative",overflow:"hidden",padding:"22px 18px",borderRadius:16,border:"1px solid #244357",background:"radial-gradient(ellipse at 95% 0%, #174d70 0%, transparent 65%), linear-gradient(135deg,#102b40,#091c2a)",marginBottom:14}}>
      <svg aria-hidden="true" viewBox="0 0 120 90" style={{position:"absolute",right:0,top:0,width:120,height:90,opacity:.32}}><g fill="none" stroke="#75c5fa" strokeWidth="1"><circle cx="100" cy="12" r="30"/><circle cx="100" cy="12" r="49"/><circle cx="100" cy="12" r="68"/><path d="M25 67 L45 53 L60 59 L79 31 L99 38 L119 14"/></g></svg>
      <small style={{color:"#a0c9e6",letterSpacing:".08em",fontSize:10,fontWeight:600}}>CLARITY · MARKET INTELLIGENCE</small>
      <h2 style={{position:"relative",fontSize:23,lineHeight:1.2,letterSpacing:"-.025em",margin:"10px 0 6px",maxWidth:250}}>Wydarzenia, które mają znaczenie</h2>
      <p style={{fontSize:12,color:"#a6bfce",margin:0}}>W kontekście Twojego portfela</p>
    </section>{error&&<p role="status">{error}</p>}{!visible.length&&!error&&<div style={{textAlign:"center",padding:"30px 12px",color:"#9bb4c5"}}><svg width="48" height="48" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="20" fill="#102b3d" stroke="#294c62"/><path d="M10 24h8l4-9 5 17 4-8h7" fill="none" stroke="#75b9e6" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"/></svg><p style={{fontSize:13,margin:"10px 0 0"}}>Spokojny rynek informacji</p><small style={{fontSize:11}}>Brak zakwalifikowanych wydarzeń</small></div>}
    {visible.map(x=><button key={x.id} onClick={()=>select(x.id)} style={{display:"grid",gridTemplateColumns:"68px minmax(0,1fr) 66px",alignItems:"center",gap:12,width:"100%",padding:"14px 0",textAlign:"left",background:"transparent",border:0,borderBottom:"1px solid #203443",borderRadius:0}}>
      <span style={{width:68,height:68,overflow:"hidden",borderRadius:10,display:"block",position:"relative"}}><NewsCover url={x.image_url} category={x.category}/></span>
      <span style={{minWidth:0,display:"grid",gap:6}}><b style={{fontSize:14,lineHeight:1.35,display:"-webkit-box",WebkitLineClamp:2,WebkitBoxOrient:"vertical",overflow:"hidden"}}>{x.ai_impact?.title??x.title}</b>
      <small style={{opacity:.75}}>{x.source} · {new Date(x.published).toLocaleString("pl-PL",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"})}</small>
      <small>{x.ai_impact?({positive:"Korzystny",negative:"Niekorzystny",mixed:"Mieszany",uncertain:"Nieustalony"} as Record<string,string>)[x.ai_impact.direction]:"Oczekuje na ocenę"}</small></span>
      <span style={{display:"grid",justifyItems:"center",gap:3,minWidth:66}}><svg width="64" height="40" viewBox="0 0 64 40" role="img" aria-label={"Istotność "+(x.ai_impact?.importance??0)+" na 100"}><path d="M6 32 A26 26 0 0 1 58 32" fill="none" stroke="#263d4c" strokeWidth="4" strokeLinecap="round" pathLength="100"/><path d="M6 32 A26 26 0 0 1 58 32" fill="none" stroke={(x.ai_impact?.importance??0)>=80?"#e59b67":(x.ai_impact?.importance??0)>=60?"#e3bf73":"#77b6da"} strokeWidth="4" strokeLinecap="round" pathLength="100" strokeDasharray={String(x.ai_impact?.importance??0)+" 100"}/><text x="32" y="28" textAnchor="middle" fill="#e1edf5" fontSize="16" fontWeight="600">{x.ai_impact?.importance??"—"}</text><text x="32" y="39" textAnchor="middle" fill="#8ca7b9" fontSize="8">/100</text></svg><small style={{fontSize:10,color:"#b9cedb"}}>{(x.ai_impact?.importance??0)>=80?"Krytyczny":(x.ai_impact?.importance??0)>=60?"Wysoki":(x.ai_impact?.importance??0)>=40?"Umiarkowany":"Niski"}</small></span>
    </button>)} </>}
    {!ai&&<button className="primary" aria-label="Otwórz Clarity AI" aria-expanded={chatOpen} onClick={()=>setChatOpen(true)} style={{position:"fixed",right:16,bottom:"calc(86px + env(safe-area-inset-bottom))",width:48,height:48,borderRadius:24,zIndex:30,padding:0,fontSize:23,boxShadow:"0 4px 20px #0005"}}>✦</button>}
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
  const [threads, updateThreads] = useState<Threads>({ active: [], past: [] });
  const [trial, remember] = useState<Trial>();

  const [page, route] = useState(location.hash.slice(1) || "home");
  const [error, warn] = useState("");
  const [book, setBook] = useState(selectedBook);
  const [trades, update] = useState<Trade[] | null>(() => {
    try {
      const saved = read(book);
      if (!location.hostname.endsWith(".vercel.app") || saved.length || localStorage.getItem(bookKey(book)) !== null) return saved;
      return [
        {id:"NVDA",kind:"trade",quantity:100,price:130,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"},
        {id:"AAPL",kind:"trade",quantity:40,price:222.5,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"},
        {id:"BTC",kind:"trade",quantity:0.1,price:95000,currency:"USD",fx:4,at:"2026-01-02T12:00:00.000Z"}
      ];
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
    risk: ["Ryzyko", <><Atlas w={p.w} initial={4}/><Shortcut title="Test odporności portfela" note="Scenariusze stresowe" open={()=>go("stress")}/></>],
    correlations: ["Korelacje", <><Atlas w={p.w} initial={5}/><Shortcut title="Pełna analiza" note="Modele ryzyka, skład i dane historyczne" open={()=>go("metrics")}/></>],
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
    impact: ["Wpływ na portfel", <News p={p} />],
    notifications: [
      "Powiadomienia",
      <>
        {inbox.view}
        <News p={p} alerts />
      </>,
    ],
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
      {page !== "ai" && (
        <div className="demo">
          Demo · ceny syntetyczne{" "}
          <button onClick={() => go("live")}>Portfel prywatny ›</button>
        </div>
      )}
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
