// The small part of Markdown our docs use, to HTML. Every word is escaped; a link goes only where `to` sends it.
const LIST = /^(\s*)([-*]|\d+[.)])\s+(.*)$/;
const RULE = /^\|?[\s:|-]+\|?\s*$/;

const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

export function inline(text, to) {
  const spans = /(`[^`]+`)|\[([^\]]+)\]\(([^)\s]+)\)|(https?:\/\/[^\s)<>]*[^\s)<>.,;:])|\*\*(.+?)\*\*|\*([^*\s][^*]*?)\*/g;
  let html = "";
  let from = 0;
  for (const match of text.matchAll(spans)) {
    html += escape(text.slice(from, match.index));
    from = match.index + match[0].length;
    const [, code, words, url, bare, strong, em] = match;
    if (code) html += `<code>${escape(code.slice(1, -1))}</code>`;
    else if (words) html += link(to(url), inline(words, to));
    else if (bare) html += link(bare, escape(bare));
    else if (strong) html += `<strong>${inline(strong, to)}</strong>`;
    else html += `<em>${inline(em, to)}</em>`;
  }
  return html + escape(text.slice(from));
}

function link(href, words) {
  if (!href || !/^(https?:\/\/|\/|#)/.test(href)) return words;
  const away = /^https?:/.test(href) ? ' target="_blank" rel="noopener noreferrer"' : "";
  return `<a href="${escape(href)}"${away}>${words}</a>`;
}

function list(lines, at, indent, to) {
  const first = lines[at].match(LIST);
  const ordered = /\d/.test(first[2]);
  const items = [];
  while (at < lines.length) {
    const line = lines[at];
    const item = line.match(LIST);
    const depth = item ? item[1].length : -1;
    if (!line.trim()) {
      const after = lines[at + 1] ?? "";
      const next = after.match(LIST);
      if (next && next[1].length >= indent) { at++; continue; }
      // An indented paragraph after a blank line still belongs to the item above it.
      if (!next && after.search(/\S/) > indent && items.length) {
        items[items.length - 1] += `<p>${inline(after.trim(), to)}</p>`;
        at += 2;
        continue;
      }
      break;
    }
    if (item && depth === indent) { items.push(inline(item[3], to)); at++; }
    else if (item && depth > indent && items.length) {
      const [nested, next] = list(lines, at, depth, to);
      items[items.length - 1] += nested;
      at = next;
    } else if (!item && /^\s/.test(line) && items.length) { items[items.length - 1] += ` ${inline(line.trim(), to)}`; at++; }
    else break;
  }
  const tag = ordered ? "ol" : "ul";
  const start = ordered && parseInt(first[2]) !== 1 ? ` start="${parseInt(first[2])}"` : "";
  return [`<${tag}${start}>${items.map((item) => `<li>${item}</li>`).join("")}</${tag}>`, at];
}

const cells = (row) => row.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());

export function render(markdown, to = (url) => url) {
  const lines = markdown.replace(/\r/g, "").split("\n");
  const html = [];
  let at = 0;
  const opens = (line) => /^(#{1,4}\s|```|>|\|)/.test(line) || LIST.test(line);
  while (at < lines.length) {
    const line = lines[at];
    let heading;
    if (!line.trim()) at++;
    else if (line.startsWith("```")) {
      const body = [];
      while (++at < lines.length && !lines[at].startsWith("```")) body.push(lines[at]);
      at++;
      html.push(`<pre><code>${escape(body.join("\n"))}</code></pre>`);
    } else if ((heading = line.match(/^(#{1,4})\s+(.*)$/))) {
      html.push(`<h${heading[1].length}>${inline(heading[2], to)}</h${heading[1].length}>`);
      at++;
    } else if (line.startsWith(">")) {
      const quoted = [];
      while (at < lines.length && lines[at].startsWith(">")) quoted.push(lines[at++].replace(/^>\s?/, ""));
      html.push(`<blockquote>${render(quoted.join("\n"), to)}</blockquote>`);
    } else if (line.startsWith("|") && RULE.test(lines[at + 1] ?? "")) {
      const head = cells(line).map((cell) => `<th>${inline(cell, to)}</th>`).join("");
      const rows = [];
      at += 2;
      while (at < lines.length && lines[at].startsWith("|")) rows.push(cells(lines[at++]).map((cell) => `<td>${inline(cell, to)}</td>`).join(""));
      html.push(`<div class="table"><table><thead><tr>${head}</tr></thead><tbody>${rows.map((row) => `<tr>${row}</tr>`).join("")}</tbody></table></div>`);
    } else if (LIST.test(line)) {
      const [nested, next] = list(lines, at, line.match(LIST)[1].length, to);
      html.push(nested);
      at = next;
    } else {
      const words = [];
      while (at < lines.length && lines[at].trim() && (!words.length || !opens(lines[at]))) words.push(lines[at++].trim());
      html.push(`<p>${inline(words.join(" "), to)}</p>`);
    }
  }
  return html.join("\n");
}
