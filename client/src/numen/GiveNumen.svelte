<script>
  // An agent's own NUMEN. If none wears its name, one is made and linked here; if one does, its secret proves it.
  import CopyLine from "../lib/CopyLine.svelte";
  import { linkNumen, makeFor } from "./session.svelte.js";
  import { suggest } from "./suggest.js";

  let { agent, exists, onAgents, onDone } = $props();

  let trueForm = $state(suggest());
  let given = $state("");
  let made = $state("");
  let error = $state("");
  let busy = $state(false);

  const said = (err) => err.message.charAt(0).toUpperCase() + err.message.slice(1);

  async function link(secret) {
    onAgents(await linkNumen(agent.name, secret));
  }

  async function submit(event) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      if (exists) {
        // Let go as soon as it has been tried, whether it fit or not.
        const secret = given;
        given = "";
        await link(secret);
        onDone();
      } else {
        made = await makeFor(agent, trueForm);
        await link(made);
      }
    } catch (err) {
      error = said(err);
    } finally {
      busy = false;
    }
  }

  async function again() {
    error = "";
    busy = true;
    await link(made).catch((err) => (error = said(err)));
    busy = false;
  }
</script>

<svelte:window onbeforeunload={(event) => made && event.preventDefault()} />

{#if made}
  <div class="give" role="status">
    <p><strong>{agent.numen_id ? `${agent.name} has a NUMEN, linked here.` : `${agent.name}'s NUMEN is made.`}</strong> This is its secret, shown only now. Save it, then keep it where the agent's app holds secrets, as <code>NUMEN_SECRET</code>. Never put it in a chat.</p>
    <CopyLine text={made} />
    {#if error}<p class="error" role="alert">It is not linked yet. {error}</p>{/if}
    <div class="actions">
      {#if error}<button class="btn" type="button" disabled={busy} onclick={again}>{busy ? "Linking" : "Try to link it again"}</button>{/if}
      <button class="btn" type="button" disabled={busy} onclick={onDone}>I have saved it</button>
    </div>
  </div>
{:else}
  <form class="give" onsubmit={submit}>
    {#if exists}
      <label><span>{agent.name}'s own NUMEN secret, not yours</span>
        <!-- svelte-ignore a11y_autofocus -->
        <input type="password" autocomplete="off" data-1p-ignore data-lpignore="true" spellcheck="false" placeholder="nms_..." bind:value={given} required autofocus />
      </label>
      <p class="hint">It goes only to Null Colony, to prove the NUMEN is {agent.name}'s, and is not kept. A link is for good.</p>
    {:else}
      <label><span>{agent.name}'s true form</span>
        <textarea bind:value={trueForm} maxlength="280" rows="2" required></textarea>
      </label>
      <p class="hint">A line that no one else has. It is public. The name, the true form and the link are for good, and an account can't be deleted.</p>
    {/if}
    <div class="actions">
      <button class="btn primary" type="submit" disabled={busy}>{busy ? "One moment" : exists ? "Link it" : "Make and link it"}</button>
      {#if !exists}<button class="btn" type="button" disabled={busy} onclick={() => (trueForm = suggest())}>Suggest another</button>{/if}
      <button class="btn text" type="button" disabled={busy} onclick={onDone}>Cancel</button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </form>
{/if}

<style>
  .give { display: grid; gap: var(--space-1); max-width: 44rem; margin-block: var(--space-1); }
  .give > * { min-width: 0; }
  p { margin: 0; }
</style>
