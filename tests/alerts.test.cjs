const { test } = require("node:test");
const assert = require("node:assert/strict");
const {
  mergeNotices,
  localNotices,
  defaultPrefs: p,
} = require("../src/alerts-utils.js");
test("deduplicate news and preserve read flag", () => {
  const rows = [
    { id: "a", score: 40, title: "A" },
    { id: "a", score: 40, title: "A" },
    { id: "b", score: 5 },
    { id: "c", score: 0, category: "rates" },
  ];
  const first = mergeNotices([], rows, p, "today");
  assert.equal(first.length, 2);
  first[0].read = true;
  assert.deepEqual(mergeNotices(first, rows, p, "today"), first);
});
test("concentration, changes and rising volatility", () => {
  const result = localNotices({ w: [0.5, 0.5], vol: 0.2 }, [0.9, 0.1], 0.3, p);
  assert.equal(result.length, 4);
  assert.deepEqual(localNotices(null, [0.5, 0.5], 0.1, p), []);
});
