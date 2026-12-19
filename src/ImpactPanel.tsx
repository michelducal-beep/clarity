import {Exposure,Info} from "./Explain";import {matched,Mark} from "./Identity";
import { useEffect, useState } from "react";
import { api } from "./services.js";
import type { Item, Detail, Book } from "./Live";
import { media, rank } from "./Identity";
export function Band({ context }: { context?: Detail["context"] }) {
  const row = Object.entries(context?.historical_data ?? {})
    .flatMap(([asset, items]) =>
      Object.values(items).map((m) => ({ asset, ...m })),
    )
    .filter((m) => m.excess_path && m.path_count)
    .sort(
      (a, b) => b.excess_path!.median.length - a.excess_path!.median.length,
    )[0];
  const path = row?.excess_path;
  if (!path)
    return (
      <div className="band empty">
        Brak pełnych ścieżek do porównania z benchmarkiem.
      </div>
    );
  const [lo, hi] = path.band_10_90,
    mid = path.median,
    n = mid.length;
  if (
    n < 2 ||
    lo?.length !== n ||
    hi?.length !== n ||
    !mid.every((v, i) => Number.isFinite(v) && lo[i] <= v && v <= hi[i])
  )
    return <p>Niepełne dane reakcji.</p>;
  const min = Math.min(...lo, 0),
    max = Math.max(...hi, 0);
  const x = (i: number) => 36 + (202 * i) / (n - 1),
    y = (v: number) => 80 - (68 * (v - min)) / (max - min || 1);
  const pts = (vs: number[]) => vs.map((v, i) => x(i) + "," + y(v));
  return (
    <div className="band">
      <small>
        {row.asset} względem {row.benchmark} · n={row.path_count} · pp.
      </small>
      <svg
        role="img"
        aria-label="Nadwyżka względem benchmarku w punktach procentowych"
        viewBox="0 0 330 102"
        fill="#d2e6fc"
        fontSize="11"
      >
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <path stroke="#203447" d={"M36 " + (80 - 68 * t) + "H238"} />
            <text x="0" y={83 - 68 * t}>
              {((min + (max - min) * t) * 100).toFixed(1)}
            </text>
            <text x={x(Math.round(t * (n - 1)))} textAnchor="middle" y="98">
              D+{Math.round(t * (n - 1))}
            </text>
          </g>
        ))}
        <polygon
          points={[...pts(lo), ...pts(hi).reverse()].join(" ")}
          fill="#126db5"
          opacity=".53"
        />
        <polyline
          stroke="white"
          fill="none"
          strokeWidth="2"
          points={pts(mid).join(" ")}
        />
        <text x="250" y="35">
          ━ Mediana
        </text>
        <text x="250" y="59" fill="#65c6ff">
          ▰ P10–90
        </text>
      </svg>
    </div>
  );
}
export function ImpactPanel({
  x,
  book,
  chat,
}: {
  x: Item;
  book: Book;
  chat: () => void;
}) {
  const [context, set] = useState<Detail["context"]>();
  const [busy, wait] = useState(true);
  useEffect(() => {
    let active = true;
    api("live/explain", { uid: x.id, mode: "context", consent: false })
      .then((d: Detail) => {
        if (active) set(d.context);
      })
      .catch(() => {})
      .finally(() => {
        if (active) wait(false);
      });
    return () => {
      active = false;
    };
  }, [x.id]);
  const positions=matched(x,book.holdings),linked=positions.length;
  return (
    <section className="impactTop">
      <div className="panorama">{media(x.title, x.symbols)}</div>
      <div className="badges">
        <span>{x.category}</span>{" "}
        {new Date(x.published).toLocaleString("pl", {
          day: "numeric",
          month: "short",
          hour: "2-digit",
          minute: "2-digit",
        })}{" "}
        {x.stale && "· Archiwum"}
        <em><Info id="importance" value={rank(x)}>{rank(x)} istotność ⓘ</Info></em>
      </div>
      <h2>{x.title}</h2>
      <p>
        {linked
          ? "W portfelu powiązane z wydarzeniem są pozycje: " +
            positions.slice(0,4).map(h=>h.ticker||h.asset_id).join(", ") +
            "."
          : "Sprawdź pośredni wpływ na skład portfela."}
      </p>
      <div className="eventFacts">
        <div>
          Powiązane
          <b>
            {linked} z {book.holdings.length}
          </b>
        </div>
        <div><Exposure share={x.exposure} count={linked} total={book.holdings.length}>
 {positions.map(h=>{const link=x.evidence?.[h.asset_id],w=book.weights[h.asset_id];return <div className="linkedAsset" key={h.asset_id}><Mark id={h.asset_id}/><span>{h.name} · {h.ticker||h.asset_id}<small>{link?.evidence?"Bezpośrednio · dopasowanie do wiadomości":link?"Pośrednio · przez sieć powiązań":"Typ powiązania niedostępny"}</small></span>{w==null?"—":w.toLocaleString("pl",{style:"percent",maximumFractionDigits:2})}</div>})}<p>Kierunek nieustalony.</p></Exposure></div>
        <div title="Brak wiarygodnej estymacji">
          Potencjalny zakres<b>—</b>
        </div>
      </div>
      
 <h3>Historyczne reakcje aktywów <Info id="history"/></h3>
      {busy ? (
        <div className="band empty">Sprawdzam historię…</div>
      ) : (
        <Band context={context} />
      )}
      <h3>Scenariusze dla portfela</h3>
      {[0, 1].map((i) => (
        <div key={i} className="condition">
          <span>⑂</span>
          <div>
            <b>Wariant {i ? "B" : "A"}</b>
            <small>
              {x.scenarios[i] ?? "Brak warunku dla tego zdarzenia."}
            </small>
          </div>
        </div>
      ))}
      <button className="primary" onClick={chat}>
        ✦　Pełna analiza w Clarity AI
      </button>
    </section>
  );
}
