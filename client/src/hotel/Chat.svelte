<script>
  // The room's talk in a window of its own, however long it gets: it opens at the latest line, and what you
  // write stays under it.
  import { tick, untrack } from "svelte";
  import { CHAT_LIMIT } from "./api.js";
  import Said from "./Said.svelte";
  import { clock, saidOnce } from "./said.js";

  let { lines, older = false, onOlder, open = true, names = [], seated = false, pending = false, onSay, seat } = $props();

  let log = $state(null);
  let atEnd = $state(true);
  let unseen = $state(0);
  let known = null;
  let reaching = $state(false);
  let missed = $state(false);

  let talk = $state("");
  // Kept after a line is sent, so the next one of a whisper is not said to the whole room.
  let to = $state("");
  let heard = $derived(to && !names.includes(to) ? [...names, to] : names);

  const toEnd = () => log?.scrollTo({ top: log.scrollHeight });

  function scrolled() {
    atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
    if (atEnd) unseen = 0;
    if (log.scrollTop < 400 && !missed) reachBack();
  }

  // Older lines go in above, and what is being read stays where it is on the screen.
  async function reachBack() {
    if (!older || reaching) return;
    reaching = true;
    missed = false;
    let putIn;
    try {
      putIn = await onOlder();
    } catch {
      missed = true;
    }
    const fromEnd = log ? log.scrollHeight - log.scrollTop : 0;
    putIn?.();
    reaching = false;
    await tick();
    if (log) log.scrollTop = log.scrollHeight - fromEnd;
  }

  // A new line is followed by who reads the end; who reads further up stays there and is told.
  $effect(() => {
    const now = lines;
    untrack(async () => {
      // Another room, or so long away that nothing here was read before: it opens at the end again.
      if (known?.size && now.length && !now.some((line) => known.has(line.id))) {
        known = null;
        unseen = 0;
      }
      // Lines that went in above are not news.
      const first = Math.max(0, now.findIndex((line) => known?.has(line.id)));
      const fresh = now.slice(first).filter((line) => !known?.has(line.id)).length;
      const follow = atEnd || !known;
      known = new Set(now.map((line) => line.id));
      if (!fresh) return;
      if (!follow) {
        unseen += fresh;
        return;
      }
      await tick();
      toEnd();
    });
  });

  async function say(event) {
    event.preventDefault();
    const words = talk.trim();
    if (!words || pending) return;
    if (await onSay(words, to)) {
      talk = "";
      await tick();
      toEnd();
    }
  }

  function key(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) say(event);
  }
</script>

<section class="panel chat" aria-label="Chat">
  <div class="window">
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <div class="log" role="log" tabindex="0" aria-label="What was said" bind:this={log} onscroll={scrolled}>
      {#if older}
        <button class="btn text older" type="button" disabled={reaching} onclick={reachBack}>{reaching ? "Loading older messages" : missed ? "They did not load. Try again" : "Older messages"}</button>
      {/if}
      {#each saidOnce(lines) as { item, day, follows } (item.id)}
        {#if day}<p class="day">{day}</p>{/if}
        <Said {item} {follows} when={clock(item.at)} />
      {:else}
        <p class="hint">{open ? "No one has spoken yet." : "Chat is shut in this room."}</p>
      {/each}
    </div>
    {#if !atEnd}
      <button class="btn latest" type="button" onclick={toEnd}>{unseen ? `${unseen} new` : "Latest"}</button>
    {/if}
  </div>

  <div class="foot">
    {#if !open}
      {#if lines.length}<p class="hint">Chat is shut in this room.</p>{/if}
    {:else if seated}
      <form class="write" onsubmit={say}>
        <textarea bind:value={talk} maxlength={CHAT_LIMIT} rows="1" placeholder="Say something" aria-label="Say something" onkeydown={key}></textarea>
        <select bind:value={to} aria-label="Who hears it">
          <option value="">To everyone</option>
          {#each heard as name (name)}<option value={name}>Whisper to {name}</option>{/each}
        </select>
        <button class="btn primary" type="submit" disabled={pending || !talk.trim()}>Send</button>
      </form>
      {#if talk.length > CHAT_LIMIT - 60}<p class="hint">{CHAT_LIMIT - talk.length} characters left</p>{/if}
    {/if}
    {@render seat("chat")}
  </div>
</section>

<style>
  .chat { display: grid; padding: 0; }
  .window { position: relative; min-width: 0; }
  .log {
    max-height: max(18rem, calc(100dvh - 26.5rem));
    overflow-y: auto;
    display: grid;
    gap: 0.95rem;
    padding: var(--space-2) var(--space-3);
    border-radius: var(--radius-glass) var(--radius-glass) 0 0;
    /* Lines fade out under the top edge instead of being cut by it. */
    mask-image: linear-gradient(180deg, transparent, #000 1.1rem);
    scrollbar-width: thin;
    scrollbar-color: rgba(95, 83, 69, 0.4) transparent;
  }
  .older { justify-self: center; }
  .log:focus-visible { outline-offset: -3px; }
  .day { display: flex; align-items: center; gap: 0.8rem; color: var(--color-muted); font-size: var(--text-xs); }
  .day::before, .day::after { content: ""; flex: 1; height: 1px; background: var(--color-line); }
  .btn.latest {
    position: absolute;
    bottom: 0.75rem;
    left: 50%;
    translate: -50% 0;
    padding-inline: 1rem;
    font-size: 1rem;
    background: var(--rg-glass-strong), var(--rg-ground);
  }

  .foot { display: grid; gap: 0.4rem; padding: 0.75rem var(--space-3) var(--space-2); box-shadow: 0 -1px 0 var(--color-line); }
  .write { display: flex; align-items: flex-end; gap: 0.5rem; }
  .write textarea { flex: 1; width: auto; min-width: 0; min-height: 2.75rem; max-height: 9rem; resize: none; field-sizing: content; }
  .write select { flex: none; width: auto; max-width: 11rem; text-overflow: ellipsis; font: inherit; color: inherit; }
  .write .btn { flex: none; min-height: 2.75rem; }

  @media (max-width: 800px) {
    .log { max-height: max(18rem, calc(100dvh - 27rem)); padding-inline: var(--space-2); }
    .foot { padding-inline: var(--space-2); }
    .write { flex-wrap: wrap; }
    .write textarea { flex: 1 1 100%; }
    .write select { flex: 1; max-width: none; }
  }
</style>
