import { Fragment, useMemo, useState } from "react";
import { catalog } from "./risk.js";
import { diversity } from "./diversification.js";
import "./atlas.css";

const views = ["Aktywa", "Sektory", "Geografia", "Waluty", "Ryzyko", "Korelacje"];
const ink = ["#599fff", "#50debd", "#ffba6b", "#af9aff", "#80d9ff", "#fc909b"];
const assetClass: Record<string,string> = {
  SPY:"ETF akcyjny", VWCE:"ETF akcyjny", GLD:"Złoto", BTC:"Krypto",
  AAPL:"Akcje", NVDA:"Akcje"
};
const pct = (v:number) => v.toLocaleString("pl-PL", {style:"percent",maximumFractionDigits:1});
const fmt = (v:number) => v.toLocaleString("pl-PL", {minimumFractionDigits:2,maximumFractionDigits:2});
type Slice = { label:string; amount:number; tone:string };
type Box = {x:number; y:number; width:number; height:number};
type ChartProps = { entries:Slice[]; active:number; pick:(n:number)=>void };

// Partition actual area in two along the longest side at the closest weight midpoint.
function partition(rows:Slice[], box:Box):Box[] {
  if (rows.length <= 1) return rows.length ? [box] : [];
  const total = rows.reduce((v,r)=>v+r.amount,0);
  let split = 1, used = rows[0].amount;
  while(split < rows.length - 1 &&
    Math.abs(used + rows[split].amount - total/2) < Math.abs(used-total/2)) {
    used += rows[split++].amount;
  }
  const a = {...box}, b = {...box};
  if(box.width >= box.height) {
    a.width *= used/total;
    b.width -= a.width;
    b.x += a.width;
  } else {
    a.height *= used/total;
    b.height -= a.height;
    b.y += a.height;
  }
  return [...partition(rows.slice(0,split),a), ...partition(rows.slice(split),b)];
}

function Tree({entries, active, pick}:ChartProps) {
  const boxes = partition(entries,{x:0,y:0,width:320,height:175});
  return <div className="at-tree">
    {boxes.map(({x,y,width,height},i)=>{
      const item = entries[i];
      return <button key={item.label} aria-label={item.label+" "+pct(item.amount)} aria-pressed={i===active}
        onClick={()=>pick(i)} style={{
          left:x/3.2+"%", top:y/1.75+"%", width:width/3.2+"%", height:height/1.75+"%",
          backgroundColor:item.tone
        }}>
        {height>=32 && width>item.label.length*9+10 && <b>{item.label}</b>}
        {height>=59 && width>74 && <span>{pct(item.amount)}</span>}
      </button>;
    })}
  </div>;
}

function Wheel({entries, active, pick}:ChartProps) {
  let offset = 0;
  return <svg className="at-wheel" viewBox="0 0 160 160" aria-hidden="true">
    <circle cx="80" cy="80" r="55" fill="none" stroke="#1b2636" strokeWidth="17"/>
    {entries.map(({tone,amount,label},i)=>{
      const start = offset;
      offset += amount*100;
      const length = amount*100 - (entries.length===1 ? 0 : Math.min(.85,amount*10));
      return <circle key={label} cx="80" cy="80" r="55" fill="none"
        transform="rotate(-90 80 80)" stroke={tone} pathLength="100"
        strokeWidth={i===active?22:14} strokeDasharray={length+" "+(100-length)}
        strokeDashoffset={-start} onClick={()=>pick(i)} opacity={i===active?1:.8}/>;
    })}
    {Array.from({length:60},(_,i)=><path key={i} d={i%5===0?"M80 3v6":"M80 5v3"} stroke={i%5===0?"#879bb7":"#3f5069"} transform={"rotate("+i*6+" 80 80)"}/>)}
    <text x="80" y="77" textAnchor="middle" fill="#f3f8ff" fontSize="18" fontWeight="650">{pct(entries[active].amount)}</text>
    <text x="80" y="95" textAnchor="middle" fill="#aebed5" fontSize="10">{entries[active].label}</text>
  </svg>;
}

function Allocation({entries}: {entries:Slice[]}) {
  const [tile, change] = useState(false);
  const [idx, pick] = useState(0);
  const active = Math.min(idx, entries.length-1);
  const props = {entries,active,pick};
  if (!entries.length) return <p>Brak danych o strukturze.</p>;
  return <>
    <div className="at-choice">
      <span>{entries[active].label} · {pct(entries[active].amount)}</span>
      <button onClick={()=>change(!tile)}>{tile?"Pierścień":"Mapa udziałów"}
        <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5">
          {tile?<circle cx="8" cy="8" r="5" strokeWidth="3"/>:<path d="M1 1h14v14H1ZM8 1v14M8 7h7"/>}
        </svg>
      </button>
    </div>
    <div className={tile?"at-block":"at-allocation"}>
      {tile?<Tree {...props}/>:<Wheel {...props}/>}
      <div className="at-key">
        {entries.map(({label,tone,amount},i)=><button key={label} aria-pressed={i===active} onClick={()=>pick(i)}>
          <i style={{background:tone}}/><span>{label}</span><b>{pct(amount)}</b>
        </button>)}
      </div>
    </div>
  </>;
}

function Matrix({corr, ids}:{corr:number[][];ids:number[]}) {
  const owned = ids.length>1;
  const [all,toggle]=useState(!owned);
  const range = all || !owned ? catalog.map((_,i)=>i) : ids;
  const [pair,choose]=useState<number[]>([]);
  const a=range.includes(pair[0])?pair[0]:range[0];
  const b=range.includes(pair[1])?pair[1]:range[1];
  const value=corr[a][b];
  return <>
    <div className="at-choice">
      <span>{catalog[a].id} × {catalog[b].id} · {fmt(value)}</span>
      {owned && <button aria-pressed={all} onClick={()=>{choose([]);toggle(!all)}}>{all?"Tylko portfel":"Cały rynek demo"}</button>}
    </div>
    {!owned && <small>Jedna pozycja w portfelu. Porównanie całego rynku demo.</small>}
    <div className="at-grid" style={{gridTemplateColumns:"38px repeat("+range.length+", minmax(0,1fr))"}}>
      <span/>
      {range.map(i=><span key={i}>{catalog[i].id}</span>)}
      {range.map(i=><Fragment key={i}>
        <span>{catalog[i].id}</span>
        {range.map(j=>{
          const v=corr[i][j];
          return <button key={j} aria-label={catalog[i].id+" i "+catalog[j].id+" "+fmt(v)} aria-pressed={a===i&&b===j}
            style={{backgroundColor:v>=0?"rgba(44,118,232,"+(.09+.65*v)+")":"rgba(223,129,61,"+(.09-.6*v)+")"}}
            onClick={()=>choose([i,j])}>{i===j?"1":fmt(v).replace(/^(-?)0,/, "$1,")}</button>;
        })}
      </Fragment>)}
    </div>
    <div className="at-scale">−1<i/>0<i/>+1</div>
    <p>{a===b?"Wybrano ten sam instrument.":value>0?"Dodatnia zależność dziennych zwrotów.":value<0?"Ujemna zależność dziennych zwrotów.":"Brak zależności liniowej."} Korelacja Pearsona z 504 sesji demo.</p>
  </>;
}

function Risk({ids,w,parts,vol}:{ids:number[];w:number[];parts:number[];vol:number}) {
  if(!vol) return <p>Brak zmienności. Nie można obliczyć udziałów w ryzyku.</p>;
  const order=[...ids].sort((a,b)=>Math.abs(parts[b])-Math.abs(parts[a]));
  const peak=Math.max(1,...parts.map(x=>Math.abs(x)/vol));
  const top=order[0];
  return <>
    <div className="at-guide"><i/>Waga kapitału<i/>Wkład w ryzyko</div>
    {order.map(i=>{
      const v=parts[i]/vol;
      return <div key={i} className="at-contribution">
        <b>{catalog[i].id}</b>
        <span><i style={{width:w[i]*100/peak+"%"}}/><i style={{width:Math.abs(v)*100/peak+"%",background:v<0?"#ffbb7a":undefined}}/></span>
        <span>{pct(w[i])}<br/><b>{pct(v)}</b></span>
      </div>;
    })}
    <p>Największy bezwzględny wkład ma {catalog[top].id} ({fmt(parts[top]*100)} p.p.). Łączna zmienność roczna wynosi {pct(vol)}. Długość paska pokazuje wielkość wkładu, znak minus oznacza redukcję ryzyka.</p>
  </>;
}

export function Atlas({w,initial=0}:{w:number[],initial?:0|4|5}) {
  const [view,set] = useState<number>(initial);
  const report = useMemo(()=>diversity(w),[w]);
  const ids = w.flatMap((x,i)=>x>0?[i]:[]);
  const groups = report.breakdown[view-1];
  const entries:Slice[] = groups ? Object.entries(groups.groups).map(([label,v],i)=>({label,amount:Number(v),tone:ink[i]})) :
    ids.map(i=>({label:catalog[i].id,amount:w[i],tone:ink[i]}));
  if(groups && groups.coverage < 1-1e-8) entries.push({label:"Nieznane",amount:1-groups.coverage,tone:"#8294ac"});
  entries.sort((a,b)=>b.amount-a.amount);
  const classes = new Map<string,number>();
  ids.forEach(i=>{
    const label=assetClass[catalog[i].id];
    classes.set(label, (classes.get(label) || 0)+w[i]);
  });
  const lead=entries[0];
  return <section className="atlas" aria-label="Struktura portfela">
    <h2>Struktura portfela</h2>
    <div className="at-views" role="group" aria-label="Perspektywa analizy">
      {views.map((v,i)=><button key={v} onClick={()=>set(i)} aria-pressed={i===view}>{v}</button>)}
    </div>
    {view===5?<Matrix corr={report.risk.corr} ids={ids}/>:view===4?
      <Risk ids={ids} w={w} parts={report.risk.parts} vol={report.risk.vol}/>:
      <Allocation key={view} entries={entries}/>}
    {view===0 && lead && <>
      <div className="at-classes">{Array.from(classes).map(([name,v])=><span key={name}>{name} <b>{pct(v)}</b></span>)}</div>
      <p>{lead.label} ma największy udział w kapitale. {ids.length===1?"Całe ryzyko zależy od jednej pozycji.":"Porównaj udziały w ryzyku przed oceną koncentracji."}</p>
    </>}
    {groups && <p>Pokrycie {pct(groups.coverage)} · {view===3?"Waluta notowania nie mierzy pełnego ryzyka walutowego.":"Modelowy skład ETF. Nieznana część pozostaje w portfelu."}</p>}
  </section>;
}
