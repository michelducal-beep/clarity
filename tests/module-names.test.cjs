const test = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");

test("tracked paths and JS/TS module stems are unique on Windows", () => {
  const paths = execFileSync("git", ["ls-files", "-z"], { encoding: "utf8" });
  const seen = new Map();
  for (const file of paths.split("\0").filter(Boolean)) {
    const path = file.toLowerCase();
    const keys = ["path:" + path];
    if (/\.[cm]?[jt]sx?$/.test(path)) {
      keys.push("module:" + path.replace(/\.[cm]?[jt]sx?$/, ""));
    }
    for (const key of keys) {
      assert.ok(!seen.has(key), file + " conflicts with " + seen.get(key));
      seen.set(key, file);
    }
  }
});
