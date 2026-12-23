import { stats, catalog, sum, market } from "./risk.js";
const hhi = (w) => sum(w.map((x) => x * x));
// Synthetic fund look-through; not issuer disclosures.
const funds = {
  SPY: { NVDA: 0.08, AAPL: 0.07, US_REST: 0.85 },
  VWCE: { NVDA: 0.04, AAPL: 0.03, US_REST: 0.53, GLOBAL_REST: 0.4 },
};
const dimensions = {
  sector: {
    NVDA: "Technologia",
    AAPL: "Technologia",
    GLD: "Złoto",
    BTC: "Krypto",
  },
  region: { NVDA: "USA", AAPL: "USA", US_REST: "USA", GLOBAL_REST: "Poza USA" },
  currency: Object.fromEntries(catalog.map((a) => [a.id, a.currency])),
};
export function diversity(w, importance = [40, 35, 25]) {
  const risk = stats(w);
  const holdings = {},
    raw = {};
  for (let i = 0; i < w.length; i++) {
    const id = catalog[i].id;
    raw[id] = w[i];
    for (const [name, v] of Object.entries(funds[id] ?? { [id]: 1 }))
      holdings[name] = (holdings[name] ?? 0) + v * w[i];
  }
  const combined = ["NVDA", "AAPL"].map((id) => holdings[id] || 0);
  const breakdown = Object.entries(dimensions).map(([field, labels]) => {
    const groups = {};
    for (const [name, x] of Object.entries(
      field === "currency" ? raw : holdings,
    )) {
      const group = labels[name];
      if (group && x) groups[group] = (groups[group] ?? 0) + x;
    }
    const coverage = sum(Object.values(groups));
    return {
      field,
      groups,
      coverage,
      value: coverage
        ? 1 - hhi(Object.values(groups).map((x) => x / coverage))
        : 0,
    };
  });
  const parts = risk.parts.map(Math.abs),
    gross = sum(parts);
  const lower = market.filter((row) => row[1] < 0);
  const crisis = stats(w, lower);
  function independent(r) {
    const variances = w.map(
      (x, i) => x * Math.sqrt(sum(r.map((row) => row[i] ** 2)) / r.length),
    );
    const denom = sum(variances);
    if (!denom) return null;
    const shares = variances.map((v) => v / denom);
    const c = r === market ? risk.corr : crisis.corr;
    return (
      1 -
      sum(
        shares.map(
          (a, i) => a * sum(shares.map((b, j) => b * Math.abs(c[i][j]))),
        ),
      )
    );
  }
  const coverage = sum(breakdown.map((d) => d.coverage)) / 3;
  const values = [
    (1 - hhi(w) + (gross ? 1 - hhi(parts.map((v) => v / gross)) : 0)) / 2,
    (independent(market) + independent(lower)) / 2,
    coverage
      ? sum(breakdown.map((d) => d.coverage * d.value)) / (coverage * 3)
      : 0,
  ];
  const avail = [1, 1, coverage];
  function score(params) {
    const den = sum(params.map((v, i) => v * avail[i]));
    return den
      ? Math.round(
          (100 * sum(params.map((v, i) => v * avail[i] * values[i]))) / den,
        )
      : null;
  }
  const sensitivity = importance
    .flatMap((_, i) =>
      [0.8, 1.2].map((x) =>
        score(importance.map((v, j) => (j === i ? x * v : v))),
      ),
    )
    .filter((x) => x != null);
  return {
    score: score(importance),
    values,
    combined,
    breakdown,
    coverage: sum(importance.map((x, i) => x * avail[i])) / sum(importance),
    low: Math.min(...sensitivity),
    high: Math.max(...sensitivity),
    risk,
    capital: hhi(w),
  };
}
export function shift(w, index, target, extra, total) {
  if (extra > 0)
    return w.map(
      (x, i) => (total * x + (i === index ? extra : 0)) / (total + extra),
    );
  if (w[index] === 1) return target === 1 ? [...w] : null;
  return w.map((x, i) =>
    i === index ? target : (x * (1 - target)) / (1 - w[index]),
  );
}
