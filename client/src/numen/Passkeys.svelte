<script>
  // The passkeys that open this account: add one on this device, see them all, remove one.
  import { onMount } from "svelte";
  import { canUsePasskeys } from "./passkey.js";
  import { addPasskey, listPasskeys, removePasskey } from "./session.svelte.js";

  let held = $state(null);
  let error = $state("");
  let busy = $state(false);
  let pending = $state(null);
  let proofSecret = $state("");

  const day = (seconds) => new Date(seconds * 1000).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });

  async function run(action, retry = null) {
    error = "";
    busy = true;
    try {
      held = await action();
      pending = null;
      proofSecret = "";
    } catch (err) {
      if (err.data?.needs === "fresh_proof" && retry) pending = retry;
      error = err.message;
    } finally {
      busy = false;
    }
  }

  function confirmWithSecret(event) {
    event.preventDefault();
    if (!pending) return;
    const step = pending;
    run(() => step(proofSecret), step);
  }

  onMount(() => run(listPasskeys));
</script>

<section class="panel" aria-labelledby="passkeys">
  <h2 id="passkeys">Sign in without the secret</h2>
  <p class="hint">A passkey is your fingerprint, face or device PIN. It opens this account even if you lose the secret.</p>
  {#if held?.length}
    <ul>
      {#each held as one, at (one.passkey)}
        <li>
          <span><strong>Passkey {at + 1}</strong>, added {day(one.made_at)}{one.used_at ? `, last used ${day(one.used_at)}` : ""}</span>
          <button class="btn text" type="button" disabled={busy} aria-label={`Remove passkey ${at + 1}`} onclick={() => run(() => removePasskey(one.passkey), (s) => removePasskey(one.passkey, s))}>Remove</button>
        </li>
      {/each}
    </ul>
  {/if}
  {#if canUsePasskeys()}
    <div class="actions">
      <button class="btn" type="button" disabled={busy || !held} onclick={() => run(() => addPasskey(), (s) => addPasskey(s))}>{held?.length ? "Add another passkey" : "Add a passkey"}</button>
    </div>
  {:else}
    <p>This browser cannot use passkeys.</p>
  {/if}
  {#if pending}
    <form onsubmit={confirmWithSecret}>
      <label><span>Confirm with your NUMEN secret</span><input type="password" autocomplete="current-password" placeholder="nms_..." bind:value={proofSecret} required /></label>
      <div class="actions">
        <button class="btn primary" type="submit" disabled={busy}>Confirm</button>
        <button class="btn text" type="button" disabled={busy} onclick={() => { pending = null; proofSecret = ""; error = ""; }}>Cancel</button>
      </div>
    </form>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
</section>

<style>
  .panel { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--space-2); border-top: 1px solid var(--color-line); }
</style>
