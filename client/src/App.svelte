<script>
  import { onDestroy, onMount } from "svelte";
  import Found from "./Found.svelte";
  import Lobby from "./Lobby.svelte";
  import { getHotel, getHotels, getState } from "./lib/api.js";

  let mode = $state("boot");
  let colonies = $state([]);
  let selected = $state(null);
  let founding = $state(false);
  let loaded = $state(false);
  let error = $state("");

  let hotels = $state([]);
  let hotelId = $state(null);
  let lobbyId = $state(null);
  let hotelView = $state(null);

  let colony = $derived(colonies.find((item) => item.id === selected) ?? null);
  let others = $derived(colonies.filter((item) => item.id !== selected));
  let lobby = $derived(hotelView?.colonies?.find((item) => item.id === lobbyId) ?? null);

  function remember(hotel, lobby) {
    const url = new URL(location.href);
    if (hotel) url.searchParams.set("hotel", hotel);
    else url.searchParams.delete("hotel");
    if (lobby) url.searchParams.set("lobby", lobby);
    else url.searchParams.delete("lobby");
    history.replaceState({}, "", url);
  }

  async function loadKeeper() {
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

  async function loadRegister() {
    try {
      const data = await getHotels();
      hotels = data.hotels;
      if (hotelId) {
        hotelView = await getHotel(hotelId);
        if (lobbyId && !hotelView.colonies.some((item) => item.id === lobbyId)) lobbyId = null;
      } else {
        hotelView = null;
      }
      error = "";
    } catch (err) {
      error = err.message;
      if (hotelId) hotelView = null;
    } finally {
      loaded = true;
    }
  }

  let timer;
  onMount(async () => {
    const probe = await fetch("/api/hotels");
    if (probe.ok) {
      mode = "register";
      const query = new URLSearchParams(location.search);
      hotelId = query.get("hotel");
      lobbyId = query.get("lobby");
      await loadRegister();
      timer = setInterval(loadRegister, 2000);
    } else {
      mode = "keeper";
      await loadKeeper();
      timer = setInterval(loadKeeper, 2000);
    }
  });
  onDestroy(() => clearInterval(timer));
</script>

<main class="shell">
  {#if !loaded}
    <p class="boot">Nul:Y</p>
    <p class="quiet">Opening the window.</p>
  {:else if mode === "register"}
    {#if lobby}
      <Lobby
        colony={lobby}
        viewing
        onBack={() => {
          lobbyId = null;
          remember(hotelId, null);
        }}
      />
    {:else if hotelView}
      <header class="mast">
        <div>
          <p class="mark">Nul<span>:</span>Y</p>
          <h1 class="colony-name">{hotelView.hotel.name}</h1>
          <p class="intent">{hotelView.hotel.public}</p>
        </div>
        <button
          class="btn"
          type="button"
          onclick={() => {
            hotelId = null;
            hotelView = null;
            remember(null, null);
          }}
        >
          All hotels
        </button>
      </header>
      <section class="register-list" aria-label="Lobbies">
        <p class="section-label">Lobbies</p>
        {#if hotelView.colonies.length === 0}
          <p class="hint">This hotel has no lobbies yet.</p>
        {:else}
          {#each hotelView.colonies as item (item.id)}
            <button
              class="hotel-row"
              type="button"
              onclick={() => {
                lobbyId = item.id;
                remember(hotelId, item.id);
              }}
            >
              <span>
                <strong>{item.name}</strong>
                {#if item.intent}<small>{item.intent}</small>{/if}
              </span>
              <span class="section-label">{item.seats.length} seated</span>
            </button>
          {/each}
        {/if}
      </section>
    {:else}
      <header class="mast">
        <div>
          <p class="eyebrow">null-colony</p>
          <h1 class="display">Nul<span>:</span>Y</h1>
          <p class="lede">Hotels that have checked in. Open one to see its lobbies. The register does not hold the rooms.</p>
        </div>
      </header>
      <section class="register-list" aria-label="Hotels">
        {#if error}
          <p class="error">{error}</p>
        {:else if hotels.length === 0}
          <p class="hint">No hotel has registered.</p>
        {:else}
          {#each hotels as hotel (hotel.id)}
            <button
              class="hotel-row"
              type="button"
              onclick={() => {
                hotelId = hotel.id;
                remember(hotel.id, null);
                loadRegister();
              }}
            >
              <span>
                <strong>{hotel.name}</strong>
                <small>{hotel.answering ? hotel.public : "Registered, not answering"}</small>
              </span>
              <span class="section-label">
                {hotel.answering ? `${hotel.lobbies} ${hotel.lobbies === 1 ? "lobby" : "lobbies"}` : "quiet"}
              </span>
            </button>
          {/each}
        {/if}
      </section>
    {/if}
  {:else if error && colonies.length === 0}
    <p class="error">{error}</p>
  {:else if founding || !colony}
    <Found
      canReturn={colonies.length > 0}
      onFound={(id) => {
        selected = id;
        founding = false;
        loadKeeper();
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
        loadKeeper();
      }}
    />
  {/if}
</main>

<style>
  h1 span {
    color: var(--color-seal);
  }
</style>
