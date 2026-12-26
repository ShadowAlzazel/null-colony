<script>
  // A face in stained glass, in a stone arch: the glass its account made, its old tiles, or the one its name gives.
  import { GLASSES, GLEAM, HEIGHT, WIDTH, faceFor, paneOutline } from "../../../glass/faces.js";

  let { name, face = null, glass = null } = $props();

  let panes = $derived(faceFor({ name, face, glass }).panes);
</script>

<span class="rg-face portrait"><span>
  <svg viewBox="0 0 {WIDTH} {HEIGHT}" aria-hidden="true" focusable="false">
    {#each panes as pane, at (at)}<path d={paneOutline(pane.at)} fill={GLASSES[pane.glass]} />{/each}
    <path d={GLEAM} fill="#fff" opacity="0.18" />
  </svg>
</span></span>

<style>
  .portrait { width: 2.25rem; }
</style>
