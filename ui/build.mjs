import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const shellPath = path.join(__dirname, "src", "shell.html");
const appHtmlPath = path.join(__dirname, "app.html");

const shell = fs.readFileSync(shellPath, "utf-8");

const result = await esbuild.build({
  entryPoints: [path.join(__dirname, "src", "app.ts")],
  bundle: true,
  minify: true,
  format: "iife",
  target: ["chrome110", "edge110"],
  write: false,
});

const js = result.outputFiles[0].text.replace(/<\/script>/gi, "<\\/script>");
const marker = "<!--APP_SCRIPT-->";
const idx = shell.indexOf(marker);
if (idx === -1) {
  throw new Error(`Marker ${marker} not found in shell.html`);
}
const finalHtml = shell.slice(0, idx) + `<script>${js}</script>` + shell.slice(idx + marker.length);
fs.writeFileSync(appHtmlPath, finalHtml, "utf-8");
console.log(`Built ${appHtmlPath} (${(finalHtml.length / 1024).toFixed(1)} KB)`);
