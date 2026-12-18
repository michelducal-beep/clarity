import {api} from "./services.js";
import {useEffect} from "react";
import {useId,useState,useRef} from "react"
import {catalog,market,stats,allocate} from "./risk.js"
import {diversity} from "./diversification.js"
import type {portfolio} from "./portfolio.js"
export type Position=ReturnType<typeof portfolio>
export const usd=(v:number)=>new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(v/4)
const pct=(v:number)=>(v>0?"+":"")+(v*100).toFixed(2)+"%"
export const colors=["#69bf8b","#478dff","#ecbf67","#ff9748","#36cddb","#aad8ff"]
import {Mark} from "./Identity"
export {Mark}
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
 <span className="row"><b>Dywersyfikacja · demo</b><span>Analiza →</span></span>
 <span className="mixbody">
 <svg viewBox="0 0 120 120" aria-label="Alokacja i wynik dywersyfikacji">
 {w.map((v,i)=>{const start=offset;offset+=v*100;return v>0&&<circle key={i} transform="rotate(-90 60 60)" cx="60" cy="60" r="52" pathLength="100" stroke={colors[i]} strokeWidth="10" strokeDasharray={Math.max(.05,v*100-1)+" 100"} strokeDashoffset={-start} fill="none"/>})}
 <text x="60" y="65" textAnchor="middle" fill="white" fontSize="30" fontWeight="600">{d.score}</text><text x="60" y="81" fontSize="10" fill="#a4b1c8" textAnchor="middle">/ 100</text></svg>
 <span>{w.map((v,i)=>({v,i})).sort((a,b)=>b.v-a.v).filter(a=>a.v).map(({v,i})=><span className="slice" key={i}><i style={{background:colors[i]}}/>{catalog[i].id}<b>{(100*v).toFixed(1)}%</b></span>)}</span>
 </span><span className="row"><small>Efektywne pozycje <b>{r.effective.toFixed(2)}</b></small><small>Zmienność roczna <b>{pct(r.vol).slice(1)}</b></small></span></button>
}

function AssetHistory({id,quote}:{id:string;quote:MarketQuote|null}){
 const [days,setDays]=useState(365),[points,setPoints]=useState<{at:string;price:number}[]>([]),[source,setSource]=useState(""),[status,setStatus]=useState("loading");
 useEffect(()=>{let alive=true;setPoints([]);setStatus("loading");
 const url="/api/market-quotes?history="+encodeURIComponent(id)+"&days="+days;
 (location.hostname.endsWith(".vercel.app") ? fetch(url,{signal:AbortSignal.timeout(20000)}).then(r=>{if(!r.ok)throw Error();return r.json();}) : api("live/dashboard-history?id="+encodeURIComponent(id)+"&days="+days)).then(r=>{if(alive){setPoints(r.points||[]);setSource((r.source||"")+(r.stale?" · zapisane dane":""));setStatus("ready");}}).catch(()=>{if(alive)setStatus("missing");});
 return()=>{alive=false;};},[id,days]);
 const series=points.filter(x=>Number.isFinite(Date.parse(x.at))&&Number.isFinite(x.price)&&x.price>0).sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
 if(series.length&&quote?.price_usd!=null&&quote.observed_at&&Date.parse(quote.observed_at)>Date.parse(series.at(-1)!.at))series.push({at:quote.observed_at,price:quote.price_usd});
 const prices=series.map(x=>x.price),first=prices[0],last=prices.at(-1),change=first&&last?last/first-1:0;
 const lo=Math.min(...prices),hi=Math.max(...prices),range=hi-lo||1;
 const start=Date.parse(series[0]?.at||""),end=Date.parse(series.at(-1)?.at||"");
 const pts=prices.length>1?series.map(x=>[(Date.parse(x.at)-start)/(end-start||1)*278,131-(x.price-lo)/range*125]):[];
 const axis=(v:number)=>new Intl.NumberFormat("en-US",{maximumFractionDigits:v>=1000?0:2}).format(v);
 const gradient=useId().replace(/:/g,"");
 return <section style={{padding:"14px 0",borderBottom:"1px solid #263748"}}>
 <div className="row"><small>Historia ceny · USD</small>{pts.length>0&&<b className={change>=0?"green":"red"}>{pct(change)}</b>}</div>
 {pts.length>0?<svg viewBox="0 0 340 155" role="img" aria-label="Historyczny wykres ceny" style={{width:"100%",display:"block",margin:"12px 0"}}><defs><linearGradient id={gradient} x2="0" y2="1"><stop stopColor="#428fff" stopOpacity=".25"/><stop offset="1" stopColor="#428fff" stopOpacity="0"/></linearGradient></defs>{[25,65,105].map(y=><path key={y} d={"M0 "+y+"H278"} stroke="#263748" strokeDasharray="3 5"/>)}<path d={"M0 140 L"+pts.join(" ")+" L278 140Z"} fill={"url(#"+gradient+")"}/><polyline points={pts.join(" ")} fill="none" stroke="#75b5ff" strokeWidth="2"/>{[0,.5,1].map(f=><text key={f} x="338" y={131-f*125+4} textAnchor="end" fill="#91a5bd" fontSize="10">{axis(lo+range*f)}</text>)}<circle cx={pts.at(-1)![0]} cy={pts.at(-1)![1]} r="3" fill="#a2d4ff"/><text x="0" y="153" fill="#91a5bd" fontSize="10">{series[0].at.slice(0,10)}</text><text x="340" y="153" textAnchor="end" fill="#91a5bd" fontSize="10">{series.at(-1)?.at.slice(0,10)}</text></svg>:<div style={{minHeight:110,display:"grid",placeItems:"center",color:"#91a5bd"}}>{status==="loading"?"Pobieranie historii…":"Historia notowań niedostępna"}</div>}
 <div className="period">{[30,90,180,365].map((n,i)=><button key={n} aria-pressed={days===n} onClick={()=>setDays(n)}>{["1M","3M","6M","1R"][i]}</button>)}</div>
 {pts.length>0&&<small>{source} · dane historyczne</small>}
 </section>;
}
export function Asset({i,p,onChoose}:{i:number,p:Position,onChoose?:()=>void}){
 const ref=useRef<HTMLDialogElement>(null)
 const a=catalog[i], own=p.units[i]>0
 const quote=useProviderQuote(a.id)
 const single=p.w.map((_:number,j:number)=>+(i===j))
 const risk=stats(single),rel=stats(p.w).corr[i]
 const event=[1,0,0,2,1,1][i]
 return <>
 <button className="ticker" onClick={()=>ref.current?.showModal()}>
 <Mark id={a.id}/><span><b>{a.id}</b><small>{a.name}</small></span>
 <span><b><QuotePrice id={a.id}/></b>{own&&<small>{p.units[i]} szt. · {quote?.price_usd!=null?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(p.units[i]*quote.price_usd):"—"}</small>}</span></button>
 <dialog className="assetProfile" ref={ref} aria-label={"Profil "+a.id} onClick={e=>{if(e.target===ref.current)ref.current.close()}}><div className="sheet assetProfileSheet">
 <style>{`
 dialog.assetProfile{width:min(100%,520px)!important;max-height:92dvh!important;overflow:auto!important;padding:0!important;background:#091522!important;border:1px solid #25384b!important;border-radius:24px 24px 0 0!important}
 .assetProfileSheet{padding:16px 20px max(18px,env(safe-area-inset-bottom))!important;display:block!important;background:linear-gradient(165deg,#102235,#091522 36%)!important}
 .assetProfile .assetHeader{display:flex;align-items:center;gap:12px;margin-bottom:20px}
 .assetProfile .assetIdentity{flex:1;display:grid;gap:3px}
 .assetProfile .assetIdentity strong{font-size:17px;font-weight:650}
 .assetProfile small{font-size:12px;line-height:1.4;color:#9eb2c8}
 .assetProfile .assetHeader .assetClose{position:static!important;display:grid!important;place-items:center!important;flex:0 0 44px!important;width:44px!important;height:44px!important;min-height:44px!important;padding:0!important;margin:0!important;border-radius:50%!important;background:#172a3d!important;border:1px solid #293d51!important;color:#d9e7f6!important;transform:none!important;box-shadow:none!important}
 .assetProfile .assetClose::before,.assetProfile .assetClose::after{content:none!important;display:none!important}
 .assetProfile .assetClose svg{display:block!important;width:20px!important;height:20px!important;margin:0!important;transform:none!important;flex:none!important}
 .assetProfile .assetPrice{font-size:36px;line-height:1.15;letter-spacing:-.045em;font-weight:620;font-variant-numeric:tabular-nums;margin:4px 0 6px}
 .assetProfile .assetPosition{border:1px solid #253b50;border-radius:16px;padding:14px;margin:14px 0;background:linear-gradient(150deg,#11273b,#0b1928)}
 .assetProfile .assetPosition h2{font-size:26px;font-weight:620;letter-spacing:-.035em;margin:5px 0 12px;font-variant-numeric:tabular-nums}
 .assetProfile .assetStats{display:grid;grid-template-columns:1fr 1fr;gap:12px}
 .assetProfile .assetStats>div{display:grid;gap:5px;min-width:0}
 .assetProfile .assetStats b{font-size:15px;font-weight:600}
 .assetProfile .assetStats>div+div{border-left:1px solid #263b4e;padding-left:12px}
 .assetProfile .period{gap:4px!important}
 .assetProfile .period button{min-height:34px!important;padding:6px!important;font-size:12px!important;border-radius:9px!important}
 .assetProfile .assetFooter{position:sticky;bottom:0;background:#091522;padding:10px 0 max(6px,env(safe-area-inset-bottom));z-index:2}
 .assetProfile .assetFooter .primary{min-height:46px!important;font-size:14px!important;margin:0!important}
 `}</style>
 <header className="assetHeader"><Mark id={a.id}/><div className="assetIdentity"><strong>{a.name}</strong><small>{a.id} · {a.exchange} · USD</small></div><button className="assetClose" aria-label="Zamknij profil" onClick={()=>ref.current?.close()}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true"><path d="M6 6L18 18M18 6L6 18"/></svg></button></header>
 <small>Cena rynkowa</small>
 <h1 className="assetPrice">{quote?.price_usd!=null?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(quote.price_usd):"—"}</h1>
 <small>{quote?.source||"Brak notowania"}{quote?.observed_at?" · "+new Date(quote.observed_at).toLocaleString("pl-PL",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"}):""}{quote?.status==="stale"?" · ostatnie notowanie":""}</small>
 <AssetHistory id={a.id} quote={quote}/>
 {own&&<section className="assetPosition"><small>Twoja pozycja · USD</small><h2>{quote?.price_usd!=null?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(p.units[i]*quote.price_usd):"—"}</h2><div className="assetStats"><div><small>Liczba jednostek</small><b>{p.units[i]} {a.id}</b></div><div><small>Udział w portfelu</small><b>—</b><div style={{height:5,borderRadius:4,background:"#25384b"}} aria-label="Brak pełnej wyceny"/></div></div></section>}
 <details className="assetRiskCard"><style>{`
.assetProfile .assetRiskCard{border:1px solid #263d52;border-radius:16px;padding:14px;margin:12px 0;background:linear-gradient(145deg,#13283b,#0c1c2b)}
.assetProfile .assetRiskCard>summary{display:block!important;width:100%!important;max-width:none!important;list-style:none;padding:0!important;color:#e8f1ff;cursor:pointer}
.assetProfile .assetRiskCard>summary::-webkit-details-marker{display:none}
.assetProfile .assetRiskCard>summary::after,.assetProfile .assetRiskCard>summary::before{content:none!important}
.assetProfile .assetRiskCard>summary .riskTop{display:grid!important;grid-template-columns:24px minmax(0,1fr) 18px!important;align-items:center;gap:10px;width:100%!important;max-width:none!important}.assetProfile .assetRiskCard>summary .riskTop>svg{width:100%!important;height:24px!important;min-width:0!important}.assetProfile .assetRiskCard>summary .riskHeading{width:100%!important;max-width:none!important;min-width:0!important;overflow-wrap:normal!important;word-break:normal!important}.assetProfile .assetRiskCard>summary .riskHeading>*{width:auto!important;max-width:none!important;word-break:normal!important;overflow-wrap:normal!important;white-space:normal!important}
.assetProfile .riskHeading{display:block!important;flex:1;min-width:0}
.assetProfile .riskHeading b{display:block;font-size:15px;font-weight:600}
.assetProfile .riskHeading small{display:block;margin-top:3px}
.assetProfile .riskChevron{flex:none;color:#8abfff;transition:transform .18s}
.assetProfile .assetRiskCard[open] .riskChevron{transform:rotate(180deg)}
.assetProfile .riskPreview{display:grid!important;grid-template-columns:minmax(0,1fr) 100px;align-items:center;gap:12px;border-top:1px solid #263b50;padding-top:12px;margin-top:12px;width:100%}
.assetProfile .riskMetric{display:block!important;min-width:0}
.assetProfile .riskMetric small{display:block;white-space:nowrap;font-size:11px}
.assetProfile .riskMetric strong{display:block!important;white-space:nowrap!important;font-size:26px;font-weight:600;letter-spacing:-.035em;font-variant-numeric:tabular-nums;margin-top:4px}
.assetProfile .riskPreview svg{width:100px!important;height:52px!important;display:block}
.assetProfile .riskExpanded{border-top:1px solid #263b50;margin-top:14px;padding-top:14px}
.assetProfile .riskCorrelation{display:grid;grid-template-columns:48px minmax(0,1fr) 42px;gap:10px;align-items:center;margin:12px 0}
.assetProfile .riskCorrelation small{white-space:nowrap}
`}</style><summary><span className="riskTop" style={{display:"grid",gridTemplateColumns:"24px minmax(0,1fr) 18px",width:"100%",alignItems:"center",gap:10}}><svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#8abfff" strokeWidth="1.5"><path d="M3 19V5 M3 19H21 M6 15l4-6 5 4 6-8" strokeLinecap="round" strokeLinejoin="round"/></svg><span className="riskHeading"><b>Profil ryzyka</b><small>Model demonstracyjny</small></span><svg className="riskChevron" viewBox="0 0 20 20" width="18" height="18"><path d="m5 7 5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.7"/></svg></span><span className="riskPreview"><span className="riskMetric"><small>Zmienność roczna</small><strong>{pct(risk.vol).slice(1)}</strong></span><svg viewBox="0 0 100 52" aria-hidden="true"><path d="M7 46 A43 43 0 0 1 93 46" fill="none" stroke="#263b50" strokeWidth="5" strokeLinecap="round"/><path d="M7 46 A43 43 0 0 1 93 46" fill="none" stroke="#80baff" strokeWidth="5" strokeLinecap="round" pathLength="100" strokeDasharray={Math.min(100,Math.max(0,risk.vol*100))+" 100"}/></svg></span></summary><div className="riskExpanded"><b style={{fontSize:13}}>Korelacje z aktywami</b><small style={{display:"block",marginTop:5}}>Od −1 (przeciwny kierunek) do +1 (wspólny kierunek)</small>{catalog.map((x,j)=>i!==j&&<div className="riskCorrelation" key={x.id}><small>{x.id}</small><div style={{position:"relative",height:6,background:"#25384b",borderRadius:4}}><span style={{position:"absolute",left:"50%",height:10,top:-2,width:1,background:"#8095aa"}}/><span style={{position:"absolute",left:(rel[j]<0?50+rel[j]*50:50)+"%",width:Math.abs(rel[j])*50+"%",height:6,borderRadius:4,background:"#77b5f5"}}/></div><small style={{textAlign:"right"}}>{rel[j].toFixed(2)}</small></div>)}</div></details>
 <section className="assetDeepDive">
 <style>{`
 .assetDeepDive{display:grid;gap:9px;margin:18px 0}
 .assetDeepDive .deepHeading{font-size:15px;font-weight:650;letter-spacing:-.02em;margin:0 0 3px}
 .assetDeepDive .deepCard{display:grid!important;grid-template-columns:42px minmax(0,1fr) 18px;align-items:center;gap:12px;width:100%;text-align:left!important;padding:14px 12px!important;border:1px solid #253b50!important;border-radius:14px;background:radial-gradient(ellipse at 0% 0%,#142c43,#0b1928 75%)!important;color:#e8f1ff;min-height:84px}
 .assetDeepDive .deepIcon{display:grid;place-items:center;width:42px;height:42px;border-radius:11px;background:#18334e;color:#8abfff}
 .assetDeepDive .deepIcon svg{width:24px;height:24px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
 .assetDeepDive .deepCopy{display:grid;gap:5px;min-width:0}
 .assetDeepDive .deepCopy b{font-size:14px;line-height:1.25;font-weight:600;letter-spacing:-.015em}
 .assetDeepDive .deepCopy small{font-size:12px;line-height:1.4;color:#9eb2c8}
 .assetDeepDive .deepArrow{color:#8abfff;font-size:23px}
 .assetDeepDive .deepCard:active{background:#17334b!important}
 `}</style>
 <h3 className="deepHeading">Poznaj ryzyko i potencjał</h3>
 {[
 {title:"Analizuj aktywo z AI",note:"Poznaj potencjał, zagrożenia i znaczenie dla Twojego portfela.",path:"M12 2l2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5z M19 3v4 M17 5h4",open:()=>window.dispatchEvent(new CustomEvent("clarity-analyze-asset",{detail:"Przeanalizuj "+a.name+" ("+a.id+") w kontekście mojego portfela. "+(quote?.price_usd!=null?"Ostatnia dostępna cena: "+quote.price_usd+" USD, źródło: "+(quote.source||"nieznane")+", czas: "+(quote.observed_at||"nieznany")+". ":"Brak potwierdzonej ceny. ")+(own?"Posiadam "+p.units[i]+" jednostek. ":"")+"Oceń potencjał, ryzyka, wydarzenia i dywersyfikację. Oddziel fakty od hipotez, nie wymyślaj danych ani prognoz."}))},
 {title:"Wydarzenia i analogie",note:"Sprawdź, jak podobne sytuacje wpływały na rynek.",path:"M3 5h18v14H3z M7 9h10 M7 13h6 M7 16h8",open:()=>location.hash="impact"},
 {title:"Stres rynkowy i sentyment",note:"Zrozum zmienność i sygnały presji rynkowej.",path:"M3 17a9 9 0 0 1 18 0 M12 17l5-6 M5 17h2 M17 17h2",open:()=>location.hash="stress"},
 {title:"Wpływ na Twój portfel",note:"Zbadaj zmianę alokacji, ryzyka i dywersyfikacji.",path:"M4 20V12h4v8 M10 20V7h4v13 M16 20V3h4v17",open:()=>{window.dispatchEvent(new CustomEvent("pickasset",{detail:i}));location.hash="sim"}}
 ].map(item=><button key={item.title} className="deepCard" onClick={()=>{ref.current?.close();item.open()}}><span className="deepIcon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d={item.path}/></svg></span><span className="deepCopy"><b>{item.title}</b><small>{item.note}</small></span><span className="deepArrow" aria-hidden="true">›</span></button>)}
 </section>
 <div className="assetFooter"><button className="primary" onClick={()=>{ref.current?.close();if(onChoose)onChoose();else {window.dispatchEvent(new CustomEvent("pickasset",{detail:i}));location.hash="search"}}}>Dodaj transakcję · {a.id}</button></div>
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

export type MarketQuote = {price_usd:number|null;status:string;source?:string;observed_at?:string};
export async function loadMarketQuotes(ids:string):Promise<Record<string,MarketQuote>> {
 const unique=[...new Set(ids.split(",").filter(Boolean))];
 const quotes:Record<string,MarketQuote>={};
 for(let i=0;i<unique.length;i+=50){
  const batch=unique.slice(i,i+50);
  const result=location.hostname.endsWith(".vercel.app") ? await fetch("/api/market-quotes?ids="+encodeURIComponent(batch.join(",")),{signal:AbortSignal.timeout(25000)}).then(r=>{if(!r.ok)throw Error("Notowania niedostępne");return r.json();}) : await api("live/dashboard-quotes?ids="+encodeURIComponent(batch.join(",")));
  for(const id of batch){
   const q=result.quotes?.[id];
   if(q&&["success","stale","demo"].includes(q.status)&&typeof q.price_usd==="number"&&Number.isFinite(q.price_usd)&&q.price_usd>0)quotes[id]=q;
  }
 }
 return quotes;
}
export function useProviderQuote(id:string) {
 const [quote,setQuote]=useState<MarketQuote|null>(null);
 useEffect(()=>{
  let alive=true; let timer:ReturnType<typeof setTimeout>;
  setQuote(null);
  async function load(){
   try {const rows=await loadMarketQuotes(id);if(alive)setQuote(rows[id]??null);}
   catch {if(alive)setQuote(null);}
   finally {if(alive)timer=setTimeout(load,300000);}
  }
  void load();return ()=>{alive=false;clearTimeout(timer);};
 },[id]);
 return quote;
}
export function QuotePrice({id}:{id:string}){
 const q=useProviderQuote(id);
 return <span>{q?.price_usd!=null&&Number.isFinite(q.price_usd)?new Intl.NumberFormat("en-US",{style:"currency",currency:"USD"}).format(q.price_usd):"—"}{q?.status==="stale"&&<small>Ostatnie notowanie</small>}{q?.status==="demo"&&<small>Demo</small>}</span>;
}
function ProviderQuote({id}:{id:string}){
 const q=useProviderQuote(id);
 return <small>{q?.price_usd!=null ? [q.source,q.observed_at,q.status==="stale"?"Ostatnie notowanie":""].filter(Boolean).join(" · "):"Brak potwierdzonego notowania"}</small>;
}
