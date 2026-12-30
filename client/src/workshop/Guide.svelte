<script>
  // One guide, read like a page of a book: a way back, its date and tags, its title, then the words.
  import { dated, docs, linkFor } from "./docs.js";
  import { render } from "./markdown.js";

  let { page, onNavigate } = $props();

  let doc = $derived(docs.find((item) => item.path === page));
  let html = $derived(doc ? render(doc.text, linkFor) : "");

  function follow(event) {
    const href = event.target.closest?.("a")?.getAttribute("href");
    if (!href?.startsWith("/") || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    onNavigate(href);
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
<div class="guide" onclick={follow}>
  <a class="back" href="/workshop"><span aria-hidden="true">←</span> All guides</a>
  {#if doc}
    <p class="meta">{[dated(doc.date), doc.tags.join(", ")].filter(Boolean).join(" · ")}</p>
    <h1>{doc.title}</h1>
    <article class="words">{@html html}</article>
    <p class="meta source"><a href={doc.source} target="_blank" rel="noopener noreferrer">This guide on GitHub</a></p>
  {:else}
    <h1>No such guide</h1>
    <p class="words">Nothing is written at this address.</p>
  {/if}
</div>

<style>
  .guide { max-width: 44rem; margin-top: var(--space-4); }
  .back { display: inline-flex; gap: 0.5rem; font-style: italic; color: var(--rg-ink-muted); text-decoration: none; }
  .back:hover { color: var(--color-seal); }
  .meta { margin: var(--space-5) 0 0; color: var(--rg-ink-muted); font-size: 0.98rem; }
  h1 { margin: 0.4rem 0 var(--space-4); font: 500 3rem/1.1 var(--font-body); text-wrap: balance; }

  .words { display: grid; gap: 1.1rem; font-size: 1.18rem; line-height: 1.65; }
  .words :global(:is(p, ul, ol, pre, blockquote)) { margin: 0; }
  .words :global(h2) { margin: var(--space-3) 0 0; font: 500 1.75rem/1.2 var(--font-body); }
  .words :global(h3) { margin: var(--space-2) 0 0; font: 600 1.3rem/1.25 var(--font-body); }
  .words :global(a) { color: var(--color-seal); text-underline-offset: 0.18em; }
  .words :global(:is(ul, ol)) { display: grid; gap: 0.4rem; padding-left: 1.4rem; }
  .words :global(li > :is(ul, ol, p)) { margin-top: 0.4rem; }
  .words :global(code) {
    padding: 0.05rem 0.3rem;
    border-radius: 0.25rem;
    background: color-mix(in srgb, var(--rg-ink) 7%, transparent);
    font: 0.82em var(--font-mono);
    overflow-wrap: anywhere;
  }
  .words :global(pre) {
    padding: var(--space-2) var(--space-3);
    overflow-x: auto;
    border-radius: var(--radius-glass);
    background: color-mix(in srgb, var(--rg-ink) 6%, transparent);
    line-height: 1.5;
  }
  .words :global(pre code) { padding: 0; background: none; font-size: 0.8rem; }
  /* The one pane of clear glass on a guide: words quoted from someone, held up to the light. */
  .words :global(blockquote) {
    padding: var(--space-3) var(--space-4);
    border-radius: var(--radius-glass);
    background: var(--slg-clear-bg);
    box-shadow: var(--slg-clear-shadow);
    -webkit-backdrop-filter: var(--slg-clear-blur);
    backdrop-filter: var(--slg-clear-blur);
    font-style: italic;
  }
  .words :global(.table) { overflow-x: auto; }
  .words :global(table) { width: 100%; border-collapse: collapse; font-size: 1rem; line-height: 1.45; }
  .words :global(:is(th, td)) { padding: 0.5rem 0.6rem 0.5rem 0; border-bottom: 1px solid color-mix(in srgb, var(--rg-ink) 14%, transparent); text-align: left; vertical-align: top; }
  .words :global(th) { font-weight: 600; }
  .source { margin-top: var(--space-5); }
  .source a { color: inherit; }

  @media (max-width: 800px) { h1 { font-size: 2.3rem; } }
</style>
