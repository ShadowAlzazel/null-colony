<script>
  // A low wall still being built: whole courses below, a few stones of the next one on top. It only decorates.
  import { lay } from "./masonry.js";
  import { seeded } from "./shapes.js";

  let { width = 1600, courses = 3, stone = 42, height = 16, seed = 3 } = $props();

  const LIGHT = ["#fbf2dd", "#ecdab4", "#fbf2dd", "#e6d0a4", "#fbf2dd"];
  let stones = $derived.by(() => {
    const pick = seeded(seed), H = courses * height;
    const all = lay([[0, H], [width, H], [width, 0], [0, 0]], Math.round(width / stone), courses, LIGHT, { rough: 0.035, seed });
    let gap = false;
    // The top course comes in runs, with gaps where the next stones will go.
    return all.filter((piece) => {
      if (piece.y > height) return true;
      if (pick(0, 1) > 0.7) gap = !gap;
      return !gap;
    });
  });
</script>

<svg viewBox="0 0 {width} {courses * height}" preserveAspectRatio="xMidYMax slice" aria-hidden="true" focusable="false">
  {#each stones as piece, i (i)}
    <path d={piece.d} fill={piece.fill} />
  {/each}
</svg>

<style>
  svg { display: block; width: 100%; }
  path { stroke: #c9ae7c; stroke-width: 1; }
</style>
