import {useState} from "react";
import {api} from "./services.js";
type Macro={status:string;coverage:number;vintage:string;regime?:{states:Record<string,string>;indicators:Record<string,{series:string;from_date:string;to_date:string;unit:string;value:number}[]>;contradictory:string[]}};
const labels:Record<string,string>={rates:"Stopy i rentowności",activity:"Aktywność gospodarcza",inflation:"Inflacja",rising_rate_environment:"Wzrost stóp i rentowności",falling_rate_environment:"Spadek stóp i rentowności",economic_acceleration:"Poprawa aktywności",economic_slowdown:"Spowolnienie aktywności",accelerating_inflation:"Przyspieszenie inflacji i oczekiwań",disinflation:"Dezinflacja",mixed_conditions:"Sygnały mieszane",insufficient_evidence:"Brak wystarczających danych"};
export function MacroIntel(){
 const [report,set]=useState<Macro>(),[busy,wait]=useState(false),[error,warn]=useState("");
 async function load(){wait(true);warn("");try{set(await api("live/macro"))}catch(e){warn(e instanceof Error?e.message:"Brak danych makro")}finally{wait(false)}}
 return <details className="card">
   <summary>Otoczenie makroekonomiczne</summary>
   <button className="card full" disabled={busy} onClick={load}>{busy?"Pobieranie…":"Sprawdź dane makro"}</button>
   {error&&<p role="alert">{error}</p>}
   {report&&<div role="status"><small>FRED · pokrycie {Math.round(report.coverage*100)}% · najnowsza dostępna rewizja</small>
     {Object.entries(report.regime?.states??{}).map(([domain,state])=><section key={domain}><b>{labels[domain]??domain}: {labels[state]??state}</b>{report.regime?.indicators[domain]?.map(x=><p key={x.series}>{x.series} · {(x.value*(x.unit==="fraction"?100:1)).toFixed(2)} {x.unit==="fraction"?"%":"p.p."} · {x.from_date} – {x.to_date}</p>)}</section>)}
     <small>Reguły opisowe, nie skalibrowana prognoza recesji lub kierunku cen. Brak danych nie jest zastępowany szacunkiem.</small>
   </div>}
 </details>;
}
