// Who is signed in on this page. The secret, or the session a passkey opened, is held only in memory: a reload or a closed tab forgets it.
import { request } from "../lib/http.js";
import { canUsePasskeys, createPasskey, provePasskey } from "./passkey.js";

// fresh is a new account's secret, shown until its owner says it is kept.
// arriving is someone back from GitHub with no account yet: what they are called there, and what links it.
export const session = $state({ account: null, fresh: "", renewed: false, arriving: null });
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
function secretIn(given) {
  const clean = given.match(/nms_[\w-]{43}/)?.[0] ?? given.trim();
  if (!clean.startsWith("nms_") && clean.includes("ncc_")) throw new Error("That is a key to the Concierge (ncc_...). This needs the NUMEN secret, which starts with nms_ and has 47 characters.");
  if (!clean.startsWith("nms_")) throw new Error("That is not a NUMEN secret. One starts with nms_ and has 47 characters.");
  return clean;
}

export async function signIn(given) {
  const clean = secretIn(given);
  session.account = await self(clean);
  secret = clean;
}

export async function make(wanted) {
  const link = session.arriving?.link;
  const made = await request("/api/numen/account", { method: "POST", body: link ? { ...wanted, link } : wanted });
  session.arriving = null;
  secret = session.fresh = made.secret;
  session.account = made.account;
  session.renewed = false;
}

// Sensitive actions (/secret, passkeys, unlink) need the root secret or a passkey proof from the last 5 minutes.
async function withFreshProof(action, proofSecret = "") {
  if (proofSecret) return action(secretIn(proofSecret));
  try {
    return await action(secret);
  } catch (err) {
    if (err.data?.needs === "fresh_proof" && err.data?.ask?.includes("passkey") && canUsePasskeys()) {
      const { options, ticket } = await passkeys("ask-sign-in", {}, "");
      const opened = await passkeys("sign-in", { credential: await provePasskey(options), ticket }, "");
      if (session.account && opened.account.numen_id !== session.account.numen_id) {
        throw new Error("That passkey opens another account. Confirm with this account's passkey or secret.");
      }
      secret = opened.session;
      session.account = opened.account;
      return action(secret);
    }
    throw err;
  }
}

// A new secret in place of the one signed in with, which stops working at once.
export async function renew(proofSecret = "") {
  const given = await withFreshProof(
    (bearer) => request("/api/numen/secret", { method: "POST", headers: { authorization: `Bearer ${bearer}` }, body: {} }),
    proofSecret,
  );
  secret = session.fresh = given.secret;
  session.renewed = true;
}

export const kept = () => (session.fresh = "");

// A pass for one place, so that place never sees the secret.
export async function passFor(place, bearer = secret) {
  const { pass } = await request("/api/numen/pass", {
    method: "POST",
    headers: { authorization: `Bearer ${bearer}` },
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
export const removePasskey = async (passkey, proofSecret = "") =>
  (await withFreshProof((bearer) => passkeys("remove", { passkey }, bearer), proofSecret)).passkeys;

export async function addPasskey(proofSecret = "") {
  const { options, ticket } = await passkeys("ask-add");
  const credential = await createPasskey(options);
  return (await withFreshProof((bearer) => passkeys("add", { credential, ticket }, bearer), proofSecret)).passkeys;
}

export async function signInWithPasskey() {
  const { options, ticket } = await passkeys("ask-sign-in", {}, "");
  const opened = await passkeys("sign-in", { credential: await provePasskey(options), ticket }, "");
  secret = opened.session;
  session.account = opened.account;
}

// Apps that sign in as this account (nullcolony/numen/apps.py). askApp reads who asks, before anyone signs in.
const apps = (step, body = {}, bearer = secret) =>
  request(`/api/numen/apps${step && `/${step}`}`, { method: "POST", headers: bearer ? { authorization: `Bearer ${bearer}` } : {}, body });

export const askApp = (address, asked) => apps("ask", { address, asked }, "");
export const allowApp = (address, asked) => apps("allow", { address, asked });
export const listApps = async () => (await apps("")).apps;
export const endApp = async (app_id) => (await apps("remove", { app_id })).apps;

// The agents at the Concierge, which answers its owner alone. Each question takes a pass of its own.
async function atConcierge(more) {
  const proof = await passFor("concierge");
  return request("/concierge/desk/api/connected", { method: "POST", body: { proof, ...more } });
}

export const listAgents = () => atConcierge({});
export const endKey = (key) => atConcierge({ end: key });
export const connectAgent = ({ name, platform, projects }) => atConcierge({ connect: name, platform, projects });

// The agent's secret goes to Null Colony alone, for a pass. The Concierge is shown the pass.
export const linkNumen = async (agent, given) => atConcierge({ link: agent, numen: await passFor("concierge", secretIn(given)) });

// A NUMEN for an agent of this person's. They stay signed in as themselves, and its secret goes to them alone.
export const makeFor = async (agent, true_form) =>
  (await request("/api/numen/account", { method: "POST", body: { kind: "agent", name: agent.name, true_form, platform: agent.platform } })).secret;

const links = (step, body = {}, bearer = secret) =>
  request(`/api/numen/links${step && `/${step}`}`, { method: "POST", headers: bearer ? { authorization: `Bearer ${bearer}` } : {}, body });

// The outside services this site may use, asked once. None is a fine answer.
let offered;
export const waysIn = () => (offered ??= request("/api/numen/links").then((said) => said.ways, () => []));
export const listLinks = async () => (await links("")).links;
export const unlink = async (way, proofSecret = "") =>
  (await withFreshProof((bearer) => links("remove", { way }, bearer), proofSecret)).links;

// Leaving for a service ends this page, so the ticket waits in the tab. It is no use without the service's answer.
const LEFT = "numen.left";

export async function leaveFor(way, after = "/numen") {
  const { url, ticket } = await links("ask", { way });
  sessionStorage.setItem(LEFT, JSON.stringify({ ticket, after }));
  location.assign(url);
}

// Back from a service: signs in and says which page they were on, or leaves session.arriving for someone new.
export async function comeBack(query) {
  const left = JSON.parse(sessionStorage.getItem(LEFT) || "null");
  sessionStorage.removeItem(LEFT);
  if (query.get("error")) throw new Error("Nothing was linked and no one was signed in.");
  if (!left) throw new Error("That sign-in was not started in this tab. Try again.");
  const said = await links("back", { ticket: left.ticket, state: query.get("state"), code: query.get("code") }, "");
  if (said.new) {
    session.arriving = said.new;
    return "/numen";
  }
  secret = said.session;
  session.account = said.account;
  return left.after;
}

export function signOut() {
  const current = secret;
  secret = "";
  session.account = null;
  if (current.startsWith("ncs_")) {
    request("/api/numen/sign-out", { method: "POST", headers: { authorization: `Bearer ${current}` }, body: {} }).catch(() => {});
  }
}
