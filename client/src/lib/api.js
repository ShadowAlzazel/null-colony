async function request(path, options = {}) {
  const response = await fetch(path, {
    method: options.method || "GET",
    headers: { "content-type": "application/json", accept: "application/json" },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || "The colony process refused that.");
  }
  return data;
}

export const getHotels = () => request("/api/hotels");

export const getHotel = (id) => request(`/api/hotels/${id}`);

export const getState = () => request("/api/state");

export const foundColony = (name, intent) =>
  request("/api/colonies", { method: "POST", body: { name, intent } });

export const dissolveColony = (id) => request(`/api/colonies/${id}`, { method: "DELETE" });

export const setDoor = (id, door, open) =>
  request(`/api/colonies/${id}/doors/${door}`, { method: "POST", body: { open } });

export const clearSeat = (id, seatId) =>
  request(`/api/colonies/${id}/seats/${seatId}`, { method: "DELETE" });

export const leaveNote = (id, body) =>
  request(`/api/colonies/${id}/notes`, { method: "POST", body: { body, by: "keeper" } });

export const sendChat = (id, body) =>
  request(`/api/colonies/${id}/chat`, { method: "POST", body: { body, by: "keeper" } });

export const setHandoff = (id, title, body) =>
  request(`/api/colonies/${id}/handoff`, { method: "POST", body: { title, body, by: "keeper" } });

export const clearHandoff = (id) => request(`/api/colonies/${id}/handoff`, { method: "DELETE" });

export function endpointUrl(colony) {
  if (typeof colony.endpoint === "string" && colony.endpoint.startsWith("http")) {
    return colony.endpoint;
  }
  return `${location.origin}/c/${colony.id}/mcp`;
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
