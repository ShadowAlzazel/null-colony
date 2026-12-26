<script>
  // The buttons above the secret: a passkey, and each outside service this site may use.
  import { canUsePasskeys } from "./passkey.js";
  import { leaveFor, signInWithPasskey, waysIn } from "./session.svelte.js";

  // run(action) does the work and shows what went wrong; after is the page to come back to.
  let { run, busy, after = "/numen", other = $bindable(false) } = $props();
  let ways = $state([]);

  waysIn().then((found) => (ways = found));
  $effect(() => { other = canUsePasskeys() || ways.length > 0; });
</script>

{#if canUsePasskeys() || ways.length}
  <div class="actions">
    {#if canUsePasskeys()}<button class="btn primary" type="button" disabled={busy} onclick={() => run(signInWithPasskey)}>Use a passkey</button>{/if}
    {#each ways as { way, called } (way)}
      <button class="btn" type="button" disabled={busy} onclick={() => run(() => leaveFor(way, after), true)}>Use {called}</button>
    {/each}
  </div>
{/if}
