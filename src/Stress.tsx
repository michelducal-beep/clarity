import {useMemo,useState} from "react";
import {catalog,market} from "./risk.js";
import {pressure} from "./stress-utils.js";
import {api} from "./services.js";
import "./stress.css";

type Props={w:number[]};
type Series={rank:number;downside:number;decline:number;change:number}[];
const assets=catalog.map((a,i)=>({name:a.id,data:pressure(market.map(row=>row[i]))}));
const percent=(n:number)=>n.toLocaleString("pl",{style:"percent",maximumFractionDigits:2});
const tint=(v:number)=>v>=80?"#ffc07c":v<30?"#60dbbf":"#6daeff";
function basket(w:number[]){
  return pressure(market.map(row=>row.reduce((s,r,i)=>s+r*w[i],0)));
}
function Trace({rows}:{rows:Series}){
  const points=rows.map(({rank},i)=>i*300/(rows.length-1)+","+(100-rank)).join(" ");
  return <svg viewBox="0 -3 300 106" aria-hidden="true" preserveAspectRatio="none">
    <polygon points={"0,100 "+points+" 300,100"} fill="#559cff" opacity=".13"/>
    <polyline points={points} fill="none" stroke="#69adff" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
  </svg>
}
function Orbit({value}:{value:number}){
  return <svg viewBox="0 0 100 100" aria-hidden="true">
    <circle cx="50" cy="50" r="46" fill="none" stroke="#435571" strokeWidth="5" strokeDasharray="1 3.014"/>
    <circle cx="50" cy="50" r="36" fill="none" stroke="#202e44" strokeWidth="7"/>
    <circle cx="50" cy="50" r="36" fill="none" stroke={tint(value)} strokeWidth="7" strokeLinecap="round" pathLength="100" strokeDasharray={value+" 100"} transform="rotate(-90 50 50)"/>
    <text x="50" y="59" fontSize="26" fontWeight="600" textAnchor="middle" fill="#eef5ff">{Math.round(value)}%</text>
  </svg>
}
export function Pulse({w}:Props){
  const data=useMemo(()=>basket(w),[w]);
  const last=data.at(-1);
  if(!last)return <small>Brak historii dla stresu cenowego</small>;
  return <button className="cpulse" onClick={()=>location.hash="stress"}>
    <Orbit value={last.rank}/><span>Stres cenowy · demo<small>Wyższy niż w {Math.round(last.rank)}% okien</small></span>
    <Trace rows={data.slice(-42)}/><span aria-hidden="true">›</span>
  </button>
}
function ProviderStress({positions}:{positions:Record<string,number>}){
  const [busy,setBusy]=useState(false),[result,setResult]=useState("");
  async function check(){
    setBusy(true);setResult("");
    try{
      const data=await api("live/dashboard-risk",{visible_positions:positions});
      const score=data.metrics?.stress_score;
      if(data.status!=="success"||typeof score!=="number"||!Number.isFinite(score)){
        setResult("Brak aktualnej, wystarczająco długiej historii do wyznaczenia stresu.");
      }else{
        const sources=Array.from(new Set(Object.values(data.sources??{}).map(v=>(v as {source?:string}).source).filter(Boolean))).join(", ");
        setResult("Stres cenowy na danych dostawców: "+score.toFixed(1)+"/100 · "+data.observations+" obserwacji · "+data.as_of+" · "+sources+
          ". Ranga 21-sesyjnego ryzyka spadków względem maksymalnie 252 wcześniejszych okien (co najmniej 60, remisy z wagą ½). Bieżące stałe wagi USD. Nie oznacza prawdopodobieństwa spadku ani emocji inwestorów.");
      }
    }catch{setResult("Brak połączenia z API rzeczywistych danych.")}
    finally{setBusy(false)}
  }
  return <section><button className="full" disabled={busy} onClick={check}>{busy?"Pobieranie danych…":"Sprawdź stres na danych dostawców"}</button>{result&&<p role="status">{result}</p>}</section>;
}
export function Stress({w,positions}:Props&{positions:Record<string,number>}){
  const own=useMemo(()=>basket(w),[w]);
  const sets=[{name:"Portfel",data:own},...assets];
  const [idx,select]=useState(0);
  const [period,range]=useState(63);
  const [offset,move]=useState(0);
  const rows=sets[idx].data.slice(-period);
  const pos=rows.length-1-offset;
  const point=rows[pos];
  if(!point)return <p>Za mało danych do porównania stresu cenowego.</p>;
  const prior=sets[idx].data.at(-22-offset);
  const delta=prior?point.rank-prior.rank:null;
  function choose(n:number){select(n);move(0)}
  return <div className="cstress">
    <h2>Stres cenowy</h2>
    <small>Historia syntetyczna · 21 sesji względem poprzednich 252 okien</small>
    <div className="csegments">{[0,2,4].map((n,i)=><button key={n} aria-pressed={idx===n} onClick={()=>choose(n)}>{["Portfel","Akcje · SPY","Krypto · BTC"][i]}</button>)}</div>
    <div className="cfocus">
      <Orbit value={point.rank}/>
      <div><small>{sets[idx].name} · {offset?"−"+offset+" sesji":"ostatnia sesja"}</small>
      <strong>Wyższy niż w {Math.round(point.rank)}% okien</strong>
      <small>{delta!==null?((delta>0?"+":"")+delta.toFixed(1)+" pp względem 21 sesji temu"):"Brak porównania"}</small></div>
    </div>
    <div className="ctrace"><Trace rows={rows}/><i style={{left:100*pos/(rows.length-1)+"%",top:((103-point.rank)/106)*100+"%"}}/></div>
    <input type="range" min="0" max={rows.length-1} aria-label="Sesja porównania stresu" value={pos} onChange={e=>move(rows.length-1-Number(e.target.value))}/>
    <div className="csegments">{[21,63,126,231].map(n=><button key={n} aria-pressed={n===period} onClick={()=>{range(n);move(0)}}>{n} sesji</button>)}</div>
    <div className="cfacts"><span>Spadki<b>{point.decline} / 21</b></span><span>Ryzyko w dół<b>{percent(point.downside)}</b></span><span>Zwrot<b>{percent(point.change)}</b></span></div>
    <h2>Mapa stresu</h2>
    <small>12 ostatnich tygodni po 5 sesji · jaśniej oznacza większy stres</small>
    {assets.map(({name,data},i)=><button key={name} className="cheat" aria-pressed={idx===i+1} onClick={()=>choose(i+1)}>
      {name}<span aria-hidden="true">{Array.from({length:12},(_,j)=>{
        const value=data.at(-1-(11-j)*5)!.rank;
        return <i key={j} style={{opacity:.2+.008*value,background:tint(value)}}/>
      })}</span><b>{Math.round(data.at(-1)!.rank)}%</b>
    </button>)}
    <ProviderStress key={JSON.stringify(positions)} positions={positions}/>
    <h2>Sentyment inwestorów</h2>
    <p>Brak pomiaru strachu i euforii. Same ceny nie pozwalają ustalić nastroju ani powiązać go z konkretnym wydarzeniem.</p>
    <button className="full" onClick={()=>location.hash="impact"}>Przejdź do wydarzeń →</button>
    <details><summary>Jak odczytać wynik?</summary>
      <p>Ryzyko w dół to pierwiastek średniej kwadratów dziennych strat z 21 sesji. Dni bez strat mają wartość zero. Porównujemy wynik z 252 poprzednimi oknami tej samej serii, licząc odsetek ściśle niższych wyników. Okna nakładają się. To pozycja w historii, nie prawdopodobieństwo spadku.</p>
      <p>SPY i BTC są pojedynczymi przykładami rynków. Wskaźnik portfela używa stałych wag demo. Kolory rozdzielają zakresy poniżej 30%, od 30% do poniżej 80% oraz od 80%. To progi wizualne, bez kalibracji rynkowej.</p>
    </details>
  </div>
}
