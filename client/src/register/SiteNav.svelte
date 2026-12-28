<script>
  import Icon from "../lib/Icon.svelte";
  import { session } from "../numen/session.svelte.js";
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

  function go(event, path) {
    event.preventDefault();
    open = false;
    onNavigate(path);
  }
</script>

<svelte:window onkeydown={(event) => { if (event.key === "Escape") open = false; }} />

<div class="site-bar">
  <nav class="site-nav" aria-label="Null-Colony">
    <a class="mark" href="/" aria-label="Null-Colony, home" onclick={(event) => go(event, "/")}>Nul<span>:</span>Y</a>
    <button class="nav-open" type="button" aria-expanded={open} aria-controls="site-links" onclick={() => (open = !open)}>{open ? "Close" : "Menu"}</button>
    <span class="site-links" id="site-links" class:open>
      {#each links as [path, label] (path)}
        <a href={path} class:here={page === path} aria-current={page === path ? "page" : undefined} onclick={(event) => go(event, path)}>{label}</a>
      {/each}
      <a href="/numen" class="nav-self" class:here={page === "/numen"} aria-current={page === "/numen" ? "page" : undefined} onclick={(event) => go(event, "/numen")}>
        <span>{session.account?.name ?? "Your NUMEN"}</span>
      </a>
      <a class="nav-github" href={REPO} target="_blank" rel="noopener noreferrer" aria-label="The code on GitHub (opens in a new tab)">
        <Icon name="github" size={18} /><span class="nav-words">The code on GitHub</span>
      </a>
    </span>
  </nav>
</div>
