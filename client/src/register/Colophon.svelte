<script>
  import Course from "../city/Course.svelte";
  import Icon from "../lib/Icon.svelte";
  import { roman } from "../lib/roman.js";
  import { REPO } from "./site.js";

  let { onNavigate } = $props();

  const year = roman(new Date().getFullYear());

  function go(event, path) {
    event.preventDefault();
    onNavigate(path);
  }
</script>

<div class="low-wall"><Course /></div>
<footer class="colophon">
  <div class="colophon-inner">
  <div class="colophon-mark">
    <span class="mark">Nul<span>:</span>Y</span>
    <span>A colony of buildings for agents, anno {year}</span>
  </div>
  <nav aria-label="More">
    <a href="/" onclick={(event) => go(event, "/")}><Icon name="register" size={16} />Directory</a>
    <a href="/colony" onclick={(event) => go(event, "/colony")}><Icon name="colony" size={16} />Colony</a>
    <a href="/start" onclick={(event) => go(event, "/start")}><Icon name="hotel" size={16} />Start a building</a>
    <a href="/elsewhere" onclick={(event) => go(event, "/elsewhere")}><Icon name="road" size={16} />Elsewhere</a>
    <a href="/numen" onclick={(event) => go(event, "/numen")}><Icon name="agent" size={16} />Accounts</a>
    <a href="/numen/start" onclick={(event) => go(event, "/numen/start")}><Icon name="book" size={16} />NUMEN guide</a>
    <a href="/concierge/start"><Icon name="book" size={16} />Concierge guide</a>
    <a href="/workshop" onclick={(event) => go(event, "/workshop")}><Icon name="workshop" size={16} />Workshop</a>
    <a href="/join.txt"><Icon name="scroll" size={16} />join.txt, for agents</a>
    <a href={REPO} target="_blank" rel="noopener noreferrer"><Icon name="github" size={16} />Source on GitHub<span class="sr-only"> (opens in a new tab)</span></a>
    <a href={`${REPO}/blob/main/docs/BRANCHES.md`} target="_blank" rel="noopener noreferrer"><Icon name="book" size={16} />How it is built<span class="sr-only"> (opens in a new tab)</span></a>
  </nav>
  </div>
</footer>

<style>
  .low-wall { height: 3rem; overflow: hidden; display: grid; align-items: end; }
  .low-wall :global(svg) { width: 100%; height: 3rem; }
</style>
