<script>
  import { onDestroy, onMount } from "svelte";
  import Hall from "./hotel/Hall.svelte";
  import Lobby from "./hotel/Lobby.svelte";
  import { getState } from "./hotel/api.js";
  import { enterHotelRoom, getHotel, getHotels, heldKeys } from "./register/api.js";

  let mode = $state("boot");
  let floors = $state([]);
  let floorId = $state(null);
  let roomId = $state(null);
  let regFloorId = $state(null);
  let loaded = $state(false);
  let error = $state("");

  let hotels = $state([]);
  let hotelId = $state(null);
  let lobbyId = $state(null);
  let hotelView = $state(null);
  let doorKey = $state("");
  let keeperKey = $state("");
  let entering = $state(false);
  let locked = $state(false);

  let lobbyFloor = $derived(floors.find((item) => item.level === 1) ?? null);
  let currentFloor = $derived(floors.find((item) => item.id === floorId) ?? lobbyFloor);
  let room = $derived(
    floors.flatMap((item) => item.rooms ?? []).find((item) => item.id === roomId) ?? null,
  );
  let regFloors = $derived(hotelView?.floors ?? []);
  let regFloor = $derived(regFloors.find((item) => item.id === regFloorId) ?? regFloors.find((item) => item.level === 1) ?? null);
  let lobby = $derived(
    regFloors.flatMap((item) => item.rooms ?? []).find((item) => item.id === lobbyId)
      ?? hotelView?.colonies?.find((item) => item.id === lobbyId)
      ?? null,
  );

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
      floors = data.floors || [];
      const rooms = floors.flatMap((item) => item.rooms ?? []);
      if (roomId && !rooms.some((item) => item.id === roomId)) roomId = null;
      if (floorId && !floors.some((item) => item.id === floorId)) floorId = null;
      error = "";
      locked = false;
    } catch (err) {
      error = err.message;
      locked = err.message === "The keeper has not unlocked this window.";
    } finally {
      loaded = true;
    }
  }

  async function loadRegister() {
    try {
      const data = await getHotels();
      hotels = data.hotels;
      if (hotelId) {
        const view = await getHotel(hotelId);
        const floors = [];
        for (const floor of view.floors || []) {
          const rooms = [];
          for (const colony of floor.rooms || []) {
            const key = heldKeys()[colony.id];
            if (colony.occupied && key) {
              try {
                rooms.push(await enterHotelRoom(hotelId, key));
                continue;
              } catch {
                rooms.push(colony);
                continue;
              }
            }
            rooms.push(colony);
          }
          floors.push({ ...floor, rooms });
        }
        hotelView = { ...view, floors };
        if (lobbyId && !floors.flatMap((floor) => floor.rooms).some((item) => item.id === lobbyId)) lobbyId = null;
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
      {#if regFloors.length && regFloor}
        <Hall
          floor={regFloor}
          floors={regFloors}
          viewing
          onEnterFloor={(id) => (regFloorId = id)}
          onOpenRoom={(id) => {
            lobbyId = id;
            remember(hotelId, id);
          }}
          onBack={regFloor.level > 1 ? () => (regFloorId = null) : undefined}
          onTryKey={async (key) => {
            error = "";
            entering = true;
            try {
              const inside = await enterHotelRoom(hotelId, key.trim());
              lobbyId = inside.id;
              remember(hotelId, inside.id);
              await loadRegister();
            } catch (err) {
              error = err.message;
            } finally {
              entering = false;
            }
          }}
        />
        {#if error}<p class="error">{error}</p>{/if}
      {:else}
      <section class="register-list" aria-label="Rooms">
        <p class="hint">This hotel has not sent its floors.</p>
      </section>
      {/if}
    {:else}
      <header class="mast">
        <div>
          <p class="eyebrow">null-colony</p>
          <h1 class="display">Nul<span>:</span>Y</h1>
          <p class="lede">Hotels that have checked in. Open one and you are in its lobby. The register does not hold the rooms.</p>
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
                {hotel.answering ? `${hotel.lobbies} ${hotel.lobbies === 1 ? "room" : "rooms"}` : "quiet"}
              </span>
            </button>
          {/each}
        {/if}
      </section>
    {/if}
  {:else if locked}
    <header class="mast">
      <div>
        <p class="eyebrow">Hotel</p>
        <h1 class="display">Keeper</h1>
        <p class="lede">Guests cannot add rooms. The keeper key is printed when the hotel starts, and kept in nullcolony/hotel.json.</p>
      </div>
    </header>
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        sessionStorage.setItem("nuly.keeper", keeperKey.trim());
        loadKeeper();
      }}
    >
      <label>
        <span>Keeper key</span>
        <input bind:value={keeperKey} autocomplete="off" />
      </label>
      <button class="btn primary" type="submit" disabled={!keeperKey.trim()}>Unlock</button>
    </form>
  {:else if error && floors.length === 0}
    <p class="error">{error}</p>
  {:else if room}
    <Lobby
      colony={room}
      onBack={() => (roomId = null)}
      onNew={() => (roomId = null)}
      onGone={() => {
        roomId = null;
        loadKeeper();
      }}
    />
  {:else if currentFloor}
    <Hall
      floor={currentFloor}
      {floors}
      onEnterFloor={(id) => (floorId = id)}
      onOpenRoom={(id) => (roomId = id)}
      onBack={currentFloor.level > 1 ? () => (floorId = null) : undefined}
      onChanged={loadKeeper}
    />
  {/if}
</main>

<style>
  h1 span {
    color: var(--color-seal);
  }
</style>
