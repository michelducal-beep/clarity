import {useEffect,useState,useRef} from "react";
import {api} from "./services.js";
import {visiblePositions,portfolio} from "./portfolio.js";
type Position=ReturnType<typeof portfolio>;
type Report={
  status:string; reason?:string; missing?:string[]; assets?:string[]; as_of?:string;
  observations?:number; annualization?:number; snapshot_id?:string;
  analysis_receipt?:{analysis_id?:string; snapshot_id?:string; validation_status?:string};
  sources?:Record<string,{source:string;last?:string}>;
  weights?:Record<string,number>;
  metrics?:{diversification_score?:number|null; volatility?:number|null; downside?:number|null;
    drawdown?:number|null; es?:number|null; var_95?:number|null; capital_hhi?:number|null;
    correlation?:(number|null)[][]; percentage_risk_contribution?:(number|null)[]};
};
export function useLiveRisk(p:Position,book:string,enabled:boolean) {
  const positions=JSON.stringify(visiblePositions(p));
  const scope=JSON.stringify([book,p.mode,positions]);
  const [state,set]=useState<{scope:string;report:Report}>({scope:"",report:{status:"loading"}});
  const recent=useRef<{scope:string;at:number;delay:number}|null>(null);
  useEffect(()=>{
    if(!enabled||positions==="{}")return;
    let active=true,timer:ReturnType<typeof setTimeout>;
    async function refresh(){
      let report:Report;
      try {
        report=await api("live/dashboard-risk",{visible_positions:JSON.parse(positions)});
      }catch{report={status:"provider_unavailable"};}
      if(active){
        // Honor the refresh window when users move between tabs. The cache
        // belongs only to the same book, mode and exact visible quantities.
        const delay=report.status==="provider_unavailable"?60000:300000;
        recent.current={scope,at:Date.now(),delay};
        set({scope,report});
        timer=setTimeout(refresh,delay);
      }
    }
    const last=recent.current;
    const remaining=last?.scope===scope?last.delay-(Date.now()-last.at):0;
    if(remaining>0)timer=setTimeout(refresh,remaining);
    else void refresh();
    return()=>{active=false;clearTimeout(timer)};
  },[scope,positions,enabled]);
  if(p.mode==="demo")return {status:"demo"};
  if(positions==="{}")return {status:"empty"};
  return state.scope===scope?state.report:{status:"loading"};
}
export const riskScore=(r:Report)=>r.status==="success"&&typeof r.metrics?.diversification_score==="number"&&Number.isFinite(r.metrics.diversification_score)?r.metrics.diversification_score:null;
const format=(v:number|null|undefined,percent=false)=>typeof v==="number"&&Number.isFinite(v)?(v*(percent?100:1)).toFixed(percent?2:4)+(percent?"%":""):"—";
export function RiskStatus({report:r}:{report:Report}){
  return <small role="status">{r.status==="success"?`${r.observations} obserwacji · do ${r.as_of} · historia USD`:r.status==="loading"?"Pobieranie historii…":r.status==="empty"?"Brak pozycji":r.status==="stale"?"Historia nieaktualna — wynik wstrzymany":r.status==="demo"?"Model demo":"Brak zweryfikowanych danych ryzyka"}</small>;
}
export function LiveRisk({report:r,correlations=false}:{report:Report;correlations?:boolean}){
  const m=r.metrics, ids=r.assets??[];
  return <article className="card">
    <h2>{correlations?"Korelacje · historia USD":"Ryzyko · historia USD"}</h2>
    <RiskStatus report={r}/>
    {r.status==="success"&&m&&<>
      {!correlations&&<>
        {([["Zmienność roczna",m.volatility,true],["Zmienność spadkowa",m.downside,true],["Maksymalne obsunięcie",m.drawdown,true],["VaR 95% dzienny",m.var_95,true],["ES dzienny",m.es,true],["Koncentracja HHI",m.capital_hhi,false]] as const).map(([label,v,pct])=><p className="spread" key={label}><span>{label}</span><b>{format(v,pct)}</b></p>)}
        <h3>Udział w ryzyku (Euler)</h3>
        {ids.map((k,i)=><div className="spread" key={k}><span>{k}</span><b>{format(m.percentage_risk_contribution?.[i],true)}</b></div>)}
        <small>Wkład do zmienności może być ujemny. Wagi instrumentów z migawki, bez gotówki.</small>
      </>}
      <h3>Korelacja Pearsona</h3>
      <div style={{overflowX:"auto",maxWidth:"100%"}}><table style={{borderSpacing:6,fontVariantNumeric:"tabular-nums"}}><thead><tr><th>Aktywo</th>{ids.map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{ids.map((k,i)=><tr key={k}><th scope="row">{k}</th>{ids.map((j,l)=><td key={j} style={{textAlign:"right"}}>{format(m.correlation?.[i]?.[l])}</td>)}</tr>)}</tbody></table></div>
      <small>Źródła: {Array.from(new Set(Object.values(r.sources??{}).map(x=>x.source))).join(", ")||"—"} · {r.annualization} okresów/rok · obliczenia historyczne, nie walidacja prognozy.</small>
      <details><summary>Dowód obliczenia</summary><small style={{overflowWrap:"anywhere"}}>Migawka: {r.snapshot_id??"—"}<br/>Analiza: {r.analysis_receipt?.analysis_id??"—"}<br/>Ocena: {r.analysis_receipt?.validation_status??"niezweryfikowana empirycznie"}</small></details>
    </>}
    {r.missing?.length? <small>Brak danych: {r.missing.join(", ")}</small>:null}
  </article>;
}
