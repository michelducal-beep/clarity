import {useState} from "react";
import {api} from "./services.js";
type Metric={value:number;unit:string;quality:string;filed?:string;basis?:string};
type Profile={status:string;source:string;observed_at?:string;available_at?:string;method?:string;metrics?:Record<string,Metric>;missing?:string[];annual_comparison?:{periods:string[];signals:string[];anomaly_details?:{rule:string;possible_interpretations:string;limitations:string}[]}};
const names:Record<string,string>={revenue:"Przychody",revenue_yoy:"Zmiana przychodów r/r",gross_margin:"Marża brutto",operating_margin:"Marża operacyjna",net_margin:"Marża netto",net_income:"Zysk netto",operating_cash_flow:"Przepływ operacyjny",free_cash_flow:"Wolne przepływy pieniężne",long_term_debt:"Dług długoterminowy (część długoterminowa)",cash:"Gotówka i ekwiwalenty",current_ratio:"Płynność bieżąca",interest_coverage:"Pokrycie odsetek",roe:"ROE",roa:"ROA",shares_outstanding:"Liczba akcji",weighted_average_diluted_shares:"Średnia rozwodniona liczba akcji",market_cap:"Kapitalizacja",price:"Cena",volume_24h:"Wolumen 24h",circulating_supply:"Podaż w obiegu"};
const signalLabels:Record<string,string>={revenue_up_margin_down:"Wzrost przychodów przy spadku marży operacyjnej",earnings_up_operating_cash_down:"Wzrost zysku przy spadku przepływów operacyjnych",noncurrent_debt_up_operating_income_not_up:"Wzrost długu bez wzrostu zysku operacyjnego",reported_shares_increase_ge_10pct:"Co najmniej 10% wzrost raportowanej liczby akcji (nie dowodzi rozwodnienia)",current_ratio_down:"Spadek wskaźnika płynności bieżącej"};
export function FundamentalsIntel({id}:{id:string}){
 const [report,set]=useState<Profile>(),[busy,wait]=useState(false),[error,warn]=useState("");
 async function load(){wait(true);warn("");try{set(await api("live/dashboard-profile?id="+encodeURIComponent(id)))}catch(e){warn(e instanceof Error?e.message:"Brak danych")}finally{wait(false)}}
 function fmt(m:Metric){if(!Number.isFinite(m.value))return "—";const v=m.unit==="fraction"?m.value*100:m.value;return new Intl.NumberFormat("pl-PL",{maximumFractionDigits:2}).format(v)+" "+(m.unit==="fraction"?"%":m.unit==="ratio"?"×":m.unit);}
 return <details>
   <summary>Fundamenty i dane źródłowe</summary>
   <button className="card full" disabled={busy} onClick={load}>{busy?"Pobieranie…":"Sprawdź dane dostawcy"}</button>
   {error&&<p role="alert">{error}</p>}
   {report&&<section role="status">
     <small>{report.source} · {report.status==="stale"?"dane nieaktualne":report.status==="partial"?"niepełne dane":report.status==="success"?"dostępne dane":"brak zweryfikowanych danych"} · {report.method?.includes("annual")?"raport roczny, nie TTM":"dane rynkowe aktywa"}</small>
     {report.observed_at&&<p>Okres / obserwacja: {report.observed_at} · dostępne: {report.available_at??"—"}</p>}
     {Object.entries(report.metrics??{}).filter(([k])=>names[k]).map(([k,m])=><div key={k} className="spread"><span>{names[k]}<small> · {m.quality==="derived"?"obliczone":"raportowane"}</small></span><b>{fmt(m)}</b></div>)}
     {report.annual_comparison?.signals?.map(k=><p key={k}>{signalLabels[k]??k}</p>)}
     {Boolean(report.annual_comparison?.signals?.length)&&<small>Porównanie zgodnych okresów rocznych; sygnał do dalszego badania, nie dowód nadużycia ani prognoza.</small>}
     <small>Brak danych oznacza pominięcie wskaźnika, nie wartość zero.</small>
   </section>}
 </details>;
}
