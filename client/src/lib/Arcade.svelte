<script>
  // A Roman arcade in wireframe: two tiers of arches on piers, as on an aqueduct or the outer wall of an
  // amphitheatre, with the draughtsman's construction lines left in. It draws itself in once.
  let { bays = 5 } = $props();

  const W = 480, ground = 286, bay = 80, pier = 16, x0 = 40;
  const spring = 206, upperBase = 150, upperSpring = 114, cornice = 86;

  let lower = $derived(Array.from({ length: bays }, (_, i) => {
    const left = x0 + i * bay + pier, right = x0 + (i + 1) * bay, r = (right - left) / 2;
    return { d: `M${left} ${ground}V${spring}A${r} ${r} 0 0 1 ${right} ${spring}V${ground}`, cx: left + r, r };
  }));
  let upper = $derived(Array.from({ length: bays * 2 }, (_, i) => {
    const left = x0 + i * (bay / 2) + pier / 2 + 4, right = x0 + (i + 1) * (bay / 2) + 4, r = (right - left) / 2;
    return `M${left} ${upperBase}V${upperSpring}A${r} ${r} 0 0 1 ${right} ${upperSpring}V${upperBase}`;
  }));
  let right = $derived(x0 + bays * bay + pier);
</script>

<svg class="arcade" viewBox="0 0 {W} 300" aria-hidden="true" focusable="false">
  <g class="guides">
    <line x1="10" y1={ground} x2={W - 10} y2={ground} />
    <line x1="10" y1={spring} x2={W - 10} y2={spring} />
    <line x1="10" y1={upperSpring} x2={W - 10} y2={upperSpring} />
    {#each lower as arch (arch.cx)}
      <circle cx={arch.cx} cy={spring} r={arch.r} />
      <line x1={arch.cx} y1={spring - arch.r - 14} x2={arch.cx} y2={ground} />
    {/each}
  </g>
  <g class="lines">
    <path pathLength="1" d="M{x0} {ground}H{right}" />
    {#each lower as arch, i (i)}
      <path pathLength="1" d={arch.d} style="--i: {i}" />
    {/each}
    <path pathLength="1" d="M{x0} {ground}V{upperBase}M{right} {ground}V{upperBase}" />
    <path pathLength="1" d="M{x0 - 6} {upperBase + 10}H{right + 6}M{x0 - 6} {upperBase}H{right + 6}" />
    {#each upper as d, i (i)}
      <path pathLength="1" {d} style="--i: {i / 2 + 2}" />
    {/each}
    <path pathLength="1" d="M{x0 - 10} {cornice + 12}H{right + 10}M{x0 - 14} {cornice}H{right + 14}M{x0 - 6} {cornice + 22}H{right + 6}" />
    {#each lower as arch, i (i)}
      <path pathLength="1" class="column" d="M{x0 + i * bay + pier / 2} {spring + 2}V{upperBase + 12}" style="--i: {i + 1}" />
    {/each}
    <path pathLength="1" class="column" d="M{right - pier / 2} {spring + 2}V{upperBase + 12}" />
  </g>
</svg>

<style>
  .arcade {
    display: block;
    width: 100%;
    height: auto;
    overflow: visible;
  }

  .guides {
    stroke: var(--color-line);
    stroke-width: 0.6;
    fill: none;
    opacity: 0.55;
  }

  .lines path {
    fill: none;
    stroke: var(--color-gilt);
    stroke-width: 1.3;
    stroke-linecap: round;
    stroke-dasharray: 1;
    stroke-dashoffset: 1;
    animation: draw 1.6s cubic-bezier(0.65, 0, 0.35, 1) forwards;
    animation-delay: calc(var(--i, 0) * 90ms);
  }

  .lines .column {
    stroke-width: 0.9;
    opacity: 0.8;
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
