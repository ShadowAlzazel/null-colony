<script>
  // One building's front, drawn by its kind: a hotel is an insula, an exchange a temple-fronted stoa, an
  // office a sealed tabularium, a guild the same with its door open, a workshop an officina with its forge lit, and any other kind a plain house.
  // It is made of pieces; lampsOnly draws just its lit windows, to lay over it by night. With `raise` it is built, starting `after` seconds from now.
  import { FACADES, facadeOf } from "./facades.js";
  import { piecesOf } from "./masonry.js";

  let { kind = "building", x = 0, y = 0, width = undefined, height = undefined, raise = false, after = 0, lampsOnly = false } = $props();

  const id = $props.id();
  const SECONDS = 3.4;
  const PAINTS = new Set(["wall", "stone", "roof", "dark", "lamp", "bronze"]);
  const paint = (name) => (PAINTS.has(name) ? `url(#${id}-${name})` : name ?? "none");
  let shape = $derived(facadeOf(kind));
  let size = $derived(FACADES[shape]);
  let pieces = $derived(lampsOnly ? piecesOf(shape).filter((piece) => piece.fill === "lamp") : piecesOf(shape));
  // A stone is edged in its own color, or a hairline of sky shows between two of them.
  const edge = (piece) => (piece.joint ? "#a98650" : piece.stroke ?? (piece.stone ? piece.fill : undefined));
</script>

<svg class:raise {x} {y} width={width ?? size.width} height={height ?? size.height} viewBox="0 0 {size.width} {size.height}" aria-hidden="true" focusable="false">
  <defs>
    <linearGradient id="{id}-wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff3d3" /><stop offset="0.55" stop-color="#ecd5a5" /><stop offset="1" stop-color="#d6b378" /></linearGradient>
    <linearGradient id="{id}-stone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fffaea" /><stop offset="1" stop-color="#e6cf9f" /></linearGradient>
    <linearGradient id="{id}-roof" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b9533a" /><stop offset="1" stop-color="#74261c" /></linearGradient>
    <linearGradient id="{id}-dark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2c1a14" /><stop offset="1" stop-color="#6d4430" /></linearGradient>
    <linearGradient id="{id}-lamp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e58a32" /><stop offset="1" stop-color="#ffe19a" /></linearGradient>
    <linearGradient id="{id}-bronze" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5f9c8a" /><stop offset="0.5" stop-color="#2f5a50" /><stop offset="1" stop-color="#1c3c35" /></linearGradient>
  </defs>
  {#each pieces as piece, i (i)}
    <path
      class={piece.how ?? "set"}
      d={piece.d}
      fill={paint(piece.fill)}
      stroke={edge(piece)}
      stroke-width={piece.thick ?? (piece.joint ? 1.2 : 0.6)}
      style:--at={raise ? `${(after + piece.turn * SECONDS).toFixed(2)}s` : undefined}
    />
  {/each}
</svg>

<style>
  svg { overflow: visible; }
</style>
