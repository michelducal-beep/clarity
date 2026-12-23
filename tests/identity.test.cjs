const { test } = require("node:test");
const assert = require("node:assert/strict");
const { buildSync } = require("esbuild");
const { renderToStaticMarkup } = require("react-dom/server");
const result = buildSync({
  entryPoints: ["src/Identity.tsx"],
  bundle: true,
  write: false,
  platform: "node",
  format: "cjs",
  jsx: "automatic",
  packages: "external",
});
const visuals = {};
require("node:vm").runInNewContext(result.outputFiles[0].text, {
  module: visuals,
  require,
});
const { identity, registry, media } = visuals.exports;
test("Visual registry binds provider keys and disambiguates venues", () => {
  assert.equal(identity("TD:XNAS:NVDA").name, "NVIDIA");
  assert.equal(identity("TD:XETR:NVDA"), undefined);
  assert.equal(identity("SEC:1045810:Nasdaq:NVDA").name, "NVIDIA");
  assert.equal(identity("SEC:123:Nasdaq:NVDA"), undefined);
  assert.equal(identity("CG:bitcoin").ticker, "BTC");
  assert.equal(identity("CG:btc"), undefined);
  assert.equal(identity("TD:XNAS:BTC"), undefined);
  assert.equal(new Set(registry.map((x) => x.key)).size, registry.length);
  assert.ok(registry.length >= 19);
  for (const entry of registry) {
    assert.ok(entry.source.startsWith("https://github.com/simple-icons/"));
    assert.match(entry.path, /^[Mm]/);
  }
});
test("News uses local media only, respecting title boundaries", () => {
  assert.match(renderToStaticMarkup(media("Fed and NVDA")), /fedArt/);
  assert.match(renderToStaticMarkup(media("NVIDIA wyniki")), /NVIDIA/);
  assert.doesNotMatch(
    renderToStaticMarkup(media("metale i inflacja https://invalid.example/")),
    /Meta|https:|<img/,
  );
});
