import catalog from "../backend/registry.json" with { type: "json" };
// Fixed seed so offline sessions and comparisons share the same synthetic market.
function randomStream() {
  let seed = 42;
  return () =>
    (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
}
function syntheticMarket() {
  const random = randomStream(),
    shock = () => (random() + random() + random() - 1.5) * 0.02;
  return Array.from({ length: 504 }, () => {
    const m = shock(),
      t = shock(),
      g = shock();
    return [
      1.4 * m + 0.4 * t,
      m + 0.1 * t,
      0.05 * m + 0.8 * g,
      0.8 * m + 1.8 * t,
      0.9 * m + 0.1 * t + 0.1 * g,
      1.2 * m + 0.3 * t,
    ].map((x) => x + shock() / 2);
  });
}
const market = syntheticMarket();
const sum = (a) => a.reduce((s, x) => s + x, 0);
const dot = (a, b) => sum(a.map((x, i) => x * b[i]));
function allocate(w, id, fraction) {
  return w.map(
    (x, i) => x * (1 - fraction) + (catalog[i].id === id ? fraction : 0),
  );
}
function covariance(a, b) {
  const ma = sum(a) / a.length,
    mb = sum(b) / b.length;
  return sum(a.map((x, i) => (x - ma) * (b[i] - mb))) / (a.length - 1);
}
function stats(w, rows = market) {
  const daily = rows.map((r) => dot(w, r)),
    variance = covariance(daily, daily);
  const vol = Math.sqrt(252 * variance);
  const columns = w.map((_, i) => rows.map((r) => r[i]));
  const parts = columns.map((c, i) =>
    vol ? (w[i] * covariance(c, daily) * 252) / vol : 0,
  );
  const corr = columns.map((a) =>
    columns.map(
      (b) => covariance(a, b) / Math.sqrt(covariance(a, a) * covariance(b, b)),
    ),
  );
  return { daily, vol, parts, corr, effective: 1 / dot(w, w) };
}
function scenarios(daily, days) {
  const random = randomStream();
  const paths = Array.from({ length: 1000 }, () => {
    let value = 1;
    for (let d = 0; d < days; d += 20) {
      const start = Math.floor(random() * (daily.length - 19));
      for (let i = 0; i < Math.min(20, days - d); i++)
        value *= 1 + daily[start + i];
    }
    return value - 1;
  }).sort((a, b) => a - b);
  return [100, 500, 900].map((i) => paths[i]);
}
export { catalog, stats, allocate, scenarios, sum, market };
export function beta(daily) {
  const benchmark = market.map((r) => r[1]);
  return covariance(daily, benchmark) / covariance(benchmark, benchmark);
}
