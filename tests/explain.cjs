const {test} = require("node:test");
const assert = require("node:assert/strict");
const React = require("react");
const {renderToStaticMarkup} = require("react-dom/server");
const {buildSync} = require("esbuild");
const source = buildSync({
  entryPoints: ["src/Explain.tsx"], bundle:true, write:false,
  platform:"node", packages:"external", jsx:"automatic",
}).outputFiles[0].text;
const mod = {exports:{}};
new Function("module","require",source)(mod,require);
const {Bar, Exposure} = mod.exports;
const render = (component, props) => renderToStaticMarkup(React.createElement(component,props));
const fills = (value,blue=false) => [...render(Bar,{value,blue}).matchAll(/width:([\d.]+)%/g)].map(x=>Number(x[1]));
test("segments preserve zero, full and partial values",()=>{
  assert.deepEqual(fills(0),[0,0,0,0]);
  assert.deepEqual(fills(100),[100,100,100,100]);
  assert.deepEqual(fills(31),[100,24,0,0]);
  assert.deepEqual(fills(42,true),[100,100,100,100,20,0,0,0,0,0]);
});
test("unknown exposure remains distinct from zero",()=>{
  for (const share of [null,NaN]) {
    const html=render(Exposure,{share,count:0});
    assert.match(html,/—/);
    assert.doesNotMatch(html,/metricTrack/);
  }
  assert.match(render(Exposure,{share:0,count:0}),/metricTrack/);
});
