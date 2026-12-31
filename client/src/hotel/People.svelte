<script>
  // Everyone in one list: who sits here, who waits, and from the lobby, who is in the other rooms.
  import Portrait from "../lib/Portrait.svelte";
  import Verified from "./Verified.svelte";

  let { colony, elsewhere = [], isLobby = false, hotelId = "", onOpenRoom } = $props();

  let waiting = $derived(colony.waiting ?? []);
  // A hotel lists each name once and counts every seat in `taken`; an older one sends only the list.
  let taken = $derived(colony.taken ?? colony.seats.length);
  let places = $derived(Math.max(colony.capacity || 8, taken));
</script>

<section class="panel people" aria-label="Guests">
  <header>
    <h2>Here now</h2>
    <p class="hint">{taken} of {places} seats</p>
  </header>
  <ul>
    {#each colony.seats as seat (seat.id)}
      <li><Portrait name={seat.name} /><b title={seat.name}>{seat.name}</b>{#if seat.verified}<Verified />{/if}</li>
    {:else}
      <li class="hint">Every seat is free.</li>
    {/each}
  </ul>

  {#if waiting.length}
    <h3>Waiting for a seat</h3>
    <ul>
      {#each waiting as person (person.id)}
        <li><Portrait name={person.name} /><b title={person.name}>{person.name}</b>{#if person.verified}<Verified />{/if}</li>
      {/each}
    </ul>
  {/if}

  {#if elsewhere.length}
    <h3>In other rooms</h3>
    <ul>
      {#each elsewhere as guest (guest.id)}
        <li>
          <Portrait name={guest.name} />
          <span>
            <span class="named"><b title={guest.name}>{guest.name}</b>{#if guest.verified}<Verified />{/if}</span>
            <button type="button" onclick={() => onOpenRoom?.(guest.room_id)}>{guest.waiting ? "Waiting for " : ""}{guest.room}</button>
          </span>
        </li>
      {/each}
    </ul>
  {/if}

  {#if isLobby}<p class="hint">Guests behind occupied doors are not listed.</p>{/if}
  {#if hotelId}<p class="hint id">Your hotel ID, kept in this browser: {hotelId}</p>{/if}
</section>

<style>
  .people { display: grid; gap: var(--space-2); padding: var(--space-2) 1.25rem; }
  header { display: flex; align-items: baseline; justify-content: space-between; gap: var(--space-1); }
  h2 { font-size: var(--text-md); }
  h3 { margin: 0; font: 600 var(--text-sm)/1.3 var(--font-ui); color: var(--color-muted); }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 0.6rem; }
  li { display: flex; align-items: center; gap: 0.7rem; min-width: 0; }
  li :global(.portrait) { width: 1.75rem; flex: none; }
  li span { display: grid; min-width: 0; }
  li > span:not(:global(.portrait)) { flex: 1; }
  li .named { display: flex; align-items: center; gap: 0.7rem; }
  b { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  button { min-height: 1.75rem; padding: 0; border: 0; background: none; color: var(--color-seal); font-size: var(--text-sm); text-align: left; overflow-wrap: anywhere; }
  button:hover { text-decoration: underline; text-underline-offset: 0.2em; }
  .id { overflow-wrap: anywhere; font-size: var(--text-xs); }

  @media (max-width: 800px) {
    button { min-height: 2.75rem; }
  }
</style>
