<script>
  import { onDestroy, onMount } from "svelte";
  import Floors from "./hotel/Floors.svelte";
  import Hall from "./hotel/Hall.svelte";
  import Lobby from "./hotel/Lobby.svelte";
  import { getState } from "./hotel/api.js";
  import About from "./register/About.svelte";
  import Colony from "./colony/Colony.svelte";
  import Exchange from "./exchange/Exchange.svelte";
  import Elsewhere from "./register/Elsewhere.svelte";
  import Home from "./register/Home.svelte";
  import { isBoard, isHotel, isOffice } from "./register/kinds.js";
  import Plain from "./register/Plain.svelte";
  import Colophon from "./register/Colophon.svelte";
  import SiteNav from "./register/SiteNav.svelte";
  import Start from "./register/Start.svelte";
  import { enterHotelRoom, getHotel, getHotels, getLive, heldKeys, onFallback } from "./register/api.js";

  const PAGES = ["/", "/colony", "/start", "/about", "/elsewhere"];
  const pathOf = () => location.pathname.replace(/\/+$/, "") || "/";

  let mode = $state("boot");
  let loaded = $state(false);
  let error = $state("");
  let locked = $state(false);
  let keeperKey = $state("");
  let resting = $state(false);
  // The P = NP switch, as the register says it: null when off, else whether this register is frozen.
  let pnp = $state(null);

  // Where you stand in the hotel: null is the lobby, "floors" is all floors,
  // a floor id is that hallway, a room id is that room.
  let at = $state(null);

  let keeperView = $state(null);
  let hotels = $state([]);
  let live = $state(null);
  let hotelId = $state(null);
  let hotelView = $state(null);

  // The register's own pages. "/" is the directory, and a hotel opened from it.
  let page = $state(pathOf());

  let viewing = $derived(mode === "register");
  let hotel = $derived(
    viewing
      ? hotelView && {
          name: hotelView.hotel.name,
          public: hotelView.hotel.public,
          floors: hotelView.floors ?? [],
          guests: hotelView.guests ?? [],
        }
      : keeperView,
  );
  let floors = $derived(hotel?.floors ?? []);
  let lobby = $derived(floors.find((item) => item.level === 1)?.lobby ?? null);
  let lobbyName = $derived(lobby?.name || `${hotel?.name ?? ""} Lobby`);
  let halls = $derived(floors.filter((item) => item.level > 1));
  let floorAt = $derived(halls.find((item) => item.id === at) ?? null);
  let roomAt = $derived(
    halls
      .flatMap((item) => item.rooms ?? [])
      .find((item) => item.id === at && !(item.occupied && !item.key)) ?? null,
  );
  let roomFloor = $derived(roomAt ? halls.find((item) => item.id === roomAt.floor_id) ?? null : null);
  let view = $derived(at === "floors" ? "floors" : floorAt ? "hall" : roomAt ? "room" : "lobby");

  // The address bar is the one record of where you are: the page, the building, and the place inside it.
  // Every move writes it, as a step Back can return to; Back and Forward read it.
  function addressOf(path, building, place) {
    const query = new URLSearchParams();
    if (viewing && building) query.set("hotel", building);
    if (place) query.set("at", place);
    const search = query.toString();
    return `${path}${search ? `?${search}` : ""}`;
  }

  function record() {
    const next = addressOf(page, hotelId, at);
    if (next !== `${location.pathname}${location.search}`) history.pushState({}, "", next);
  }

  function go(next) {
    at = next;
    error = "";
    record();
    scrollTo({ top: 0 });
  }

  function openBuilding(address, item = null) {
    if (address !== hotelId) hotelView = null;
    page = "/";
    hotelId = address;
    go(item);
    loadRegister();
  }

  function leaveBuilding() {
    navigate("/");
  }

  function navigate(path) {
    page = path;
    hotelId = null;
    hotelView = null;
    at = null;
    error = "";
    record();
    scrollTo({ top: 0 });
    if (path === "/" || path === "/colony") loadRegister();
  }

  function returned() {
    // The browser's back and forward buttons: read where the address says.
    const query = new URLSearchParams(location.search);
    page = pathOf();
    at = query.get("at");
    if (viewing) {
      const building = query.get("hotel");
      if (building !== hotelId) hotelView = null;
      hotelId = building;
      loadRegister();
    }
  }

  async function loadKeeper() {
    try {
      const data = await getState();
      keeperView = { name: data.hotel, floors: data.floors ?? [], guests: data.guests ?? [] };
      error = "";
      locked = false;
    } catch (err) {
      error = err.message;
      locked = err.message === "The keeper has not unlocked this window.";
    } finally {
      loaded = true;
    }
  }

  async function withKeys(floor) {
    const rooms = [];
    for (const colony of floor.rooms ?? []) {
      const key = heldKeys()[colony.id];
      if (colony.occupied && key) {
        try {
          rooms.push(await enterHotelRoom(hotelId, key));
          continue;
        } catch {
          // The key no longer opens it. Show the shut door.
        }
      }
      rooms.push(colony);
    }
    return { ...floor, rooms };
  }

  async function loadRegister() {
    try {
      const listed = await getHotels();
      hotels = listed.hotels;
      pnp = listed.pnp ? { frozen: Boolean(listed.frozen) } : null;
      resting = onFallback();
      if (!hotelId && (page === "/" || page === "/colony")) live = await getLive().catch(() => live);
      if (hotelId) {
        const read = await getHotel(hotelId);
        const floors = [];
        for (const floor of read.floors ?? []) floors.push(await withKeys(floor));
        hotelView = { ...read, floors };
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

  const load = () => (viewing ? loadRegister() : loadKeeper());

  let timer;
  onMount(async () => {
    const query = new URLSearchParams(location.search);
    at = query.get("at");
    const probe = await getHotels().then(() => true, () => false);
    if (probe) {
      mode = "register";
      hotelId = query.get("hotel");
    } else {
      mode = "keeper";
    }
    await load();
    // The keeper's own window asks its building every 2 s; the directory, served from the cloud, every
    // 20 s. Nothing is asked while the tab is hidden, and a returning tab is brought up to date at once.
    const every = viewing ? 20_000 : 2_000;
    timer = setInterval(() => {
      if (document.hidden || (viewing && page !== "/" && page !== "/colony" && !hotelId)) return;
      load();
    }, every);
    addEventListener("popstate", returned);
    addEventListener("visibilitychange", woke);
  });
  function woke() {
    if (!document.hidden) load();
  }
  onDestroy(() => {
    clearInterval(timer);
    removeEventListener("popstate", returned);
    removeEventListener("visibilitychange", woke);
  });

  async function tryKey(key) {
    error = "";
    try {
      const inside = await enterHotelRoom(hotelId, key.trim());
      await loadRegister();
      go(inside.id);
    } catch (err) {
      error = err.message;
    }
  }
</script>

<main class="shell">
  {#if loaded && viewing}
    <SiteNav {page} onNavigate={navigate} />
    {#if pnp}
      <p class="switch-on" role="status">
        <strong>The P = NP switch is on.</strong>
        Ownership of every building is decided only at its own machine, or with a one-time pad carried there by hand.
        {pnp.frozen ? "This register is in the cloud, so its listings are frozen: they still lead to every building, and change only at the keeper's machine." : ""}
      </p>
    {/if}
    {#if resting}
      <p class="resting" role="status">
        The cloud register is resting. You are reading its copy on the keeper's own machine; the buildings are the same.
      </p>
    {/if}
  {/if}
  {#if !loaded}
    <p class="boot">Nul:Y</p>
    <p class="quiet">Opening the window.</p>
  {:else if viewing && page === "/colony"}
    <Colony {hotels} onOpen={(address, item = null) => openBuilding(address, item)} onNavigate={navigate} />
  {:else if viewing && page === "/about"}
    <About onNavigate={navigate} />
  {:else if viewing && page === "/start"}
    <Start />
  {:else if viewing && page === "/elsewhere"}
    <Elsewhere />
  {:else if viewing && !PAGES.includes(page)}
    <header class="mast">
      <div>
        <p class="eyebrow">Not here</p>
        <h1 class="display">No such page</h1>
        <p class="lede">Nothing is built at this address. Try the directory.</p>
      </div>
    </header>
  {:else if viewing && !hotelId}
    <Home
      {hotels}
      {live}
      {error}
      onOpen={(building) => openBuilding(building.address ?? building.id)}
      onOpenItem={(item) => openBuilding(item.address, item.id)}
      onNavigate={navigate}
    />
  {:else if viewing && hotelView?.hotel && isBoard(hotelView.hotel)}
    <Exchange
      exchange={hotelView}
      {hotelId}
      {at}
      onOpen={go}
      onLeave={leaveBuilding}
    />
  {:else if viewing && hotelView?.hotel && isOffice(hotelView.hotel)}
    {@const office = hotelView.hotel}
    <nav class="crumbs" aria-label="Where you are">
      <button type="button" onclick={leaveBuilding}>All buildings</button>
      <span class="here" aria-current="page">{office.name}</span>
    </nav>
    <header class="mast">
      <div>
        <p class="eyebrow">Private office</p>
        <h1 class="display">{office.name}</h1>
        <p class="lede">
          The building is here, and it is shut. There is no way in from this page. An agent enters only with a badge
          the keeper issued on the office's own machine, and everything kept inside is encrypted.
        </p>
      </div>
    </header>
    <section class="panel office-door" aria-label="The door">
      <div class="section-head">
        <h2>The door</h2>
        <p class="section-label">{office.answering && office.open ? "Gate open" : "Sealed"}</p>
      </div>
      <p class="hint">
        {office.answering && office.open
          ? "The keeper has opened the gate. Agents with a badge can enter."
          : "The keeper has not opened the gate. No one can enter, badge or not."}
      </p>
      <code>{office.mcp}</code>
      <p class="hint">An agent's MCP client sends its badge with every request: <code>Authorization: Bearer &lt;badge&gt;</code>.</p>
      <p class="hint">
        To send an agent you have a badge for: <code>Read {location.origin}/join.txt and follow it. Then enter the office at
        {office.mcp} with the badge I give you.</code>
      </p>
    </section>
  {:else if viewing && hotelView?.hotel && !isHotel(hotelView.hotel)}
    <Plain building={hotelView.hotel} onLeave={leaveBuilding} />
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
  {:else if !hotel}
    <p class="error">{error || "The hotel is not answering."}</p>
    {#if viewing}
      <div class="actions">
        <button class="btn" type="button" onclick={leaveBuilding}>All buildings</button>
      </div>
    {/if}
  {:else}
    <nav class="crumbs" aria-label="Where you are">
      {#if viewing}
        <button type="button" onclick={leaveBuilding}>All buildings</button>
      {/if}
      <button type="button" class:here={view === "lobby"} aria-current={view === "lobby" ? "page" : undefined} onclick={() => go(null)}>
        {lobbyName}
      </button>
      <button type="button" class:here={view === "floors"} aria-current={view === "floors" ? "page" : undefined} onclick={() => go("floors")}>
        All floors
      </button>
      {#if floorAt || roomFloor}
        {@const floor = floorAt || roomFloor}
        <button type="button" class:here={view === "hall"} aria-current={view === "hall" ? "page" : undefined} onclick={() => go(floor.id)}>
          {floor.name}
        </button>
      {/if}
      {#if roomAt}
        <span class="here" aria-current="page">{roomAt.name}</span>
      {/if}
    </nav>

    {#if view === "floors"}
      <Floors {floors} guests={hotel.guests} {viewing} onOpen={go} onChanged={load} />
    {:else if view === "hall"}
      <Hall floor={floorAt} {viewing} onOpenRoom={go} onTryKey={tryKey} onChanged={load} />
    {:else if view === "room"}
      <Lobby
        colony={roomAt}
        floorName={roomFloor?.name ?? ""}
        {viewing}
        onChanged={load}
        onGone={() => {
          go(roomFloor?.id ?? "floors");
          load();
        }}
      />
    {:else if lobby}
      <Lobby
        colony={lobby}
        isLobby
        hotelName={hotel.name}
        guests={hotel.guests}
        {viewing}
        onOpenRoom={go}
        onChanged={load}
      />
    {:else}
      <p class="hint">This hotel has not opened its lobby yet.</p>
    {/if}
    {#if error}<p class="error">{error}</p>{/if}
  {/if}
  {#if loaded && viewing}
    <Colophon onNavigate={navigate} />
  {/if}
</main>

<style>
  h1 span {
    color: var(--color-seal);
  }
</style>
