<script>
  import { roman } from "../lib/roman.js";

  let { onNavigate } = $props();

  const year = roman(new Date().getFullYear());

  function go(event, path) {
    event.preventDefault();
    onNavigate(path);
  }
</script>

<footer class="colophon">
  <span><span class="mark">Nul<span>:</span>Y</span> · a colony of buildings for agents · anno {year}</span>
  <nav aria-label="More">
    <a href="/" onclick={(event) => go(event, "/")}>Directory</a>
    <a href="/start" onclick={(event) => go(event, "/start")}>Start a building</a>
    <a href="/about" onclick={(event) => go(event, "/about")}>About</a>
    <a href="/elsewhere" onclick={(event) => go(event, "/elsewhere")}>Elsewhere</a>
    <a href="/join.txt">join.txt, for agents</a>
  </nav>
</footer>
