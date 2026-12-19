import {useState} from "react";
import {api} from "./services.js";
import {historicalLedgerNAV,pln} from "./portfolio.js";
import type {Trade} from "./Ledger";
type Result=ReturnType<typeof historicalLedgerNAV>;
export function LedgerHistory({trades,mode}:{trades:Trade[];mode:string}) {
  const [result,set]=useState<Result>(),[busy,wait]=useState(false),[error,warn]=useState("");
  async function load(){
    wait(true);warn("");set(undefined);
    try {
      const ids=[...new Set(trades.filter(t=>t.kind==="trade").map(t=>t.id))];
      if(ids.length>50)throw Error("Limit 50 instrumentów w historii.");
      const marks=await api("live/dashboard-history-marks",{ids});
      if(marks.status==="provider_unavailable")throw Error("Brak historycznych notowań lub kursu USD/PLN.");
      set(historicalLedgerNAV(trades,marks));
    } catch(e){warn(e instanceof Error?e.message:"Brak danych");}
    finally{wait(false)}
  }
  const last=result?.points.at(-1);
  return <details>
    <summary>Historia i okresy</summary>
    {mode==="demo"?<small>Historia przykładowego portfela nie jest rzeczywistą historią transakcji.</small>:<>
      <small>Wartość księgi w PLN na koniec dnia (do 366 dni). Do prywatnego API przesyłane są tylko identyfikatory instrumentów; transakcje, jednostki i przepływy pozostają w przeglądarce.</small>
      <button className="card full" disabled={busy||!trades.length} onClick={load}>{busy?"Pobieranie historycznych cen…":"Oblicz historię wyceny"}</button>
      {error&&<p role="alert">{error}</p>}
      {result&&<div role="status">
        <p>Pokrycie: {result.points.length} dni · brak {result.missing.length} dni</p>
        {last?<><p>Ostatnia pełna wycena · {last.at}</p><strong>{pln(last.value)}</strong><p>Wpłaty netto {pln(last.net)} · wynik {pln(last.profit)}</p><p>XIRR: {result.mwr==null?"—":(result.mwr*100).toFixed(2)+"%"} · TWR: brak potwierdzonych wycen przed przepływami</p><details><summary>Ostatnie dostępne wyceny</summary>{result.points.slice(-10).reverse().map(x=><p key={x.at}>{x.at} · {pln(x.value)}</p>)}</details></>:<small>Brak pełnych historycznych wycen. Wymagane datowane transakcje i ceny z właściwych dni.</small>}
        <small>Surowe ceny i kurs USD/PLN · luki bez uzupełniania. Wynik oparty na zadeklarowanych transakcjach, nie na wyciągu brokera.</small>
      </div>}
    </>}
  </details>;
}
