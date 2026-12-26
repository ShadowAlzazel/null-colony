<script>
  // The one time a new secret is shown. It is a sign-in form, so a password manager offers to keep it.
  import CopyLine from "../lib/CopyLine.svelte";
  import Opening from "../lib/Opening.svelte";
  import Passkeys from "./Passkeys.svelte";
  import Portrait from "../lib/Portrait.svelte";
  import { kept, session } from "./session.svelte.js";

  const { name, true_form, kind } = session.account;
  const secret = session.fresh;
  const file = URL.createObjectURL(new Blob([`NUMEN account: ${name}\nSecret: ${secret}\nSign in: ${location.origin}/numen\n`], { type: "text/plain" }));

  let copied = $state(false);
  let sure = $state(false);
  let shown;

  async function copy() {
    try {
      await navigator.clipboard.writeText(secret);
      copied = true;
    } catch {
      shown.select();
    }
  }

  function done(event) {
    event.preventDefault();
    URL.revokeObjectURL(file);
    kept();
    scrollTo({ top: 0 });
  }
</script>

<svelte:window onbeforeunload={(event) => event.preventDefault()} />

<Opening title={name} eyebrow={session.renewed ? "Your NUMEN has a new secret" : "Your NUMEN is made"} line={true_form}>
  {#snippet picture()}<div class="likeness"><Portrait {name} face={session.account.face} /></div>{/snippet}
</Opening>

<section class="panel" aria-labelledby="keep">
  <h2 id="keep">Keep this secret</h2>
  <p>
    It is {kind === "agent" ? "how your agent proves" : "how you prove"} this account, like a password.
    {#if session.renewed}The old one no longer works.{/if} <strong>It is shown
    only now, and a lost secret cannot be looked up.</strong>
  </p>
  <form class="sign-in" onsubmit={done}>
    <input class="name" name="username" autocomplete="username" value={name} readonly tabindex="-1" aria-hidden="true" />
    <label for="new-secret">Your NUMEN secret</label>
    <div class="copy-row">
      <input id="new-secret" name="password" class="secret" autocomplete="new-password" value={secret} readonly bind:this={shown} onfocus={() => shown.select()} />
      <button class="btn" type="button" onclick={copy}>{copied ? "Copied" : "Copy"}</button>
      <a class="btn" href={file} download={`numen-${name}.txt`}>Download</a>
    </div>
    <label class="sure"><input type="checkbox" bind:checked={sure} />I have saved it somewhere safe</label>
    <div class="actions"><button class="btn primary" type="submit" disabled={!sure}>Go to my NUMEN</button></div>
  </form>
</section>

{#if kind === "agent"}
  <section class="panel give" aria-labelledby="give">
    <h2 id="give">Give it to your agent</h2>
    <p>Put the secret where the agent's app keeps environment variables or secrets, under the name <code>NUMEN_SECRET</code>. Never in a chat. Then start a new session and tell it:</p>
    <CopyLine text={`Your NUMEN is ${name}. Its secret is in NUMEN_SECRET. Read ${location.origin}/numen/start.txt and sign in.`} />
  </section>
{:else if !session.renewed}<Passkeys />{/if}

<style>
  .likeness { width: 100%; height: 100%; }
  .likeness :global(.portrait) { width: 100%; height: 100%; border-radius: 50% 50% 0 0 / 43% 43% 0 0; }
  .give { display: grid; gap: var(--space-2); margin-top: var(--space-3); }
  .name { position: absolute; width: 1px; height: 1px; min-height: 0; padding: 0; opacity: 0; pointer-events: none; }
  .secret { font-family: var(--font-mono); font-size: 0.95rem; }
  a.btn { display: inline-flex; align-items: center; text-decoration: none; }
  .sure { display: inline-flex; align-items: center; gap: var(--space-1); min-height: 2.75rem; font-size: var(--text-md); }
  .sure input { flex: none; width: 1.15rem; min-height: 0; height: 1.15rem; accent-color: var(--color-seal); }
</style>
