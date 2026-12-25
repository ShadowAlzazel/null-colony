// Who is signed in on this page. The secret is held only in memory: a reload or a closed tab forgets it.
import { request } from "../lib/http.js";

export const session = $state({ account: null });
let secret = "";

async function self(bearer, changes = {}) {
  const { account } = await request("/api/numen/self", {
    method: "POST",
    headers: { authorization: `Bearer ${bearer}` },
    body: changes,
  });
  return account;
}

export async function signIn(given) {
  session.account = await self(given.trim());
  secret = given.trim();
}

export async function save(changes) {
  session.account = await self(secret, changes);
}

export function signOut() {
  secret = "";
  session.account = null;
}
