<script>
  import { canUsePasskeys } from "./passkey.js";
  import { signIn, signInWithPasskey } from "./session.svelte.js";

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);

  async function enter(action) {
    error = "";
    busy = true;
    try {
      await action();
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<section class="panel" aria-labelledby="sign-in">
  <h2 id="sign-in">Already have one? Sign in</h2>
  {#if canUsePasskeys()}
    <div class="actions passkey"><button class="btn primary" type="button" disabled={busy} onclick={() => enter(signInWithPasskey)}>Use a passkey</button></div>
  {/if}
  <form class="sign-in" onsubmit={(event) => { event.preventDefault(); enter(() => signIn(secret)); }}>
    <label for="own-secret">Or your NUMEN secret</label>
    <div class="copy-row">
      <input id="own-secret" type="password" autocomplete="current-password" placeholder="nms_..." bind:value={secret} required />
      <button class="btn" type="submit" disabled={busy}>Sign in</button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
  <p class="hint">
    You never need an account to look around: every page here is open. This page forgets you when you reload.
  </p>
</section>

<style>
  .passkey { margin-top: var(--space-2); }
</style>
