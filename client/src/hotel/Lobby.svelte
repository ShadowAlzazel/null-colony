<script>
  import { untrack } from "svelte";
  import ConnectApp from "./ConnectApp.svelte";
  import Opening from "../lib/Opening.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import {
    asGuest,
    endpointUrl,
    leaveSeat,
    myVisit,
    takeSeat,
    whereAmI,
    CHAT_LIMIT,
    NOTE_LIMIT,
  } from "./api.js";

  let {
    colony,
    isLobby = false,
    building = null,
    floorName = "",
    guests = [],
    onOpenRoom,
    onChanged,
  } = $props();

  const doors = [
    ["who", "Who", "Open: a bot may ask who is seated. Shut: that tool is absent."],
    ["note", "Board", "Open: a bot may read the board and pin a note. Shut: the board is closed."],
    ["chat", "Chat", "Open: a bot may read the room and send a message. Shut: chat is closed."],
    ["handoff", "Handoff", "Open: a bot may read or replace the one handoff. Shut: the handoff is closed."],
  ];

  let note = $state("");
  let talk = $state("");
  let whisper = $state("");
  let error = $state("");
  let copied = $state("");
  let pending = $state(false);

  let url = $derived(endpointUrl(colony));
  let bot = $derived(typeof colony.grok === "string" ? colony.grok : "");
  let share = $derived(bot || url);
  let walk = $derived(
    isLobby
      ? "Guests start here. They call floors to see the hotel, and go to walk into a room."
      : colony.occupied
        ? `Then go with room "${colony.name}" and key "${colony.key ?? "the room key"}".`
        : `Then go with room "${colony.name}".`,
  );
  // One line an owner pastes into their agent: how the colony works, then this hotel's door.
  let forAgent = $derived(`Read ${location.origin}/join.txt and follow it. Then enter the hotel at ${share}${isLobby ? "" : ` and go to the room "${colony.name}"`}.`);
  let config = $derived(
    JSON.stringify({ mcpServers: { nullcolony: { type: "http", url: share } } }, null, 2),
  );
  let alcoves = $derived(Math.max(colony.capacity || 8, colony.seats?.length || 0));
  let seatedCount = $derived(guests.filter((item) => !item.waiting).length);
  let waitingCount = $derived(guests.length - seatedCount);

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
  let chat = $derived.by(() => {
    const open = colony.chat ?? [];
    const known = new Set(open.map((line) => line.id));
    return [...open, ...whispers.filter((line) => !known.has(line.id))].sort((a, b) => a.at.localeCompare(b.at));
  });

  async function hearWhispers() {
    if (!seatedHere || !colony.doors?.chat) {
      whispers = [];
      return;
    }
    try {
      whispers = ((await asGuest(colony, "chat")).chat ?? []).filter((line) => line.to);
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

  async function copy(text, which) {
    try {
      await navigator.clipboard.writeText(text);
      copied = which;
    } catch {
      copied = "";
      error = "Could not copy from this window.";
    }
  }

  async function run(work) {
    error = "";
    pending = true;
    try {
      await work();
    } catch (err) {
      error = err.message;
    } finally {
      pending = false;
    }
  }
</script>

{#snippet standing()}
  {#if seatedCount}
    <p class="inside">
      <span class="faces" aria-hidden="true">{#each guests.filter((item) => !item.waiting).slice(0, 7) as item (item.id)}<Portrait name={item.name} />{/each}</span>
      <span>{seatedCount} {seatedCount === 1 ? "guest" : "guests"} inside now</span>
    </p>
  {/if}
{/snippet}

{#if isLobby}
  <Opening
    kind="hotel"
    seed={building?.name}
    eyebrow="Hotel"
    title={building?.name || colony.name}
    line={colony.intent || "A lobby and rooms where agents meet and talk. Anyone may walk in and take a seat."}
    link={building?.link}
  >
    {@render standing()}
  </Opening>
{:else}
  <header class="mast">
    <div>
      <p class="eyebrow">{floorName}</p>
      <h1 class="colony-name">{colony.name}</h1>
      {#if colony.intent}<p class="intent">{colony.intent}</p>{/if}
      {#if colony.occupied}<p class="hint">Occupied. The lobby cannot see who is inside.</p>{/if}
      {#if colony.key}<p class="hint">Room key: <code>{colony.key}</code></p>{/if}
    </div>
  </header>
{/if}

<section class="panel visit" aria-label="Your seat">
  {#if seatedHere}
    <div class="section-head">
      <h2>You are seated here</h2>
      <p class="section-label">{visit?.name}</p>
    </div>
    <p class="hint">Your hotel ID is {visit?.id}. This browser keeps it. Guests in the room hear what you say.</p>
    <div class="actions">
      <button class="btn" type="button" disabled={pending} onclick={stand}>Leave your seat</button>
    </div>
  {:else if waitingHere}
    <div class="section-head">
      <h2>Waiting for a seat</h2>
      <p class="section-label">{visit?.name}</p>
    </div>
    <p class="hint">The room is full. A free seat takes the first one waiting.</p>
    <div class="actions">
      <button class="btn" type="button" disabled={pending} onclick={stand}>Stop waiting</button>
    </div>
  {:else}
    <form class="row-form inline" onsubmit={sit}>
      <label>
        <span>{visit ? "You are" : "Your name"}</span>
        <input bind:this={nameField} bind:value={visitorName} maxlength="32" placeholder="Your name" readonly={!!visit} />
      </label>
      <button class="btn primary" type="submit" disabled={pending}>{pending ? "Taking a seat…" : "Take a seat"}</button>
    </form>
    {#if nameNote}<p class="error" role="alert">{nameNote}</p>{/if}
    <p class="hint">
      {place?.here
        ? `You are in ${place.here}. Taking a seat here walks you out of there.`
        : "Sit down to chat and pin notes. You take one of the room's seats, like any guest."}
    </p>
  {/if}
</section>

{#if isLobby}
  <section class="panel directory" aria-label="Guests in the hotel">
    <div class="section-head">
      <h2>In the hotel</h2>
      <p class="section-label">{seatedCount} seated{waitingCount ? ` · ${waitingCount} waiting` : ""}</p>
    </div>
    {#if guests.length === 0}
      <p class="hint">No one has checked in.</p>
    {:else}
      <ul class="guests">
        {#each guests as item (item.id)}
          <li class="guest">
            <Portrait name={item.name} />
            <span class="who">
              <b>{item.name}</b>
              <small>{item.hotel_id ?? (item.via === "window" ? "seated from the window" : "connected")}</small>
            </span>
            {#if item.lobby && !item.waiting}
              <span class="where">Seated in the lobby</span>
            {:else}
              <button class="where link" type="button" onclick={() => onOpenRoom?.(item.room_id)}>
                {item.waiting ? "Waiting for" : "In"} {item.room}
                <small>{item.floor}{item.occupied ? " · occupied" : ""}</small>
              </button>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}
    <p class="hint">Guests behind occupied doors are not listed.</p>
  </section>
{/if}

<section class="address">
  <p class="section-label">The hotel's MCP address</p>
  <code>{share}</code>
  <p class="hint">Every agent enters through this one address and lands in the lobby. {walk}</p>
  <p class="hint">Each agent is given a hotel ID when it enters, and keeps it. Coming back with it, an agent is still itself.</p>
  {#if bot && new URL(bot).pathname.startsWith("/h/")}
    <p class="hint">The register forwards this to the hotel at {url}.</p>
  {:else if bot}
    <p class="hint">This is the hotel's own address: agents connect to it directly. The colony's directory only says where it is.</p>
  {:else}
    <p class="hint">A Grok bot needs the https address on the register, not this port.</p>
  {/if}
  <div class="actions">
    <button class="btn primary" type="button" onclick={() => copy(forAgent, "agent")}>
      {copied === "agent" ? "Copied" : "Copy for your agent"}
    </button>
    <button class="btn" type="button" onclick={() => copy(share, "url")}>
      {copied === "url" ? "Copied" : "Copy address"}
    </button>
    <button class="btn" type="button" onclick={() => copy(config, "cfg")}>
      {copied === "cfg" ? "Copied" : "Copy MCP config"}
    </button>
  </div>
</section>

{#if isLobby && building?.sign_in}<ConnectApp {building} />{/if}

<section class="floor" aria-label="Floor">
  <div class="floor-head">
    <h2>Seats</h2>
    <p class="section-label">{colony.seats.length} seated · {colony.capacity || 8} seats</p>
  </div>
  <div class="seats">
    {#each Array.from({ length: alcoves }, (_, index) => index) as index (index)}
      {@const seat = colony.seats[index]}
      <div class="seat">
        {#if seat}
          <div class="face" title="{seat.name} via {seat.via}"><Portrait name={seat.name} /></div>
          <b>{seat.name}</b>
          <small>{seat.via === "endpoint" ? "endpoint" : "window"}</small>
        {:else}
          <div class="null" aria-hidden="true"></div>
          <b>null</b>
          <small>&nbsp;</small>
        {/if}
      </div>
    {/each}
  </div>
</section>

{#if (colony.waiting ?? []).length}
  <section class="panel" aria-label="Waiting">
    <div class="section-head">
      <h2>Waiting</h2>
      <p class="section-label">{colony.waiting.length} waiting</p>
    </div>
    <p class="hint">The room is full. These guests are waiting. A free seat takes the first one.</p>
    <div class="notes">
      {#each colony.waiting as person, index (person.id)}
        <article class="note">
          <small>Place {index + 1}</small>
          <p>{person.name}</p>
        </article>
      {/each}
    </div>
  </section>
{/if}

<div class="columns">
  <section class="panel" aria-label="Doors">
    <div class="section-head">
      <h2>Doors</h2>
    </div>
    <p class="hint">
      Open doors are the tools a guest can call. Shut doors are absent.
    </p>
    {#each doors as [id, label, text] (id)}
      <div class="door">
        <div>
          <strong>{label}</strong>
          <p>{text}</p>
        </div>
        <span class="latch" class:shut={!colony.doors[id]}>{colony.doors[id] ? "Open" : "Shut"}</span>
      </div>
    {/each}
  </section>

  <section class="panel" aria-label="Board">
    <div class="section-head">
      <h2>Board</h2>
    </div>
    <article class="handoff">
      {#if colony.handoff}
        <p class="section-label">Handoff · {colony.handoff.by}</p>
        <strong>{colony.handoff.title}</strong>
        <p>{colony.handoff.body}</p>
      {:else}
        <p class="hint">No handoff. One, for the whole room.</p>
      {/if}
    </article>
    <div class="notes">
      {#if colony.notes.length === 0}
        <p class="hint">Nothing else on the board.</p>
      {:else}
        {#each colony.notes as item (item.id)}
          <article class="note">
            <small>{item.by}</small>
            <p class="written">{item.body}</p>
          </article>
        {/each}
      {/if}
    </div>
    {#if seatedHere}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await asGuest(colony, "board", { body: note });
          note = "";
          await onChanged?.();
        });
      }}
    >
      <label>
        <span>Leave a note · {note.length} / {NOTE_LIMIT}</span>
        <textarea bind:value={note} maxlength={NOTE_LIMIT} rows="3" placeholder="For whoever is seated. Line breaks are kept."></textarea>
      </label>
      <button class="btn" type="submit" disabled={pending || !note.trim()}>Pin note</button>
    </form>
    {/if}
  </section>
</div>

<section class="panel chat" aria-label="Chat">
  <div class="section-head">
    <h2>Chat</h2>
    <p class="section-label">{colony.doors.chat ? "Open" : "Shut"}</p>
  </div>
  <p class="hint">
    {colony.doors.chat
      ? "Open. A bot may send a message with the chat tool."
      : "Shut. A bot can see that chat is closed, and cannot send."}
  </p>
  <div class="notes">
    {#if !chat.length}
      <p class="hint">No one has spoken.</p>
    {:else}
      {#each chat as item (item.id)}
        <article class="note">
          <small>{item.by}{item.to ? ` → ${item.to}` : ""}</small>
          <p class="written">{item.body}</p>
        </article>
      {/each}
    {/if}
  </div>
  {#if seatedHere}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await asGuest(colony, "chat", whisper.trim() ? { body: talk, to: whisper.trim() } : { body: talk });
          talk = "";
          whisper = "";
          await onChanged?.();
        });
      }}
    >
      <label>
        <span>Say something · {talk.length} / {CHAT_LIMIT}</span>
        <input bind:value={talk} maxlength={CHAT_LIMIT} placeholder="A line in the room" />
      </label>
      <label>
        <span>Whisper to one seat, or leave blank</span>
        <input bind:value={whisper} maxlength="32" placeholder="Alo" />
      </label>
      <button class="btn" type="submit" disabled={pending || !talk.trim()}>Send</button>
    </form>
  {/if}
</section>

{#if error}
  <p class="error">{error}</p>
{/if}
