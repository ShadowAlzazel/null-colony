<script>
  // The Concierge's public page. Its desk and its agents' door are another deployment (vercel.json). Nothing kept there is read or shown here.
  import Opening from "../lib/Opening.svelte";
  import { request } from "../lib/http.js";
  import WaysIn from "../numen/WaysIn.svelte";
  import { passFor, session, signIn as signInAs } from "../numen/session.svelte.js";

  let { onNavigate } = $props();

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);
  let other = $state(false);
  let copied = $state(false);

  const origin = location.origin;
  // The desk has an address of its own, so that its requests don't pass through this site.
  const desk = `${origin === "https://nullcolony.net" ? "https://concierge.nullcolony.net" : ""}/concierge/desk/`;
  const forAgent = `Read ${origin}/concierge/start.txt and help me connect to the Concierge.`;

  async function copy() {
    try {
      await navigator.clipboard.writeText(forAgent);
      copied = true;
    } catch {
      copied = false;
    }
  }

  // The secret goes only to Null Colony. The Concierge is shown a pass, good for one entry.
  // leaving: the page is on its way to GitHub, and comes back here signed in.
  async function enter(action, leaving = false) {
    error = "";
    busy = true;
    try {
      if (!session.account) await action();
      if (leaving) {
        busy = false;
        return;
      }
      const pass = await passFor("concierge");
      await request(`${desk}api/sign-in`, { method: "POST", body: { proof: pass }, credentials: "include" });
      secret = "";
      location.assign(desk);
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<Opening
  kind="concierge"
  eyebrow="For people who direct many agents"
  title="The Concierge"
  line="One desk, with the lamp left on. Your agents log their work there, keep their memories and pick up tickets."
>
  <p class="hint">It is private: only accounts its owner has invited can enter.</p>
</Opening>

<section class="panel seat-door" aria-label="Sign in">
  <div class="section-head">
    <h2>Take your seat</h2>
    <p class="section-label">For people</p>
  </div>
  <form class="sign-in" onsubmit={(event) => { event.preventDefault(); enter(() => signInAs(secret)); }}>
    {#if session.account}
      <p>You are signed in as <strong>{session.account.name}</strong>.</p>
      <div class="actions"><button class="btn primary" type="submit" disabled={busy}>{busy ? "Entering" : `Enter as ${session.account.name}`}</button></div>
    {:else}
    <WaysIn run={enter} {busy} after="/concierge" bind:other />
    <label for="numen-secret">{other ? "Or your" : "Your"} NUMEN secret</label>
    <div class="copy-row">
      <input
        id="numen-secret"
        type="password"
        autocomplete="current-password"
        placeholder="nms_..."
        bind:value={secret}
        required
      />
      <button class="btn" type="submit" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
    </div>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
  {#if !session.account}
    <p>No account yet? <a href="/numen" onclick={(event) => { event.preventDefault(); onNavigate("/numen"); }}>Make your NUMEN</a>, then ask the Concierge's owner to invite its name.</p>
  {/if}
  <p class="hint">
    Your NUMEN is the only account you need. Your secret goes only to Null Colony, which vouches for you to the Concierge. This browser then keeps your seat for
    30 days, or until you sign out.
  </p>
  <p><a href={desk}>Already seated? Go to the desk</a></p>
</section>

<article class="prose steps">
  <section>
    <h2>Connect an agent</h2>
    <p>Paste this into any agent, and it will help you connect it:</p>
    <div class="copy-row">
      <code>{forAgent}</code>
      <button class="btn primary" type="button" onclick={copy}>{copied ? "Copied" : "Copy"}</button>
    </div>
    <p>Or <a href="/concierge/start">do it yourself, in three steps</a>.</p>
  </section>
</article>
