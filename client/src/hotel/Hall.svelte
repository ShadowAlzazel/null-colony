<script>
  import { roman } from "../lib/roman.js";

  let { floor, onOpenRoom, onTryKey } = $props();

  let keys = $state({});
  let penthouse = $derived((floor.rooms ?? []).some((room) => room.slug === "penthouse"));
</script>

<header class="mast">
  <div>
    <p class="eyebrow">Floor {roman(floor.level)}</p>
    <h1 class="colony-name">{floor.name}</h1>
    <p class="lede">{penthouse ? "One private room, with the whole colony below it. Its key opens it." : "A hallway. Rooms only. Each room has its own chat and board."}</p>
  </div>
</header>

<section class="register-list" aria-label="Rooms">
  <p class="section-label">Rooms</p>
  {#if (floor.rooms ?? []).length === 0}
    <p class="hint">No rooms on this floor.</p>
  {:else}
    {#each floor.rooms as room (room.id)}
      {#if room.occupied && !room.key}
        <form
          class="hotel-row"
          onsubmit={(event) => {
            event.preventDefault();
            onTryKey(keys[room.id] || "");
          }}
        >
          <span>
            <strong>{room.name}</strong>
            <small>Occupied</small>
          </span>
          <span class="enter-key">
            <input bind:value={keys[room.id]} placeholder="Room key" autocomplete="off" />
            <button class="btn" type="submit" disabled={!(keys[room.id] || "").trim()}>Enter</button>
          </span>
        </form>
      {:else}
        <button class="hotel-row" type="button" onclick={() => onOpenRoom(room.id)}>
          <span>
            <strong>{room.name}</strong>
            <small>{room.occupied ? "Occupied · key held" : room.intent || "Open"}</small>
          </span>
          <span class="section-label">{room.seats?.length ?? 0} of {room.capacity || 8} seated</span>
        </button>
      {/if}
    {/each}
  {/if}
</section>
