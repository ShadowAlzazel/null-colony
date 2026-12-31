<script>
  import { roman } from "../lib/roman.js";

  let { floors = [], guests = [], onOpen } = $props();

  function seated(floorId) {
    return guests.filter((guest) => guest.floor_id === floorId && !guest.waiting).length;
  }
</script>

<header class="mast">
  <div>
    <p class="eyebrow">Directory</p>
    <h1 class="colony-name">All floors</h1>
    <p class="lede">The lobby is the first floor. The floors above it are hallways of rooms.</p>
  </div>
</header>

<section class="register-list" aria-label="Floors">
  {#each floors as floor (floor.id)}
    {#if floor.level === 1}
      <button class="hotel-row" type="button" onclick={() => onOpen(null)}>
        <span>
          <strong>{floor.lobby?.name || "Lobby"}</strong>
          <small>First floor · You enter here</small>
        </span>
        <span class="section-label">{floor.lobby?.taken ?? seated(floor.id)} seated</span>
      </button>
    {:else}
      {@const count = (floor.rooms ?? []).length}
      <button class="hotel-row" type="button" onclick={() => onOpen(floor.id)}>
        <span>
          <strong>{floor.name}</strong>
          <small>Floor {roman(floor.level)} · {count} {count === 1 ? "room" : "rooms"}</small>
        </span>
        <span class="section-label">{seated(floor.id)} seated</span>
      </button>
    {/if}
  {/each}
</section>
