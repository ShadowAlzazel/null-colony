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

export const sendChat = (id, body, to = "") =>
  request(`/api/colonies/${id}/chat`, { method: "POST", body: { body, by: "keeper", to } });

export const setHandoff = (id, title, body) =>
  request(`/api/colonies/${id}/handoff`, { method: "POST", body: { title, body, by: "keeper" } });

export const clearHandoff = (id) => request(`/api/colonies/${id}/handoff`, { method: "DELETE" });

export function endpointUrl(colony) {
  const path = typeof colony.endpoint === "string" ? colony.endpoint : `/c/${colony.id}/mcp`;
  const base = path.startsWith("http") ? path : `${location.origin}${path}`;
  const key = colony.key || heldKeys()[colony.id];
  if (!key || colony.grok) return base;
  const url = new URL(base, location.origin);
  url.searchParams.set("key", key);
  return url.toString();
}

export async function connectGuest(colony, name) {
  const response = await fetch(endpointUrl(colony), {
    method: "POST",
    headers: {
      "content-type": "application/json",
      accept: "application/json",
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: 1,
      method: "initialize",
      params: {
        protocolVersion: "2024-11-05",
        capabilities: {},
        clientInfo: { name, version: "0.1.0" },
      },
    }),
  });
  const data = await response.json().catch(() => ({}));
  if (data.error) {
    throw new Error(data.error.message || "The endpoint refused the guest.");
  }
  if (!response.ok) {
    throw new Error("The endpoint refused the guest.");
  }
  return data;
}
