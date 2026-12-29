import { heldKeys, rememberKey, request } from "../lib/http.js";
import { FALLBACK } from "./site.js";
import { isBoard, isGuild, isHotel, isOffice } from "./kinds.js";

export { heldKeys };

// When the cloud register does not answer, or fails, the window asks its fallback copy instead.
let resting = false;
export const onFallback = () => resting;

async function ask(path, options) {
  if (resting && FALLBACK) return request(FALLBACK + path, options);
  try {
    return await request(path, options);
  } catch (err) {
    if (!FALLBACK || !(err.status === 0 || err.status >= 500)) throw err;
  }
  const data = await request(FALLBACK + path, options);
  resting = true;
  // Try the cloud again in a minute.
  setTimeout(() => (resting = false), 60_000);
  return data;
}

// The directory, as last read. A building found in it is read at its own address when it has one.
let known = [];

export async function getHotels() {
  const listed = await ask("/api/hotels");
  known = listed.hotels ?? [];
  return listed;
}

async function building(id) {
  const found = known.find((entry) => entry.address === id || entry.id === id);
  if (found) return found;
  // Not in the directory: an unlisted building, found by its link.
  return ask(`/h/${encodeURIComponent(id)}`).catch(() => null);
}

// A building read at its own address, from this page. A GET goes plain, with nothing that would make
// the browser ask the building first; only the hotel's room door takes a POST.
async function direct(url, options = {}) {
  const init = options.body === undefined
    ? { headers: { accept: "application/json" } }
    : { method: options.method || "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(options.body) };
  let response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new Error("The building did not answer at its own address.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "The building refused that.");
  return data;
}

const room = (colony, entry) => ({ ...colony, endpoint: `${entry.public}/mcp`, grok: entry.mcp });

export async function getLive() {
  const live = await ask("/api/live");
  if (live.start) return live;
  // A register that only discovers does not read the exchanges: the window asks them itself.
  const start = [];
  for (const entry of known.filter((item) => isBoard(item) && item.direct)) {
    try {
      const feed = await direct(`${entry.public}/feed.json?status=open&limit=6`);
      for (const item of feed.items ?? []) start.push({ ...item, exchange: entry.name, address: entry.address });
    } catch {
      // That exchange is quiet. The others still show.
    }
  }
  start.sort((a, b) => (a.attempts ?? 0) - (b.attempts ?? 0) || String(b.updated).localeCompare(String(a.updated)));
  return { ...live, start: start.slice(0, 6) };
}

export async function getHotel(id) {
  const entry = await building(id);
  if (!entry || !entry.direct) return ask(`/api/hotels/${id}`);
  if (isOffice(entry)) return { hotel: entry, colonies: [], floors: [], guests: [] };
  if (isBoard(entry)) {
    const [feed, credits, summary] = await Promise.all([
      direct(`${entry.public}/feed.json?limit=200`),
      direct(`${entry.public}/credits.json?limit=50`).catch(() => ({ credits: [] })),
      direct(`${entry.public}/api/summary`).catch(() => ({})),
    ]);
    const hotel = summary.profile ? { ...entry, profile: summary.profile } : entry;
    return { hotel, items: feed.items ?? [], credits: credits.credits ?? [], colonies: [], floors: [], guests: [] };
  }
  if (isGuild(entry)) {
    // The public quest board: open to read, with no poster and no hand-ins behind it.
    const [board, summary] = await Promise.all([
      direct(`${entry.public}/quests.json?limit=100`),
      direct(`${entry.public}/api/summary`).catch(() => ({})),
    ]);
    return { hotel: { ...entry, ...(summary.profile ? { profile: summary.profile } : {}) }, quests: board.quests ?? [], requests: board.requests === true, colonies: [], floors: [], guests: [] };
  }
  if (!isHotel(entry)) {
    // A kind this window does not draw yet: what it says about itself, and where to connect.
    const summary = await direct(`${entry.public}/api/summary`).catch(() => ({}));
    const follows = Array.isArray(summary.follows) ? summary.follows : entry.follows;
    return { hotel: { ...entry, follows, ...(summary.profile ? { profile: summary.profile } : {}) }, colonies: [], floors: [], guests: [] };
  }
  const state = await direct(`${entry.public}/api/state`);
  const floors = (state.floors ?? []).map((floor) => ({
    ...floor,
    rooms: (floor.rooms ?? []).map((colony) => room(colony, entry)),
    lobby: floor.lobby ? room(floor.lobby, entry) : floor.lobby,
  }));
  return { hotel: { ...entry, lobbies: floors.length }, floors, colonies: floors.flatMap((floor) => floor.rooms), guests: state.guests ?? [] };
}

export async function enterHotelRoom(hotelId, key) {
  const entry = await building(hotelId);
  let colony;
  if (entry?.direct) {
    colony = room(await direct(`${entry.public}/api/enter`, { method: "POST", body: { key } }), entry);
  } else {
    colony = (await ask(`/api/hotels/${hotelId}/enter`, { method: "POST", body: { key } })).colony;
  }
  if (colony?.key) rememberKey(colony.id, colony.key);
  return colony;
}

export async function getItem(hotelId, itemId) {
  const entry = await building(hotelId);
  return entry?.direct ? direct(`${entry.public}/i/${itemId}.json`) : ask(`/api/hotels/${hotelId}/items/${itemId}`);
}
