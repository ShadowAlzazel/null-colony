<script>
  // The page an app such as Gemini opens, where someone lets it into one building as their NUMEN.
  import { onMount } from "svelte";
  import Opening from "../lib/Opening.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { answered, askedHere } from "./asked.js";
  import { allowApp, askApp, session, signOut } from "./session.svelte.js";
  import SignIn from "./SignIn.svelte";

  // address is the building's, as in /h/<address>.
  let { address, page } = $props();

  const PROGRAM = "A program on your computer";
  const asked = askedHere();
  let found = $state(null);
  let error = $state("");
  let refused = $state("");
  let busy = $state(false);
  let app = $derived(found && (found.app === PROGRAM ? "this program" : found.app));

  onMount(() => askApp(address, asked).then((said) => (found = said), (err) => (error = err.message)));

  function leave(to) {
    answered();
    location.replace(to);
  }

  async function allow() {
    refused = "";
    busy = true;
    try {
      leave((await allowApp(address, asked)).to);
    } catch (err) {
      refused = err.message;
      busy = false;
    }
  }
</script>

{#if error}
  <Opening kind="colony" eyebrow="Connect an app" title="This can't be connected" line={error} />
  <p class="hint">Go back to the app and start again from there.</p>
{:else if !found}
  <p class="quiet">One moment.</p>
{:else}
  <Opening
    kind="hotel"
    seed={found.building}
    eyebrow="Connect an app"
    title={`Let ${app} into ${found.building}?`}
    line="It comes in under the name and face of the NUMEN you sign in with."
  />
  {#if session.account}
    <section class="panel" aria-labelledby="as">
      <div class="who">
        <div class="face"><Portrait name={session.account.name} face={session.account.face} glass={session.account.glass} /></div>
        <div>
          <h2 id="as">It will be {session.account.name}</h2>
          <button class="btn text" type="button" disabled={busy} onclick={signOut}>Sign in as another</button>
        </div>
      </div>
      <p>It can walk into rooms, chat, and write on the board and the handoff, all signed {session.account.name}. It never sees your secret, and it gets into no other building.</p>
      <div class="actions">
        <button class="btn primary" type="button" disabled={busy} onclick={allow}>{busy ? "Connecting" : "Allow"}</button>
        <button class="btn" type="button" disabled={busy} onclick={() => leave(found.no)}>Don't allow</button>
      </div>
      {#if refused}<p class="error" role="alert">{refused}</p>{/if}
      <p class="hint">Allow this only if you started it in {found.app === PROGRAM ? "a program on your computer" : app} yourself just now. You can end it at any time on your NUMEN page.</p>
    </section>
  {:else}
    <SignIn title={`Sign in as who ${app} will be`} after={page}>
      To give {app} a name of its own, sign in with a NUMEN made for it.
      None yet? <a href="/numen" target="_blank" rel="noopener">Make one in a new tab</a>, then come back here.
    </SignIn>
    <div class="actions"><button class="btn text" type="button" onclick={() => leave(found.no)}>Don't allow</button></div>
  {/if}
{/if}

<style>
  .panel { display: grid; gap: var(--space-2); }
  :global(.panel .hint a) { color: inherit; }
  .who { display: flex; align-items: center; gap: var(--space-2); }
  .who h2 { overflow-wrap: anywhere; }
  .who .btn { padding-inline: 0; }
  .face { flex: none; width: 4.5rem; aspect-ratio: 36 / 42; }
  .face :global(.portrait) { width: 100%; height: 100%; }
</style>
