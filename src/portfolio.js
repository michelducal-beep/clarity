import { catalog, sum } from "./risk.js";
export const key = "clarity.trades.v2";
export const pln = (n) =>
  new Intl.NumberFormat("pl-PL", { style: "currency", currency: "PLN" }).format(
    n,
  );
export function portfolio(trades) {
  const units = catalog.map(() => 0);
  for (const t of trades) {
    const i = catalog.findIndex((a) => a.id === t.id);
    if (
      i < 0 ||
      !Number.isFinite(t.quantity) ||
      !t.quantity ||
      Math.abs(t.quantity) > 1e9
    )
      throw Error("Niepoprawna transakcja");
    units[i] = Math.round((units[i] + t.quantity) * 1e6) / 1e6;
    if (units[i] < 0 || units[i] > 1e9)
      throw Error("Przekroczono zakres pozycji");
  }
  const values = units.map((n, i) => n * catalog[i].price),
    total = sum(values);
  return {
    units,
    values,
    total,
    w: total ? values.map((x) => x / total) : [0.25, 0.55, 0, 0, 0, 0.2],
  };
}
export function read() {
  const data = JSON.parse(
    localStorage.getItem(key) ??
      localStorage.getItem("clarity.demo.positions.v1") ??
      "[]",
  );
  if (!Array.isArray(data)) throw Error();
  portfolio(data);
  return data.map(({ id, quantity, at }) => ({
    id,
    quantity,
    at: typeof at === "string" ? at : "Import",
  }));
}
