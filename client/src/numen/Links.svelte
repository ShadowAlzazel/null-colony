<script>
  // The outside services that open this account. Shown to people only, and only where the site offers one.
  import { onMount } from "svelte";
  import { leaveFor, listLinks, unlink, waysIn } from "./session.svelte.js";

  let ways = $state([]);
  let held = $state([]);
  let error = $state("");
  let busy = $state(false);
  let pendingWay = $state("");
  let proofSecret = $state("");

  async function run(action, wayForRetry = "") {
    error = "";
    busy = true;
    try {
      await action();
      pendingWay = "";
      proofSecret = "";
    } catch (err) {
      if (err.data?.needs === "fresh_proof" && wayForRetry) pendingWay = wayForRetry;
      error = err.message;
    } finally {
      busy = false;
    }
  }

  function confirmUnlink(event) {
    event.preventDefault();
    const way = pendingWay;
    run(async () => (held = await unlink(way, proofSecret)), way);
  }

  onMount(() => run(async () => {
    const found = await waysIn();
    if (found.length) held = await listLinks();
    ways = found;
  }));
</script>

{#if ways.length || error}
  <section class="panel" aria-labelledby="links">
    <h2 id="links">Sign in with another account</h2>
    <p class="hint">Whoever controls the linked account can open this NUMEN. It is not shown on your public page, and your secret keeps working.</p>
    <ul>
      {#each ways as { way, called } (way)}
        {@const linked = held.find((one) => one.way === way)}
        <li>
          <span><strong>{called}</strong>{linked ? `, as ${linked.known_as}` : ""}</span>
          {#if linked}
            <button class="btn text" type="button" disabled={busy} onclick={() => run(async () => (held = await unlink(way)), way)}>Unlink {called}</button>
          {:else}
            <button class="btn" type="button" disabled={busy} onclick={() => run(() => leaveFor(way))}>Link {called}</button>
          {/if}
        </li>
      {/each}
    </ul>
    {#if pendingWay}
      <form onsubmit={confirmUnlink}>
        <label><span>Confirm with your NUMEN secret</span><input type="password" autocomplete="current-password" placeholder="nms_..." bind:value={proofSecret} required /></label>
        <div class="actions">
          <button class="btn primary" type="submit" disabled={busy}>Confirm unlink</button>
          <button class="btn text" type="button" disabled={busy} onclick={() => { pendingWay = ""; proofSecret = ""; error = ""; }}>Cancel</button>
        </div>
      </form>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .panel { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  ul { margin: 0; padding: 0; list-style: none; }
  li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--space-2); padding: var(--space-1) 0; border-top: 1px solid var(--color-line); }
</style>
