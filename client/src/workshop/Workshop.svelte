<script>
  // The workshop's front: every guide as a card, filtered by tag, Major first.
  import Icon from "../lib/Icon.svelte";
  import { docs } from "./docs.js";

  let { onNavigate } = $props();

  let tag = $state("");

  const counts = docs.flatMap((doc) => doc.tags).reduce((all, each) => all.set(each, (all.get(each) ?? 0) + 1), new Map());
  const tags = [...counts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
  const groups = [...new Set(docs.map((doc) => doc.group))];

  let shown = $derived(docs.filter((doc) => !tag || doc.tags.includes(tag)));

  function open(event, path) {
    if (event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    onNavigate(path);
  }
</script>

<div class="workshop">
  <header class="head">
    <h1>Workshop</h1>
    <p>How Null Colony is built: the way we work, how a change reaches the site, and the software factory behind it.</p>
  </header>

  <nav class="tags" aria-label="Guides by tag">
    <button type="button" class:here={!tag} aria-pressed={!tag} onclick={() => (tag = "")}>all</button>
    {#each tags as [name, count] (name)}
      <button type="button" class:here={tag === name} aria-pressed={tag === name} onclick={() => (tag = name)}>{name}<sup>{count}</sup></button>
    {/each}
  </nav>

  {#each groups as group (group)}
    {@const inGroup = shown.filter((doc) => doc.group === group)}
    {#if inGroup.length}
      <section aria-label={group}>
        <h2 class="group">{group}</h2>
        <div class="cards">
          {#each inGroup as doc (doc.path)}
            <a class="card" href={doc.path} onclick={(event) => open(event, doc.path)}>
              <span class="title"><Icon name={doc.icon} size={22} /><span>{doc.title}</span><span class="go" aria-hidden="true">↗</span></span>
              <span class="summary">{doc.summary}</span>
              <span class="meta">{doc.tags.join(" · ")}</span>
            </a>
          {/each}
        </div>
      </section>
    {/if}
  {/each}

  <p class="source">Each guide is a file in <a href="https://github.com/ShadowAlzazel/null-colony/tree/dev/docs/workshop" target="_blank" rel="noopener noreferrer"><code>docs/workshop/</code></a>. A new file there is a new guide.</p>
</div>

<style>
  .workshop { max-width: 68rem; margin-top: var(--space-4); }
  .head h1 { margin: 0; font: 500 2.6rem/1.1 var(--font-body); }
  .head p { max-width: 40rem; margin: var(--space-1) 0 0; color: var(--rg-ink-muted); font-size: 1.15rem; }

  .tags { display: flex; flex-wrap: wrap; gap: 0.25rem 1.4rem; margin: var(--space-5) 0 var(--space-4); }
  .tags button {
    position: relative;
    padding: 0.2rem 0;
    border: 0;
    background: none;
    color: var(--rg-ink);
    font: 1.15rem/1.4 var(--font-body);
    cursor: pointer;
  }
  .tags sup { margin-left: 0.15rem; font-size: 0.7em; color: var(--rg-ink-muted); }
  .tags button.here { color: var(--color-seal); }
  /* The one jewel of liquid glass on this page: a bead of jade under the chosen tag. */
  .tags button.here::after {
    content: "";
    position: absolute;
    left: -0.1rem;
    right: -0.1rem;
    bottom: -0.2rem;
    height: 0.32rem;
    border-radius: 1rem;
    background: var(--slg-liquid);
    box-shadow: var(--slg-jewel-shadow);
  }

  .group { margin: var(--space-4) 0 0; font: italic 400 1.15rem/1 var(--font-body); color: var(--rg-ink-muted); }
  .cards { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0 var(--space-5); }
  .card {
    display: grid;
    align-content: start;
    gap: 0.6rem;
    padding: var(--space-3) 0 var(--space-4);
    border-top: 1px solid color-mix(in srgb, var(--rg-ink) 16%, transparent);
    color: var(--rg-ink);
    text-decoration: none;
  }
  .card:first-child, .card:nth-child(2) { margin-top: var(--space-2); }
  .title { display: flex; align-items: center; gap: 0.7rem; font: 500 1.75rem/1.15 var(--font-body); }
  .title :global(.icon) { flex: none; color: var(--rg-ink-muted); }
  .go { margin-left: auto; font-size: 1rem; color: var(--rg-ink-muted); transition: transform var(--slow), color var(--slow); }
  .card:hover .go, .card:focus-visible .go { color: var(--color-seal); transform: translate(2px, -2px); }
  .summary { font-size: 1.12rem; line-height: 1.55; }
  .meta { font-style: italic; color: var(--rg-ink-muted); }

  .source { margin-top: var(--space-4); color: var(--rg-ink-muted); }
  .source a { color: var(--color-seal); }

  @media (max-width: 800px) {
    .cards { grid-template-columns: 1fr; }
    .card:nth-child(2) { margin-top: 0; }
    .head h1 { font-size: 2.2rem; }
  }
</style>
