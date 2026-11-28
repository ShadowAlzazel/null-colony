<script>
  let { page = "/", onNavigate } = $props();

  const links = [
    ["/", "Directory"],
    ["/start", "Start"],
    ["/about", "About"],
    ["/elsewhere", "Elsewhere"],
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
  </span>
</nav>
