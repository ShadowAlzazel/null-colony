// The browser's half of a passkey: the server's options in, the proof out. Bytes travel as base64url.
export const canUsePasskeys = () => Boolean(globalThis.PublicKeyCredential && navigator.credentials);

const bytes = (text) => Uint8Array.from(atob(text.replace(/-/g, "+").replace(/_/g, "/")), (letter) => letter.charCodeAt(0));
const text = (buffer) =>
  btoa(String.fromCharCode(...new Uint8Array(buffer))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const ids = (list = []) => list.map((one) => ({ ...one, id: bytes(one.id) }));

function proof(credential, fields) {
  const response = Object.fromEntries(fields.filter((field) => credential.response[field]).map((field) => [field, text(credential.response[field])]));
  return { id: credential.id, rawId: text(credential.rawId), type: credential.type, response, clientExtensionResults: {} };
}

// Closing the browser's own window is a choice, not a failure: it is said gently.
async function ask(action) {
  try {
    return await action();
  } catch (err) {
    if (err.name === "InvalidStateError") throw new Error("This device already has a passkey for this account.");
    if (err.name === "NotAllowedError" || err.name === "AbortError") throw new Error("No passkey was used.");
    throw new Error("This browser could not use a passkey here.");
  }
}

export async function createPasskey(options) {
  const publicKey = {
    ...options,
    challenge: bytes(options.challenge),
    user: { ...options.user, id: bytes(options.user.id) },
    excludeCredentials: ids(options.excludeCredentials),
  };
  return proof(await ask(() => navigator.credentials.create({ publicKey })), ["clientDataJSON", "attestationObject"]);
}

export async function provePasskey(options) {
  const publicKey = { ...options, challenge: bytes(options.challenge), allowCredentials: ids(options.allowCredentials) };
  return proof(await ask(() => navigator.credentials.get({ publicKey })), ["clientDataJSON", "authenticatorData", "signature", "userHandle"]);
}
