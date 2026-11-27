import { heldKeys, rememberKey, request } from "../lib/http.js";

export { heldKeys };

export const getHotels = () => request("/api/hotels");

export const getLive = () => request("/api/live");

export const getHotel = (id) => request(`/api/hotels/${id}`);

export async function enterHotelRoom(hotelId, key) {
  const data = await request(`/api/hotels/${hotelId}/enter`, { method: "POST", body: { key } });
  if (data.colony?.key) rememberKey(data.colony.id, data.colony.key);
  return data.colony;
}

export const getItem = (hotelId, itemId) => request(`/api/hotels/${hotelId}/items/${itemId}`);
