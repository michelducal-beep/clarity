import { useState } from "react";
import { ImpactAnalysis } from "./ImpactAnalysis";
import "./impact-forward.css";

export type Holding = {
  asset_id:string; ticker:string; reason:string; weight?:number|null; basis:string; relationship:string;
};
type ImpactScore = {
  significance_score?:number|null;
  portfolio_score?:number|null;
  transmission_weighted_share?:number|null;
  portfolio_score_reason?:string;
  confidence?:string;
  significance_reason?:string;
};
export type Catalyst = {
  id:string;
  revision:string;
  title:string;
  original_title:string;
  source:string;
  source_url?:string|null;
  category:"inflation"|"growth"|"employment"|"rates"|"earnings";
  scheduled_at?:string|null;
  scheduled_date?:string|null;
  scheduled_end_date?:string|null;
  event_status:string;
  image_url?:string|null;
  image_source?:string|null;
  impact:ImpactScore;
  rationale:string;
  watch:string;
  sectors?:string|null;
  holdings:Holding[];
  documented_capital?:number|null;
  sector_capital?:number|null;
  evidence_confidence?:string;
};
export type ForwardResult = {
  items:Catalyst[];
  undated?:{id:string;title:string;original_title:string;source:string;source_url?:string|null}[];
  days:number;
  sources:{source:string;status:string;http_status?:number|null}[];
};

const categoryNames = {
  rates:"Polityka pieniężna", inflation:"Inflacja", growth:"Wzrost gospodarczy",
  employment:"Rynek pracy", earnings:"Wyniki spółki",
};
const statusNames:Record<string,string> = {
  confirmed:"Potwierdzony termin",
  implementation_scheduled:"Zaplanowane wejście w życie",
  tentative:"Termin wstępny",
  vendor_schedule_unconfirmed:"Termin według dostawcy",
};
const scoreLabel = (score:number) => score<=20?"Bardzo niskie":
  score<=40?"Niskie":score<=60?"Umiarkowane":score<=80?"Wysokie":"Bardzo wysokie";
const scoreTier = (score:number|null|undefined) => score==null?"unknown":Math.ceil(score/20);
const dateOnly = (value:string) => new Date(value+"T12:00:00Z").toLocaleDateString("pl-PL",{
  day:"numeric",month:"long",year:"numeric",timeZone:"UTC",
});
const dateText = (item:Catalyst) => {
  if(item.scheduled_at)return new Date(item.scheduled_at).toLocaleString("pl-PL",{
    day:"numeric",month:"long",year:"numeric",hour:"2-digit",minute:"2-digit",
  });
  if(!item.scheduled_date)return "Termin nieustalony";
  return item.scheduled_end_date&&item.scheduled_end_date!==item.scheduled_date
    ? dateOnly(item.scheduled_date)+" – "+dateOnly(item.scheduled_end_date)
    : dateOnly(item.scheduled_date);
};
export const percentage = (n:number) => n.toLocaleString("pl-PL",{style:"percent",maximumFractionDigits:1});

function CatalystImage({item}:{item:Catalyst}) {
  const [failed,setFailed]=useState(false);
  const url=item.image_url;
  const safe=url&&/^https:\/\/[a-z\d.-]+\/\S+$/i.test(url)&&!failed;
  return <div className="impact-art" data-category={item.category}>
    {safe?<img src={url} alt="" referrerPolicy="no-referrer" loading="lazy"
      onError={()=>setFailed(true)}/>:<span className="impact-art-mark" aria-hidden="true"/>}
  </div>;
}

function CatalystCard({item,scope,demo,onAsk}:{item:Catalyst;scope:string;demo:boolean;onAsk:(item:Catalyst)=>void}) {
  const [opened,setOpened]=useState(false);
  const score=item.impact.significance_score;
  const portfolio=item.impact.portfolio_score;
  const assets=item.holdings??[];
  return <details className="impact-catalyst" onToggle={event=>{if(event.currentTarget.open)setOpened(true);}}>
    <summary className="impact-summary">
      <CatalystImage key={item.image_url??item.id} item={item}/>
      <div className="impact-copy">
        <p className="impact-category">{categoryNames[item.category]}</p>
        <h3>{item.title}</h3>
        <div className="impact-timing"><time dateTime={item.scheduled_at??item.scheduled_date??undefined}>{dateText(item)}</time>
          <span>{statusNames[item.event_status]??"Status nieustalony"}</span></div>
        <p className="impact-rationale">{item.rationale}</p>
        <p className="impact-assets">{assets.length?<>
          {demo?"Portfel demo":"Powiązane pozycje"} · {assets.slice(0,4).map(x=>x.ticker).join(", ")}
          {assets.length>4&&" +"+(assets.length-4)}
          {item.documented_capital!=null&&" · "+percentage(item.documented_capital)+" zainwestowanego kapitału"}
          {item.sector_capital!=null&&<span> · wrażliwość sektorowa {percentage(item.sector_capital)}</span>}
        </>:<span>{item.impact.portfolio_score_reason==="no_portfolio"
          ?"Znaczenie rynkowe · pusty portfel":"Brak rozpoznanych powiązań portfelowych"}</span>}</p>
      </div>
      <div className="impact-score" data-tier={scoreTier(score)} aria-label="Znaczenie globalne">
        <small>Znaczenie globalne</small>
        {score==null?<span>Nieustalone</span>:<><strong>{score}<small>/100</small></strong><span>{scoreLabel(score)}</span></>}
        {portfolio!=null&&<small>Portfel · {portfolio}/100</small>}
      </div>
      <span className="impact-chevron" aria-hidden="true"/>
    </summary>
    <div className="impact-detail">
      <section className="impact-analysis-section"><h4>Co obserwować</h4><p>{item.watch}</p>
        {item.sectors&&<p>Potencjalnie wrażliwe obszary · {item.sectors}</p>}
        {!item.scheduled_at&&<p>Godzina nieustalona.</p>}
      </section>
      {opened&&<ImpactAnalysis key={scope+":"+item.revision} item={item} scope={scope} demo={demo}/>}
      <div className="impact-provenance">
        <p>{item.source} · {item.source_url&&/^https:\/\//.test(item.source_url)?<a href={item.source_url} target="_blank" rel="noopener noreferrer">{item.original_title}</a>:item.original_title}</p>
        {item.image_source&&<small>Źródło zdjęcia · {item.image_source}</small>}
        <button type="button" className="soft" onClick={()=>onAsk(item)}>Omów w Clarity AI</button>
      </div>
    </div>
  </details>;
}

export function ImpactForward({feed,error,scope,demo,onAsk}:{
  feed?:ForwardResult;error?:string;scope:string;demo:boolean;onAsk:(item:Catalyst)=>void;
}) {
  const unavailable=feed?.sources.filter(source=>source.status!=="success")??[];
  return <section className="impact-forward" aria-labelledby="impact-upcoming">
    <header className="impact-heading">
      <h2 id="impact-upcoming">Nadchodzące wydarzenia</h2>
      <p>Znaczenie rynkowe i ekspozycja portfela · {feed?.days??14} dni</p>
    </header>
    {feed?.items.map(item=><CatalystCard key={item.id} item={item} scope={scope} demo={demo} onAsk={onAsk}/>)}
    {!feed?.items.length&&<p className="impact-empty" role="status">{error||
      (feed?unavailable.length?"Brak terminów w dostępnych źródłach. Część harmonogramów jest niedostępna."
        :"Brak wydarzeń w dostępnych harmonogramach w tym oknie.":"Pobieranie harmonogramów…")}</p>}
    {!!feed?.undated?.length&&<details className="impact-coverage impact-announcements">
      <summary>Zapowiedzi bez terminu wejścia w życie</summary>
      <ul>{feed.undated.map(item=><li key={item.id}>
        {item.source_url&&/^https:\/\//.test(item.source_url)?<a href={item.source_url} target="_blank" rel="noopener noreferrer">{item.title}</a>:item.title}
        {" · "+item.source}
      </li>)}</ul>
    </details>}
    {!!unavailable.length&&<details className="impact-coverage"><summary>Ograniczenia źródeł</summary>
      <ul>{unavailable.map(source=><li key={source.source}>{source.source} · {source.http_status===403?"odmowa dostępu":
        source.status==="stale"?"harmonogram wymaga odświeżenia":"brak aktualnych danych"}</li>)}</ul>
    </details>}
  </section>;
}
