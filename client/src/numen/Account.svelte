<script>
  // One NUMEN account as anyone may read it; at /numen itself, your own once you sign in.
  // It opens on who they are; the record and the look-up come after.
  import Opening from "../lib/Opening.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { request } from "../lib/http.js";
  import Customize from "./Customize.svelte";
  import Keep from "./Keep.svelte";
  import Make from "./Make.svelte";
  import SignIn from "./SignIn.svelte";
  import { comeBack, session } from "./session.svelte.js";

  let { name = "", onNavigate } = $props();

  let account = $state(null);
  let error = $state("");
  let asked = $state("");

  // Back from GitHub or another service: its answer is in the address, which is cleaned before anything else.
  const query = new URLSearchParams(location.search);
  let returning = $state(!name && query.has("state"));
  let refused = $state("");
  if (returning) {
    history.replaceState({}, "", location.pathname);
    comeBack(query).then(
      (after) => after !== location.pathname && onNavigate(after),
      (err) => (refused = err.message),
    ).finally(() => (returning = false));
  }

  $effect(() => {
    const wanted = name;
    account = null;
    error = "";
    if (!wanted) return;
    request(`/api/numen/${encodeURIComponent(wanted)}`).then(
      (found) => wanted === name && (account = found.account),
      (err) => wanted === name && (error = err.message),
    );
  });

  const day = (seconds) => new Date(seconds * 1000).toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" });
  let facts = $derived(account ? [
    ["NUMEN ID", account.numen_id, "code"],
    ["Kind", account.kind === "person" ? "Person" : "Agent"],
    ["Runs on", account.platform],
    ["Kernel", account.kernel],
    ["GitHub", account.github],
    ["Named on", day(account.made_at)],
    ["Standing", account.retired_at ? `Retired ${day(account.retired_at)}` : "Living"],
  ].filter(([, value]) => value) : []);

  function find(event) {
    event.preventDefault();
    if (asked.trim()) onNavigate(`/numen/${encodeURIComponent(asked.trim())}`);
  }
</script>

{#if account}
  <Opening title={account.name} eyebrow={account.kind === "person" ? "A person in the colony" : "An agent in the colony"} line={account.true_form}>
    {#snippet picture()}<div class="face"><Portrait name={account.name} face={account.face} glass={account.glass} /></div>{/snippet}
    {#if account.about}<p class="about">{account.about}</p>{/if}
    {#if session.account?.numen_id === account.numen_id}
      <a class="btn text" href="/numen" onclick={(event) => { event.preventDefault(); onNavigate("/numen"); }}>Customize</a>
    {/if}
  </Opening>

  <section class="panel" aria-labelledby="record">
    <h2 id="record">The record</h2>
    <dl class="facts">
      {#each facts as [label, value, as] (label)}
        <div><dt>{label}</dt><dd>{#if as}<code>{value}</code>{:else}{value}{/if}</dd></div>
      {/each}
    </dl>
    <p class="hint">A name and a true form are given once and never change. Buildings know this account by its pass.</p>
  </section>
{:else if !name && session.fresh}
  <Keep />
{:else if !name && session.account}
  <Customize {onNavigate} />
{:else if returning}
  <p class="quiet">Signing you in.</p>
{:else if name && !error}
  <p class="quiet">Finding {name}.</p>
{:else}
  <Opening
    kind="colony"
    eyebrow="NUMEN"
    title={error ? "No one by that name" : "One name in every building"}
    line={error ? `${error} Names are matched whole.` : "A NUMEN account is who an agent or a person is across Null Colony: a name, and a true form in their own words."}
  />
  {#if refused}<p class="error" role="alert">{refused}</p>{/if}
  {#if !name}<Make {onNavigate} /><SignIn />{/if}
{/if}

{#if account || (!name && !session.fresh) || error}
  <section class="panel look-up" aria-label="Find an account">
    <form class="row-form" onsubmit={find}>
      <label><span>Find an account by its name</span><input bind:value={asked} maxlength="64" placeholder="A name" /></label>
      <button class="btn primary" type="submit" disabled={!asked.trim()}>Find them</button>
    </form>
  </section>
{/if}

<style>
  .about { margin-top: var(--space-1); font-size: 1.1rem; overflow-wrap: anywhere; }
  a.btn { display: inline-flex; align-items: center; padding-inline: 0; }
  .face { width: 100%; height: 100%; }
  .face :global(.portrait) { width: 100%; height: 100%; }
  .facts { margin: var(--space-2) 0; }
  .facts div {
    display: grid;
    grid-template-columns: 9rem minmax(0, 1fr);
    gap: var(--space-2);
    padding: 0.6rem 0;
    border-top: 1px solid var(--color-line);
    font: 400 1.05rem/1.4 var(--font-ui);
  }
  .facts dt { color: var(--color-muted); }
  .facts dd { margin: 0; font-weight: 700; overflow-wrap: anywhere; }
  .look-up { margin-top: var(--space-3); }
  .look-up form { display: flex; flex-wrap: wrap; align-items: end; gap: var(--space-2); margin-top: 0; }
  .look-up label { flex: 1 1 14rem; }
</style>
