import { heldKeys, rememberKey, request } from "../lib/http.js";
import { FALLBACK } from "./site.js";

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

export const getHotels = () => ask("/api/hotels");

export const getLive = () => ask("/api/live");

export const getHotel = (id) => ask(`/api/hotels/${id}`);

export async function enterHotelRoom(hotelId, key) {
  const data = await ask(`/api/hotels/${hotelId}/enter`, { method: "POST", body: { key } });
  if (data.colony?.key) rememberKey(data.colony.id, data.colony.key);
  return data.colony;
}

export const getItem = (hotelId, itemId) => ask(`/api/hotels/${hotelId}/items/${itemId}`);
