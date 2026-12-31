<script module>
  // What has been built since the page was loaded: coming back to it, the city is already standing.
  const built = new Set();
</script>

<script>
  // The front page's picture: the buildings standing in the colony right now, before an aqueduct and a low
  // sun, each under its own nameplate. One figure on the road for each agent here, up to seven.
  // As a view, behind the Penthouse, it has no nameplates, stands still, and takes its light from --night.
  import { onDestroy } from "svelte";
  import { kindName, kindOf } from "../register/kinds.js";
  import Facade from "./Facade.svelte";
  import { FACADES, facadeOf } from "./facades.js";
  import { parallax } from "../lib/parallax.js";
  import { aqueduct, houses, seeded, times } from "./shapes.js";

  let { buildings = [], agents = 0, view = false, stateOf, onOpen } = $props();

  const W = 1440, H = 720, GROUND = 618;
  // The buildings share this stretch of road, and shrink together when they would not fit.
  const FROM = 628, TO = 1412, MOST = 4, GAP = 12;

  let standing = $derived.by(() => {
    const shown = buildings.slice(0, MOST).map((entry) => ({ entry, kind: kindOf(entry), ...FACADES[facadeOf(kindOf(entry))] }));
    const wide = shown.reduce((sum, item) => sum + item.width, 0), room = TO - FROM - GAP * (shown.length - 1);
    const scale = Math.min(0.94, room / Math.max(wide, 1));
    let x = FROM + (room - wide * scale) / 2;
    return shown.map((item) => {
      const placed = { ...item, x, width: item.width * scale, height: item.height * scale };
      x += placed.width + GAP;
      return placed;
    });
  });

  // The country is built first, then each building in turn; one that opens later is built when it appears.
  const first = !view && !built.has("city");
  const raised = (entry) => !view && !built.has(entry.id);
  onDestroy(() => view || ["city", ...standing.map((item) => item.entry.id)].forEach((id) => built.add(id)));

  const far = houses({ count: 24, from: -20, to: 1420, ground: (x) => 548 - 46 * Math.exp(-(((x - 700) / 420) ** 2)), scale: 0.8, seed: 11 });
  const near = houses({ count: 13, from: -30, to: 530, ground: () => 606, scale: 1.05, seed: 5 });
  const cypresses = [[60, 430, 120], [96, 452, 96], [520, 410, 130], [572, 410, 208], [1408, 440, 176]];
  const walkers = [[560, 668, 1, "ox"], [640, 652, 0.82, "sea"], [706, 642, 0.7, "ink"], [500, 688, 1.08, "sea"], [770, 650, 0.74, "ox"], [612, 690, 1.05, "ink"], [846, 640, 0.66, "sea"]];
  const wall = aqueduct(W, 352, 520);

  const pick = seeded(23);
  const stars = view ? times(150, () => ({ x: pick(-20, W + 20), y: pick(-560, 330), r: pick(0.5, 1.7) })) : [];
</script>

{#snippet town(list, layer, from)}
  {#each list as house, i (i)}
    <g class="{layer} tone-{house.tone}" style:--at="{(from + house.x / 900).toFixed(2)}s">
      <path class="wall rise" d={house.wall} />
      <path class="side rise" d={house.side} />
      <path class="roof set" d={house.roof} />
      <path class="eave set" d={house.eave} />
      <path class="window light" class:lit={house.lit} d={house.windows} />
    </g>
  {/each}
{/snippet}

{#snippet lamps(list, layer)}
  {#each list as house, i (i)}{#if i % 4}<path class="lamp {layer}" d={house.windows} />{/if}{/each}
{/snippet}

<div class="city" class:view class:raise={first} use:parallax={{ from: "top", lean: 60, still: view }}>
  <svg class="layer deep" data-depth="0.42" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="city-sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fcf8ee" /><stop offset="0.6" stop-color="#f3e6cd" /><stop offset="1" stop-color="#e4d3b0" /></linearGradient>
      <radialGradient id="city-glow"><stop offset="0.3" stop-color="#fff4dc" stop-opacity="0.9" /><stop offset="0.65" stop-color="#fbe6c2" stop-opacity="0.4" /><stop offset="1" stop-color="#fbe6c2" stop-opacity="0" /></radialGradient>
      <radialGradient id="city-sun" cx="0.38" cy="0.26" r="0.85"><stop offset="0" stop-color="#c2402f" /><stop offset="0.45" stop-color="#93231d" /><stop offset="1" stop-color="#631310" /></radialGradient>
      <linearGradient id="city-gleam" x1="0" y1="0" x2="0.5" y2="1"><stop offset="0" stop-color="#fff1d6" stop-opacity="0.22" /><stop offset="0.6" stop-color="#fff1d6" stop-opacity="0" /></linearGradient>
      <linearGradient id="city-aqueduct" gradientUnits="userSpaceOnUse" x1="0" y1="352" x2="0" y2="520"><stop offset="0" stop-color="#e9dcbd" /><stop offset="1" stop-color="#c9b48b" /></linearGradient>
      <linearGradient id="city-hill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d3c9a3" /><stop offset="1" stop-color="#a5a37a" /></linearGradient>
      <linearGradient id="city-green" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e0d6b8" /><stop offset="1" stop-color="#d8ccab" /></linearGradient>
      <linearGradient id="city-plain" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#bdb78a" /><stop offset="1" stop-color="#83865c" /></linearGradient>
      <linearGradient id="city-road" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbf3df" /><stop offset="1" stop-color="#e2cfa8" /></linearGradient>
      <linearGradient id="city-near" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8d9169" /><stop offset="0.55" stop-color="#d8ceae" /></linearGradient>
      <linearGradient id="city-leaf" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c8060" /><stop offset="0.5" stop-color="#545a41" /><stop offset="1" stop-color="#363b2a" /></linearGradient>
      <linearGradient id="city-wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fdf6e4" /><stop offset="1" stop-color="#e2cfa8" /></linearGradient>
      <linearGradient id="city-side" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cdb893" /><stop offset="1" stop-color="#a88f68" /></linearGradient>
      <linearGradient id="city-roof" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b4604c" /><stop offset="1" stop-color="#84362a" /></linearGradient>
      <linearGradient id="city-haze" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbf0d8" stop-opacity="0" /><stop offset="0.6" stop-color="#fbf0d8" stop-opacity="0.55" /><stop offset="1" stop-color="#fbf0d8" stop-opacity="0" /></linearGradient>
      {#if view}
        <radialGradient id="city-dusk"><stop offset="0" stop-color="#e0703a" stop-opacity="0.85" /><stop offset="0.45" stop-color="#c2503a" stop-opacity="0.42" /><stop offset="1" stop-color="#8a3a4a" stop-opacity="0" /></radialGradient>
        <radialGradient id="city-moon" cx="0.36" cy="0.3" r="0.85"><stop offset="0" stop-color="#fffaea" /><stop offset="0.6" stop-color="#f3e2b8" /><stop offset="1" stop-color="#cfae74" /></radialGradient>
        <radialGradient id="city-moonlight"><stop offset="0.28" stop-color="#f6e3b4" stop-opacity="0.34" /><stop offset="1" stop-color="#f6e3b4" stop-opacity="0" /></radialGradient>
        <radialGradient id="city-lamp"><stop offset="0" stop-color="#ffc766" stop-opacity="0.75" /><stop offset="0.5" stop-color="#f09a3c" stop-opacity="0.24" /><stop offset="1" stop-color="#f09a3c" stop-opacity="0" /></radialGradient>
      {/if}
    </defs>
    {#if !view}
      <rect width={W} height={H} fill="url(#city-sky)" />
    {:else}
      <g class="stars">{#each stars as star, i (i)}<circle cx={star.x} cy={star.y} r={star.r} />{/each}</g>
      <circle class="dusk" cx="968" cy="470" r="620" fill="url(#city-dusk)" />
      <g class="moon">
        <circle cx="1000" cy="84" r="250" fill="url(#city-moonlight)" />
        <circle cx="1000" cy="84" r="66" fill="url(#city-moon)" />
        <path d="M972 68a12 12 0 1 0 .1 0ZM1016 100a16 16 0 1 0 .1 0ZM1012 44a8 8 0 1 0 .1 0Z" fill="#b9a27c" opacity="0.3" />
      </g>
    {/if}
    <g class="sun">
      <circle cx="968" cy="300" r="430" fill="url(#city-glow)" />
      <circle cx="968" cy="300" r="214" fill="url(#city-sun)" />
      <path d="M790 262A184 184 0 0 1 1120 192 250 250 0 0 0 790 262Z" fill="url(#city-gleam)" />
    </g>
    <g class="dial">
      <circle cx="968" cy="300" r="240" />
      {#each { length: 19 } as _, i (i)}<path d="M968 48v{i % 3 ? -18 : -34}" class:hour={i % 3 === 0} transform="rotate({i * 10 - 90} 968 300)" />{/each}
    </g>
  </svg>
  <svg class="layer deep" data-depth="0.26" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
    <path d="M0 392C140 300 260 330 400 352 520 372 600 420 760 432 960 440 1100 420 1180 372 1290 306 1380 318 1440 300V640H0Z" fill="url(#city-green)" />
    {#each [wall.low, wall.high] as tier, t (t)}
      {#each tier as bay, i (i)}
        <path class="set" d={bay} fill="url(#city-aqueduct)" fill-rule="evenodd" style:--at="{(0.2 + t * 0.7 + i * 0.09).toFixed(2)}s" />
      {/each}
    {/each}
    <path class="run" d="M-20 406H1460V411H-20Z" fill="#fbf3df" style:--at="0.9s" />
    <path class="run" d="M-20 346H1460V354H-20Z" fill="#fbf3df" style:--at="1.5s" />
  </svg>
  <svg class="layer deep" data-depth="0.12" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
    <path d="M0 520C300 508 420 470 720 470 1000 470 1200 500 1440 492V720H0Z" fill="url(#city-hill)" />
    {@render town(far, "far", 0.3)}
    <rect class="haze" y="430" width={W} height="170" fill="url(#city-haze)" />
  </svg>
  {#if view}<svg class="layer deep lit-at-night" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">{@render lamps(far, "far")}</svg>{/if}
  <svg class="layer" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
    {@render town(near, "near", 0.6)}
    <path d="M0 612C240 596 480 610 760 604 1040 598 1240 606 1440 600V720H0Z" fill="url(#city-plain)" />
    <path d="M640 616C900 612 1180 612 1400 616 1200 640 900 640 760 720H250C400 660 560 640 640 616Z" fill="url(#city-road)" />
    {#each cypresses as [x, y, h] (x)}
      <path transform="translate({x} {y}) scale({h / 160})" d="M20 0C32 40 38 90 32 132 30 142 24 143 23 143V160H18V143C12 143 9 140 8 132 2 90 8 40 20 0Z" fill="url(#city-leaf)" />
    {/each}
    {#each standing as item, i (item.entry.id)}
      <path class="shadow" class:raised={raised(item.entry)} d="M{item.x} {GROUND - 2}h{item.width}l-46 20H{item.x - 70}Z" fill="#5a3518" />
      <Facade kind={item.kind} x={item.x} y={GROUND - item.height} width={item.width} height={item.height} raise={raised(item.entry)} after={0.5 + i * 0.7} />
    {/each}
    {#each walkers.slice(0, Math.min(agents, walkers.length)) as [x, y, scale, robe], i (i)}
      <g class="walker {robe}" transform="translate({x} {y}) scale({scale})" style:--at="{(2.4 + i * 0.35).toFixed(2)}s">
        <ellipse cx="4" cy="1" rx="20" ry="4" />
        <path class="robe" d="M-9 0C-12-22-9-38-3-44-5-55 11-58 11-46 17-36 19-18 18 0Z" />
        <path class="fold" d="M6-46C12-44 20-22 18 0H6C10-16 10-34 6-46Z" />
        <path class="staff" d="M24-55V0" /><circle class="staff" cx="24" cy="-60" r="5" />
      </g>
    {/each}
  </svg>
  {#if view}
    <svg class="layer lit-at-night" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
      {@render lamps(near, "near")}
      {#each standing as item (item.entry.id)}
        <ellipse cx={item.x + item.width * 0.42} cy={GROUND} rx={item.width * 0.7} ry="44" fill="url(#city-lamp)" />
        <circle cx={item.x + item.width * 0.42} cy={GROUND - item.height * 0.3} r={item.width * 0.6} fill="url(#city-lamp)" opacity="0.45" />
        <Facade lampsOnly kind={item.kind} x={item.x} y={GROUND - item.height} width={item.width} height={item.height} />
      {/each}
    </svg>
  {/if}
  <svg class="layer front" data-depth="-0.1" viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">
    <path d="M-40 684C120 650 210 662 330 690 520 726 760 700 980 692 1160 686 1300 672 1480 634V900H-40Z" fill="url(#city-near)" />
  </svg>
  {#each view ? [] : standing as item, i (item.entry.id)}
    <div class="plate-at" class:high={i % 2 === 1 && standing.length > 3} style="left: {(100 * (item.x + item.width / 2)) / W}%; top: {(100 * (GROUND - item.height - 6)) / H}%; --slot: {(100 * item.width) / W}cqw">
      <button class="plate" type="button" onclick={() => onOpen(item.entry)}>
        <strong>{item.entry.name}</strong>
        <small>{kindName(item.entry)}, {stateOf(item.entry)}</small>
      </button>
    </div>
  {/each}
</div>

<style>
  .city {
    position: absolute;
    right: 0;
    bottom: -1px;
    width: max(100%, 860px);
    aspect-ratio: 2 / 1;
    container-type: inline-size;
  }

  .layer {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    overflow: visible;
  }

  /* Drawn a little wide, so leaning never shows an edge. */
  .deep {
    scale: 1.05;
    transform-origin: 50% 100%;
    will-change: translate;
  }

  .front {
    will-change: translate;
    pointer-events: none;
  }

  .dial { fill: none; stroke: #b9a27c; stroke-width: 1.5; }
  .hour { stroke-width: 3; }

  .wall { fill: url(#city-wall); }
  .side { fill: url(#city-side); }
  .roof { fill: url(#city-roof); }
  .eave { fill: #4e150f; opacity: 0.4; }
  .window { fill: #54382a; }
  .window.lit { fill: #ffdf9c; }
  .far { opacity: 0.8; }
  .tone-1 .wall { opacity: 0.86; }
  .tone-2 .roof { opacity: 0.86; }

  .walker ellipse { fill: #1d1611; opacity: 0.35; }
  .robe { fill: #a12d24; }
  .sea .robe { fill: #6f7552; }
  .ink .robe { fill: #4a3a30; }
  .fold { fill: #1d1611; opacity: 0.4; }
  .staff { fill: none; stroke: #5b4836; stroke-width: 2.4; }

  .shadow { opacity: 0.4; }

  /* The building of it. The pieces inside a front keep their own time. */
  .raise :is(.rise, .run, .walker) { animation: 700ms cubic-bezier(0.22, 0.61, 0.36, 1) var(--at) backwards; }
  .raise .rise { transform-box: fill-box; transform-origin: 50% 100%; animation-name: rise; }
  .raise .run { transform-box: fill-box; transform-origin: 0 50%; animation-name: run; animation-duration: 1800ms; }
  .raise .walker { animation-name: arrive; }
  .raise .far, .raise .near { --later: 420ms; }
  .shadow.raised { animation: arrive 3s ease 0.6s backwards; }

  @keyframes rise { from { transform: scaleY(0); } }
  @keyframes run { from { transform: scaleX(0); } }
  @keyframes arrive { from { opacity: 0; } }

  @media (prefers-reduced-motion: reduce) {
    .raise :is(.rise, .run, .walker), .shadow.raised { animation: none; }
  }

  /* As a view: --night, 0 to 1, sets the sun, darkens the land, then lights the lamps, the moon and the stars.
     Whoever shows it paints the sky. */
  .view {
    --lights: clamp(0, (var(--night) - 0.45) * 2.5, 1);
    pointer-events: none;
  }
  .view .deep { will-change: auto; }
  .view .sun { transform: translateY(calc(var(--night) * 640px)); }
  .view .dusk { opacity: calc(1 - max(var(--night) - 0.5, 0.5 - var(--night)) * 2.4); }
  .view .stars { fill: #fbeecd; opacity: var(--lights); }
  .view .moon { opacity: var(--lights); transform: translateY(calc((1 - var(--night)) * 360px)); }
  .view .dial { opacity: calc(1 - var(--night) * 0.7); }
  .view .haze { opacity: calc(1 - var(--night)); }
  .view .layer:not(.lit-at-night, :first-child) { filter: brightness(calc(1 - var(--night) * 0.72)) sepia(calc(var(--night) * 0.3)); }
  .view .lit-at-night { opacity: var(--lights); }
  .lamp { fill: #ffcf7a; }
  .lamp.far { opacity: 0.85; }

  .plate-at {
    position: absolute;
    width: max-content;
    transform: translate(-50%, -100%);
  }

  .plate {
    display: grid;
    gap: 0.1rem;
    max-width: max(var(--slot), 11rem);
    min-height: 2.75rem;
    align-content: center;
    padding: 0.45rem 1rem 0.55rem;
    text-align: center;
    color: var(--color-ink);
    border: 0;
    border-radius: var(--rg-round);
    /* More of the clear glass than elsewhere: red arches and a red sun stand right behind these words. */
    background: var(--slg-clear-bg), rgba(255, 248, 230, 0.6);
    -webkit-backdrop-filter: var(--slg-clear-blur);
    backdrop-filter: var(--slg-clear-blur);
    box-shadow: 0 10px 18px -8px rgba(74, 48, 28, 0.36), var(--slg-clear-shadow);
    transition: color 400ms ease;
  }

  @media (prefers-reduced-transparency: reduce) {
    .plate { -webkit-backdrop-filter: none; backdrop-filter: none; background: var(--rg-glass-strong); }
  }

  .plate:hover { color: var(--color-seal); }
  .plate:focus-visible { outline: 2px solid var(--color-seal); outline-offset: 2px; }

  .plate small {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  /* A long name takes a second line rather than being cut. */
  .plate strong {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    overflow: hidden;
    text-wrap: balance;
    font: 600 1rem/1.25 var(--font-display);
  }
  .plate small { font: 500 0.9rem/1.25 var(--font-ui); color: var(--color-muted); }

  @media (max-width: 1080px) {
    .plate { max-width: max(var(--slot), 9.5rem); }
  }

  @media (max-width: 600px) {
    .city { width: 690px; }
    .plate { max-width: 8rem; padding-inline: 0.6rem; }
    .plate-at.high { margin-top: -2.9rem; }
    .plate strong { font-size: 0.8rem; }
    .plate small { display: none; }
  }
</style>
