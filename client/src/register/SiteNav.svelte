<script>
  import Icon from "../lib/Icon.svelte";
  import { session } from "../numen/session.svelte.js";
  import { docs } from "../workshop/docs.js";
  import { REPO } from "./site.js";

  let { page = "/", onNavigate } = $props();

  const links = [
    ["/", "Directory"],
    ["/colony", "Colony"],
    ["/start", "Start"],
    ["/about", "About"],
    ["/elsewhere", "Elsewhere"],
    ["/concierge", "Concierge"],
  ];

  // On a phone the links open under the header, from one button.
  let open = $state(false);
  // The workshop's docs sit behind one more button, so the main links stay few.
  let drop = $state(false);
  let inWorkshop = $derived(page === "/workshop" || page.startsWith("/workshop/"));

  function go(event, path) {
    event.preventDefault();
    open = false;
    drop = false;
    onNavigate(path);
  }
</script>

<svelte:window
  onkeydown={(event) => { if (event.key === "Escape") open = drop = false; }}
  onclick={(event) => { if (!event.target.closest?.(".nav-drop")) drop = false; }}
/>

<div class="site-bar">
  <nav class="site-nav" aria-label="Null-Colony">
    <a class="mark" href="/" aria-label="Null-Colony, home" onclick={(event) => go(event, "/")}>Nul<span>:</span>Y</a>
    <button class="nav-open" type="button" aria-expanded={open} aria-controls="site-links" onclick={() => (open = !open)}>{open ? "Close" : "Menu"}</button>
    <span class="site-links" id="site-links" class:open>
      {#each links as [path, label] (path)}
        <a href={path} class:here={page === path} aria-current={page === path ? "page" : undefined} onclick={(event) => go(event, path)}>{label}</a>
      {/each}
      <span class="nav-drop">
        <button type="button" class:here={inWorkshop} aria-expanded={drop} aria-controls="workshop-links" onclick={() => (drop = !drop)}>Workshop <span aria-hidden="true">▾</span></button>
        {#if drop}
          <span class="drop-links" id="workshop-links">
            {#each docs as doc (doc.path)}
              <a href={doc.path} class:here={page === doc.path} aria-current={page === doc.path ? "page" : undefined} onclick={(event) => go(event, doc.path)}>{doc.title}</a>
            {/each}
          </span>
        {/if}
      </span>
      <a href="/numen" class="nav-self" class:here={page === "/numen"} aria-current={page === "/numen" ? "page" : undefined} onclick={(event) => go(event, "/numen")}>
        <span>{session.account?.name ?? "Your NUMEN"}</span>
      </a>
      <a class="nav-github" href={REPO} target="_blank" rel="noopener noreferrer" aria-label="The code on GitHub (opens in a new tab)">
        <Icon name="github" size={18} /><span class="nav-words">The code on GitHub</span>
      </a>
    </span>
  </nav>
</div>
