// Every file in docs/workshop/ is a page, in the order of its number. The first is /workshop itself.
import { REPO } from "../register/site.js";

const files = import.meta.glob("../../../docs/workshop/*.md", { query: "?raw", import: "default", eager: true });

export const docs = Object.entries(files)
  .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))
  .map(([path, text], index) => {
    const file = path.split("/").pop();
    const name = file.replace(/^\d+-/, "").replace(/\.md$/, "").toLowerCase();
    return {
      file,
      title: text.match(/^# (.+)$/m)?.[1] ?? name,
      path: index === 0 ? "/workshop" : `/workshop/${name}`,
      source: `${REPO}/blob/dev/docs/workshop/${file}`,
      text: text.replace(/^# .+\n+/, ""),
    };
  });

// A link between these docs stays on the site; any other file of the repo opens on GitHub.
export function linkFor(url) {
  if (/^(https?:|#)/.test(url)) return url;
  const doc = docs.find((item) => item.file === url.split("#")[0]);
  return doc ? doc.path : new URL(url, `${REPO}/blob/dev/docs/workshop/`).href;
}
