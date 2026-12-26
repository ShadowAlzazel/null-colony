<script>
  // A face in stained glass, in an arch: the glass its account made, its old tiles, or the one its name gives.
  import { CATCH, HEIGHT, WIDTH, faceFor, paneFill, paneOutline } from "../../../glass/faces.js";

  let { name, face = null, glass = null } = $props();

  let panes = $derived(faceFor({ name, face, glass }).panes);
</script>

<span class="rg-face portrait">
  <svg viewBox="0 0 {WIDTH} {HEIGHT}" aria-hidden="true" focusable="false">
    {#each panes as pane, at (at)}<path d={paneOutline(pane.at)} fill={paneFill(pane)} />{/each}
    <g transform={CATCH}>{#each panes as pane, at (at)}<path class="catch" d={paneOutline(pane.at)} />{/each}</g>
  </svg>
</span>

<style>
  .portrait { width: 2.25rem; }
</style>
