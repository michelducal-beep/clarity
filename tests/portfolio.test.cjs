const { test } = require("node:test");
const assert = require("node:assert/strict");
const { portfolio, read } = require("../src/portfolio.js");
const { stats, allocate, scenarios, market, sum } = require("../src/risk.js");
test("empty demo and own positions remain separate", () => {
  assert.equal(portfolio([]).total, 0);
  assert.equal(sum(portfolio([]).w), 1);
});
test("buy sell and close fractional holdings", () => {
  const t = [0.1, 0.2, -0.3].map((quantity) => ({ quantity, id: "NVDA" }));
  assert.equal(portfolio(t.slice(0, 2)).total, 156);
  assert.equal(portfolio(t).total, 0);
});
test("legacy storage migration", () => {
  global.localStorage = {
    getItem: (k) => (k.endsWith("v1") ? '[{"id":"GLD","quantity":1}]' : null),
  };
  assert.equal(read()[0].at, "Import");
});
test("invalid input", () => {
  for (const quantity of [Infinity, NaN, 0, -1, "1", 1e10])
    assert.throws(() => portfolio([{ id: "BTC", quantity }]));
  assert.throws(() => portfolio([{ id: "XYZ", quantity: 1 }]));
});
test("risk decomposes and allocation merges duplicate", () => {
  const w = portfolio([]).w;
  assert.deepEqual(allocate(w, "GLD", 0), w);
  assert.equal(allocate(w, "NVDA", 1)[0], 1);
  assert.equal(allocate(w, "NVDA", 0.2)[0], 0.4);
  const r = stats(w);
  assert.ok(Math.abs(sum(r.parts) - r.vol) < 1e-10);
  assert.equal(r.corr[0][0], 1);
  assert.equal(market.length, 504);
});
test("bootstrap reproducible, ordered, flat series", () => {
  const r = stats(portfolio([]).w).daily;
  const x = scenarios(r, 63);
  assert.deepEqual(x, scenarios(r, 63));
  assert.deepEqual(
    x,
    [...x].sort((a, b) => a - b),
  );
  assert.deepEqual(scenarios(Array(30).fill(0), 21), [0, 0, 0]);
});
