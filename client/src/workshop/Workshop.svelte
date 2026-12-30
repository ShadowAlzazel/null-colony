<script>
  import Opening from "../lib/Opening.svelte";
  import { docs, linkFor } from "./docs.js";
  import { render } from "./markdown.js";

  let { page, onNavigate } = $props();

  let doc = $derived(docs.find((item) => item.path === page));
  let html = $derived(doc ? render(doc.text, linkFor) : "");

  function follow(event) {
    const link = event.target.closest?.("a");
    const href = link?.getAttribute("href");
    if (!href?.startsWith("/") || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    onNavigate(href);
  }
</script>

{#if doc}
  <nav class="crumbs" aria-label="The workshop docs">
    {#each docs as item (item.path)}
      {#if item === doc}
        <span class="here" aria-current="page">{item.title}</span>
      {:else}
        <button type="button" onclick={() => onNavigate(item.path)}>{item.title}</button>
      {/if}
    {/each}
  </nav>
  <Opening kind="workshop" seed={doc.title} eyebrow="Workshop" title={doc.title} />
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <article class="prose doc" onclick={follow}>{@html html}</article>
  <p class="hint source"><a href={doc.source} target="_blank" rel="noopener noreferrer">This page on GitHub</a></p>
{:else}
  <header class="mast">
    <div>
      <p class="eyebrow">Workshop</p>
      <h1 class="display">No such page</h1>
      <p class="lede">Nothing is written at this address. Try <a href="/workshop" onclick={follow}>the workshop</a>.</p>
    </div>
  </header>
{/if}

<style>
  .doc :global(:is(h2, h3)) { margin-top: var(--space-2); }
  .doc :global(:is(ul, ol)) { display: grid; gap: var(--space-1); margin: 0; padding-left: 1.3rem; }
  .doc :global(blockquote) {
    margin: 0;
    padding: var(--space-2) var(--space-3);
    border-left: 3px solid var(--rg-tint-mid);
    border-radius: var(--radius-glass);
    background: var(--glass-pale);
    font-style: italic;
  }
  .doc :global(.table) { overflow-x: auto; }
  .doc :global(table) { width: 100%; border-collapse: collapse; font-size: var(--text-sm); }
  .doc :global(:is(th, td)) { padding: 0.45rem 0.6rem; border-bottom: 1px solid var(--color-line); text-align: left; vertical-align: top; }
  .doc :global(th) { font-family: var(--font-display); }
  .source { max-width: 44rem; margin-top: var(--space-3); }
</style>
