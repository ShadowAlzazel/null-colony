// Every file in docs/workshop/ is a guide at /workshop/<name>, in the order of its number. Its head says how it is listed.
import { REPO } from "../register/site.js";

const files = import.meta.glob("../../../docs/workshop/*.md", { query: "?raw", import: "default", eager: true });

function read(text) {
  const [, head = "", body = text] = text.match(/^---\n([\s\S]*?)\n---\n+([\s\S]*)$/) ?? [];
  const fields = Object.fromEntries(head.split("\n").map((line) => line.split(/:\s*(.*)/s, 2)).filter(([key]) => key));
  return { fields, body };
}

export const docs = Object.entries(files)
  .sort(([a], [b]) => a.localeCompare(b, undefined, { numeric: true }))
  .map(([path, text]) => {
    const file = path.split("/").pop();
    const name = file.replace(/^\d+-/, "").replace(/\.md$/, "").toLowerCase();
    const { fields, body } = read(text);
    return {
      file,
      title: body.match(/^# (.+)$/m)?.[1] ?? name,
      summary: fields.summary ?? "",
      tags: (fields.tags ?? "").split(",").map((tag) => tag.trim()).filter(Boolean),
      group: fields.group || "Guides",
      date: fields.date ?? "",
      icon: fields.icon || "book",
      path: `/workshop/${name}`,
      source: `${REPO}/blob/dev/docs/workshop/${file}`,
      text: body.replace(/^# .+\n+/, ""),
    };
  });

// A link between these docs stays on the site; any other file of the repo opens on GitHub.
export function linkFor(url) {
  if (/^(https?:|#)/.test(url)) return url;
  const doc = docs.find((item) => item.file === url.split("#")[0]);
  return doc ? doc.path : new URL(url, `${REPO}/blob/dev/docs/workshop/`).href;
}

export const dated = (date) =>
  date ? new Date(`${date}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) : "";
