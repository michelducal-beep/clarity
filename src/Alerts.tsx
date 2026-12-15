import { useEffect, useState } from "react";
import { defaultPrefs, localNotices, mergeNotices } from "./alerts-utils.js";
import { stats } from "./risk.js";
type Notice = {
  id: string;
  text: string;
  priority: number;
  read: boolean;
  day: string;
};
type Prefs = typeof defaultPrefs;
type Box = {
  rows: Notice[];
  prefs: Prefs;
  prev?: { w: number[]; vol: number };
};
function load(key: string): Box {
  try {
    const x = JSON.parse(localStorage.getItem(key) || "null");
    if (
      x &&
      Array.isArray(x.rows) &&
      x.prefs &&
      (!x.prev || Array.isArray(x.prev.w))
    )
      return x;
  } catch {}
  return { rows: [], prefs: defaultPrefs };
}
export function useInbox(book: string, w: number[], own: boolean) {
  const storage = "clarity.alerts.v1." + book;
  const [box, update] = useState(() => load(storage));
  const [error, warn] = useState(false);
  function commit(next: Box) {
    try {
      localStorage.setItem(storage, JSON.stringify(next));
      warn(false);
    } catch {
      warn(true);
    }
    update(next);
  }
  useEffect(() => {
    const prevBox = load(storage);
    const vol = stats(w).vol;
    const day = new Date().toISOString();
    const rows = own
      ? mergeNotices(
          prevBox.rows,
          localNotices(prevBox.prev, w, vol, prevBox.prefs),
          prevBox.prefs,
          day,
        )
      : prevBox.rows;
    commit({ ...prevBox, rows, prev: own ? { w, vol } : undefined });
    function incoming(e: Event) {
      const current = load(storage);
      const items = (e as CustomEvent).detail;
      commit({
        ...current,
        rows: mergeNotices(
          current.rows,
          items,
          current.prefs,
          new Date().toISOString(),
        ),
      });
    }
    window.addEventListener("clarity-update", incoming);
    return () => window.removeEventListener("clarity-update", incoming);
  }, [storage, w, own]);
  const unread = box.rows.filter((x) => !x.read).length;
  function mark(id?: string) {
    commit({
      ...box,
      rows: box.rows.map((n) =>
        !id || id === n.id ? { ...n, read: true } : n,
      ),
    });
  }
  function change(key: keyof Prefs, value: number | boolean) {
    const prefs = { ...box.prefs, [key]: value };
    const rows = own
      ? mergeNotices(
          box.rows,
          localNotices(null, w, stats(w).vol, prefs),
          prefs,
          new Date().toISOString(),
        )
      : box.rows;
    commit({ ...box, prefs, rows });
  }
  const fields = [
    ["importance", "Minimalne znaczenie wiadomości"],
    ["concentration", "Największa pozycja (%)"],
    ["risk", "Roczna zmienność (%)"],
    ["change", "Zmiana wag (%)"],
  ] as const;
  const view = (
    <>
      <h2>Nieprzeczytane · {unread}</h2>
      {error && <p role="alert">Brak zapisu powiadomień na urządzeniu.</p>}
      <details>
        <summary>Progi i preferencje</summary>
        {fields.map(([k, label]) => (
          <label key={k}>
            {label} · {box.prefs[k]}
            <input
              type="range"
              min="1"
              max="100"
              value={box.prefs[k]}
              onChange={(e) => change(k, +e.target.value)}
            />
          </label>
        ))}
        <label>
          <input
            type="checkbox"
            checked={box.prefs.macro}
            onChange={(e) => change("macro", e.target.checked)}
          />{" "}
          Uwzględnij makro także poniżej progu
        </label>
        <small>
          Analiza lokalna po operacji lub pobraniu wiadomości. Wykorzystuje ceny
          demonstracyjne. Lista obejmuje 100 ostatnich alertów dla wybranego
          portfela.
        </small>
      </details>
      {unread > 0 && (
        <button onClick={() => mark()}>
          Oznacz wszystkie jako przeczytane
        </button>
      )}
      <div className="scroll">
        {[...box.rows]
          .sort(
            (a, b) =>
              Number(a.read) - Number(b.read) || b.priority - a.priority,
          )
          .map((n) => (
            <div className="card scenario" key={n.id}>
              <small>
                {n.priority === 2 ? "Podwyższony" : "Zwykły"} ·{" "}
                {new Date(n.day).toLocaleString("pl")}
              </small>
              <p>{n.text}</p>
              {n.read ? (
                <small>Przeczytane</small>
              ) : (
                <button onClick={() => mark(n.id)}>
                  Oznacz jako przeczytane
                </button>
              )}
            </div>
          ))}
        {!box.rows.length && (
          <p className="muted">
            Brak alertów. Poniżej znajdziesz przykładowe wydarzenia i archiwum
            serwera.
          </p>
        )}
      </div>
    </>
  );
  return { unread, view };
}
