import { execFileSync } from "node:child_process";
import { build } from "esbuild";
import { mkdir, copyFile, readFile, writeFile } from "node:fs/promises";
import { createHash } from "node:crypto";
await mkdir("dist", { recursive: true });
await build({
  entryPoints: ["src/app.tsx"],
  bundle: true,
  assetNames: "art-[name]",
  loader: { ".webp": "file" },
  minify: true,
  outfile: "dist/app.js",
  target: "safari16",
  define: { "process.env.NODE_ENV": '"production"' },
});
// Fixed Commons derivative, no user URLs or client-side third-party requests.
// Dan Smith / Dontworry, CC BY-SA 2.5. Credit and crop notice in Settings.
if (process.env.VERCEL || process.env.CLARITY_FETCH_ART === "1") {
  try {
    const photo = await fetch(
      "https://upload.wikimedia.org/wikipedia/commons/thumb/f/f4/Federal_Reserve.jpg/960px-Federal_Reserve.jpg",
      {
        redirect: "error",
        signal: AbortSignal.timeout(6000),
        headers: {
          "User-Agent":
            "ClarityPreview/1.0 (https://github.com/michelducal-beep/clarity)",
        },
      },
    );
    if (
      !photo.ok ||
      !photo.headers.get("content-type")?.startsWith("image/jpeg")
    )
      throw new Error("Missing JPEG");
    let size = 0;
    const chunks = [];
    for await (const part of photo.body) {
      size += part.length;
      if (size > 700000) throw new Error("Oversized photo");
      chunks.push(part);
    }
    const bytes = Buffer.concat(chunks);
    if (
      bytes.readUInt16BE(0) !== 0xffd8 ||
      bytes.readUInt16BE(bytes.length - 2) !== 0xffd9
    )
      throw new Error("Invalid JPEG");
    const name =
      "fed-" +
      createHash("sha256").update(bytes).digest("hex").slice(0, 12) +
      ".jpg";
    await writeFile("dist/" + name, bytes);
    const css = await readFile("dist/app.css", "utf8");
    await writeFile(
      "dist/app.css",
      css +
        '\nmain#app .fedArt{background-image:url("./' +
        name +
        '")!important;background-size:cover!important;background-position:center 45%!important}main#app :is(.visual.wide,.panorama) .fedArt{mask-image:linear-gradient(black 55%,transparent)!important}',
    );
    console.log("Bundled Commons photo", name);
  } catch {
    console.warn("Using packaged Fed illustration");
  }
}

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
let revision =
  process.env.CLARITY_REVISION ||
  process.env.VERCEL_GIT_COMMIT_SHA ||
  process.env.GITHUB_SHA;
if (!revision) {
  try {
    revision = execFileSync("git", ["rev-parse", "HEAD"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    }).trim();
  } catch {
    /* Building outside a checkout. */
  }
}
const commit = /^[0-9a-f]{40}$/.test(revision || "")
  ? revision.slice(0, 12)
  : "lokalna";
const version = commit + "/" + hash.digest("hex").slice(0, 12);
const html = await readFile("index.html", "utf8");
await writeFile(
  "dist/index.html",
  html.replaceAll("./app.js", "./app.js?v=" + version).replaceAll("./app.css", "./app.css?v=" + version).replace(
    "</head>",
    '<meta name="clarity-build" content="' + version + '"></head>',
  ),
);
await writeFile("dist/version.json", JSON.stringify({ version }));
await writeFile(
  "dist/sw.js",
  (await readFile("sw.js", "utf8")).replace("BUILD_ID", version).replaceAll('"./app.js"', '"./app.js?v=' + version + '"').replaceAll('"./app.css"', '"./app.css?v=' + version + '"'),
);
