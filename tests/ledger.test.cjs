const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  portfolio,
  xirr,
  toCSV,
  fromCSV,
  read,
  key,
  bookKey,
} = require("../src/portfolio.js");
const at = "2024-01-01T00:00:00.000Z";
const later = "2024-12-31T00:00:00.000Z";
const entry = (quantity, extra = {}) => ({
  at,
  kind: "trade",
  id: "NVDA",
  price: 500,
  currency: "PLN",
  quantity,
  ...extra,
});
const cash = (quantity, extra = {}) => ({
  at,
  id: "CASH",
  kind: "cash",
  currency: "PLN",
  quantity,
  ...extra,
});
const close = (actual, expected) =>
  assert.ok(Math.abs(actual - expected) < 1e-8, actual + " vs " + expected);
test("average cost includes commissions; partial sale and dividend settle in PLN", () => {
  const trades = [
    cash(2000),
    entry(1, { fee: 1 }),
    entry(1, { price: 150, currency: "USD", fx: 4, fee: 1 }),
    entry(-0.5, { price: 700, fee: 2 }),
    {
      id: "NVDA",
      at,
      kind: "dividend",
      quantity: 20,
      currency: "EUR",
      fx: 4.2,
      fee: 2,
    },
    cash(-100),
  ];
  const p = portfolio(trades);
  close(p.cost[0], 1105 * 0.75);
  close(p.realized, 348 - 1105 * 0.25);
  close(p.dividends, 75.6);
  close(p.fees, 15.4);
  close(p.cash, 1218.6);
  close(p.net, 1900);
  close(p.equity - p.net, p.realized + p.unrealized + p.dividends);
  assert.deepEqual(fromCSV(toCSV(trades)), trades);
});
test("TWR and XIRR equal total return without intermediate flows over 365 days", () => {
  const p = portfolio([entry(2)], Date.parse(later));
  close(p.twr, 0.04);
  close(p.mwr, 0.04);
  assert.equal(portfolio([entry(1), cash(20, { at: later })]).twr, null);
  close(
    portfolio([entry(1), cash(100, { at: later, nav: 550 })]).twr,
    (550 / 500) * (620 / 650) - 1,
  );
  assert.equal(portfolio([entry(1)], Date.parse(at)).mwr, null);
});
test("XIRR rejects ambiguous signs and nets same-day flows", () => {
  const day = 86400000;
  assert.equal(
    xirr([
      [0, -100],
      [day, 110],
      [2 * day, -5],
      [3 * day, 1],
    ]),
    null,
  );
  close(
    xirr([
      [0, -100],
      [day / 2, 50],
      [365 * day, 55],
    ]),
    0.1,
  );
  close(
    xirr([
      [0, -100],
      [365 * day, 80],
    ]),
    -0.2,
  );
});
test("prevent malformed entries, missing dates, prices, oversale and overspending", () => {
  for (const t of [
    cash(-5),
    entry(2, { funding: "cash" }),
    entry(1, { currency: "USD" }),
    entry(0.0000001),
    entry(1, { price: undefined }),
    entry(1, { at: "2024-02-31T00:00:00.000Z" }),
    entry(1, { at: "2100-01-01T00:00:00.000Z" }),
    entry(1, { fx: 2 }),
    entry(1, { fee: -1 }),
    entry(1, { currency: "CAD" }),
    entry(-1),
  ])
    assert.throws(() => portfolio([t]));
  assert.throws(() => portfolio([cash(1, { at: later }), entry(1)]));
  assert.throws(() => fromCSV(toCSV([entry(1)]).replace("NVDA", "=1+1")));
  assert.throws(() => fromCSV(toCSV([entry(1)]).replace("500", "")));
});
test("independent local storage separates books and migrates legacy", () => {
  const map = new Map([
    [key, JSON.stringify([entry(1)])],
    [bookKey("A"), JSON.stringify([entry(3)])],
  ]);
  global.localStorage = { getItem: (k) => map.get(k) };
  assert.equal(read("A")[0].quantity, 3);
  assert.equal(read()[0].quantity, 1);
  assert.deepEqual(read("B"), []);
});
test("randomized deterministic accounting identity across 250 mixed trades", () => {
  const trades = [];
  let n = 0;
  for (let i = 0; i < 250; i++) {
    const q = n && i % 3 === 0 ? -1 : 1;
    n += q;
    trades.push(entry(q, { price: 50 + ((i * 51) % 83), fee: (i % 4) * 0.5 }));
    const p = portfolio(trades);
    close(p.equity - p.net, p.realized + p.unrealized);
    close(p.units[0], n);
  }
});
