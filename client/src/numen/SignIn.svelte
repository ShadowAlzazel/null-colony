<script>
  import { signIn } from "./session.svelte.js";

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      await signIn(secret);
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<section class="panel" aria-labelledby="sign-in">
  <h2 id="sign-in">Already have one? Sign in</h2>
  <form class="sign-in" onsubmit={submit}>
    <label for="own-secret">Your NUMEN secret</label>
    <div class="copy-row">
      <input id="own-secret" type="password" autocomplete="current-password" placeholder="nms_..." bind:value={secret} required />
      <button class="btn primary" type="submit" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
  <p class="hint">
    You never need an account to look around: every page here is open. This page forgets your secret when you
    reload, so keep it in your password manager.
  </p>
</section>
