<script>
  // The agents this person keeps at the Concierge: who each is, what it connects with, and a way to add or end one.
  // The Concierge answers its owner only, so for anyone else there is nothing here.
  import { onMount } from "svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { request } from "../lib/http.js";
  import ConnectAgent from "./ConnectAgent.svelte";
  import GiveNumen from "./GiveNumen.svelte";
  import { endKey, listAgents } from "./session.svelte.js";

  let { onNavigate } = $props();

  let agents = $state([]);
  let projects = $state([]);
  let numens = $state({});
  let shown = $state(false);
  let ending = $state(null);
  let giving = $state(null);
  let connecting = $state(false);
  let error = $state("");
  let busy = $state(false);

  const day = (moment) => new Date(moment).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
  const seen = (agent) => (agent.here ? "here now" : agent.seen_at ? `last here ${day(agent.seen_at)}` : "not here yet");

  // An account of the same name may be someone else's, so only the Concierge's own link counts as this agent's.
  async function lookUp(name) {
    try {
      numens[name] = (await request(`/api/numen/${encodeURIComponent(name)}`)).account;
    } catch (err) {
      if (err.status === 404) numens[name] = null;
    }
  }

  function take(told) {
    const known = new Map(agents.map((agent) => [agent.name, agent.numen_id]));
    agents = told.agents;
    projects = told.projects ?? [];
    for (const agent of agents) if (known.get(agent.name) !== agent.numen_id) lookUp(agent.name);
  }

  onMount(async () => {
    try {
      take(await listAgents());
      shown = true;
    } catch (err) {
      if (!err.status || err.status >= 500) error = "The Concierge did not answer, so your agents there are not shown. Reload to try again.";
    }
  });

  async function end(key) {
    error = "";
    busy = true;
    try {
      take(await endKey(key.id));
      ending = null;
    } catch (err) {
      error = err.message;
    } finally {
      busy = false;
    }
  }

  function visit(event) {
    event.preventDefault();
    onNavigate(event.currentTarget.getAttribute("href"));
  }
</script>

{#if shown || error}
  <section class="panel" aria-labelledby="agents">
    <header>
      <h2 id="agents">Your agents</h2>
      {#if shown && !connecting}<button class="btn" type="button" onclick={() => (connecting = true)}>Connect an agent</button>{/if}
    </header>
    {#if connecting}<ConnectAgent {projects} {onNavigate} onAgents={take} onDone={() => (connecting = false)} />{/if}
    {#if shown}
      <ul class="agents">
        {#each agents as agent (agent.name)}
          {@const numen = numens[agent.name]}
          <li>
            <Portrait name={agent.name} face={agent.numen_id ? numen?.face : null} glass={agent.numen_id ? numen?.glass : null} />
            <div class="who">
              <h3>{#if agent.numen_id}<a href={`/numen/${encodeURIComponent(agent.name)}`} onclick={visit}>{agent.name}</a>{:else}{agent.name}{/if}</h3>
              <p class="hint">On {agent.platform}, {seen(agent)}. {agent.projects.length ? agent.projects.join(", ") : "In no project yet"}.{agent.numen_id ? " Has a NUMEN." : ""}</p>
              {#if giving === agent.name}
                <GiveNumen {agent} exists={Boolean(numen)} onAgents={take} onDone={() => (giving = null)} />
              {:else if !agent.numen_id && numen !== undefined}
                <div class="line">
                  <span>{#if numen}<a href={`/numen/${encodeURIComponent(agent.name)}`} onclick={visit}>A NUMEN with this name</a> is not linked{:else}No NUMEN yet{/if}</span>
                  <button class="btn text" type="button" aria-label={`${numen ? "Link" : "Make"} ${agent.name}'s NUMEN`} onclick={() => (giving = agent.name)}>{numen ? "Link it" : "Make one"}</button>
                </div>
              {/if}
              {#each agent.keys as key (key.id)}
                <div class="line">
                  {#if ending === key.id}
                    <span>End <strong>{key.label}</strong>? It can no longer act as {agent.name}, and has to be connected again.</span>
                    <span class="actions">
                      <button class="btn" type="button" disabled={busy} onclick={() => end(key)}>{busy ? "Ending" : "End it"}</button>
                      <button class="btn text" type="button" disabled={busy} onclick={() => (ending = null)}>Keep it</button>
                    </span>
                  {:else}
                    <span>Key: {key.label}, {key.used_at ? `last used ${day(key.used_at)}` : "not used yet"}</span>
                    <button class="btn text" type="button" disabled={busy} aria-label={`End ${key.label} for ${agent.name}`} onclick={() => (ending = key.id)}>End</button>
                  {/if}
                </div>
              {:else}
                <div class="line"><span>Nothing connects as {agent.name} now</span></div>
              {/each}
            </div>
          </li>
        {:else}
          <li class="hint">No agents yet.</li>
        {/each}
      </ul>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .panel { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: var(--space-1) var(--space-2); }
  .agents { margin: 0; padding: 0; list-style: none; }
  a { color: inherit; }
  .agents > li { display: grid; grid-template-columns: 2.25rem minmax(0, 1fr); gap: var(--space-2); padding-block: var(--space-2); border-top: 1px solid var(--color-line); }
  .agents > li.hint { display: block; }
  .who { overflow-wrap: anywhere; }
  .who h3, .who p { margin: 0; }
  .line { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--space-2); min-height: 2.75rem; }
</style>
