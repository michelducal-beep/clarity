import {media} from "./Identity"
import {useId, useState} from "react";
import {catalog} from "./risk.js";
import "./stories.css";

const format = new Intl.NumberFormat("pl-PL",{style:"percent",maximumFractionDigits:2});
const pct=(v:number)=>format.format(v);
const colors=["#70b5ff","#62dfbd","#ffbc78"];
const label=["Polityka pieniężna","Wyniki spółki","Rynek cyfrowy"];

export function Artwork({index,wide=false}:{index:number;wide?:boolean}) {
  const id=useId().replace(/:/g,"");
  if(index>=0&&index<=2)return <span className={wide?"visual wide":"visual"}>{media(["Fed","NVIDIA","BTC"][index])}</span>
  const category=index>=3&&index<=5?index-3:colors[index]?index:0;
  return <svg className={'editorial'+(wide?' wide':'')} viewBox={wide?"-90 0 280 100":"0 0 100 100"} preserveAspectRatio="xMidYMid slice" role="img" aria-label={label[category]} style={{color:colors[category]}}>
    <defs>
      <radialGradient id={id} cx="50%" cy="90%" r="85%">
        <stop stopColor="currentColor" stopOpacity=".4"/><stop offset="1" stopColor="currentColor" stopOpacity=".04"/>
      </radialGradient>
    </defs>
    <rect x="-200" width="500" height="100" fill={'url(#'+id+')'}/>
    <g stroke="currentColor" fill="none">
      {Array.from({length:14},(_,i)=><ellipse key={i} cx="50" cy={55+i*2} rx={48+i*9} ry={41-i*2} strokeOpacity=".16" transform="rotate(-20 50 50)"/>)}
      {category===0?<g transform="translate(-8 4) skewY(-6)" fill="#112239" strokeWidth="1.5">
        <path d="M16 39L58 17L100 39V44H16Z M14 79H102V85H14Z M18 74H98V79H18Z"/>
        <path d="M31 36L58 23L85 36Z"/>
        {[24,39,54,69,84].map(x=><path key={x} d={'M'+x+' 44h8l1 30h-10z m4 3v24'}/>)}
      </g>:category===1?<g transform="translate(50 48) scale(1 .72) rotate(-35)" fill="#102a2b" strokeWidth="1.5">
        {[20,10,0].map(y=><g key={y} transform={'translate(0 '+y+')'}>
          <rect x="-30" y="-30" rx="4" width="60" height="60"/>
          <rect x="-21" y="-21" width="42" height="42" fill="currentColor" fillOpacity=".25"/>
        </g>)}
        {[-14,-7,0,7,14].map(x=><path key={x} d={'M'+x+' -30v-10 M30 '+x+'h10 M-30 '+x+'h-10'}/>)}
      </g>:<g transform="rotate(18 50 50)" strokeWidth="2" fill="#362710">
        <ellipse cx="46" cy="50" rx="30" ry="36"/><ellipse cx="52" cy="50" rx="30" ry="36"/>
        <ellipse cx="52" cy="50" rx="26" ry="32" strokeDasharray="1 2"/>
        <path d="M40 35H55C70 35 70 49 55 49H46M54 49C71 49 71 65 54 65H40M46 35V65M49 29V35M56 29V35M49 65V71M56 65V71" strokeWidth="4" fill="none"/>
      </g>}
    </g>
  </svg>;
}

export function Fork({scenarios}:{scenarios:string[]}){
  const [picked,select]=useState(0);
  if(!scenarios.length) return <p>Brak scenariuszy dla tej kategorii.</p>;
  return <div className="storyFork">
    {scenarios.length===2 && <svg viewBox="0 0 300 84" aria-hidden="true">
      <path d="M20 42H280" stroke="#30455b" strokeDasharray="3 5"/>
      {[16,68].map((y,i)=><g key={i} opacity={i===picked?1:.53}>
        <path d={'M22 42H79C150 42 140 '+y+' 221 '+y+'H263'} stroke={colors[i]} strokeWidth={i===picked?3:1.6} fill="none"/>
        <circle cx="271" cy={y} r="12" fill={colors[i]}/>
        <text x="271" y={y+4} textAnchor="middle" fill="#070b12" fontSize="12" fontWeight="700">{i?"B":"A"}</text>
      </g>)}
      <circle cx="22" cy="42" r="11" fill="#559cff" fillOpacity=".24"/><circle cx="22" cy="42" r="5" fill="#f3f8ff"/>
    </svg>}
    {scenarios.map((scenario,i)=><button key={i} aria-pressed={i===picked} onClick={()=>select(i)}>
      <b style={{color:colors[i%3]}}>{String.fromCharCode(65+i)}</b>
      <span>{scenario}</span>
    </button>)}
    <small>Warianty jakościowe. Linie pokazują alternatywy bez skali ceny i prawdopodobieństwa.</small>
  </div>
}

export function ImpactMap({links,w,score}:{links:number[];w:number[];score:number}){
  const rows=w.map((weight,i)=>({weight,id:catalog[i].id,direct:links[i]===1,part:weight*links[i]})).filter(x=>x.part>0).sort((a,b)=>b.part-a.part);
  const [chosen,pick]=useState("");
  const focus=rows.find(x=>x.id===chosen)??rows[0];
  return <div className="storyImpact">
    <div className="storyHead">
      <svg viewBox="0 0 96 96" aria-label={'Znaczenie '+score+' na 100'} role="img">
        <circle cx="48" cy="48" r="41" stroke="#22344c" strokeWidth="6" fill="none"/>
        <circle cx="48" cy="48" r="41" stroke="#70b5ff" strokeWidth="6" fill="none" pathLength="100" strokeDasharray={score+" 100"} transform="rotate(-90 48 48)"/>
        <text x="48" y="52" fill="white" textAnchor="middle" fontSize="26" fontWeight="600">{score}</text>
        <text x="48" y="67" fill="#afc0d8" textAnchor="middle" fontSize="11">/ 100</text>
      </svg>
      <div><small>Znaczenie dla portfela · demo</small><strong>{pct(rows.reduce((acc,r)=>acc+r.weight,0))}</strong>powiązanych pozycji wg wartości</div>
    </div>
    {rows.map(x=><button key={x.id} aria-pressed={x===focus} onClick={()=>pick(x.id)}>
      <span>{x.id}</span>
      <span><small>{x.direct?"Bezpośrednio":"Pośrednio"}</small>
      <i><i style={{width:pctWidth(x.weight),background:x.direct?colors[0]:colors[1]}}/></i></span>
      {pct(x.weight)}
    </button>)}
    {focus?<p aria-live="polite">{focus.id} wnosi {pct(focus.part)} do wskaźnika. {focus.direct?"Liczymy całą wagę pozycji.":"Liczymy połowę wagi pozycji."}</p>:<p>Brak powiązanych pozycji w modelu.</p>}
    <small>Powiązania testowe. Kierunek reakcji i sentyment nie zostały oszacowane.</small>
  </div>
}
const pctWidth=(n:number)=>100*n+"%";

type Band={median?:number;range_10_90?:number[];mean?:number};
export function HistoryBand({data}:{data:Band}){
  const {median,range_10_90:range}=data;
  if(median==null||!range||range.length!==2) return null;
  const scale=Math.max(...range.map(Math.abs),1e-10);
  const x=(n:number)=>50+46*n/scale+"%";
  return <div className="storyBand">
    <small>P10 · mediana · P90</small>
    <div><i style={{left:x(range[0]),right:x(-range[1])}}/><b style={{left:x(median)}}/></div>
    <span>{pct(range[0])}<strong>{pct(median)}</strong>{pct(range[1])}</span>
    {data.mean!=null && <p>Średnia · {pct(data.mean)}</p>}
    <small>Środek osi oznacza wynik równy benchmarkowi.</small>
  </div>
}

type Point={event:string;as_of:string;estimate:number;actual?:number};
export function BacktestPaths({data}:{data:{status:string;trace?:Point[];trace_actual?:number[]}}){
  const [cursor,move]=useState<number|null>(null);
  const rows=data.trace?.map((row,i)=>({...row,actual:data.trace_actual?.[i]}));
  if(!rows||rows.length<2)return null;
  const i=Math.min(cursor??rows.length-1,rows.length-1);
  const scale=rows.reduce((m,r)=>Math.max(m,Math.abs(r.estimate),Math.abs(r.actual??0)),1e-10);
  const x=(j:number)=>8+284*j/(rows.length-1);
  const y=(n:number)=>60-52*n/scale;
  const point=rows[i];
  return <div className="storyBack">
    <h2>Zwrot ponad benchmark</h2>
    <small>{new Date(point.as_of).toLocaleDateString("pl-PL")} · {point.event}</small>
    <div aria-live="polite">Mediana analogii <b>{pct(point.estimate)}</b>
      {point.actual!=null&&<> · Wynik <strong>{pct(point.actual)}</strong></>}
    </div>
    <svg viewBox="0 0 300 120" aria-label="Wyniki kolejnych zdarzeń i mediany wcześniejszych analogii" role="img"
      onPointerMove={e=>{const box=e.currentTarget.getBoundingClientRect();move(Math.max(0,Math.min(rows.length-1,Math.round(((e.clientX-box.left)/box.width*300-8)/284*(rows.length-1)))));}}>
      <path d="M8 60H292" stroke="#64829e" strokeDasharray="3 4"/>
      {(["estimate","actual"] as const).map((field,k)=>rows.every(r=>r[field]!=null)&&<polyline key={field} points={rows.map((r,j)=>x(j)+","+y(r[field]!)).join(" ")} fill="none" stroke={colors[k]} strokeWidth="1.7"/>)}
      <path d={"M"+x(i)+" 0v120"} stroke="white" strokeOpacity=".6"/>
      <circle cx={x(i)} cy={y(point.estimate)} r="4" fill={colors[0]}/>
      {point.actual!=null&&<circle cx={x(i)} cy={y(point.actual)} r="4" fill={colors[1]}/>}
    </svg>
    <input type="range" min="0" max={rows.length-1} value={i} onChange={e=>move(+e.target.value)} aria-label="Zdarzenie w próbie"/>
    <small>Kolejne zdarzenia w próbie · linia przerywana oznacza 0%. Brak ścieżek wewnątrz okien do pomiaru obsunięcia i czasu odrobienia strat.</small>
  </div>;
}
