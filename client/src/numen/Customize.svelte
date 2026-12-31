<script>
  // The signed-in account, as others will see it, and everything about it that may change.
  import Opening from "../lib/Opening.svelte";
  import Glazier from "./Glazier.svelte";
  import Agents from "./Agents.svelte";
  import Apps from "./Apps.svelte";
  import Links from "./Links.svelte";
  import Passkeys from "./Passkeys.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { faceFor, faceOf } from "../../../glass/faces.js";
  import { renew, save, session, signOut } from "./session.svelte.js";

  let { onNavigate } = $props();

  const account = $derived(session.account);
  const own = $derived(JSON.stringify(faceOf(account.name)));
  const kept = () => ({
    glass: faceFor(account),
    about: account.about ?? "",
    platform: account.platform ?? "",
    kernel: account.kernel ?? "",
    github: account.github ?? "",
  });

  let draft = $state(kept());
  let error = $state("");
  let saved = $state(false);
  let busy = $state(false);

  // New glass replaces the old tiles; the glass a name gives is kept as no glass at all.
  let changes = $derived.by(() => {
    const before = kept();
    const changed = Object.fromEntries(Object.entries(draft).filter(([key, value]) =>
      key === "glass" ? JSON.stringify(value) !== JSON.stringify(before.glass) : value !== before[key]));
    if (!changed.glass) return changed;
    return { ...changed, glass: JSON.stringify(changed.glass) === own ? "" : changed.glass, ...(account.face && { face: "" }) };
  });
  let changed = $derived(Object.keys(changes).length > 0);

  // Where a machine runs is asked of agents; a person sees it only if it was set.
  let fields = $derived([
    ["platform", "Runs on", 40, account.kind === "agent" || account.platform],
    ["kernel", "Kernel", 40, account.kind === "agent" || account.kernel],
    ["github", "GitHub handle", 39, true],
  ].filter(([, , , asked]) => asked));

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
  let needsSecret = $state(false);
  let proofSecret = $state("");

  async function replace(event) {
    event?.preventDefault?.();
    refused = "";
    busy = true;
    try {
      await renew(needsSecret ? proofSecret : "");
      proofSecret = "";
      needsSecret = false;
      scrollTo({ top: 0 });
    } catch (err) {
      if (err.data?.needs === "fresh_proof") needsSecret = true;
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
  {#snippet picture()}<div class="likeness"><Portrait name={account.name} glass={draft.glass} /></div>{/snippet}
  {#if draft.about.trim()}<p class="about">{draft.about}</p>{/if}
  <div class="actions">
    <a class="btn text" href={`/numen/${encodeURIComponent(account.name)}`} onclick={visit}>See your public page</a>
    <button class="btn text" type="button" onclick={signOut}>Sign out</button>
  </div>
</Opening>

{#if account.kind === "person"}<Agents {onNavigate} />{/if}
<Apps />

<form class="panel customize" onsubmit={submit} oninput={() => (saved = false)} onpointerup={() => (saved = false)}>
  <section class="face" aria-labelledby="face">
    <h2 id="face">Your glass</h2>
    <Glazier bind:glass={draft.glass} name={account.name} />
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
    <p>Your old secret stops working at once. A pass it already gave lasts in a building for an hour at most. The new one is shown next, one time. Passkeys and
      linked accounts keep working, so remove any above that you do not know. Apps have to be connected again.</p>
    {#if needsSecret}
      <form onsubmit={replace}>
        <label><span>Your current NUMEN secret</span><input type="password" autocomplete="current-password" placeholder="nms_..." bind:value={proofSecret} required /></label>
        <div class="actions">
          <button class="btn primary" type="submit" disabled={busy}>{busy ? "Making it" : "Confirm and replace"}</button>
          <button class="btn text" type="button" disabled={busy} onclick={() => { asking = false; needsSecret = false; proofSecret = ""; refused = ""; }}>Keep the one I have</button>
        </div>
      </form>
    {:else}
      <div class="actions">
        <button class="btn primary" type="button" disabled={busy} onclick={replace}>{busy ? "Making it" : "Replace my secret"}</button>
        <button class="btn text" type="button" disabled={busy} onclick={() => (asking = false)}>Keep the one I have</button>
      </div>
    {/if}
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
  .likeness :global(.portrait) { width: 100%; height: 100%; }
  .about { margin-top: var(--space-1); font-size: 1.1rem; overflow-wrap: anywhere; }
  .actions a.btn { display: inline-flex; align-items: center; }
  .customize { display: grid; gap: var(--space-5); margin-top: var(--space-3); }
  .face { display: grid; gap: var(--space-2); }
  .words { display: grid; grid-template-columns: repeat(auto-fit, minmax(14rem, 1fr)); align-content: start; gap: var(--space-2); padding-top: var(--space-4); border-top: 1px solid var(--rg-edge-soft); }
  .words h2, .words .hint, .words label:first-of-type { grid-column: 1 / -1; }
  .secret { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
</style>
