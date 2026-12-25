// Draws the link previews in client/public/share/ from the same emblems the window shows.
// Run it when client/src/city/emblem.js changes: node scripts/share-images.mjs. It needs Playwright, which
// is not a dependency of this repo.
import { mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { emblem } from "../client/src/city/emblem.js";

const { chromium } = createRequire(import.meta.url)("playwright");
const out = new URL("../client/public/share/", import.meta.url).pathname;
mkdirSync(out, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
for (const kind of ["colony", "hotel", "exchange", "office", "workshop", "building", "concierge"]) {
  await page.setContent(`<style>body{margin:0}svg{display:block;width:1200px;height:630px}</style>${emblem(kind)}`);
  await page.screenshot({ path: `${out}${kind}.jpg`, type: "jpeg", quality: 88 });
}
await browser.close();
