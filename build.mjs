import { execFileSync } from "node:child_process";
import { build } from "esbuild";
import { mkdir, copyFile, readFile, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
await mkdir("dist", { recursive: true });
await build({
  entryPoints: ["src/app.tsx"],
  bundle: true,
  assetNames: "art-[name]",
  loader: {".webp":"file"},
  minify: true,
  outfile: "dist/app.js",
  target: "safari16",
  define: { "process.env.NODE_ENV": '"production"' },
});
const hash = createHash("sha256");
for (const file of [
  "index.html",
  "manifest.webmanifest",
  "icon-192.png",
  "icon-512.png",
  "app.js",
  "app.css",
]) {
  if (!file.startsWith("app.")) await copyFile(file, "dist/" + file);
  hash.update(await readFile("dist/" + file));
}
hash.update(await readFile("dist/art-A.webp"));
hash.update(await readFile("sw.js"));
let revision = process.env.CLARITY_REVISION || process.env.VERCEL_GIT_COMMIT_SHA || process.env.GITHUB_SHA;
if (!revision) {
  try {
    revision = execFileSync("git", ["rev-parse","HEAD"], {encoding:"utf8",stdio:["ignore","pipe","ignore"]}).trim();
  } catch { /* Building outside a checkout. */ }
}
const commit = /^[0-9a-f]{40}$/.test(revision || "") ? revision.slice(0, 12) : "lokalna";
const version = commit + "/" + hash.digest("hex").slice(0, 12);
const html = await readFile("index.html", "utf8");
await writeFile("dist/index.html", html.replace("</head>", '<meta name="clarity-build" content="' + version + '"></head>'));
await writeFile("dist/version.json", JSON.stringify({version}));
await writeFile("dist/sw.js", (await readFile("sw.js", "utf8")).replace("BUILD_ID", version));
