const test = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { existsSync, readdirSync } = require("node:fs");
const { join, resolve } = require("node:path");

const root = resolve(__dirname, "..");
const generated = new Set([
  "node_modules", "dist", ".venv", "__pycache__", ".pytest_cache",
  ".ruff_cache", ".hypothesis", "acceptance_reports", "screenshots", ".git",
]);

// A source ZIP omits the index. Check the delivered files even when the
// archive was extracted inside another repository. Never follow symlinks.
function* archivePaths(dir = "") {
  for (const entry of readdirSync(join(root, dir), { withFileTypes: true })) {
    const file = dir ? dir + "/" + entry.name : entry.name;
    if (!entry.isDirectory()) yield file;
    else if (!generated.has(entry.name)) yield* archivePaths(file);
  }
}

test("source paths and JS/TS module stems are unique on Windows", () => {
  const paths = existsSync(join(root, ".git"))
    ? execFileSync("git", ["ls-files", "-z"], { cwd: root, encoding: "utf8" }).split("\0").filter(Boolean)
    : [...archivePaths()];
  assert.ok(paths.includes("src/app.tsx"), "missing application source");
  const seen = new Map();
  for (const file of paths) {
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
