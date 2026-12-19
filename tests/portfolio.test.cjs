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

test("external trades, FX marks, sales and CSV stay separate from the demo model", () => {
  const {toCSV, fromCSV} = require("../src/portfolio.js");
  const buy = {id:"USR:WAW", kind:"trade", price:10, quantity:3, currency:"USD", fx:4, at:"2025-01-01T10:00:00.000Z"};
  const mark = {...buy, kind:"mark", quantity:1, price:12};
  const rows = [buy, mark];
  const p = portfolio(fromCSV(toCSV(rows)));
  assert.equal(p.total,144);
  assert.equal(p.unrealized,24);
  assert.equal(p.net,120);
  assert.equal(p.modelTotal,0);
  assert.equal(p.w.length,6);
  assert.ok(Math.abs(p.twr - .2)<1e-10);
  const mixed = portfolio([...rows,{...buy,quantity:-1,price:11},{...buy,id:"NVDA",quantity:1}]);
  assert.equal(mixed.realized,4);
  assert.equal(mixed.modelTotal,520);
  assert.equal(mixed.total,608);
  assert.equal(mixed.w[0],1);
  for(const change of [{quantity:2},{fee:1},{id:"NVDA"},{price:0},{id:"USR:a,b"}])
    assert.throws(()=>portfolio([buy,{...mark,...change}]));
  assert.throws(()=>portfolio([mark]));
});


test("current USD composition uses every held instrument and never substitutes demo or stale values",()=>{
  const {marketValuation}=require("../src/portfolio.js");
  const held=[{id:"NVDA",quantity:2},{id:"SEC:OTHER",quantity:1}];
  const quotes={NVDA:{price_usd:100,status:"success"},"SEC:OTHER":{price_usd:50,status:"success"}};
  const r=marketValuation(held,quotes);
  assert.equal(r.value,250);
  assert.deepEqual(r.weights,{NVDA:.8,"SEC:OTHER":.2});
  assert.ok(Math.abs(r.capitalHhi-.68)<1e-10);
  for(const status of ["stale","demo","missing","invalid"]){
    const degraded=marketValuation(held,{...quotes,"SEC:OTHER":{price_usd:50,status}});
    assert.deepEqual(degraded.weights,{});
    assert.equal(degraded.capitalHhi,null);
    assert.equal(degraded.value,["stale","demo"].includes(status)?250:null);
  }
  assert.equal(marketValuation([],{}).value,0);
  assert.equal(marketValuation(held,{NVDA:quotes.NVDA}).value,null);
  assert.equal(marketValuation([{id:"NVDA",quantity:1e300}],{NVDA:{price_usd:1e300,status:"success"}}).value,null);
});

test("seeded example has no visible positions, including saved/edited demo and legacy",()=>{
  const {loadBook,visiblePositions,demoSeed,modeKey,bookKey}=require("../src/portfolio.js");
  const storage=new Map();
  global.localStorage={getItem:k=>storage.get(k)??null};
  const fresh=loadBook();
  assert.equal(fresh.mode,"demo");
  assert.deepEqual(visiblePositions(portfolio(fresh.trades,Date.now(),fresh.mode)),{});
  storage.set(bookKey(""),JSON.stringify(demoSeed.slice(0,1)));
  assert.equal(loadBook().mode,"demo");
  storage.set(modeKey(""),"demo");
  storage.set(bookKey(""),"[]");
  assert.equal(loadBook().mode,"demo");
  storage.set(bookKey("owned"),JSON.stringify([{...demoSeed[0],at:"2026-01-03T12:00:00.000Z"}]));
  const owned=loadBook("owned");
  assert.equal(owned.mode,"local");
  assert.deepEqual(visiblePositions(portfolio(owned.trades,Date.now(),owned.mode)),{NVDA:100});
  storage.clear();storage.set("clarity.demo.positions.v1",'[{"id":"GLD","quantity":1}]');
  assert.equal(loadBook().mode,"demo");
});

test("historical NAV uses dated units, actual FX, cash and no forward-fill",()=>{
  const {historicalLedgerNAV}=require("../src/portfolio.js");
  const trade={id:"NVDA",kind:"trade",quantity:2,price:100,currency:"USD",fx:4,at:"2026-01-01T10:00:00.000Z"};
  const sale={...trade,quantity:-1,price:120,fx:4.2,at:"2026-01-03T10:00:00.000Z"};
  const marks={status:"success",series:{NVDA:{"2026-01-01":100,"2026-01-03":120}},fx:{"2026-01-01":4,"2026-01-02":4.1,"2026-01-03":4.2}};
  const r=historicalLedgerNAV([trade,sale],marks,Date.parse("2026-01-04T00:00:00Z"));
  assert.deepEqual(r.points.map(x=>[x.at,x.value,x.net]),[["2026-01-01",800,800],["2026-01-03",1008,800]]);
  assert.deepEqual(r.missing.map(x=>x.at),["2026-01-02"]);
  assert.equal(r.status,"partial");assert.equal(r.twr,null);
  assert.equal(historicalLedgerNAV([{id:"NVDA",quantity:1}],marks).status,"insufficient_evidence");
});
