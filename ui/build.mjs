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
const finalHtml = shell.replace("<!--APP_SCRIPT-->", `<script>${js}</script>`);
fs.writeFileSync(appHtmlPath, finalHtml, "utf-8");
console.log(`Built ${appHtmlPath} (${(finalHtml.length / 1024).toFixed(1)} KB)`);
