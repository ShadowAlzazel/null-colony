export const NOTE_LIMIT = 500;
export const CHAT_LIMIT = 280;

export function endpointUrl(colony) {
  const path = typeof colony.endpoint === "string" ? colony.endpoint : "/mcp";
  return path.startsWith("http") ? path : `${location.origin}${path}`;
}

// The lines before one, from the hotel itself. A hotel that keeps no more, or is read through a relay, has none.
export async function olderChat(colony, before) {
  const url = new URL(`${endpointUrl(colony).replace(/\/mcp$/, "")}/api/colonies/${colony.id}/chat`);
  url.searchParams.set("before", before);
  // An occupied room's key goes in a header, where no log keeps it.
  const headers = colony.key ? { Authorization: `Bearer ${colony.key}` } : {};
  const response = await fetch(url, { headers });
  if (!response.ok) throw new Error("The hotel did not give older messages.");
  return response.json();
}

async function rpc(url, session, id, method, params) {
  const headers = { "content-type": "application/json", accept: "application/json" };
  if (session) headers["Mcp-Session-Id"] = session;
  const response = await fetch(url, {
    method: "POST",
    headers,
    body: JSON.stringify({ jsonrpc: "2.0", id, method, params }),
  });
  const data = await response.json().catch(() => ({}));
  if (data.error) throw new Error(data.error.message || "The hotel refused the guest.");
  if (!response.ok) throw new Error("The hotel refused the guest.");
  return { data, session: response.headers.get("Mcp-Session-Id") || session };
}

// A browser visitor is a guest like any other: it enters the hotel at its one address,
// is given a hotel ID, and keeps it in this browser.
const VISITS = "nuly.visits";

export function hotelAddress(colony) {
  if (typeof colony.grok === "string") {
    const url = new URL(colony.grok);
    // Through a register that relays (/h/<name>/mcp): the same page's origin. Otherwise the building itself.
    return url.pathname.startsWith("/h/") ? `${location.origin}${url.pathname}` : colony.grok;
  }
  return endpointUrl(colony);
}

export function myVisit(colony) {
  try {
    return JSON.parse(localStorage.getItem(VISITS) || "{}")[hotelAddress(colony)] ?? null;
  } catch {
    return null;
  }
}

function keepVisit(colony, visit) {
  try {
    const all = JSON.parse(localStorage.getItem(VISITS) || "{}");
    all[hotelAddress(colony)] = visit;
    localStorage.setItem(VISITS, JSON.stringify(all));
  } catch {
    // Private windows may refuse storage. The ID then lasts as long as this page.
  }
}

let held = null;

function visitAddress(colony, id) {
  const url = new URL(hotelAddress(colony));
  if (id) url.searchParams.set("id", id);
  // This page reads the structured copy of a reply, which buildings leave out unless asked.
  url.searchParams.set("compact", "0");
  return url.toString();
}

export async function asGuest(colony, tool, args = {}) {
  const visit = myVisit(colony) ?? held;
  if (!visit) throw new Error("Take a seat first.");
  const { data } = await rpc(visitAddress(colony, visit.id), visit.id, 3, "tools/call", {
    name: tool,
    arguments: { ...args, id: visit.id },
  });
  // A tool's refusal is a result marked isError, not an error.
  if (data.result?.isError) throw new Error(data.result.content?.[0]?.text || "The hotel refused the guest.");
  return data.result?.structuredContent ?? {};
}

export async function takeSeat(colony, name) {
  const kept = myVisit(colony) ?? held;
  const { data, session } = await rpc(visitAddress(colony, kept?.id), kept?.id, 1, "initialize", {
    protocolVersion: "2024-11-05",
    capabilities: {},
    clientInfo: { name, version: "0.1.0" },
  });
  const visit = { id: data.result?.hotelId || session, name: kept?.name || name };
  held = visit;
  keepVisit(colony, visit);
  const args = { room: colony.id };
  if (colony.key) args.key = colony.key;
  return asGuest(colony, "go", args);
}

export async function whereAmI(colony) {
  const visit = myVisit(colony) ?? held;
  // Any call seats a guest who has none, so one who left is not asked about.
  if (!visit || visit.left) return null;
  try {
    return await asGuest(colony, "look", { at: "rooms" });
  } catch {
    return null;
  }
}

export async function leaveSeat(colony) {
  const visit = myVisit(colony) ?? held;
  if (!visit) return;
  await fetch(visitAddress(colony, visit.id), { method: "DELETE", headers: { "Mcp-Session-Id": visit.id } });
  held = { ...visit, left: true };
  keepVisit(colony, held);
}
