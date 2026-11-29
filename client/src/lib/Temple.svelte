<script>
  // A temple front in wireframe: three steps, a row of columns with bases and capitals, the entablature
  // with its triglyphs, and the pediment. Used where a place deserves a facade, never a gravestone.
  let { columns = 6, width = 240 } = $props();

  const H = 150, base = 136, step = 6, top = 62, entab = 18;
  let left = $derived(18), right = $derived(width - 18);
  let shafts = $derived(Array.from({ length: columns }, (_, i) => left + 10 + (i * (right - left - 20)) / (columns - 1)));
  let triglyphs = $derived(Array.from({ length: columns * 2 - 1 }, (_, i) => left + 10 + (i * (right - left - 20)) / (columns * 2 - 2)));
</script>

<svg class="temple" viewBox="0 0 {width} {H}" aria-hidden="true" focusable="false">
  <g class="lines">
    <path pathLength="1" d="M{left - 12} {base + step * 2}H{right + 12}M{left - 8} {base + step}H{right + 8}M{left - 4} {base}H{right + 4}" />
    {#each shafts as x, i (i)}
      <path pathLength="1" style="--i: {i}" d="M{x - 5} {base}h10M{x - 3.5} {base}V{top + 4}M{x + 3.5} {base}V{top + 4}M{x - 6} {top + 4}h12M{x - 5} {top}h10" />
    {/each}
    <path pathLength="1" d="M{left} {top}H{right}M{left} {top - entab / 2}H{right}M{left - 3} {top - entab}H{right + 3}" />
    {#each triglyphs as x, i (i)}
      <path pathLength="1" class="fine" d="M{x} {top - entab / 2}V{top - 2}" style="--i: {i / 2}" />
    {/each}
    <path pathLength="1" d="M{left - 6} {top - entab}L{width / 2} {top - entab - 40}L{right + 6} {top - entab}" />
    <path pathLength="1" class="fine" d="M{left + 14} {top - entab - 4}L{width / 2} {top - entab - 32}L{right - 14} {top - entab - 4}Z" />
  </g>
</svg>

<style>
  .temple {
    display: block;
    width: 100%;
    max-width: 22rem;
    height: auto;
    margin: 0 auto;
    overflow: visible;
  }

  .lines path {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.2;
    stroke-linecap: round;
    stroke-dasharray: 1;
    stroke-dashoffset: 1;
    animation: draw 1.4s cubic-bezier(0.65, 0, 0.35, 1) forwards;
    animation-delay: calc(var(--i, 0) * 70ms);
  }

  .lines .fine {
    stroke-width: 0.8;
    opacity: 0.75;
  }

  @keyframes draw {
    to {
      stroke-dashoffset: 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .lines path {
      animation: none;
      stroke-dashoffset: 0;
    }
  }
</style>
