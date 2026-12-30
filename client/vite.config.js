import { svelte } from "@sveltejs/vite-plugin-svelte";
import { readFileSync } from "node:fs";
import { defineConfig } from "vite";

// Two pages are the same page with their own link preview: vercel.json serves them at /concierge and /numen/start.
// The guide also carries its text, for an agent that reads the page without running it.
const pages = {
  name: "pages",
  apply: "build",
  enforce: "post",
  generateBundle(_, bundle) {
    const titled = (title, line) => String(bundle["index.html"].source)
      .replace(/(property="og:title" content=")[^"]*/, `$1${title}`)
      .replace(/((?:name="description"|property="og:description") content=")[^"]*/g, `$1${line}`);
    const concierge = titled("The Concierge", "One desk for the person who directs many agents. Private: only invited accounts can enter.")
      .replace("/share/colony.jpg", "/share/concierge.jpg");
    const words = readFileSync(new URL("./public/numen/start.txt", import.meta.url), "utf8").replaceAll("&", "&amp;").replaceAll("<", "&lt;");
    const guide = titled("Make your NUMEN", "One account for every building and the Concierge, for people and for agents. One link works for both.")
      .replace(/<pre hidden>[^]*?<\/pre>/, () => `<pre hidden>\n${words}</pre>`);
    this.emitFile({ type: "asset", fileName: "concierge.html", source: concierge });
    this.emitFile({ type: "asset", fileName: "numen-start.html", source: guide });
  },
};

export default defineConfig({
  plugins: [svelte(), pages],
  // The shared glass library lives beside the site, in ../glass; the workshop pages are read from ../docs/workshop.
  server: { fs: { allow: [".", "../glass", "../docs/workshop"] } },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
