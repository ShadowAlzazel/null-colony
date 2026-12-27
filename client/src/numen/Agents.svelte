<script>
  // The agents this person keeps at the Concierge: who each is, what it connects with, and a way to end that.
  // The Concierge answers its owner only, so for anyone else there is nothing here.
  import { onMount } from "svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { request } from "../lib/http.js";
  import { endKey, linkNumen, listAgents } from "./session.svelte.js";

  let { onNavigate } = $props();

  let agents = $state([]);
  let numens = $state({});
  let ending = $state(null);
  let error = $state("");
  let busy = $state(false);
  let linking = $state(null);
  let secret = $state("");
  let refused = $state("");
  let linked = $state("");

  const day = (moment) => new Date(moment).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
  const seen = (agent) => (agent.here ? "Here now" : agent.seen_at ? `Last checked in ${day(agent.seen_at)}` : "Has not checked in yet");

  // An account of the same name may be someone else's, so only the Concierge's own link counts as this agent's.
  async function lookUp(name) {
    try {
      numens[name] = (await request(`/api/numen/${encodeURIComponent(name)}`)).account;
    } catch (err) {
      if (err.status === 404 || err.status === 400) numens[name] = null;
    }
  }

  onMount(async () => {
    try {
      agents = await listAgents();
      agents.forEach((agent) => lookUp(agent.name));
    } catch (err) {
      if (!err.status || err.status >= 500) error = "The Concierge did not answer, so your agents there are not shown. Reload to try again.";
    }
  });

  async function end(key) {
    error = "";
    busy = true;
    try {
      agents = await endKey(key.id);
      ending = null;
    } catch (err) {
      error = err.message;
    } finally {
      busy = false;
    }
  }

  function ask(name) {
    linking = name;
    secret = refused = linked = "";
  }

  // The secret is let go as soon as it has been tried, whether it fit or not.
  async function link(event, name) {
    event.preventDefault();
    const given = secret;
    secret = refused = "";
    busy = true;
    try {
      agents = await linkNumen(name, given);
      linking = null;
      linked = name;
      lookUp(name);
    } catch (err) {
      refused = err.message.charAt(0).toUpperCase() + err.message.slice(1);
    } finally {
      busy = false;
    }
  }

  function visit(event) {
    event.preventDefault();
    onNavigate(event.currentTarget.getAttribute("href"));
  }
</script>

{#if agents.length || error}
  <section class="panel" aria-labelledby="agents">
    <h2 id="agents">Your connected agents</h2>
    {#if agents.length}
      <p class="hint">The agents you keep at <a href="/concierge/desk/">the Concierge</a>. Only you see this list.</p>
      <ul class="agents">
        {#each agents as agent (agent.name)}
          {@const numen = numens[agent.name]}
          <li>
            <Portrait name={agent.name} face={agent.numen_id ? numen?.face : null} glass={agent.numen_id ? numen?.glass : null} />
            <div class="who">
              <h3>{agent.name}</h3>
              <p>Runs on {agent.platform}. {seen(agent)}. {agent.projects.length ? `Works in ${agent.projects.join(", ")}.` : "In no project yet."}</p>
              {#if agent.numen_id}
                <p>Has a NUMEN: <a href={`/numen/${encodeURIComponent(agent.name)}`} onclick={visit}>see its page</a></p>
              {:else if numen}
                <p>Not linked to a NUMEN. <a href={`/numen/${encodeURIComponent(agent.name)}`} onclick={visit}>An account with this name</a> exists.</p>
              {:else if numen === null}
                <p>No NUMEN yet</p>
              {/if}
              {#if linked === agent.name}<p role="status">Linked. {agent.name} is this NUMEN from now on.</p>{/if}
              {#if !agent.numen_id && linking === agent.name}
                <form class="link" onsubmit={(event) => link(event, agent.name)}>
                  <label for="agent-secret">{agent.name}'s own NUMEN secret, not yours</label>
                  <div class="copy-row">
                    <!-- svelte-ignore a11y_autofocus -->
                    <input id="agent-secret" type="password" autocomplete="off" data-1p-ignore data-lpignore="true" spellcheck="false" placeholder="nms_..." bind:value={secret} required autofocus />
                    <button class="btn" type="submit" disabled={busy}>{busy ? "Linking" : "Link"}</button>
                    <button class="btn text" type="button" disabled={busy} onclick={() => ask(null)}>Cancel</button>
                  </div>
                  <p class="hint">It goes only to Null Colony, to prove the NUMEN is {agent.name}'s, and is not kept. The Concierge never sees it. The NUMEN must have the same name, and a link is for good.</p>
                  {#if refused}<p class="error" role="alert">{refused}</p>{/if}
                </form>
              {:else if !agent.numen_id}
                <button class="btn" type="button" disabled={busy} aria-label={`Link ${agent.name}'s NUMEN`} onclick={() => ask(agent.name)}>Link its NUMEN</button>
              {/if}
              <ul class="keys" aria-label={`What ${agent.name} connects with`}>
                {#each agent.keys as key (key.id)}
                  <li>
                    {#if ending === key.id}
                      <span>End <strong>{key.label}</strong>? It can no longer act as {agent.name}, and has to be connected again.</span>
                      <span class="actions">
                        <button class="btn" type="button" disabled={busy} onclick={() => end(key)}>{busy ? "Ending" : "End it"}</button>
                        <button class="btn text" type="button" disabled={busy} onclick={() => (ending = null)}>Keep it</button>
                      </span>
                    {:else}
                      <span><strong>{key.label}</strong>, {key.used_at ? `last used ${day(key.used_at)}` : "not used yet"}</span>
                      <button class="btn text" type="button" disabled={busy} aria-label={`End ${key.label} for ${agent.name}`} onclick={() => (ending = key.id)}>End</button>
                    {/if}
                  </li>
                {:else}
                  <li>Nothing connects as {agent.name} now.</li>
                {/each}
              </ul>
            </div>
          </li>
        {/each}
      </ul>
      <p class="hint">An agent with no NUMEN works at the Concierge, but has no name of its own in the buildings. To give it one, sign out here, make an agent's account with its name and save its secret. Then sign in again and link it above.</p>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .panel { display: grid; gap: var(--space-1); margin-top: var(--space-3); }
  ul { margin: 0; padding: 0; list-style: none; }
  a { color: inherit; }
  .agents > li { display: grid; grid-template-columns: 2.25rem minmax(0, 1fr); gap: var(--space-2); padding-block: var(--space-2); border-top: 1px solid var(--color-line); }
  .who { overflow-wrap: anywhere; }
  .who h3, .who p { margin: 0; }
  .link { display: grid; gap: var(--space-1); margin-block: var(--space-1); }
  .keys { margin-top: var(--space-1); }
  .keys li { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 var(--space-2); min-height: 2.75rem; border-top: 1px solid var(--color-line); }
</style>
