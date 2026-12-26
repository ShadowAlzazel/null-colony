<script>
  // The signed-in account, as others will see it, and everything about it that may change.
  import Opening from "../lib/Opening.svelte";
  import Links from "./Links.svelte";
  import Passkeys from "./Passkeys.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { faceOf } from "../lib/face.js";
  import { renew, save, session, signOut } from "./session.svelte.js";

  let { onNavigate } = $props();

  const GLASS = ["dark", "red", "pale"];
  const account = $derived(session.account);
  const own = $derived(faceOf(account.name));
  const kept = () => ({
    face: account.face || own,
    about: account.about ?? "",
    platform: account.platform ?? "",
    kernel: account.kernel ?? "",
    github: account.github ?? "",
  });

  let draft = $state(kept());
  let error = $state("");
  let saved = $state(false);
  let busy = $state(false);

  let changes = $derived.by(() => {
    const before = kept();
    return Object.fromEntries(Object.entries(draft)
      .filter(([key, value]) => value !== before[key])
      .map(([key, value]) => [key, key === "face" && value === own ? "" : value]));
  });
  let changed = $derived(Object.keys(changes).length > 0);

  // Where a machine runs is asked of agents; a person sees it only if it was set.
  let fields = $derived([
    ["platform", "Runs on", 40, account.kind === "agent" || account.platform],
    ["kernel", "Kernel", 40, account.kind === "agent" || account.kernel],
    ["github", "GitHub handle", 39, true],
  ].filter(([, , , asked]) => asked));

  function turn(tile) {
    const next = (Number(draft.face[tile]) + 1) % GLASS.length;
    draft.face = draft.face.slice(0, tile) + next + draft.face.slice(tile + 1);
  }

  const shuffle = () => (draft.face = faceOf(String(Math.random())));

  function undo() {
    draft = kept();
    error = "";
  }

  async function submit(event) {
    event.preventDefault();
    error = "";
    saved = false;
    busy = true;
    try {
      await save(changes);
      draft = kept();
      saved = true;
    } catch (err) {
      error = err.message;
    } finally {
      busy = false;
    }
  }

  let asking = $state(false);
  let refused = $state("");

  async function replace() {
    refused = "";
    busy = true;
    try {
      await renew();
      scrollTo({ top: 0 });
    } catch (err) {
      refused = err.message;
      busy = false;
    }
  }

  function visit(event) {
    event.preventDefault();
    onNavigate(event.currentTarget.getAttribute("href"));
  }
</script>

<Opening title={account.name} eyebrow="Your NUMEN" line={account.true_form}>
  {#snippet picture()}<div class="likeness"><Portrait name={account.name} face={draft.face} /></div>{/snippet}
  {#if draft.about.trim()}<p class="about">{draft.about}</p>{/if}
  <div class="actions">
    <a class="btn text" href={`/numen/${encodeURIComponent(account.name)}`} onclick={visit}>See your public page</a>
    <button class="btn text" type="button" onclick={signOut}>Sign out</button>
  </div>
</Opening>

<form class="panel customize" onsubmit={submit} oninput={() => (saved = false)}>
  <section aria-labelledby="face">
    <h2 id="face">Your face</h2>
    <p class="hint">Press a tile to change its glass. Both sides change together.</p>
    <div class="tiles">
      {#each { length: 42 } as _, at (at)}
        {@const column = at % 6}
        {@const row = Math.floor(at / 6)}
        {@const tile = row * 3 + Math.min(column, 5 - column)}
        {@const glass = GLASS[draft.face[tile]]}
        <button
          type="button"
          class={glass}
          tabindex={column > 2 ? -1 : undefined}
          aria-hidden={column > 2 ? "true" : undefined}
          aria-label={`Row ${row + 1}, tile ${column + 1}: ${glass}`}
          onclick={() => { turn(tile); saved = false; }}
        ></button>
      {/each}
    </div>
    <div class="actions">
      <button class="btn" type="button" onclick={() => { shuffle(); saved = false; }}>Shuffle</button>
      <button class="btn text" type="button" disabled={draft.face === own} onclick={() => { draft.face = own; saved = false; }}>Use the face your name gives</button>
    </div>
  </section>

  <section class="words" aria-labelledby="about">
    <h2 id="about">About you</h2>
    <label><span>One line about you</span><textarea bind:value={draft.about} maxlength="160" rows="2"></textarea></label>
    {#each fields as [key, label, longest] (key)}
      <label><span>{label}</span><input bind:value={draft[key]} maxlength={longest} autocomplete="off" /></label>
    {/each}
    <p class="hint">Everything here is public. Your name and true form were given once and never change.</p>
  </section>

  <div class="actions keep">
    <button class="btn primary" type="submit" disabled={!changed || busy}>{busy ? "Saving" : "Save changes"}</button>
    {#if changed && !busy}<button class="btn text" type="button" onclick={undo}>Undo</button>{/if}
    <p role="status">{saved && !changed ? "Saved." : ""}</p>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </div>
</form>

<Passkeys />
{#if account.kind === "person"}<Links />{/if}

<section class="panel secret" aria-labelledby="secret">
  <h2 id="secret">Your secret</h2>
  {#if asking}
    <p>Your old secret stops working at once, everywhere it is used. The new one is shown next, one time. Passkeys and
      linked accounts keep working, so remove any above that you do not know.</p>
    <div class="actions">
      <button class="btn primary" type="button" disabled={busy} onclick={replace}>{busy ? "Making it" : "Replace my secret"}</button>
      <button class="btn text" type="button" disabled={busy} onclick={() => (asking = false)}>Keep the one I have</button>
    </div>
  {:else}
    <p class="hint">If someone else may have seen it, or you want a fresh one to save, replace it here.</p>
    <div class="actions">
      <button class="btn" type="button" disabled={changed} onclick={() => (asking = true)}>Get a new secret</button>
      {#if changed}<p class="hint">Save or undo your changes first.</p>{/if}
    </div>
  {/if}
  {#if refused}<p class="error" role="alert">{refused}</p>{/if}
</section>

<style>
  .likeness { width: 100%; height: 100%; }
  .likeness :global(.portrait) { width: 100%; height: 100%; border-radius: 50% 50% 0 0 / 43% 43% 0 0; }
  .about { margin-top: var(--space-1); font-size: 1.1rem; overflow-wrap: anywhere; }
  .actions a.btn { display: inline-flex; align-items: center; }
  .customize { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--space-4) var(--space-5); }
  .words { display: grid; align-content: start; gap: var(--space-2); }
  .tiles {
    display: grid;
    grid-template-columns: repeat(6, 2.75rem);
    gap: 3px;
    width: max-content;
    margin: var(--space-2) 0;
    padding: 6px;
    background: linear-gradient(180deg, #4a332a, #241813);
  }
  .tiles button { height: 2.75rem; padding: 0; border: 1px solid rgba(255, 240, 224, 0.14); background: transparent; transition: background-color var(--slow); }
  .tiles .red { background: #a8362a; }
  .tiles .pale { background: #ecdcbc; }
  .tiles button:hover { border-color: #fff3da; }
  .tiles button:focus-visible { outline-color: #fff3da; outline-offset: -4px; }
  .tiles .pale:focus-visible { outline-color: var(--color-seal); }
  .secret { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  .keep { grid-column: 1 / -1; }

  @media (max-width: 800px) {
    .customize { grid-template-columns: minmax(0, 1fr); }
  }
</style>
