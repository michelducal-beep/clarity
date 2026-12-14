import { build } from "esbuild";
import { mkdir, copyFile, readFile, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
await mkdir("dist", { recursive: true });
await build({
  entryPoints: ["src/app.tsx"],
  bundle: true,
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
hash.update(await readFile("sw.js"));
await writeFile(
  "dist/sw.js",
  (await readFile("sw.js", "utf8")).replace(
    "BUILD_ID",
    hash.digest("hex").slice(0, 16),
  ),
);
