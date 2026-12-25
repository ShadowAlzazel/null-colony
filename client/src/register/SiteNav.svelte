<script>
  import Icon from "../lib/Icon.svelte";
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
</script>

<nav class="site-nav" aria-label="Null-Colony">
  <a class="mark" href="/" onclick={(event) => { event.preventDefault(); onNavigate("/"); }}>Nul<span>:</span>Y</a>
  <span class="site-links">
    {#each links as [path, label] (path)}
      <a
        href={path}
        class:here={page === path}
        aria-current={page === path ? "page" : undefined}
        onclick={(event) => {
          event.preventDefault();
          onNavigate(path);
        }}
      >{label}</a>
    {/each}
    <a class="nav-github" href={REPO} target="_blank" rel="noopener noreferrer" aria-label="The code on GitHub (opens in a new tab)">
      <Icon name="github" size={18} />
      <span class="nav-github-label">GitHub</span>
    </a>
  </span>
</nav>
