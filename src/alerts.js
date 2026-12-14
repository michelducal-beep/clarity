export const defaultPrefs = {
  importance: 30,
  concentration: 60,
  risk: 25,
  change: 10,
  macro: true,
};
export function localNotices(prev, w, vol, prefs) {
  const out = [];
  const max = Math.max(...w) * 100;
  if (max >= prefs.concentration)
    out.push({
      id: "concentration-" + Math.floor(max / 5),
      priority: 2,
      text:
        "Największa pozycja stanowi " +
        max.toFixed(1) +
        "% kapitału w instrumentach.",
    });
  if (vol * 100 >= prefs.risk)
    out.push({
      id: "risk-" + Math.floor(vol * 20),
      priority: 2,
      text:
        "Zmienność roczna na danych demo wynosi " +
        (vol * 100).toFixed(1) +
        "%.",
    });
  if (prev) {
    const delta = w.reduce((s, x, i) => s + Math.abs(x - prev.w[i]), 0) * 50;
    if (delta >= prefs.change)
      out.push({
        id: "change-" + w.map((x) => Math.round(x * 100)).join("-"),
        priority: 1,
        text:
          "Przesunięcie wag po zmianie portfela · " + delta.toFixed(1) + "%.",
      });
    if (vol - prev.vol >= 0.03)
      out.push({
        id: "vol-" + Math.round(100 * vol),
        priority: 2,
        text:
          "Zmienność demo wzrosła o " +
          ((vol - prev.vol) * 100).toFixed(1) +
          " pp.",
      });
  }
  return out;
}
export function mergeNotices(before, rows, prefs, day) {
  const seen = new Set(before.map((n) => n.id));
  const next = [];
  for (const row of rows) {
    const macro = [
      "monetary",
      "rates",
      "gdp",
      "inflation",
      "fiscal",
      "employment",
    ].includes(row.category);
    if (
      row.score != null &&
      row.score < prefs.importance &&
      !(macro && prefs.macro)
    )
      continue;
    const id = row.group || row.id;
    if (!id || seen.has(id)) continue;
    seen.add(id);
    next.push({
      id,
      text: row.text || row.title,
      priority: row.priority || (row.score >= 70 ? 2 : 1),
      day,
      read: false,
    });
  }
  return [...next, ...before].slice(0, 100);
}
