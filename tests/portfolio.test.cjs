const {test}=require('node:test');const assert=require('node:assert/strict');const vm=require('node:vm');const fs=require('node:fs');const source=fs.readFileSync('src/portfolio.js','utf8');
function setup(){const data=new Map();const ctx=vm.createContext({localStorage:{getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)},Intl});vm.runInContext(source,ctx);return s=>vm.runInContext(s,ctx)}
test('empty portfolio',()=>{const run=setup();assert.equal(run('portfolioTotal()'),0)});
test('add and aggregate',()=>{const run=setup();assert.equal(run("addPosition('NVDA',2)"),true);assert.equal(run("addPosition('NVDA',1)"),true);assert.equal(run('portfolioTotal()'),1560);assert.equal(run('positions.length'),1);assert.equal(run('readPositions()[0].quantity'),3)});
test('reject invalid input',()=>{const run=setup();for(const s of ["addPosition('BAD',1)","addPosition('NVDA',0)","addPosition('NVDA',-1)","addPosition('NVDA',Infinity)"])assert.equal(run(s),false);assert.equal(run('portfolioTotal()'),0)});
test('remove position',()=>{const run=setup();run("addPosition('SPY',2)");assert.equal(run("removePosition('SPY')"),true);assert.equal(run('portfolioTotal()'),0)});
