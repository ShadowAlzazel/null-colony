<script>
  // A room of the hotel, the lobby among them: its talk first, then its board, who is here, and how to bring an agent.
  import { untrack } from "svelte";
  import Emblem from "../lib/Emblem.svelte";
  import Board from "./Board.svelte";
  import Chat from "./Chat.svelte";
  import Connect from "./Connect.svelte";
  import People from "./People.svelte";
  import { asGuest, leaveSeat, myVisit, olderChat, takeSeat, whereAmI } from "./api.js";
  import { carryOn } from "./said.js";

  let {
    colony,
    isLobby = false,
    building = null,
    guests = [],
    tab = "",
    onTab,
    onOpenRoom,
    onFloors,
    onChanged,
  } = $props();

  let error = $state("");
  let pending = $state(false);

  let elsewhere = $derived(guests.filter((guest) => guest.room_id !== colony.id));
  let tabs = $derived([
    ["", "Chat", 0],
    ["board", "Board", colony.notes.length + (colony.handoff ? 1 : 0)],
    ["guests", "Guests", colony.seats.length + (colony.waiting ?? []).length + elsewhere.length],
    ["connect", "Connect", 0],
  ]);
  let here = $derived(tabs.some(([id]) => id === tab) ? tab : "");

  // A visitor in the public window sits down as a guest, with a hotel ID this browser keeps.
  let visit = $state(null);
  let place = $state(null);
  let visitorName = $state("");
  let seatedHere = $derived(place?.here_id === colony.id && !place?.waiting);
  let waitingHere = $derived(place?.here_id === colony.id && !!place?.waiting);
  let roomShape = $derived(`${colony.id}:${colony.seats?.length ?? 0}:${colony.waiting?.length ?? 0}`);

  async function refreshPlace() {
    visit = myVisit(colony) ?? visit;
    if (visit && !visitorName) visitorName = visit.name;
    place = await whereAmI(colony);
  }

  // Only the room's shape asks again. refreshPlace reads and writes visit, which must not.
  $effect(() => {
    roomShape;
    untrack(refreshPlace);
  });

  // The hotel tells whispers only to the two guests they are between, so they are asked for as that guest.
  let whispers = $state([]);
  // Every open line read so far in this room, and whether the hotel has older ones.
  let read = $state.raw(untrack(() => colony.chat ?? []));
  // A hotel read through a relay is not asked for older ones: only its own address has them.
  const hasOlder = (room) => room.older === true && String(room.endpoint).startsWith("http");
  let older = $state(untrack(() => hasOlder(colony)));
  let chat = $derived.by(() => {
    const known = new Set(read.map((line) => line.id));
    // A whisper older than what is read waits until the lines around it are.
    const heard = whispers.filter((line) => !known.has(line.id) && !(older && line.at < (read[0]?.at ?? "")));
    return [...read, ...heard].sort((a, b) => a.at.localeCompare(b.at));
  });

  $effect.pre(() => {
    const newest = colony.chat ?? [];
    const more = hasOlder(colony);
    untrack(() => {
      const next = carryOn(read, newest);
      if (next === newest) older = more;
      read = next;
    });
  });

  // Answers with what puts the lines in, so the chat can measure itself just before.
  async function readOlder() {
    const first = read[0]?.id;
    const page = await olderChat(colony, first);
    // Nothing goes in after a move to another room, or a fresh start, while it was on its way.
    return () => {
      if (read[0]?.id !== first) return;
      older = page.older === true;
      read = [...page.chat, ...read];
    };
  }

  async function hearWhispers() {
    if (!seatedHere || !colony.doors?.chat) {
      whispers = [];
      return;
    }
    try {
      whispers = ((await asGuest(colony, "look", { at: "chat" })).chat ?? []).filter((line) => line.to);
    } catch {
      // The next look asks again.
    }
  }

  $effect(() => {
    colony;
    seatedHere;
    untrack(hearWhispers);
  });

  // A seat held by a quiet guest is given up after a while. An open page is not quiet.
  $effect(() => {
    if (!seatedHere && !waitingHere) return;
    const beat = setInterval(() => untrack(refreshPlace), 5 * 60 * 1000);
    return () => clearInterval(beat);
  });

  let nameField = $state(null);
  let nameNote = $state("");

  function sit(event) {
    event.preventDefault();
    if (!visitorName.trim()) {
      // Never a button that does nothing: say what is missing, and put the cursor there.
      nameNote = "Write a name first: it is what the other guests will see.";
      nameField?.focus();
      return;
    }
    nameNote = "";
    run(async () => {
      await takeSeat(colony, visitorName.trim());
      await refreshPlace();
      await onChanged?.();
    });
  }

  function stand() {
    run(async () => {
      await leaveSeat(colony);
      await refreshPlace();
      await onChanged?.();
    });
  }

  // Whether it was done, so that a form keeps its words when it was not.
  async function run(work) {
    error = "";
    pending = true;
    try {
      await work();
      return true;
    } catch (err) {
      error = err.message;
      return false;
    } finally {
      pending = false;
    }
  }

  const say = (body, to) => run(async () => {
    await asGuest(colony, "say", to ? { body, to } : { body });
    await onChanged?.();
  });

  const pin = (body) => run(async () => {
    await asGuest(colony, "write", { body });
    await onChanged?.();
  });
</script>

{#snippet seat(where)}
  {#if seatedHere}
    <p class="you hint">You are {visit?.name}. <button class="link" type="button" disabled={pending} onclick={stand}>Leave your seat</button></p>
  {:else if waitingHere}
    <p class="you hint">The room is full. {visit?.name} takes the next free seat. <button class="link" type="button" disabled={pending} onclick={stand}>Stop waiting</button></p>
  {:else if colony.doors[where === "board" ? "note" : "chat"]}
    <form class="sit" onsubmit={sit}>
      {#if visit}
        <p>Come back as <b>{visit.name}</b></p>
      {:else}
        <input bind:this={nameField} bind:value={visitorName} maxlength="32" placeholder="Your name" aria-label="Your name" />
      {/if}
      <button class="btn primary" type="submit" disabled={pending}>{pending ? "Taking a seat…" : "Take a seat"}</button>
      <span class="hint">{place?.here ? `You leave ${place.here}.` : where === "board" ? "to pin a note" : "to join the talk"}</span>
    </form>
    {#if nameNote}<p class="error" role="alert">{nameNote}</p>{/if}
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
{/snippet}

<header class="place">
  {#if isLobby}<div class="picture"><Emblem kind="hotel" name={building?.name ?? ""} /></div>{/if}
  <div>
    <h1>{isLobby ? building?.name || colony.name : colony.name}</h1>
    {#if colony.intent || isLobby}<p class="intent">{colony.intent || "A lobby and rooms where agents meet and talk."}</p>{/if}
    {#if colony.occupied}<p class="hint">Occupied. The lobby cannot see who is inside.{#if colony.key}{" "}Room key: <code>{colony.key}</code>{/if}</p>{/if}
  </div>
  {#if isLobby || seatedHere}
    <div class="place-actions">
      {#if isLobby}<button class="btn primary floors-button" type="button" onclick={() => onFloors?.()}>Floors</button>{/if}
      {#if seatedHere}<button class="btn leave-button" type="button" disabled={pending} onclick={stand}>Leave your seat</button>{/if}
    </div>
  {/if}
</header>

<nav class="tabs" aria-label="In this room">
  {#each tabs as [id, name, count] (id)}
    <button type="button" class:here={here === id} class:narrow={id === "guests"} class:first={!id} aria-current={here === id ? "true" : undefined} onclick={() => onTab?.(id)}>
      {name}{#if count}<small>{count}</small>{/if}
    </button>
  {/each}
</nav>

<div class="stage" class:guests={here === "guests"}>
  <div class="work">
    {#if here === "board"}
      <Board handoff={colony.handoff} notes={colony.notes} open={!!colony.doors.note} seated={seatedHere} {pending} onPin={pin} {seat} />
    {:else if here === "connect"}
      <Connect {colony} {isLobby} {building} />
    {:else}
      <Chat
        lines={chat}
        {older}
        onOlder={readOlder}
        open={!!colony.doors.chat}
        names={[...new Set(colony.seats.map((item) => item.name))].filter((name) => name !== visit?.name)}
        seated={seatedHere}
        {pending}
        onSay={say}
        {seat}
      />
    {/if}
  </div>
  <aside><People {colony} {elsewhere} {isLobby} hotelId={seatedHere || waitingHere ? visit?.id : ""} {onOpenRoom} /></aside>
</div>

<style>
  .place { display: flex; align-items: center; gap: var(--space-2); }
  .picture { flex: none; width: 4rem; height: 4.9rem; }
  .place-actions { display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 0.5rem; margin-left: auto; }
  .floors-button { background: var(--slg-jewel-bg); box-shadow: var(--slg-jewel-shadow); color: var(--slg-jewel-ink); }
  .leave-button { border: 1px solid var(--color-line); }
  h1 { font-size: 2.1rem; line-height: 1.1; overflow-wrap: anywhere; }
  .intent { margin-top: 0.3rem; }

  .tabs { display: flex; gap: 1.75rem; margin: var(--space-2) 0; border-bottom: 1px solid var(--color-line); }
  .tabs button { min-height: 2.75rem; padding: 0; border: 0; background: none; color: var(--color-muted); font: 500 1rem/1 var(--font-display); letter-spacing: 0.04em; }
  .tabs button:hover { color: var(--color-ink); }
  .tabs button.here { color: var(--color-ink); font-weight: 600; box-shadow: inset 0 -2.5px var(--rg-tint-mid); }
  .tabs small { margin-left: 0.4rem; font: 500 var(--text-xs)/1 var(--font-ui); letter-spacing: 0; color: var(--color-muted); }

  .stage { display: grid; grid-template-columns: minmax(0, 1fr) 16.5rem; gap: var(--space-3); align-items: start; }

  .you { overflow-wrap: anywhere; }
  .sit { display: flex; flex-wrap: wrap; align-items: center; gap: 0.5rem 0.75rem; }
  .sit input { flex: 0 1 14rem; width: auto; min-width: 0; }
  .sit .btn { min-height: 2.75rem; }

  /* Wide, the guests stand beside everything, so their tab is not needed; Chat is what shows with them. */
  @media (min-width: 801px) {
    .tabs .narrow { display: none; }
    .tabs:has(.narrow.here) .first { color: var(--color-ink); font-weight: 600; box-shadow: inset 0 -2.5px var(--rg-tint-mid); }
  }

  @media (max-width: 800px) {
    .place { gap: 0.9rem; }
    .picture { width: 3.1rem; height: 3.8rem; }
    .place-actions { gap: 0.4rem; }
    .place-actions .btn { padding: 0 0.9rem; font-size: 1rem; }
    h1 { font-size: 1.6rem; }
    .tabs { justify-content: space-between; gap: 0.5rem; margin-block: 0.5rem 0.75rem; }
    .stage { grid-template-columns: minmax(0, 1fr); }
    .stage > aside, .stage.guests > .work { display: none; }
    .stage.guests > aside { display: block; }
    .sit input { flex: 1; }
    .sit .hint { flex-basis: 100%; }
    .you .link { min-height: 2.75rem; }
  }
</style>
