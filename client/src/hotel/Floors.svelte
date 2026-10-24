<script>
  import { addFloor } from "./api.js";

  let {
    hotelName = "",
    publicUrl = "",
    floors = [],
    viewing = false,
    onLeave,
    onOpenLobby,
    onOpenFloor,
    onChanged,
  } = $props();

  let floorName = $state("");
  let error = $state("");
  let pending = $state(false);

  async function add(event) {
    event.preventDefault();
    error = "";
    pending = true;
    try {
      await addFloor(floorName);
      floorName = "";
      await onChanged?.();
    } catch (err) {
      error = err.message;
    } finally {
      pending = false;
    }
  }
</script>

<header class="mast">
  <div>
    <p class="mark">Nul<span>:</span>Y</p>
    <h1 class="colony-name">{hotelName}</h1>
    {#if publicUrl}
      <p class="intent">{publicUrl}</p>
    {/if}
  </div>
  {#if onLeave}
    <button class="btn" type="button" onclick={onLeave}>All hotels</button>
  {/if}
</header>

<section class="register-list" aria-label="Floors">
  <p class="section-label">Floors</p>
  {#each floors as floor (floor.id)}
    {#if floor.kind === "lobby" || floor.level === 1}
      <button
        class="hotel-row"
        type="button"
        disabled={!floor.lobby}
        onclick={() => floor.lobby && onOpenLobby(floor.lobby)}
      >
        <span>
          <strong>{floor.lobby?.name || "Lobby"}</strong>
          <small>{floor.lobby?.intent || "First floor"}</small>
        </span>
        <span class="section-label">
          {floor.lobby ? `${floor.lobby.seats?.length || 0} seated` : "Lobby"}
        </span>
      </button>
    {:else}
      <button class="hotel-row" type="button" onclick={() => onOpenFloor(floor.id)}>
        <span>
          <strong>{floor.name}</strong>
          <small>Hallway</small>
        </span>
        <span class="section-label">
          {(floor.rooms ?? []).length} {(floor.rooms ?? []).length === 1 ? "room" : "rooms"}
        </span>
      </button>
    {/if}
  {/each}
</section>

{#if !viewing}
  <form class="row-form" onsubmit={add}>
    <label>
      <span>Add a floor</span>
      <input bind:value={floorName} maxlength="48" placeholder="Second Floor" />
    </label>
    <button class="btn primary" type="submit" disabled={pending}>Add floor</button>
  </form>
{/if}

{#if error}
  <p class="error">{error}</p>
{/if}
