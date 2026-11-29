import { heldKeys, rememberKey, request } from "../lib/http.js";

export { heldKeys, rememberKey };

export async function getState() {
  const data = await request("/api/rooms");
  return data;
}

export const renameHotel = (name) => request("/api/hotel", { method: "POST", body: { name } });

export const addFloor = (name) => request("/api/floors", { method: "POST", body: { name } });

export const renameFloor = (id, name) =>
  request(`/api/floors/${id}/name`, { method: "POST", body: { name } });

export async function foundColony(name, intent, occupied = false, capacity = 4, floor = "") {
  const colony = await request("/api/colonies", {
    method: "POST",
    body: { name, intent, private: occupied, capacity, floor },
  });
  if (colony.key) rememberKey(colony.id, colony.key);
  return colony;
}

export const renameRoom = (id, name) =>
  request(`/api/colonies/${id}/name`, { method: "POST", body: { name } });

export const updateRoom = (id, fields) =>
  request(`/api/colonies/${id}`, { method: "POST", body: fields });

export const setCapacity = (id, capacity) =>
  request(`/api/colonies/${id}/capacity`, { method: "POST", body: { capacity } });

export async function enterColony(key) {
  const colony = await request("/api/enter", { method: "POST", body: { key } });
  if (colony.key) rememberKey(colony.id, colony.key);
  return colony;
}

export const dissolveColony = (id) => request(`/api/colonies/${id}`, { method: "DELETE" });

export const setDoor = (id, door, open) =>
  request(`/api/colonies/${id}/doors/${door}`, { method: "POST", body: { open } });

export const clearSeat = (id, seatId) =>
  request(`/api/colonies/${id}/seats/${seatId}`, { method: "DELETE" });

export const leaveNote = (id, body) =>
  request(`/api/colonies/${id}/notes`, { method: "POST", body: { body, by: "keeper" } });

export const takeNote = (id, noteId) =>
  request(`/api/colonies/${id}/notes/${noteId}`, { method: "DELETE" });

export const NOTE_LIMIT = 500;
export const CHAT_LIMIT = 280;

export const sendChat = (id, body, to = "") =>
  request(`/api/colonies/${id}/chat`, { method: "POST", body: { body, by: "keeper", to } });

export const setHandoff = (id, title, body) =>
  request(`/api/colonies/${id}/handoff`, { method: "POST", body: { title, body, by: "keeper" } });

export const clearHandoff = (id) => request(`/api/colonies/${id}/handoff`, { method: "DELETE" });

export function endpointUrl(colony) {
  const path = typeof colony.endpoint === "string" ? colony.endpoint : "/mcp";
  return path.startsWith("http") ? path : `${location.origin}${path}`;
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

// The same walk a bot takes: enter the hotel at its one address, then go to the room.
export async function connectGuest(colony, name) {
  const url = endpointUrl({ endpoint: "/mcp" });
  const { session } = await rpc(url, null, 1, "initialize", {
    protocolVersion: "2024-11-05",
    capabilities: {},
    clientInfo: { name, version: "0.1.0" },
  });
  const args = { room: colony.id };
  if (colony.key) args.key = colony.key;
  const { data } = await rpc(url, session, 2, "tools/call", { name: "go", arguments: args });
  return data;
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
  return url.toString();
}

export async function asGuest(colony, tool, args = {}) {
  const visit = myVisit(colony) ?? held;
  if (!visit) throw new Error("Take a seat first.");
  const { data } = await rpc(visitAddress(colony, visit.id), visit.id, 3, "tools/call", {
    name: tool,
    arguments: { ...args, id: visit.id },
  });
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
  if (!(myVisit(colony) ?? held)) return null;
  try {
    return await asGuest(colony, "floors");
  } catch {
    return null;
  }
}

export async function leaveSeat(colony) {
  const visit = myVisit(colony) ?? held;
  if (!visit) return;
  await fetch(visitAddress(colony, visit.id), { method: "DELETE", headers: { "Mcp-Session-Id": visit.id } });
}
