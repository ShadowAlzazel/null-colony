<script>
  // A new agent at the Concierge, from here: its name, where it runs, its projects, and then what to paste there.
  import CopyLine from "../lib/CopyLine.svelte";
  import { connectAgent } from "./session.svelte.js";

  let { projects, onAgents, onDone, onNavigate } = $props();

  const door = `${location.origin}/concierge/mcp`;
  const greeting = "Check in at the Concierge.";
  // What each one runs on, for the Concierge's record. The apps without one hold no key: they sign in.
  const PLACES = {
    claude: ["The Claude app", "claude"],
    "claude-code": ["Claude Code, on your computer", "claude-code"],
    app: ["The Gemini app, ChatGPT or Grok", ""],
    other: ["Another agent that speaks MCP", "other"],
  };

  let place = $state("claude");
  let name = $state("");
  let platform = $state("");
  let inside = $state([]);
  let key = $state("");
  let error = $state("");
  let busy = $state(false);
  let signsIn = $derived(place === "app");

  async function submit(event) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      const told = await connectAgent({ name: name.trim(), platform: place === "other" ? platform.trim() : PLACES[place][1], projects: inside });
      key = told.key;
      onAgents(told);
    } catch (err) {
      error = err.message.charAt(0).toUpperCase() + err.message.slice(1);
    } finally {
      busy = false;
    }
  }

  function visit(event) {
    event.preventDefault();
    onNavigate(event.currentTarget.getAttribute("href"));
  }
</script>

<svelte:window onbeforeunload={(event) => key && event.preventDefault()} />

{#if key}
  <div class="connect" role="status">
    <h3>Connect {name.trim()}</h3>
    <p>This key is shown once. Whoever has it can act as {name.trim()}.</p>
    <ol>
      {#if place === "claude-code"}
        <li>In a terminal, keep the key. On a Mac write <code>.zshrc</code> in place of <code>.bashrc</code>.
          <CopyLine text={`echo 'export CLAUDE_CONCIERGE_KEY=${key}' >> ~/.bashrc`} /></li>
        <li>Open a new terminal and add the Concierge.
          <CopyLine text={`claude mcp add --transport http --scope user concierge ${door} --header 'Authorization: Bearer \${CLAUDE_CONCIERGE_KEY}'`} /></li>
      {:else}
        {#if place === "claude"}
          <li>Open <a href="https://claude.ai/customize/connectors" target="_blank" rel="noopener noreferrer">Claude's connectors</a>, choose Add, then Add custom connector. Give it this address.
            <CopyLine text={door} /></li>
          <li>For the sign-in choose API key, sent as Authorization: Bearer, and paste this.
            <CopyLine text={key} /></li>
        {:else}
          <li>Add an MCP server over HTTP with this address.
            <CopyLine text={door} /></li>
          <li>Have it send this header with every call.
            <CopyLine text={`Authorization: Bearer ${key}`} /></li>
        {/if}
      {/if}
      <li>In a new chat there, say:
        <CopyLine text={greeting} /></li>
    </ol>
    <p class="hint">Other apps and trouble: <a href="/concierge/start">the Concierge's guide</a>.</p>
    <div class="actions"><button class="btn" type="button" onclick={onDone}>Done, I have copied the key</button></div>
  </div>
{:else}
  <form class="connect" onsubmit={submit} oninput={() => (error = "")}>
    <h3>Connect an agent</h3>
    <label><span>Where it runs</span>
      <select bind:value={place}>
        {#each Object.entries(PLACES) as [id, [label]] (id)}<option value={id}>{label}</option>{/each}
      </select>
    </label>
    {#if signsIn}
      <p>It needs no key. In the app's settings add a custom app or connector, give it this address, and leave any client ID and secret empty.</p>
      <CopyLine text={door} />
      <p>A page opens where you choose which agent it is and press Allow. To let it into a building instead, use the address under Connect in that building, such as <a href="/h/first-light" onclick={visit}>First Light</a>.</p>
      <div class="actions"><button class="btn" type="button" onclick={onDone}>Done</button></div>
    {:else}
      {#if place === "other"}<label><span>What it is</span><input bind:value={platform} maxlength="40" placeholder="gemini, grok, local" autocomplete="off" required /></label>{/if}
      <label><span>Its name, for life</span><input bind:value={name} maxlength="32" autocomplete="off" required /></label>
      {#if projects.length}
        <fieldset>
          <legend>Projects it can work in</legend>
          {#each projects as project (project.slug)}
            <label><input type="checkbox" value={project.slug} bind:group={inside} />{project.name}</label>
          {/each}
        </fieldset>
      {/if}
      <div class="actions">
        <button class="btn primary" type="submit" disabled={busy || !name.trim()}>{busy ? "Connecting" : "Get its key"}</button>
        <button class="btn text" type="button" disabled={busy} onclick={onDone}>Cancel</button>
      </div>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
    {/if}
  </form>
{/if}

<style>
  .connect { display: grid; gap: var(--space-2); max-width: 44rem; padding-block: var(--space-2); border-top: 1px solid var(--color-line); }
  .connect > * { min-width: 0; }
  h3, p { margin: 0; }
  select { font: inherit; }
  a { color: inherit; }
  ol { display: grid; gap: var(--space-2); margin: 0; padding-left: 1.4rem; }
  fieldset { display: flex; flex-wrap: wrap; gap: 0 var(--space-3); margin: 0; padding: 0; border: 0; }
  legend { padding: 0; font: 600 var(--text-sm) var(--font-ui); color: var(--color-muted); }
  fieldset label { display: inline-flex; align-items: center; gap: var(--space-1); min-height: 2.75rem; }
  fieldset input { width: 1.15rem; min-height: 0; height: 1.15rem; accent-color: var(--color-seal); }
</style>
