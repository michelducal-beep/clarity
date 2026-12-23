import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { api } from "./services";
import type { Catalyst, Holding } from "./ImpactForward";

type Direction = "positive" | "neutral" | "negative";
const directions = {positive:"Korzystny",neutral:"Bazowy",negative:"Niekorzystny"};
type Scenario = {id:Direction;trigger:string;mechanism:string};
type Quantiles = {p10:number;p50:number;p90:number};
type Distribution = {percentiles:Quantiles;usd_changes:Quantiles;loss_fraction:number};
type Simulation = {
  status:string;reason?:string;scenario_level:string;horizons:number;paths:number;observations:number;
  as_of:string;receipt:string;assumption_note:string;shocks:Record<string,number>;
  baseline:Distribution;conditional:Distribution;paired_difference:Distribution;
  histogram:{edges:number[];baseline:number[];conditional:number[]};
  asset_returns:Record<string,{baseline:Quantiles;conditional:Quantiles}>;
  sources:Record<string,{source:string;symbol:string;retrieved:string}>;
};
type Observation = {event:string;published?:string;start:string;end:string;excess:number;source:string};
type History = {
  count:number;median?:number|null;benchmark:string;horizon:number;observations?:Observation[];
};
type Evidence = {
  event:Catalyst;snapshot_id:string|null;demo:boolean;valuation_missing:string[];
  scenarios:Scenario[];
  historical_data:Record<string,Record<string,History>>;
  observed_reactions:(History&{asset:string})[];
  simulation:{reason:string;horizons:number[];eligible_assets:string[]};
};

const returns = (value:number) => value.toLocaleString("pl-PL",{
  style:"percent",minimumFractionDigits:2,maximumFractionDigits:2,signDisplay:"exceptZero",
});
const percent = (value:number) => value.toLocaleString("pl-PL",{style:"percent",maximumFractionDigits:1});
const money = (value:number) => value.toLocaleString("pl-PL",{style:"currency",currency:"USD",signDisplay:"exceptZero"});
const outcome = (value:number) => value>0?"positive":value<0?"negative":"neutral";
const viewDate = (value:string) => value.slice(0,10).split("-").reverse().join(".");
const range = (q:Quantiles) => `${returns(q.p10)} do ${returns(q.p90)}`;
const scenarioFailure:Record<string,string> = {
  incomplete_valuation:"Brak pełnej bieżącej wyceny pozycji portfela.",
  missing_stale_or_unaligned_adjusted_usd_history:"Brak aktualnych, wspólnych szeregów cen w USD dla wszystkich instrumentów portfela.",
  history_provider_unavailable:"Dostawca nie zwrócił aktualnej historii cen potrzebnej do symulacji.",
  simulation_invalid:"Silnik odrzucił zbiór danych lub parametry tej symulacji.",
};

function SignedBar({value,extent}:{value:number;extent:number}) {
  const width=Math.abs(value)/(extent || 1)*50;
  return <div className="impact-signed" aria-hidden="true"><span data-direction={outcome(value)}
    style={{width:`${width}%`,left:`${value<0?50-width:50}%`}}/></div>;
}

function Histogram({result}:{result:Simulation}) {
  const {edges,baseline,conditional}=result.histogram;
  const max=Math.max(...baseline,...conditional,1);
  const labels=[edges[0],edges[Math.floor(edges.length/2)],edges.at(-1)!];
  return <figure className="impact-histogram">
    <figcaption>Rozkład końcowej stopy zwrotu portfela</figcaption>
    <div className="impact-plot" role="img" aria-label="Histogram częstości w tych samych przedziałach dla symulacji bez szoku i z szokiem. Dokładne wartości są dostępne w tabeli.">
      {baseline.map((qty,index)=><div key={index} className="impact-bin"
        title={`${returns(edges[index])} do ${returns(edges[index+1])} · bez szoku ${qty}, z szokiem ${conditional[index]}`}>
        <i style={{height:`${qty/max*100}%`}}/><i style={{height:`${conditional[index]/max*100}%`}}/>
      </div>)}
    </div>
    <div className="impact-axis">{labels.map((value,index)=><span key={index}>{returns(value)}</span>)}</div>
    <div className="impact-legend"><span>Bez szoku</span><span>Z szokiem</span></div>
    <details className="impact-distribution-data"><summary>Dane histogramu</summary>
      <table><thead><tr><th>Przedział zwrotu</th><th>Bez szoku</th><th>Z szokiem</th></tr></thead>
      <tbody>{baseline.map((qty,i)=><tr key={i}><th>{returns(edges[i])} do {returns(edges[i+1])}</th>
        <td>{qty}</td><td>{conditional[i]}</td></tr>)}</tbody></table>
    </details>
  </figure>;
}

function SimulationResults({result,holdings}:{result:Simulation;holdings:Holding[]}) {
  const delta=result.paired_difference;
  const keys=Object.keys(result.shocks);
  const extent=Math.max(...keys.flatMap(key=>[
    Math.abs(result.asset_returns[key].baseline.p50),Math.abs(result.asset_returns[key].conditional.p50),
  ]));
  const comparisons=[
    {label:"Bez szoku",row:result.baseline},
    {label:"Z szokiem",row:result.conditional},
    {label:"Dodatkowy wpływ zdarzenia",row:delta},
  ];
  return <div className="impact-run-results">
    <div className="impact-run-head">
      <div><small>Dodatkowy wpływ na portfel · mediana</small>
        <strong data-direction={outcome(delta.percentiles.p50)}>{returns(delta.percentiles.p50)} <span>{money(delta.usd_changes.p50)}</span></strong></div>
      <div><small>Dowody</small><b>Poziom B · scenariusz hipotetyczny</b></div>
    </div>
    <Histogram result={result}/>
    <div className="impact-result-grid">
      {comparisons.map(({label,row},i)=><div key={label}>
        <b>{label}</b><strong>{returns(row.percentiles.p50)}</strong>
        <small>P10–P90 · {range(row.percentiles)}</small>
        <small>{i<2?`Prawdopodobieństwo straty w modelu · ${percent(row.loss_fraction)}`:
          `P10–P90 w USD · ${money(row.usd_changes.p10)} do ${money(row.usd_changes.p90)}`}</small>
      </div>)}
    </div>
    <h5>Stopy zwrotu pozycji objętych szokiem</h5>
    {keys.map(key=>{
      const {baseline,conditional}=result.asset_returns[key];
      return <div className="impact-asset-return" key={key}>
        <b>{holdings.find(asset=>asset.asset_id===key)?.ticker??key}</b>
        <div><span>Bez szoku · {returns(baseline.p50)}</span><SignedBar value={baseline.p50} extent={extent}/></div>
        <div><span>Z szokiem · {returns(conditional.p50)}</span><SignedBar value={conditional.p50} extent={extent}/></div>
        <small>P10–P90 z szokiem · {range(conditional)}</small>
      </div>;
    })}
    <details className="impact-method">
      <summary>Założenia i dane symulacji</summary>
      <p>{result.assumption_note}</p>
      <p>Szoki początkowe · {keys.map(key=>(holdings.find(a=>a.asset_id===key)?.ticker??key)+" "+returns(result.shocks[key])).join(", ")}</p>
      <p>{result.horizons} sesji · {result.paths.toLocaleString("pl-PL")} ścieżek · {result.observations} wspólnych obserwacji do {viewDate(result.as_of)}. Oba warianty używają tych samych bloków zwrotów. Wpływ przyrostowy liczony jest na parach ścieżek. Brak zmian składu, opłat i podatków.</p>
      <p>P10 i P90 wyznaczają zakres środkowych 80% ścieżek modelu przy podanych założeniach. Wynik może wykraczać poza ten zakres.</p>
      <ul>{Object.entries(result.sources).map(([key,row])=><li key={key}>{row.symbol} · {row.source} · pobrano {viewDate(row.retrieved)}</li>)}</ul>
      <small>Identyfikator obliczenia · <code>{result.receipt.slice(0,12)}</code></small>
    </details>
  </div>;
}

function ScenarioPanel({data,scope}:{data:Evidence;scope:string}) {
  const [selected,setSelected]=useState<Direction>("neutral");
  const [shocks,setShocks]=useState<Record<string,string>>({});
  const [note,setNote]=useState("");
  const [horizon,setHorizon]=useState(5);
  const [runs,setRuns]=useState<Partial<Record<Direction,Simulation>>>({});
  const [pending,setPending]=useState(false);
  const [error,setError]=useState("");
  const holdings=data.event.holdings;
  const eligible=holdings.filter(asset=>data.simulation.eligible_assets.includes(asset.asset_id));
  const active=data.scenarios.find(s=>s.id===selected);
  const result=runs[selected];
  const clear=()=>{setShocks({});setNote("");setError("");};
  async function simulate(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const explicit=Object.fromEntries(Object.entries(shocks).filter(([,n])=>n.trim()!=="")
      .map(([key,n])=>[key,Number(n)/100]));
    if (!Object.keys(explicit).length||note.trim().length<15) {
      setError("Podaj co najmniej jeden szok oraz uzasadnienie (minimum 15 znaków).");
      return;
    }
    setPending(true);
    setError("");
    setRuns(old=>({...old,[selected]:undefined}));
    try {
      const response:Simulation=await api("live/dashboard-news-scenario",{
        visible_positions:JSON.parse(scope),event_id:data.event.id,revision:data.event.revision,
        forward_event:true,expected_snapshot_id:data.snapshot_id,shocks:explicit,assumption_note:note.trim(),horizon,
      });
      if(response.status==="hypothetical_conditional")setRuns(old=>({...old,[selected]:response}));
      else setError(scenarioFailure[response.reason??""]??"Dane są niewystarczające do wykonania symulacji.");
    } catch (failure) {
      const message=failure instanceof Error?failure.message:"";
      setError(message==="Konflikt z istniejącymi danymi."
        ?"Wycena lub wersja wydarzenia uległa zmianie. Odśwież analizę przed kolejną symulacją."
        :message||"Nie udało się uruchomić symulacji.");
    } finally {setPending(false);}
  }
  return <>
    <section className="impact-analysis-section">
      <h4>Scenariusze inwestycyjne</h4>
      <p>{data.event.event_status==="implementation_scheduled"
        ?"Decyzja jest znana. Otwarte pozostają tempo i siła jej wpływu na warunki finansowania."
        :"Scenariusze opisują możliwe mechanizmy. Brak zweryfikowanego konsensusu liczbowego i prawdopodobieństw wariantów."}</p>
      <div className="impact-scenarios">
        {data.scenarios.map(s=>{
          const run=runs[s.id];
          return <div className="impact-scenario" data-direction={s.id} key={s.id}>
            <small>{directions[s.id]}</small><b>{s.trigger}</b><p>{s.mechanism}</p>
            {run&&<span>Wpływ na portfel · <b>{returns(run.paired_difference.percentiles.p50)}</b> · {run.horizons} sesji · poziom B</span>}
          </div>;
        })}
      </div>
    </section>
    <section className="impact-analysis-section">
      <h4>Symulacja Monte Carlo</h4>
      <p>{data.simulation.reason==="no_linked_holdings"?"Brak zidentyfikowanych pozycji w portfelu dla tego wydarzenia."
        :"Brak zatwierdzonej kalibracji zdarzenia. Wynik liczbowy jest dostępny dla jawnie zadanych założeń."}</p>
      {data.demo?<p>Symulacja kwotowa wymaga rzeczywistego portfela.</p>:
        !!data.valuation_missing.length?<p>Brak pełnej wyceny portfela.</p>:
        data.snapshot_id&&!!eligible.length&&<form onSubmit={simulate} className="impact-stress">
          <div className="impact-input-pair"><label>Wariant<select value={selected} disabled={pending}
            onChange={event=>{setSelected(event.target.value as Direction);clear();}}>
            {data.scenarios.map(s=><option key={s.id} value={s.id}>{directions[s.id]}</option>)}
          </select></label>
          <label>Horyzont<select value={horizon} disabled={pending}
            onChange={event=>setHorizon(Number(event.target.value))}>
            {data.simulation.horizons.map(days=><option key={days} value={days}>{days} {days===1?"sesja":"sesji"}</option>)}
          </select></label></div>
          {active&&<small>{active.trigger}</small>}
          <fieldset disabled={pending}><legend>Jednorazowy szok ceny (%)</legend>
            <div className="impact-shock-grid">{eligible.map(asset=><label key={asset.asset_id}>
              {asset.ticker}<input type="number" step="any" min="-99.999999" max="100" value={shocks[asset.asset_id]??""}
                onChange={e=>setShocks({...shocks,[asset.asset_id]:e.target.value})}/>
            </label>)}</div>
          </fieldset>
          <label>Uzasadnienie założenia<textarea disabled={pending} minLength={15} maxLength={500}
            value={note} onChange={event=>setNote(event.target.value)} required rows={2}/></label>
          <p>Instrumenty bez zadanego szoku nadal uczestniczą w modelu rynkowym. Wagi dotyczą zainwestowanej części portfela.</p>
          <button type="submit" className="soft" disabled={pending}>{pending?"Obliczanie ścieżek…":"Oblicz scenariusz"}</button>
          {pending&&<span role="status">Przygotowywanie danych i porównanie ścieżek.</span>}
          {error&&<p role="alert">{error}</p>}
        </form>}
      {result&&<SimulationResults result={result} holdings={holdings}/>}
    </section>
  </>;
}

function HistoricalPanel({data}:{data:Evidence}) {
  const verified=Object.entries(data.historical_data).flatMap(([asset,horizons])=>
    Object.values(horizons).filter(row=>!!row.observations?.length).map(row=>({...row,asset,kind:"Archiwum badań · obserwacja"})));
  const monitored=data.observed_reactions.filter(row=>!!row.observations?.length)
    .map(row=>({...row,kind:"Monitoring cen · bez weryfikacji przyczynowej"}));
  const groups=[...verified,...monitored];
  return <section className="impact-analysis-section">
    <h4>Historyczne reakcje rynku</h4>
    {!groups.length?<p>{data.event.holdings.length
      ?"Brak zamkniętych, porównywalnych obserwacji z potwierdzonymi danymi cenowymi dla tych pozycji i kategorii zdarzenia."
      :"Porównanie historyczne wymaga zidentyfikowanego instrumentu i porównywalnego benchmarku."}</p>:
      <><p>Zaobserwowany wynik względem benchmarku. Porównanie według kategorii zdarzenia. Na ceny mogły wpływać również inne informacje.</p>
        {groups.map((row,index)=>{
          const extent=Math.max(...row.observations!.map(observation=>Math.abs(observation.excess)));
          return <details className="impact-method" key={`${row.kind}-${row.asset}-${row.horizon}-${row.benchmark}-${index}`}>
            <summary>{data.event.holdings.find(h=>h.asset_id===row.asset)?.ticker??row.asset} · {row.horizon} sesji · {row.count} obs. · {row.benchmark}</summary>
            <p>{row.kind}{row.median!=null?` · mediana ${returns(row.median)}`:" · próba zbyt mała do raportowania mediany"}</p>
            {row.observations!.map(r=><div className="impact-history-bar" key={`${r.event}-${r.start}`}>
              <span>{viewDate(r.published??r.start)}</span><SignedBar value={r.excess} extent={extent}/><b>{returns(r.excess)}</b>
              <small>{r.source} · okno {viewDate(r.start)}–{viewDate(r.end)}</small>
            </div>)}
          </details>;
        })}
      </>}
  </section>;
}

function PortfolioExposure({data}:{data:Evidence}) {
  const {event,demo}=data;
  const {impact,holdings}=event;
  const global=impact.significance_score;
  const personal=impact.portfolio_score;
  const sectorOnly=event.documented_capital==null&&event.sector_capital!=null;
  const noScore=impact.portfolio_score_reason==="valuation_unavailable"?"Niepełna wycena":
    impact.portfolio_score_reason==="no_portfolio"?"Brak pozycji":
    personal==null&&holdings.length?"Powiązanie sektorowe":"Brak udokumentowanego powiązania";
  const scores=[
    {label:"Znaczenie globalne",value:global,missing:"Za mało danych"},
    {label:demo?"Znaczenie dla portfela demo":"Znaczenie dla portfela",value:personal,missing:noScore},
    {label:sectorOnly?"Kapitał · wrażliwość sektorowa":"Kapitał · udokumentowane powiązania",
      value:sectorOnly?100*event.sector_capital!:event.documented_capital==null?null:100*event.documented_capital,
      missing:"Udział nieustalony",capital:true},
  ];
  return <section className="impact-analysis-section">
    <h4>Ekspozycja portfela</h4>
    <div className="impact-exposure-stats">
      {scores.map(({label,value,missing,capital})=><div key={label} data-tier={value==null?"unknown":Math.ceil(value/20)}>
        <small>{label}</small>
        {value==null?<b>{missing}</b>:<strong className={capital?"impact-capital-value":undefined}>
          {capital?percent(value/100):<>{value}<small>/100</small></>}</strong>}
      </div>)}
    </div>
    {!sectorOnly&&event.sector_capital!=null&&<p><b>{percent(event.sector_capital)}</b> kapitału w pozycjach z jakościową wrażliwością sektorową.</p>}
    {holdings.map(asset=><div className="impact-holding" key={asset.asset_id}>
      <div><b>{asset.ticker}</b><span>{asset.basis==="sector_hypothesis"?"Pośrednie · sektor":
        asset.relationship==="direct"?"Bezpośrednie":"Udokumentowane pośrednie"}</span></div>
      <div>{asset.weight==null?"Waga nieustalona":<><b>{percent(asset.weight)}</b>
        <div className="impact-weight" aria-hidden="true"><i style={{width:`${asset.weight*100}%`}}/></div></>}</div>
      <small>{asset.reason}</small>
    </div>)}
    <details className="impact-method">
      <summary>Metoda oceny i siła dowodów</summary>
      <p>Znaczenie globalne wynika z reguł oceny rodzaju i udokumentowania zdarzenia. Wskaźnik przyjmuje poziomy 25, 50, 75 lub 100. Ocena portfelowa uwzględnia wagi pozycji i siłę udokumentowanych powiązań.</p>
      {impact.transmission_weighted_share!=null&&<p>Udział ważony siłą powiązań · {percent(impact.transmission_weighted_share)}.</p>}
      <p>Udziały odnoszą się do wycenionych instrumentów. Ekspozycje udokumentowane i sektorowe obejmują rozłączne pozycje. Ich udział mierzy kapitał zainwestowany w pozycje. Stopy zwrotu i prawdopodobieństwa pochodzą z odrębnych obliczeń.</p>
      <p>{event.event_status==="confirmed"||event.event_status==="implementation_scheduled"
        ?"Termin potwierdzony w źródle. Siła reakcji rynku pozostaje nieustalona."
        :"Termin ma charakter wstępny lub pochodzi z kalendarza dostawcy. Potwierdzenie źródłowe jest niepełne."}</p>
    </details>
  </section>;
}

export function ImpactAnalysis({item,scope,demo}:{item:Catalyst;scope:string;demo:boolean}) {
  const [attempt,setAttempt]=useState(0);
  const [data,setData]=useState<Evidence>();
  const [error,setError]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(30000)]);
    api("live/dashboard-news",{visible_positions:demo?{}:JSON.parse(scope),demo,include_forward:true,
      event_id:item.id,event_revision:item.revision},signal)
      .then(result=>{if(!controller.signal.aborted)setData(result);})
      .catch(()=>{if(!controller.signal.aborted)setError(true);});
    return ()=>controller.abort();
  },[item.id,item.revision,scope,demo,attempt]);
  function reload() {
    setData(undefined);
    setError(false);
    setAttempt(n=>n+1);
  }
  if(error)return <section className="impact-analysis-section">
    <p role="status">Analiza jest niedostępna. Jeśli termin lub wersja wydarzenia się zmieniły, odśwież widok.</p>
    <button className="soft" type="button" onClick={reload}>Ponów pobieranie</button>
  </section>;
  if(!data)return <p role="status">Pobieranie scenariuszy i reakcji historycznych…</p>;
  return <>
    <PortfolioExposure data={data}/>
    <ScenarioPanel data={data} scope={scope}/>
    <HistoricalPanel data={data}/>
    <button className="soft impact-refresh" type="button" onClick={reload}>Odśwież analizę i wycenę</button>
  </>;
}
