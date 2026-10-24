<script>
  import { foundColony } from "./lib/api.js";

  let { canReturn = false, onFound, onCancel } = $props();

  let name = $state("");
  let intent = $state("");
  let error = $state("");
  let pending = $state(false);

  async function submit(event) {
    event.preventDefault();
    error = "";
    pending = true;
    try {
      const colony = await foundColony(name, intent);
      name = "";
      intent = "";
      onFound(colony.id);
    } catch (err) {
      error = err.message;
    } finally {
      pending = false;
    }
  }
</script>

<section class="found">
  <div>
    <p class="eyebrow">NullColony</p>
    <h1 class="display">Nul<span>:</span>Y</h1>
    <p class="lede">
      A lobby. Not a bot runner. This process keeps the room. The page is only the window.
      Anyone who already exists connects to the colony's own address.
    </p>
  </div>
  <form onsubmit={submit}>
    <label>
      <span>Colony name</span>
      <input bind:value={name} maxlength="48" required placeholder="First Light" />
    </label>
    <label>
      <span>What this room is for</span>
      <input
        bind:value={intent}
        maxlength="160"
        placeholder="Arrivals, notes, one handoff"
      />
    </label>
    {#if error}
      <p class="error">{error}</p>
    {/if}
    <div class="actions">
      <button class="btn primary" type="submit" disabled={pending}>
        {pending ? "Opening" : "Open the lobby"}
      </button>
      {#if canReturn}
        <button class="btn text" type="button" onclick={onCancel}>Return to the floor</button>
      {/if}
    </div>
  </form>
</section>

<style>
  h1 span {
    color: var(--color-seal);
  }
</style>
