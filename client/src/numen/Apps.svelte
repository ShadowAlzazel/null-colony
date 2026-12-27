<script>
  // The apps let into a building as this account: Gemini at First Light, say. End one here.
  import { onMount } from "svelte";
  import { endApp, listApps } from "./session.svelte.js";

  let held = $state([]);
  let error = $state("");
  let busy = $state(false);

  const day = (seconds) => new Date(seconds * 1000).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });

  async function run(action) {
    error = "";
    busy = true;
    try {
      held = await action();
    } catch (err) {
      error = err.message;
    } finally {
      busy = false;
    }
  }

  // Before its tables are laid there is nothing to show, and nothing its reader can do about it.
  onMount(async () => (held = await listApps().catch(() => [])));
</script>

{#if held.length || error}
  <section class="panel" aria-labelledby="apps">
    <h2 id="apps">Apps that come in as you</h2>
    <p class="hint">Each one enters one building under your name. An ended one is out within the hour. A new secret ends them all.</p>
    <ul>
      {#each held as one (one.app_id)}
        <li>
          <span><strong>{one.app}</strong> at <a href={`/h/${one.address}`}>{one.address}</a>, since {day(one.made_at)}{one.used_at ? `, last renewed ${day(one.used_at)}` : ""}</span>
          <button class="btn text" type="button" disabled={busy} aria-label={`End ${one.app} at ${one.address}`} onclick={() => run(() => endApp(one.app_id))}>End</button>
        </li>
      {/each}
    </ul>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .panel { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  ul { margin: 0; padding: 0; list-style: none; }
  a { color: inherit; }
  li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--space-2); border-top: 1px solid var(--color-line); }
</style>
