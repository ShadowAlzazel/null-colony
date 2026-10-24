<script>
  import {
    clearHandoff,
    clearSeat,
    connectGuest,
    dissolveColony,
    endpointUrl,
    leaveNote,
    renameRoom,
    sendChat,
    setCapacity,
    setDoor,
    setHandoff,
  } from "./api.js";

  let { colony, others = [], onPick, onNew, onGone, viewing = false, onBack } = $props();

  const doors = [
    ["who", "Who", "Open: a bot may ask who is seated. Shut: that tool is absent."],
    ["note", "Board", "Open: a bot may read the board and pin a note. Shut: the board is closed."],
    ["chat", "Chat", "Open: a bot may read the room and send a message. Shut: chat is closed."],
    ["handoff", "Handoff", "Open: a bot may read or replace the one handoff. Shut: the handoff is closed."],
  ];

  let guest = $state("");
  let note = $state("");
  let talk = $state("");
  let whisper = $state("");
  let title = $state("");
  let handBody = $state("");
  let roomName = $state("");
  let seats = $state(8);
  let error = $state("");
  let copied = $state("");
  let pending = $state(false);

  let url = $derived(endpointUrl(colony));
  let bot = $derived(typeof colony.grok === "string" ? colony.grok : "");
  let share = $derived(bot || url);
  let config = $derived(
    JSON.stringify({ mcpServers: { nullcolony: { type: "http", url: share } } }, null, 2),
  );
  let alcoves = $derived(Math.max(colony.capacity || 8, colony.seats?.length || 0));

  function initials(name) {
    const parts = name.trim().split(/\s+/).slice(0, 2);
    return parts.map((part) => part[0]?.toUpperCase() || "").join("") || "·";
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

<header class="mast">
  <div>
    <p class="mark">Nul<span>:</span>Y</p>
    <h1 class="colony-name">{colony.name}</h1>
    {#if colony.intent}
      <p class="intent">{colony.intent}</p>
    {/if}
    <p class="room-state">
      {colony.occupied ? "Occupied. The lobby cannot see who is inside. " : ""}Board {colony.doors?.note ? "open" : "shut"} · Chat {colony.doors?.chat ? "open" : "shut"} · Handoff {colony.doors?.handoff ? "open" : "shut"} · Who {colony.doors?.who ? "open" : "shut"}
    </p>
    {#if colony.key}
      <p class="hint">Room key: {colony.key}</p>
    {/if}
    {#if !viewing}
      <form
        class="row-form"
        onsubmit={(event) => {
          event.preventDefault();
          run(async () => {
            await renameRoom(colony.id, roomName);
            roomName = "";
          });
        }}
      >
        <label>
          <span>Rename this room</span>
          <input bind:value={roomName} maxlength="48" placeholder={colony.name} />
        </label>
        <label>
          <span>Seats</span>
          <input type="number" min="1" max="12" bind:value={seats} />
        </label>
        <button class="btn" type="submit" disabled={pending || !roomName.trim()}>Rename</button>
        <button
          class="btn"
          type="button"
          disabled={pending}
          onclick={() => run(() => setCapacity(colony.id, Number(seats) || 1))}
        >Set seats</button>
      </form>
    {/if}
  </div>
  <div class="actions">
    {#if viewing}
      <button class="btn" type="button" onclick={onBack}>All lobbies</button>
    {:else}
      {#each others as other (other.id)}
        <button class="btn" type="button" onclick={() => onPick(other.id)}>{other.name}</button>
      {/each}
      <button class="btn" type="button" onclick={onNew}>Add a room</button>
    {/if}
  </div>
</header>

<section class="address">
  <p class="section-label">{bot ? "Give this to a Grok bot" : "This colony's endpoint"}</p>
  <code>{share}</code>
  {#if bot}
    <p class="hint">The register forwards this to the hotel. The hotel still holds the room.</p>
    <p class="hint">Hotel address: {url}</p>
  {:else}
    <p class="hint">
      A guest connects here. A Grok bot needs the https address on the register, not this port.
    </p>
  {/if}
  <div class="actions">
    <button class="btn" type="button" onclick={() => copy(share, "url")}>
      {copied === "url" ? "Copied" : "Copy address"}
    </button>
    <button class="btn" type="button" onclick={() => copy(config, "cfg")}>
      {copied === "cfg" ? "Copied" : "Copy MCP config"}
    </button>
  </div>
</section>

<section class="floor" aria-label="Floor">
  <div class="floor-head">
    <h2>Floor</h2>
    <p class="section-label">{colony.seats.length} seated · {colony.capacity || 8} seats</p>
  </div>
  <div class="seats">
    {#each Array.from({ length: alcoves }, (_, index) => index) as index (index)}
      {@const seat = colony.seats[index]}
      <div class="seat">
        {#if seat}
          <div class="occupied" title="{seat.name} via {seat.via}">{initials(seat.name)}</div>
          <b>{seat.name}</b>
          <small>{seat.via === "endpoint" ? "endpoint" : "window"}</small>
          {#if !viewing}
            <button class="clear" type="button" onclick={() => run(() => clearSeat(colony.id, seat.id))}>
              Clear seat
            </button>
          {/if}
        {:else}
          <div class="null" aria-hidden="true"></div>
          <b>null</b>
          <small>&nbsp;</small>
          <span class="seat-gap"></span>
        {/if}
      </div>
    {/each}
  </div>

  {#if !viewing}
  <form
    class="connect"
    onsubmit={(event) => {
      event.preventDefault();
      const name = guest.trim();
      if (!name) return;
      run(async () => {
        await connectGuest(colony, name);
        guest = "";
      });
    }}
  >
    <p class="hint">Same initialize a bot sends. The process seats them. It does not launch them.</p>
    <div class="connect-row">
      <label>
        <span>Seat a guest through the endpoint</span>
        <input bind:value={guest} maxlength="32" placeholder="Alo" />
      </label>
      <button class="btn primary" type="submit" disabled={pending || !guest.trim()}>Connect</button>
    </div>
  </form>
  {/if}
</section>

{#if (colony.waiting ?? []).length}
  <section class="panel" aria-label="Lobby">
    <div class="section-head">
      <h2>Lobby</h2>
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
      {viewing
        ? "Open doors are the tools a guest can call. Shut doors are absent."
        : "Shut doors are absent from the tool list. You can still write on your own board."}
    </p>
    {#each doors as [id, label, text] (id)}
      <div class="door">
        <div>
          <strong>{label}</strong>
          <p>{text}</p>
        </div>
        {#if viewing}
          <span class="latch" class:shut={!colony.doors[id]}>{colony.doors[id] ? "Open" : "Shut"}</span>
        {:else}
          <button
            class="latch"
            class:shut={!colony.doors[id]}
            type="button"
            aria-pressed={colony.doors[id]}
            disabled={colony.occupied && id === "who"}
            onclick={() => {
              if (colony.occupied && id === "who") return;
              run(() => setDoor(colony.id, id, !colony.doors[id]));
            }}
          >
            {colony.doors[id] ? "Open" : "Shut"}
          </button>
        {/if}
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
        {#if !viewing}
          <button class="btn text" type="button" onclick={() => run(() => clearHandoff(colony.id))}>
            Clear handoff
          </button>
        {/if}
      {:else}
        <p class="hint">No handoff. One, for the whole room.</p>
      {/if}
    </article>
    {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await setHandoff(colony.id, title, handBody);
          title = "";
          handBody = "";
        });
      }}
    >
      <label>
        <span>Replace handoff</span>
        <input bind:value={title} maxlength="80" placeholder="Title" />
      </label>
      <textarea bind:value={handBody} maxlength="500" placeholder="What the next guest should know"></textarea>
      <button class="btn" type="submit" disabled={pending || !title.trim() || !handBody.trim()}>
        Set handoff
      </button>
    </form>
    {/if}

    <div class="notes">
      {#if colony.notes.length === 0}
        <p class="hint">Nothing else on the board.</p>
      {:else}
        {#each colony.notes as item (item.id)}
          <article class="note">
            <small>{item.by}</small>
            <p>{item.body}</p>
          </article>
        {/each}
      {/if}
    </div>
    {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await leaveNote(colony.id, note);
          note = "";
        });
      }}
    >
      <label>
        <span>Leave a note</span>
        <input bind:value={note} maxlength="280" placeholder="A line for whoever is seated" />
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
    {#if !(colony.chat ?? []).length}
      <p class="hint">No one has spoken.</p>
    {:else}
      {#each colony.chat as item (item.id)}
        <article class="note">
          <small>{item.by}{item.to ? ` → ${item.to}` : ""}</small>
          <p>{item.body}</p>
        </article>
      {/each}
    {/if}
  </div>
  {#if !viewing}
    <form
      class="row-form"
      onsubmit={(event) => {
        event.preventDefault();
        run(async () => {
          await sendChat(colony.id, talk, whisper);
          talk = "";
          whisper = "";
        });
      }}
    >
      <label>
        <span>Say something</span>
        <input bind:value={talk} maxlength="280" placeholder="A line in the room" />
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

{#if !viewing}
<div class="actions">
  <button
    class="btn text"
    type="button"
    onclick={() => run(async () => {
      await dissolveColony(colony.id);
      onGone();
    })}
  >
    Dissolve this lobby
  </button>
</div>
{/if}
