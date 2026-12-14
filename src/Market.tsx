import {api} from "./services.js";
import {useEffect} from "react";
import {useId,useState,useRef} from "react"
import {catalog,market,stats,allocate} from "./risk.js"
import {diversity} from "./diversification.js"
import type {portfolio} from "./portfolio.js"
export type Position=ReturnType<typeof portfolio>
export const usd=(v:number)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(v/4)
const pct=(v:number)=>(v>0?"+":"")+(v*100).toFixed(2)+"%"
export const colors=["#69bf8b","#478dff","#ecbf67","#ff9748","#ac94ff","#aad8ff"]
// Simple Icons, CC0. Trademark rights remain with their owners.
const marks:Record<string,string>={"NVDA":"M8.948 8.798v-1.43a6.7 6.7 0 0 1 .424-.018c3.922-.124 6.493 3.374 6.493 3.374s-2.774 3.851-5.75 3.851c-.398 0-.787-.062-1.158-.185v-4.346c1.528.185 1.837.857 2.747 2.385l2.04-1.714s-1.492-1.952-4-1.952a6.016 6.016 0 0 0-.796.035m0-4.735v2.138l.424-.027c5.45-.185 9.01 4.47 9.01 4.47s-4.08 4.964-8.33 4.964c-.37 0-.733-.035-1.095-.097v1.325c.3.035.61.062.91.062 3.957 0 6.82-2.023 9.593-4.408.459.371 2.34 1.263 2.73 1.652-2.633 2.208-8.772 3.984-12.253 3.984-.335 0-.653-.018-.971-.053v1.864H24V4.063zm0 10.326v1.131c-3.657-.654-4.673-4.46-4.673-4.46s1.758-1.944 4.673-2.262v1.237H8.94c-1.528-.186-2.73 1.245-2.73 1.245s.68 2.412 2.739 3.11M2.456 10.9s2.164-3.197 6.5-3.533V6.201C4.153 6.59 0 10.653 0 10.653s2.35 6.802 8.948 7.42v-1.237c-4.84-.6-6.492-5.936-6.492-5.936z","BTC":"M23.638 14.904c-1.602 6.43-8.113 10.34-14.542 8.736C2.67 22.05-1.244 15.525.362 9.105 1.962 2.67 8.475-1.243 14.9.358c6.43 1.605 10.342 8.115 8.738 14.548v-.002zm-6.35-4.613c.24-1.59-.974-2.45-2.64-3.03l.54-2.153-1.315-.33-.525 2.107c-.345-.087-.705-.167-1.064-.25l.526-2.127-1.32-.33-.54 2.165c-.285-.067-.565-.132-.84-.2l-1.815-.45-.35 1.407s.975.225.955.236c.535.136.63.486.615.766l-1.477 5.92c-.075.166-.24.406-.614.314.015.02-.96-.24-.96-.24l-.66 1.51 1.71.426.93.242-.54 2.19 1.32.327.54-2.17c.36.1.705.19 1.05.273l-.51 2.154 1.32.33.545-2.19c2.24.427 3.93.257 4.64-1.774.57-1.637-.03-2.58-1.217-3.196.854-.193 1.5-.76 1.68-1.93h.01zm-3.01 4.22c-.404 1.64-3.157.75-4.05.53l.72-2.9c.896.23 3.757.67 3.33 2.37zm.41-4.24c-.37 1.49-2.662.735-3.405.55l.654-2.64c.744.18 3.137.524 2.75 2.084v.006z","AAPL":"M12.152 6.896c-.948 0-2.415-1.078-3.96-1.04-2.04.027-3.91 1.183-4.961 3.014-2.117 3.675-.546 9.103 1.519 12.09 1.013 1.454 2.208 3.09 3.792 3.039 1.52-.065 2.09-.987 3.935-.987 1.831 0 2.35.987 3.96.948 1.637-.026 2.676-1.48 3.676-2.948 1.156-1.688 1.636-3.325 1.662-3.415-.039-.013-3.182-1.221-3.22-4.857-.026-3.04 2.48-4.494 2.597-4.559-1.429-2.09-3.623-2.324-4.39-2.376-2-.156-3.675 1.09-4.61 1.09zM15.53 3.83c.843-1.012 1.4-2.427 1.245-3.83-1.207.052-2.662.805-3.532 1.818-.78.896-1.454 2.338-1.273 3.714 1.338.104 2.715-.688 3.559-1.701"}
export function Mark({id}:{id:string}){
 const i=catalog.findIndex(a=>a.id===id)
 return <span aria-hidden className="mark" style={{background:colors[i]||"#aec5e4"}}>{marks[id]?<svg viewBox="0 0 24 24"><path d={marks[id]}/></svg>:id.split(":").at(-1)?.slice(0,2)}</span>
}
const curve=(values:number[],width:number,height:number)=>{
 const lo=Math.min(...values),range=Math.max(...values)-lo||1
 return values.map((v,i)=>[i*width/(values.length-1),height-(v-lo)*height/range+6])
}
export function Spark({i}:{i:number}){
 let n=1
 const pts=curve([1,...market.slice(-32).map(r=>n*=1+r[i])],78,24)
 return <svg className="spark" viewBox="0 0 78 36" aria-label="32 sesje demo" role="img"><polyline points={pts.join(" ")} fill="none" strokeWidth="1.8" stroke={n>=1?"#53dfb3":"#ff8893"}/></svg>
}
export function Trend({daily,end,hide=false}:{daily:number[],end:number,hide?:boolean}){
 const [period,choose]=useState(63), [point,set]=useState<number|null>(null)
 const id=useId().replace(/:/g,"")
 let n=1
 const values=[1,...daily.slice(-period).map(x=>n*=1+x)]
 const pts=curve(values,348,135)
 const j=point??period, [x,y]=pts[j], current=values[j], color=current>=1?"green":"red"
 return <div className="trend">
 <div className="row"><strong className={color}>{current>1?"↗ ":"↘ "}{!hide&&usd(end*(current-1)/n)} <span>{pct(current-1)}</span></strong><small>{point===null?period+" sesji":"T−"+(period-j)}</small></div>
 <svg role="slider" aria-label="Wartość modelowa według sesji" tabIndex={0} aria-valuenow={j} aria-valuemin={0} aria-valuemax={period} aria-valuetext={hide?pct(current-1):usd(end*current/n)} viewBox="-6 -12 360 174"
 onKeyDown={e=>{if(e.key==="Escape")set(null);if(["ArrowLeft","ArrowRight"].includes(e.key)){e.preventDefault();set(Math.min(period,Math.max(0,j+(e.key==="ArrowLeft"?-1:1))))}}}
 onPointerDown={e=>{const b=e.currentTarget.getBoundingClientRect();set(Math.max(0,Math.min(period,Math.round(period*((e.clientX-b.left)/b.width*360-6)/348))))}} onPointerMove={e=>{const b=e.currentTarget.getBoundingClientRect();set(Math.max(0,Math.min(period,Math.round(period*((e.clientX-b.left)/b.width*360-6)/348))))}} onPointerLeave={()=>set(null)} onBlur={()=>set(null)}>
 <defs><linearGradient id={id} x2="0" y2="1"><stop stopColor="#378aff" stopOpacity=".43"/><stop offset="1" stopColor="#2477ff" stopOpacity="0"/></linearGradient></defs>
 {[12,54,96,138].map(v=><path key={v} stroke="#253143" strokeDasharray="2 5" d={"M0 "+v+"h348"}/>)}
 <path d={"M0 155 L"+pts.join(" ")+" L348 155Z"} fill={"url(#"+id+")"}/>
 <polyline key={period} points={pts.join(" ")} fill="none" stroke="#61aaff" strokeWidth="2.2" strokeLinejoin="round"/>
 <path stroke="#87bdff" strokeDasharray="3 4" d={"M"+x+" 0V150"}/>
 <circle cx={x} cy={y} r="7" fill="#418dff55"/><circle cx={x} cy={y} r="3.5" fill="#a2d4ff"/>
 {point!==null&&!hide&&<text x={x>170?x-8:x+8} y={y<36?y+22:y-12} textAnchor={x>170?"end":"start"} fill="white" fontSize="13" stroke="#070b12" strokeWidth="4" paintOrder="stroke">{usd(end*current/n)}</text>}
 </svg>
 <div className="period">{[1,5,21,63,252,504].map((v,i)=><button key={v} aria-pressed={period===v} onClick={()=>{choose(v);set(null)}}>{["1D","1T","1M","3M","1R","2R"][i]}</button>)}</div>
 </div>
}
export function Strip({w}:{w:number[]}){return <div className="strip">{w.map((v,i)=>v>0&&<i key={i} style={{width:v*100+"%",background:colors[i]||"#afc3df"}}/>)}</div>}
export function Mix({w}:{w:number[]}){
 const d=diversity(w), r=stats(w)
 let offset=0
 return <button className="mix" onClick={()=>location.hash="analysis"}>
 <span className="row"><b>Dywersyfikacja</b><span>Analiza →</span></span>
 <span className="mixbody">
 <svg viewBox="0 0 120 120" aria-label="Alokacja i wynik dywersyfikacji">
 {w.map((v,i)=>{const start=offset;offset+=v*100;return v>0&&<circle key={i} transform="rotate(-90 60 60)" cx="60" cy="60" r="52" pathLength="100" stroke={colors[i]} strokeWidth="10" strokeDasharray={Math.max(.05,v*100-1)+" 100"} strokeDashoffset={-start} fill="none"/>})}
 <text x="60" y="65" textAnchor="middle" fill="white" fontSize="30" fontWeight="600">{d.score}</text><text x="60" y="81" fontSize="10" fill="#a4b1c8" textAnchor="middle">/ 100</text></svg>
 <span>{w.map((v,i)=>({v,i})).sort((a,b)=>b.v-a.v).filter(a=>a.v).map(({v,i})=><span className="slice" key={i}><i style={{background:colors[i]}}/>{catalog[i].id}<b>{(100*v).toFixed(1)}%</b></span>)}</span>
 </span><span className="row"><small>Efektywne pozycje <b>{r.effective.toFixed(2)}</b></small><small>Zmienność roczna <b>{pct(r.vol).slice(1)}</b></small></span></button>
}

export function Asset({i,p,onChoose}:{i:number,p:Position,onChoose?:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 const a=catalog[i],daily=market.map(r=>r[i]), move=daily.at(-1)!, own=p.units[i]>0
 const single=p.w.map((_:number,j:number)=>+(i===j))
 const risk=stats(single),rel=stats(p.w).corr[i]
 const event=[1,0,0,2,1,1][i]
 return <>
 <button className="ticker" onClick={()=>ref.current?.showModal()}>
 <Mark id={a.id}/><span><b>{a.id}</b><small>{a.name}</small></span><Spark i={i}/>
 <span><b>{usd(a.price)}</b><small className={move>0?"green":"red"}>{pct(move)}</small></span></button>
 <dialog ref={ref} aria-label={"Profil "+a.id} onClick={e=>{if(e.target===ref.current)ref.current.close()}}><div className="sheet">
 <div className="row"><Mark id={a.id}/><strong>{a.name}</strong><button aria-label="Zamknij profil" onClick={()=>ref.current?.close()}>✕</button></div>
 <small>{a.id} · {a.exchange} · demo · 4 PLN/USD</small>
 <h1>{usd(a.price)}</h1><Trend daily={daily} end={a.price}/>
 <ProviderQuote id={a.id}/>
 <div className="row"><small>Zmienność roczna</small><b>{pct(risk.vol).slice(1)}</b></div>
 <div className="row"><small>Udział w instrumentach</small><b>{own?pct(p.values[i]/p.total).slice(1):"0%"}</b></div>
 <details><summary>Korelacje · 504 sesje</summary>{catalog.map((x,j)=>i!==j&&<div className="row" key={x.id}>{x.id}<b>{rel[j].toFixed(2)}</b></div>)}</details>
 <p>{a.id==="BTC"?"Podaż i głębokość rynku":a.id==="AAPL"||a.id==="NVDA"?"Wyniki finansowe i mnożniki":"Aktywa netto i opłaty"} · brak danych w tej serii.</p>
 <button className="full" onClick={()=>location.hash="event"+event}>Powiązane wydarzenie i analogie →</button>
 <button className="full" onClick={()=>location.hash="stress"}>Stres cenowy i sentyment →</button>
 <button className="full" onClick={()=>{window.dispatchEvent(new CustomEvent("pickasset",{detail:i})); location.hash="sim"}}>Sprawdź wpływ na portfel →</button>
 <button className="primary" onClick={()=>{ref.current?.close();if(onChoose)onChoose();else {window.dispatchEvent(new CustomEvent("pickasset",{detail:i}));location.hash="search"}}}>Dodaj transakcję · {a.id}</button>
 </div></dialog></>
}
export function Compare({w,next}:{w:number[],next:number[]}){
 const values=(v:number[])=>{
 const d=diversity(v),r=d.risk
 const concentration=(j:number)=>Math.max(0,...Object.values(d.breakdown[j].groups).map(Number))
 return [d.score??0, r.vol*100,Math.max(...v)*100,concentration(0)*100,concentration(1)*100,Math.max(...r.parts.map(Math.abs))/r.vol*100, v.reduce((s,n,i)=>s+n*v.reduce((t,m,j)=>t+m*Math.abs(r.corr[i][j]),0),0)]
 }
 const a=values(w),b=values(next)
 return <div className="comparison"><h2>Zmiana struktury</h2><small>Obecnie</small><Strip w={w}/><small>Po zmianie</small><Strip w={next}/>
 {["Dywersyfikacja","Zmienność","Największa pozycja","Największy znany sektor","Największy znany region","Największy |wkład| w ryzyko","Ważone |ρ| z przekątną"].map((label,i)=><div className="slice" key={label}><span>{label}</span><small>{a[i].toFixed(i===6?2:1)}</small> → <b>{b[i].toFixed(i===6?2:1)}{i>0&&i!==6?"%":""}</b></div>)}
 <small>Sektory i regiony obejmują rozpoznaną część. Zero może oznaczać brak pokrycia. Wynik dywersyfikacji przy domyślnych wagach.</small></div>
}

export function RiskCheck({w,id}:{w:number[],id:string}){
 const [report,set]=useState("")
 const key=w.join(",")
 useEffect(()=>{
   set("Sprawdzam model ryzyka…")
   const controller=new AbortController()
   const timer=setTimeout(async()=>{
    const deadline=setTimeout(()=>controller.abort(),8000)
    try{
     const response=await fetch("/risk",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({weights:key.split(",").map(Number),returns:market}),signal:controller.signal,redirect:"error"})
     if(!response.ok)throw Error()
     const r=await response.json()
     if(!Number.isFinite(r.annualized_volatility))throw Error()
     if(!controller.signal.aborted)set("Zmienność po zmianie · "+pct(r.annualized_volatility).replace("+","")+" · API · "+r.observations+" sesje demo")
    }catch{if(!disposed)set("Brak potwierdzenia API. Obliczenia lokalne pozostają dostępne.")}
    finally{clearTimeout(deadline)}
   },450)
   let disposed=false
   return ()=>{disposed=true;clearTimeout(timer);controller.abort()}
 },[key])
 const index=catalog.findIndex(a=>a.id===id)
 const single=stats(catalog.map(a=>Number(a.id===id)))
 return <div className="modelcheck">
 <div className="row"><Mark id={id}/><b>{id}</b><Spark i={index}/><b>{usd(catalog[index].price)}</b></div>
 <p>Udział po zmianie <b>{pct(w[index]).replace("+","")}</b> · zmienność aktywa {pct(single.vol).replace("+","")}</p>
 <small role="status">{report}</small></div>
}

function ProviderQuote({id}:{id:string}){
 const [msg,set]=useState("")
 const [busy,wait]=useState(false)
 if(id==="VWCE")return <small>Brak źródła bieżącej ceny w USD dla VWCE.</small>
 return <><button className="card full" disabled={busy} onClick={async()=>{
   wait(true)
   try{
    const rows=await api("quotes")
    const row=rows.find((q:{id:string})=>q.id===id)
    set(row ? row.source+" · "+new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(row.price)+" · pobrano "+new Date(row.at).toLocaleString("pl")+" · pamięć do 5 min" : "Dostawca nie zwrócił ceny tego instrumentu.")
   }catch(e){set(e instanceof Error?e.message:"Brak połączenia.")}
   finally{wait(false)}
 }}>{busy?"Pobieranie…":"Sprawdź cenę u dostawcy · API"}</button><small role="status">{msg}</small></>
}
