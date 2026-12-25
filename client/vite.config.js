import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

// The Concierge's page is the same page with its own link preview: vercel.json serves it at /concierge.
const conciergePage = {
  name: "concierge-page",
  apply: "build",
  enforce: "post",
  generateBundle(_, bundle) {
    const line = "One desk for the person who directs many agents. Private: only invited accounts can enter.";
    const source = String(bundle["index.html"].source)
      .replace(/(property="og:title" content=")[^"]*/, "$1The Concierge")
      .replace(/((?:name="description"|property="og:description") content=")[^"]*/g, `$1${line}`)
      .replace("/share/colony.jpg", "/share/concierge.jpg");
    this.emitFile({ type: "asset", fileName: "concierge.html", source });
  },
};

export default defineConfig({
  plugins: [svelte(), conciergePage],
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
