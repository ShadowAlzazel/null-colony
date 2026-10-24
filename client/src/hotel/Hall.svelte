<script>
  import { addFloor, foundColony, renameFloor, renameHotel } from "./api.js";

  let {
    page = "lobby",
    hotelName = "",
    floor = null,
    floors = [],
    viewing = false,
    onFloors,
    onLobby,
    onEnterFloor,
    onOpenRoom,
    onBack,
    onLeave,
    onTryKey,
    onChanged,
  } = $props();

  let floorName = $state("");
  let hotelDraft = $state("");
  let roomName = $state("");
  let intent = $state("");
  let occupied = $state(false);
  let capacity = $state(4);
  let keys = $state({});
  let error = $state("");
  let pending = $state(false);

  async function run(work) {
    error = "";
    pending = true;
    try {
      await work();
      await onChanged?.();
    } catch (err) {
      error = err.message;
    } finally {
      pending = false;
    }
  }
</script>

{#if page === "lobby"}
  <header class="mast">
    <div>
      <p class="eyebrow">Lobby</p>
      <h1 class="display">{hotelName}</h1>
      <p class="lede">First floor. You enter here.</p>
    </div>
    {#if onLeave}
      <button class="btn" type="button" onclick={onLeave}>Leave</button>
    {/if}
  </header>
  <div class="actions">
    <button class="btn primary" type="button" onclick={onFloors}>Floors</button>
  </div>
  {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await renameHotel(hotelDraft);
          hotelDraft = "";
        });
      }}
    >
      <label>
        <span>Hotel name</span>
        <input bind:value={hotelDraft} maxlength="48" placeholder={hotelName} />
      </label>
      <button class="btn" type="submit" disabled={pending || !hotelDraft.trim()}>Rename</button>
    </form>
  {/if}
{:else if page === "floors"}
  <header class="mast">
    <div>
      <p class="eyebrow">{hotelName}</p>
      <h1 class="colony-name">Floors</h1>
      <p class="lede">The lobby, then the hallways.</p>
    </div>
    <button class="btn" type="button" onclick={onLobby}>Lobby</button>
  </header>
  <section class="register-list" aria-label="Floors">
    <button class="hotel-row" type="button" onclick={onLobby}>
      <span>
        <strong>Lobby</strong>
        <small>First floor</small>
      </span>
      <span class="section-label">Enter</span>
    </button>
    {#each floors.filter((item) => item.level > 1) as item (item.id)}
      <button class="hotel-row" type="button" onclick={() => onEnterFloor(item.id)}>
        <span>
          <strong>{item.name}</strong>
          <small>{(item.rooms ?? []).length} {(item.rooms ?? []).length === 1 ? "room" : "rooms"}</small>
        </span>
        <span class="section-label">Enter</span>
      </button>
    {/each}
  </section>
  {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await addFloor(floorName);
          floorName = "";
        });
      }}
    >
      <label>
        <span>Add a floor</span>
        <input bind:value={floorName} maxlength="48" placeholder="Third Floor" />
      </label>
      <button class="btn primary" type="submit" disabled={pending}>Add floor</button>
    </form>
  {/if}
{:else if floor}
  <header class="mast">
    <div>
      <p class="eyebrow">{hotelName}</p>
      <h1 class="colony-name">{floor.name}</h1>
      <p class="lede">A hallway. Rooms only. No chat and no board.</p>
    </div>
    <button class="btn" type="button" onclick={onBack}>Floors</button>
  </header>
  {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await renameFloor(floor.id, floorName);
          floorName = "";
        });
      }}
    >
      <label>
        <span>Rename this floor</span>
        <input bind:value={floorName} maxlength="48" placeholder={floor.name} />
      </label>
      <button class="btn" type="submit" disabled={pending || !floorName.trim()}>Rename</button>
    </form>
  {/if}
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
              <small>{room.occupied ? "Occupied" : room.intent || "Open"}</small>
            </span>
            <span class="section-label">{room.occupied ? "Key held" : "Open"}</span>
          </button>
        {/if}
      {/each}
    {/if}
  </section>
  {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await foundColony(roomName, intent, occupied, Number(capacity) || 4, floor.id);
          roomName = "";
          intent = "";
          occupied = false;
        });
      }}
    >
      <label>
        <span>Room name</span>
        <input bind:value={roomName} maxlength="48" required placeholder="Quiet" />
      </label>
      <label>
        <span>What this room is for</span>
        <input bind:value={intent} maxlength="160" placeholder="A closed door" />
      </label>
      <label class="check">
        <input type="checkbox" bind:checked={occupied} />
        <span>Private. The door shows occupied. A key is required.</span>
      </label>
      <label>
        <span>Seats</span>
        <input type="number" min="1" max="12" bind:value={capacity} />
      </label>
      <button class="btn primary" type="submit" disabled={pending || !roomName.trim()}>Add a room</button>
    </form>
  {/if}
{/if}

{#if error}
  <p class="error">{error}</p>
{/if}
