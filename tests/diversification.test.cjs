const { test } = require("node:test");
const assert = require("node:assert/strict");
const { diversity, shift } = require("../src/diversification.js");
test("remove, rebalance and finance through deposits", () => {
  assert.deepEqual(shift([1, 0], 0, 1, 0, 100), [1, 0]);
  assert.equal(shift([1, 0], 0, 0, 0, 100), null);
  assert.deepEqual(shift([0.5, 0.5], 0, 0, 0, 100), [0, 1]);
  assert.deepEqual(shift([1, 0], 1, 0, 100, 100), [0.5, 0.5]);
});
test("concentration, incomplete coverage and sensitivity", () => {
  const r = diversity([1, 0, 0, 0, 0, 0]);
  assert.equal(r.score, 0);
  const mixed = diversity([0.2, 0.3, 0.2, 0.1, 0.1, 0.1]);
  assert.ok(mixed.score > r.score && mixed.coverage < 1);
  assert.ok(mixed.low <= mixed.score && mixed.score <= mixed.high);
  assert.ok(Math.abs(mixed.combined[0] - 0.228) < 1e-8);
  assert.equal(
    mixed.score,
    diversity([0.2, 0.3, 0.2, 0.1, 0.1, 0.1], [80, 70, 50]).score,
  );
});
test("continuous weight perturbation and normalized allocations", () => {
  for (let i = 0; i < 20; i++) {
    const w = shift([0.5, 0.5, 0, 0, 0, 0], 3, i / 20, 0, 100);
    const d = diversity(w);
    assert.ok(d.score >= 0 && d.score <= 100);
    assert.ok(
      Math.abs(
        d.score - diversity(shift(w, 3, i / 20 + 0.00001, 0, 100)).score,
      ) <= 1,
    );
  }
});
