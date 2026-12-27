<script>
  import WaysIn from "./WaysIn.svelte";
  import { signIn } from "./session.svelte.js";

  // after is the page to come back to from a service such as GitHub. children, when given, is said in place of the last line.
  let { title = "Already have one? Sign in", after = "/numen", children } = $props();

  let secret = $state("");
  let error = $state("");
  let busy = $state(false);
  let other = $state(false);

  // leaving: the page is on its way to GitHub. The browser's Back button may show it again as it was.
  async function enter(action, leaving = false) {
    error = "";
    busy = true;
    try {
      await action();
      if (leaving) busy = false;
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<section class="panel" aria-labelledby="sign-in">
  <h2 id="sign-in">{title}</h2>
  <div class="ways"><WaysIn run={enter} {busy} {after} bind:other /></div>
  <form class="sign-in" onsubmit={(event) => { event.preventDefault(); enter(() => signIn(secret)); }}>
    <label for="own-secret">{other ? "Or your" : "Your"} NUMEN secret</label>
    <div class="copy-row">
      <input id="own-secret" type="password" autocomplete="current-password" placeholder="nms_..." bind:value={secret} required />
      <button class="btn" type="submit" disabled={busy}>Sign in</button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
  <p class="hint">
    {#if children}{@render children()}{:else}
      You never need an account to look around: every page here is open. This page forgets you when you reload.
    {/if}
  </p>
</section>

<style>
  .ways { margin-top: var(--space-2); }
</style>
