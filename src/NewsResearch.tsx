import {useState, type ReactNode} from "react";
import type {Item} from "./Live";

type Channel = {channel:string;condition:string;countercase:string;watch:string;horizon:string};
type LinkedAsset = {
  asset_id:string; ticker:string; name?:string; level:string; reason:string; weight:number|null;
  relationship:string; qualitative_level?:string; direction?:string; link_fraction?:number;
};
export type BrowserHeadline = Item & {
  revision?:string; held_symbols?:string[]; effective_publication?:string; assessment_status?:string;
  timeline?:"latest"|"developing"|"historical";
  capital?:{direct:number|null;via_funds:number|null;identified:number|null;incomplete_funds:string[]};
  impact_v2?:{portfolio_level:string;event_level:string;significance_score?:number|null;portfolio_score?:number|null;portfolio_score_reason?:string;rationale?:string;affected_assets?:LinkedAsset[];transmission?:Channel};
  image_url?:string;ai_impact?:{title:string;summary:string;importance:number;direction:string;rationale?:string};
  analysis_status?:string;relevance_status?:string;last_published?:string;possible_conflicting_events?:string[];
  article_count?:number;sources?:string[];lookthrough_exposure?:number|null;
  article_evidence?:{article_id:string;title:string;source:string;url?:string;content_status:string}[];
  semantic?:{claims:{article_id:string;quote:string;statement:string;kind:string;mechanism:string;direction:string}[];status:string}|null;
};
export type MarketFit = {
  status:string; observations:number; through:string;
  portfolio?: {beta:number;hc1_se:number;recent_60_beta:number;test_mae:number;mean_baseline_mae:number};
};
export type NewsProfile = {
  profile_id:string;status:string;capital_hhi:number|null;positions:{asset_id:string;ticker:string;weight:number|null}[];
};
const percent = (value?:number|null) => value == null ? "—" : value.toLocaleString("pl-PL",{style:"percent",maximumFractionDigits:2});
const stamp = (value:string) => new Date(value).toLocaleString("pl-PL",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
const tabs = [
  ["latest","24 godz."],["developing","Aktualizacje"],["historical","Archiwum"],["analyzed","Z analizą AI"]
] as const;
const level = (value:string) => ({"very_high":"Bardzo wysoka",high:"Wysoka",moderate:"Średnia",low:"Niska"}[value] ?? "Nieustalona");
export function timeline(item:BrowserHeadline){
  return item.timeline ?? (Date.now()-Date.parse(item.published)>86400000?"historical":"latest");
}

export function ResearchFeed({items,profile,open,cover}:{items:BrowserHeadline[];profile?:NewsProfile;open:(id:string)=>void;cover:(item:BrowserHeadline)=>ReactNode}){
  const [filter,setFilter]=useState<typeof tabs[number][0]>("latest");
  const [limit,setLimit]=useState(12);
  const matches=(key:typeof filter)=>items.filter(x=>key==="analyzed"?!!x.semantic:timeline(x)===key);
  const rows=matches(filter);
  const portfolio = profile?.positions ?? [];
  return <section className="researchFeed">
    <div className="researchIntro">
      <strong>Wiadomości z portfela</strong>
      {portfolio.length>0&&<details><summary>Pozycje · {portfolio.length}</summary>
        {portfolio.map(x=><div key={x.asset_id} className="researchLine"><b>{x.ticker || x.asset_id}</b>
          <meter min={0} max={1} value={x.weight??0} aria-label={x.ticker||x.asset_id} hidden={x.weight==null}/><span>{percent(x.weight)}</span></div>)}
        <small>Wagi według wyceny w USD, bez gotówki. {profile?.capital_hhi!=null?"Indeks koncentracji HHI "+profile.capital_hhi.toFixed(3).replace(".",","):"Brak pełnej wyceny."}</small>
      </details>}
    </div>
    <div className="newsFilters" role="group" aria-label="Zakres wiadomości">
      {tabs.map(([key,label])=><button key={key} aria-pressed={key===filter} onClick={()=>{setFilter(key);setLimit(12)}}>{label} <span>{matches(key).length}</span></button>)}
    </div>
    <small role="status">{filter==="latest"?"Pierwsze publikacje z ostatniej doby":filter==="developing"?"Zmiany treści z ostatniej doby":filter==="historical"?"Starsze publikacje z ostatnich 7 dni":"Hipotezy modelu z ostatnich 7 dni"} · {rows.length}</small>
    {rows.length===0&&<p>Brak dopasowanych wiadomości w tym zakresie.</p>}
    {rows.slice(0,limit).map(x=>{
      const assets=x.impact_v2?.affected_assets??[];
      return <button key={x.id} className="researchStory" onClick={()=>open(x.id)}>
        <span className="researchThumb">{cover(x)}</span>
        <span className="researchTitle">
          <small>{x.source} · {stamp(x.effective_publication??x.published)}</small>
          <strong>{x.title}</strong>
          <span>{assets.slice(0,3).map(a=>a.ticker).join(" · ")}{assets.length>3?" …":""}
            {x.possible_conflicting_events?.length?" · Rozbieżne źródła":x.assessment_status==="insufficient_evidence"?" · Oczekuje na ocenę":x.semantic?" · Hipoteza AI":""}</span>
        </span>
        <span className="researchWeight"><b>{percent(x.exposure)}</b><small>powiązane</small></span>
      </button>
    })}
    {limit<rows.length&&<button className="card full" onClick={()=>setLimit(limit+12)}>Pokaż więcej</button>}
    {rows.some(x=>x.capital?.via_funds||x.capital?.incomplete_funds.length)&&<small>Udział powiązanych pozycji obejmuje całą wagę ETF. W szczegółach znajdziesz udział wynikający ze znanego składu funduszu.</small>}
  </section>;
}

export function ResearchNote({item}:{item:BrowserHeadline}){
  const impact=item.impact_v2, channel=impact?.transmission, capital=item.capital;
  const assets=impact?.affected_assets??[];
  const conflict=!!item.possible_conflicting_events?.length||assets.some(a=>a.direction==="mixed");
  return <section className="researchNote">
    {item.effective_publication&&item.effective_publication!==item.published&&<small>Zmiana treści · {stamp(item.effective_publication)}</small>}
    {conflict&&<p role="status">Rozbieżne doniesienia lub hipotezy. Kierunek pozostaje niepewny.</p>}
    <div className="researchStats">
      <span>Waga pozycji<b>{percent(item.exposure)}</b></span>
      <span>Rozpoznany udział<b>{percent(capital?.identified)}</b></span>
      <span>Skala zdarzenia<b>{level(impact?.event_level??"")}</b></span>
    </div>
    <div className="researchLine"><strong>Bezpośrednio</strong><meter aria-label="Bezpośrednio" value={capital?.direct??0} hidden={capital?.direct==null}/><b>{percent(capital?.direct)}</b></div>
    <div className="researchLine"><strong>Przez ETF</strong><meter aria-label="Przez ETF" value={capital?.via_funds??0} hidden={capital?.via_funds==null}/><b>{percent(capital?.via_funds)}</b></div>
    {!!capital?.incomplete_funds.length&&<small>Niepełne dane o składzie · {capital.incomplete_funds.join(", ")}. Udział obejmuje tylko rozpoznane składniki.</small>}
    {assets.length>0&&<><h2>Powiązane aktywa</h2>{assets.map(a=><div className="assetEvidence" key={a.asset_id}>
      <strong>{a.ticker}</strong><span>{a.reason}<small>{a.relationship==="direct"?"Bezpośrednio":"Pośrednio"} · poziom {a.qualitative_level??"C"}</small></span><b>{percent(a.weight)}</b>
    </div>)}{(item.held_symbols?.length??0)>assets.length&&<small>Pokazano pierwsze {assets.length} powiązanych pozycji.</small>}</>}
    {channel&&<div className="transmissionNote">
      <small>Scenariusz warunkowy · {channel.horizon}</small>
      <h2>{channel.channel}</h2><p>{channel.condition}</p>
      <strong>Co może zmienić ocenę</strong><p>{channel.countercase}</p>
      <strong>Co obserwować</strong><p>{channel.watch}</p>
    </div>}
    <small>Kierunek zmiany ceny pozostaje nieustalony. Brak zweryfikowanego konsensusu do pomiaru zaskoczenia.</small>
  </section>;
}

export function Sensitivity({fit}:{fit?:MarketFit}){
  const model=fit?.portfolio;
  if(!model || !fit)return <p>Brak odpowiedniego zestawu wspólnych notowań w USD dla modelu SPY.</p>;
  const n=(v:number)=>v.toFixed(2).replace(".",",");
  return <section className="researchNote">
    <h3>Beta portfela względem SPY · {n(model.beta)}</h3>
    <p>Błąd standardowy HC1 {n(model.hc1_se)} · beta z ostatnich 60 obserwacji {n(model.recent_60_beta)}.</p>
    <small>EODHD · {fit.observations} zwrotów do {fit.through}. Obecne wagi i skorygowane ceny sprzed publikacji. Zależność historyczna nie wyznacza reakcji na wiadomość.</small>
    <p>Średni błąd bezwzględny na ostatnich 30 obserwacjach przy znanym zwrocie SPY wynosi {percent(model.test_mae)}. Dla średniej historycznej wynosi {percent(model.mean_baseline_mae)}.</p>
  </section>;
}
