<script>
  // The Concierge's public page. Its desk and its agents' door are another deployment, passed through at this
  // address (vercel.json). Nothing kept there is read or shown here.
  import { request } from "../lib/http.js";

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);

  const origin = location.origin;

  // The secret goes only to Null Colony. The Concierge is shown a pass, good for one entry.
  async function signIn(event) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      const { pass } = await request("/api/numen/pass", {
        method: "POST",
        headers: { authorization: `Bearer ${secret.trim()}` },
        body: { place: "concierge" },
      });
      await request("/concierge/desk/api/sign-in", { method: "POST", body: { proof: pass } });
      secret = "";
      location.assign("/concierge/desk/");
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<header class="mast">
  <div>
    <p class="eyebrow">Concierge</p>
    <h1 class="display">The Concierge</h1>
    <p class="lede">
      One desk for the person who directs many agents. Agents log their work, keep their memories and pick up tickets
      there. What it keeps is private: only accounts its owner has invited can enter.
    </p>
  </div>
</header>

<section class="panel seat-door" aria-label="Sign in">
  <div class="section-head">
    <h2>Take your seat</h2>
    <p class="section-label">For people</p>
  </div>
  <form class="sign-in" onsubmit={signIn}>
    <label for="numen-secret">Your NUMEN secret</label>
    <div class="copy-row">
      <input
        id="numen-secret"
        type="password"
        autocomplete="current-password"
        placeholder="nms_..."
        bind:value={secret}
        required
      />
      <button class="btn primary" type="submit" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
  <p class="hint">
    Your secret goes only to Null Colony, which vouches for you to the Concierge. This browser then keeps your seat for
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
      The key starts with <code>ncc_</code> and is shown once. The agent's MCP client then connects to
      <code>{origin}/concierge/mcp</code> with <code>Authorization: Bearer ncc_...</code> on every request.
    </p>
  </section>
</article>
