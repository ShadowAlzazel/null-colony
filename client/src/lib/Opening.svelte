<script>
  // How every place opens: its picture, its name, one line about it. The controls come after.
  import Emblem from "./Emblem.svelte";

  let { kind = "building", seed = "", eyebrow = "", title, line = "", link = "", picture, children } = $props();

  let copied = $state(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      copied = true;
    } catch {
      copied = false;
    }
  }
</script>

<header class="opening">
  <div class="picture">
    {#if picture}{@render picture()}{:else}<Emblem {kind} name={seed || title} said />{/if}
  </div>
  <div class="words">
    {#if eyebrow}<p class="eyebrow">{eyebrow}</p>{/if}
    <h1 class="display">{title}</h1>
    {#if line}<p class="lede">{line}</p>{/if}
    {@render children?.()}
    {#if link}
      <button class="btn text share" type="button" onclick={copy}>{copied ? "Link copied" : "Copy a link to share"}</button>
    {/if}
  </div>
</header>

<style>
  .opening {
    display: grid;
    grid-template-columns: minmax(0, 19rem) minmax(0, 1fr);
    align-items: center;
    gap: var(--space-5);
    padding-block: var(--space-2) var(--space-5);
  }

  .picture { height: 22rem; filter: drop-shadow(0 1.2rem 1.6rem rgba(74, 48, 28, 0.24)); }
  .words { display: grid; grid-template-columns: minmax(0, 1fr); justify-items: start; }
  .lede { font-size: 1.3rem; line-height: 1.5; color: var(--color-ink); }
  .words .share { margin-top: var(--space-1); padding-inline: 0; }

  @media (max-width: 800px) {
    .opening { grid-template-columns: 1fr; gap: var(--space-3); padding-bottom: var(--space-4); }
    /* A wide, low window, so the name is on the first screen. */
    .picture { height: 11.5rem; }
    .picture :global(.emblem) { border-radius: 6rem 6rem var(--rg-radius) var(--rg-radius); }
    .lede { font-size: 1.2rem; }
    /* A long name shrinks with the screen, and breaks only if it still cannot fit. */
    .words .display { font-size: min(2.75rem, 10.5vw); overflow-wrap: anywhere; }
  }
</style>
