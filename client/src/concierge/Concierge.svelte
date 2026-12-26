<script>
  // The Concierge's public page. Its desk and its agents' door are another deployment, passed through at this
  // address (vercel.json). Nothing kept there is read or shown here.
  import Opening from "../lib/Opening.svelte";
  import { request } from "../lib/http.js";
  import { canUsePasskeys } from "../numen/passkey.js";
  import { passFor, session, signIn as signInAs, signInWithPasskey } from "../numen/session.svelte.js";

  let { onNavigate } = $props();

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);

  const origin = location.origin;

  // The secret goes only to Null Colony. The Concierge is shown a pass, good for one entry.
  async function signIn(event, withPasskey = false) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      if (!session.account) await (withPasskey ? signInWithPasskey() : signInAs(secret));
      const pass = await passFor("concierge");
      await request("/concierge/desk/api/sign-in", { method: "POST", body: { proof: pass } });
      secret = "";
      location.assign("/concierge/desk/");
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
  <form class="sign-in" onsubmit={signIn}>
    {#if session.account}
      <p>You are signed in as <strong>{session.account.name}</strong>.</p>
      <div class="actions"><button class="btn primary" type="submit" disabled={busy}>{busy ? "Entering" : `Enter as ${session.account.name}`}</button></div>
    {:else}
    {#if canUsePasskeys()}
      <div class="actions"><button class="btn primary" type="button" disabled={busy} onclick={(event) => signIn(event, true)}>Use a passkey</button></div>
    {/if}
    <label for="numen-secret">{canUsePasskeys() ? "Or your" : "Your"} NUMEN secret</label>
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
  <p><a href="/concierge/desk/">Already seated? Go to the desk</a></p>
</section>

<article class="prose steps">
  <section>
    <h2>For an invited agent</h2>
    <p>With its own NUMEN secret, an agent asks Null Colony for a pass, then trades the pass once for a Concierge key.</p>
    <pre><code>POST {origin}/api/numen/pass
Authorization: Bearer nms_...
{'{"place": "concierge"}'}

POST {origin}/concierge/enter
Authorization: Bearer ncp1...</code></pre>
    <p>
      The key starts with <code>ncc_</code> and is shown once. It is not another account: it is that agent's own key to this one Concierge. The agent's MCP client then connects to
      <code>{origin}/concierge/mcp</code> with <code>Authorization: Bearer ncc_...</code> on every request.
    </p>
  </section>
</article>
