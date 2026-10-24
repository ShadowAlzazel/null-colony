<script>
  import { onDestroy, onMount } from "svelte";
  import Found from "./Found.svelte";
  import Lobby from "./Lobby.svelte";
  import { getState } from "./lib/api.js";

  let colonies = $state([]);
  let selected = $state(null);
  let founding = $state(false);
  let loaded = $state(false);
  let error = $state("");

  let colony = $derived(colonies.find((item) => item.id === selected) ?? null);
  let others = $derived(colonies.filter((item) => item.id !== selected));

  async function load() {
    try {
      const data = await getState();
      colonies = data.colonies;
      const query = new URLSearchParams(location.search).get("colony");
      const stillHere = colonies.some((item) => item.id === selected);
      if (!stillHere) {
        if (query && colonies.some((item) => item.id === query)) selected = query;
        else selected = colonies[0]?.id ?? null;
      }
      error = "";
    } catch (err) {
      error = err.message;
    } finally {
      loaded = true;
    }
  }

  let timer;
  onMount(() => {
    load();
    timer = setInterval(load, 2000);
  });
  onDestroy(() => clearInterval(timer));
</script>

<main class="shell">
  {#if !loaded}
    <p class="boot">Nul:Y</p>
    <p class="quiet">Opening the window onto the colony process.</p>
  {:else if error && colonies.length === 0}
    <p class="error">{error}</p>
  {:else if founding || !colony}
    <Found
      canReturn={colonies.length > 0}
      onFound={(id) => {
        selected = id;
        founding = false;
        load();
      }}
      onCancel={() => (founding = false)}
    />
  {:else}
    <Lobby
      {colony}
      {others}
      onPick={(id) => (selected = id)}
      onNew={() => (founding = true)}
      onGone={() => {
        selected = null;
        load();
      }}
    />
  {/if}
</main>
