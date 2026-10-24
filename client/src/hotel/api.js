import { heldKeys, rememberKey, request } from "../lib/http.js";

export { heldKeys, rememberKey };

export async function getState() {
  const data = await request("/api/state");
  const keys = heldKeys();
  const colonies = [];
  for (const colony of data.colonies) {
    if (colony.occupied && keys[colony.id]) {
      try {
        colonies.push(await request(`/api/colonies/${colony.id}`));
        continue;
      } catch {
        colonies.push(colony);
        continue;
      }
    }
    colonies.push(colony);
  }
  return { colonies };
}

export async function foundColony(name, intent, occupied = false) {
  const colony = await request("/api/colonies", {
    method: "POST",
    body: { name, intent, private: occupied },
  });
  if (colony.key) rememberKey(colony.id, colony.key);
  return colony;
}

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
  const base =
    typeof colony.endpoint === "string" && colony.endpoint.startsWith("http")
      ? colony.endpoint
      : `${location.origin}/c/${colony.id}/mcp`;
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
