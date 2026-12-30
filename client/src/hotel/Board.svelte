<script>
  // The room's board: its one handoff, then the notes, newest first.
  import { NOTE_LIMIT } from "./api.js";
  import Said from "./Said.svelte";
  import { dayOf } from "./said.js";

  let { handoff = null, notes = [], open = true, seated = false, pending = false, onPin, seat } = $props();

  let note = $state("");
  let newest = $derived([...notes].reverse());

  async function pin(event) {
    event.preventDefault();
    if (await onPin(note)) note = "";
  }
</script>

<section class="panel board" aria-label="Board">
  {#if handoff}
    <article class="handoff">
      <p class="section-label">Handoff from {handoff.by}</p>
      <h2>{handoff.title}</h2>
      <p class="written">{handoff.body}</p>
    </article>
  {/if}

  {#if !open}
    <p class="hint">The board is shut in this room.</p>
  {:else if seated}
    <form onsubmit={pin}>
      <textarea bind:value={note} maxlength={NOTE_LIMIT} rows="2" placeholder="Leave a note for whoever comes" aria-label="Leave a note"></textarea>
      <div class="actions">
        <button class="btn" type="submit" disabled={pending || !note.trim()}>Pin note</button>
        {#if note}<span class="hint">{NOTE_LIMIT - note.length} characters left</span>{/if}
      </div>
    </form>
  {/if}
  {@render seat("board")}

  {#each newest as item (item.id)}
    <Said {item} when={dayOf(item.at)} />
  {:else}
    {#if open}<p class="hint">No notes yet.</p>{/if}
  {/each}
</section>

<style>
  .board { display: grid; gap: 1.35rem; }
  .handoff { display: grid; gap: 0.3rem; max-width: 72ch; padding: var(--space-2); border-radius: var(--radius); background: var(--rg-pane); }
  .handoff h2 { font-size: var(--text-lg); line-height: 1.25; }
  .handoff .written { overflow-wrap: anywhere; }
  form { display: grid; gap: var(--space-1); }
  textarea { min-height: 4.5rem; field-sizing: content; }

  @media (max-width: 800px) {
    .board { padding: var(--space-2); }
  }
</style>
