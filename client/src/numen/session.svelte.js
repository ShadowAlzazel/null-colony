// Who is signed in on this page. The secret, or the session a passkey opened, is held only in memory: a reload or a closed tab forgets it.
import { request } from "../lib/http.js";
import { createPasskey, provePasskey } from "./passkey.js";

// fresh is a new account's secret, shown until its owner says it is kept.
export const session = $state({ account: null, fresh: "", renewed: false });
let secret = "";

async function self(bearer, changes = {}) {
  const { account } = await request("/api/numen/self", {
    method: "POST",
    headers: { authorization: `Bearer ${bearer}` },
    body: changes,
  });
  return account;
}

// A paste often brings the words around the secret along, so it is looked for inside what was given.
export async function signIn(given) {
  const clean = given.match(/nms_[\w-]{43}/)?.[0] ?? given.trim();
  if (!clean.startsWith("nms_")) throw new Error("That is not a NUMEN secret. Yours starts with nms_ and has 47 characters.");
  session.account = await self(clean);
  secret = clean;
}

export async function make(wanted) {
  const made = await request("/api/numen/account", { method: "POST", body: wanted });
  secret = session.fresh = made.secret;
  session.account = made.account;
  session.renewed = false;
}

// A new secret in place of the one signed in with, which stops working at once.
export async function renew() {
  const given = await request("/api/numen/secret", { method: "POST", headers: { authorization: `Bearer ${secret}` }, body: {} });
  secret = session.fresh = given.secret;
  session.renewed = true;
}

export const kept = () => (session.fresh = "");

// A pass for one place, so that place never sees the secret.
export async function passFor(place) {
  const { pass } = await request("/api/numen/pass", {
    method: "POST",
    headers: { authorization: `Bearer ${secret}` },
    body: { place },
  });
  return pass;
}

export async function save(changes) {
  session.account = await self(secret, changes);
}

const passkeys = (step, body = {}, bearer = secret) =>
  request(`/api/numen/passkeys${step && `/${step}`}`, { method: "POST", headers: bearer ? { authorization: `Bearer ${bearer}` } : {}, body });

export const listPasskeys = async () => (await passkeys("")).passkeys;
export const removePasskey = async (passkey) => (await passkeys("remove", { passkey })).passkeys;

export async function addPasskey() {
  const { options, ticket } = await passkeys("ask-add");
  return (await passkeys("add", { credential: await createPasskey(options), ticket })).passkeys;
}

export async function signInWithPasskey() {
  const { options, ticket } = await passkeys("ask-sign-in", {}, "");
  const opened = await passkeys("sign-in", { credential: await provePasskey(options), ticket }, "");
  secret = opened.session;
  session.account = opened.account;
}

export function signOut() {
  secret = "";
  session.account = null;
}
