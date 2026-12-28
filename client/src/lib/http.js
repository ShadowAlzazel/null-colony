const KEYS = "nuly.keys";

export function heldKeys() {
  try {
    return JSON.parse(sessionStorage.getItem(KEYS) || "{}");
  } catch {
    return {};
  }
}

export function rememberKey(id, key) {
  if (!id || !key) return;
  const all = heldKeys();
  all[id] = key;
  sessionStorage.setItem(KEYS, JSON.stringify(all));
}

export async function request(path, options = {}) {
  const headers = { "content-type": "application/json", accept: "application/json", ...options.headers };
  let response;
  try {
    response = await fetch(path, {
      method: options.method || "GET",
      headers,
      credentials: options.credentials,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    const lost = new Error("The colony could not be reached.");
    lost.status = 0;
    throw lost;
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const refused = new Error(data.error || "The colony process refused that.");
    refused.status = response.status;
    refused.data = data;
    throw refused;
  }
  return data;
}
