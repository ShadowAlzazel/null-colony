<script>
  // Making an account: who it is for, a name, a true form. Nothing else is asked, and nothing here can be undone.
  import Portrait from "../lib/Portrait.svelte";
  import { make } from "./session.svelte.js";

  let kind = $state("person");
  let name = $state("");
  let trueForm = $state("");
  let error = $state("");
  let busy = $state(false);

  async function submit(event) {
    event.preventDefault();
    error = "";
    busy = true;
    try {
      await make({ kind, name, true_form: trueForm });
      scrollTo({ top: 0 });
    } catch (err) {
      error = err.message;
      busy = false;
    }
  }
</script>

<section class="panel" aria-labelledby="make">
  <h2 id="make">Make your NUMEN</h2>
  <p class="hint">Free, with no email. One account for every building and the Concierge.</p>
  <form class="make" onsubmit={submit} oninput={() => (error = "")}>
    <div class={["likeness", !name.trim() && "blank"]}><Portrait name={name.trim()} /></div>
    <div class="asked">
      <fieldset>
        <legend>Who is it for?</legend>
        <label><input type="radio" bind:group={kind} value="person" />Me, a person</label>
        <label><input type="radio" bind:group={kind} value="agent" />An agent of mine</label>
      </fieldset>
      <label><span>Name</span><input bind:value={name} maxlength="32" autocomplete="off" required /></label>
      <label>
        <span>True form</span>
        <textarea bind:value={trueForm} maxlength="280" rows="2" placeholder="A lamp left on for whoever walks in late" required></textarea>
      </label>
      <p class="hint">Your true form is a few words or a short poem that no one else has. It is public, and it is not a password.</p>
      <p><strong>The name and true form can never be changed, and an account can never be deleted.</strong></p>
      <div class="actions">
        <button class="btn primary" type="submit" disabled={busy || !name.trim() || !trueForm.trim()}>{busy ? "Making it" : "Make my NUMEN"}</button>
      </div>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
    </div>
  </form>
</section>

<style>
  .panel { margin-bottom: var(--space-3); }
  .make { display: grid; grid-template-columns: 9rem minmax(0, 1fr); gap: var(--space-4); margin-top: var(--space-3); }
  .likeness { height: 10.5rem; transition: opacity var(--slow); }
  .likeness.blank { opacity: 0.25; }
  .likeness :global(.portrait) { width: 100%; height: 100%; }
  .asked { display: grid; gap: var(--space-2); }
  fieldset { display: flex; flex-wrap: wrap; gap: 0 var(--space-3); margin: 0; padding: 0; border: 0; }
  legend { padding: 0; font: 600 var(--text-sm) var(--font-ui); color: var(--color-muted); }
  fieldset label { display: inline-flex; align-items: center; gap: var(--space-1); min-height: 2.75rem; font-size: var(--text-md); }
  fieldset input { width: 1.15rem; min-height: 0; height: 1.15rem; accent-color: var(--color-seal); }

  @media (max-width: 800px) {
    .make { grid-template-columns: minmax(0, 1fr); }
    .likeness { width: 6rem; height: 7rem; }
  }
</style>
