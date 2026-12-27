// What an app asked for when it opened /numen/allow/<building>. Signing in through GitHub leaves this page, so it waits in the tab.
const ASKED = "numen.asked";

export function askedHere() {
  const query = new URLSearchParams(location.search);
  if (query.has("client_id")) {
    const asked = Object.fromEntries(query);
    sessionStorage.setItem(ASKED, JSON.stringify({ at: location.pathname, asked }));
    return asked;
  }
  const kept = JSON.parse(sessionStorage.getItem(ASKED) || "null");
  return kept?.at === location.pathname ? kept.asked : {};
}

export const answered = () => sessionStorage.removeItem(ASKED);
