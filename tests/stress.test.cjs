const {test}=require("node:test");
const assert=require("node:assert/strict");
const {pressure}=require("../src/stress-utils.js");
test("pressure rejects missing history and invalid prices",()=>{
  for (const series of [Array(272).fill(0), [...Array(272).fill(0),NaN], Array(273).fill(-1.1)])
    assert.deepEqual(pressure(series),[]);
});
test("pressure compares 21 sessions only to prior windows, ties excluded",()=>{
  const flat=Array(273).fill(0);
  const [base,shock]=pressure([...flat,-0.1]);
  assert.deepEqual(base,pressure(flat)[0]);
  assert.equal(base.rank,0);
  assert.equal(shock.rank,100);
  assert.equal(shock.decline,1);
  assert.ok(Math.abs(shock.downside-0.1/Math.sqrt(21))<1e-12);
  assert.equal(pressure([...flat,0.2]).at(-1).rank,0);
});
