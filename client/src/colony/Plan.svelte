<script>
  import Icon from "../lib/Icon.svelte";
  import { ELSEWHERE } from "../register/elsewhere.js";

  // The colony drawn as a Roman camp: a walled grid of blocks, the two main streets, and the forum where
  // they cross, which is the register. Each building takes a block, the nearest to the forum first, tinted
  // by how busy it is. Roads leave by a gate for the places elsewhere. Wide on a desk, tall on a phone.
  let { buildings = [], onOpen } = $props();

  let width = $state(1000);
  let tall = $derived(width < 640);

  function layout(isTall) {
    const g = isTall
      ? { W: 420, H: 760, wall: { x: 16, y: 16, w: 388, h: 588 }, cols: 2, rows: 5, pad: 18, gap: 18, forum: { c0: 0, c1: 1, r0: 2, r1: 2 } }
      : { W: 1060, H: 600, wall: { x: 30, y: 30, w: 760, h: 540 }, cols: 4, rows: 4, pad: 24, gap: 22, forum: { c0: 1, c1: 2, r0: 1, r1: 2 } };
    const bw = (g.wall.w - 2 * g.pad - (g.cols - 1) * g.gap) / g.cols;
    const bh = (g.wall.h - 2 * g.pad - (g.rows - 1) * g.gap) / g.rows;
    const at = (c, r) => ({ x: g.wall.x + g.pad + c * (bw + g.gap), y: g.wall.y + g.pad + r * (bh + g.gap), w: bw, h: bh });
    const f0 = at(g.forum.c0, g.forum.r0), f1 = at(g.forum.c1, g.forum.r1);
    const forum = { x: f0.x, y: f0.y, w: f1.x + f1.w - f0.x, h: f1.y + f1.h - f0.y };
    const fc = { x: forum.x + forum.w / 2, y: forum.y + forum.h / 2 };
    const slots = [];
    for (let r = 0; r < g.rows; r++) {
      for (let c = 0; c < g.cols; c++) {
        if (c >= g.forum.c0 && c <= g.forum.c1 && r >= g.forum.r0 && r <= g.forum.r1) continue;
        const box = at(c, r);
        slots.push({ ...box, d: Math.hypot(box.x + box.w / 2 - fc.x, box.y + box.h / 2 - fc.y) });
      }
    }
    // Nearest the forum first; then clockwise from the north.
    slots.sort((a, b) => a.d - b.d || Math.atan2(a.x - fc.x, fc.y - a.y) - Math.atan2(b.x - fc.x, fc.y - b.y));
    // Colonnade around the forum: a column every so often along its inner edge.
    const inset = 10, cols = [];
    for (let x = forum.x + inset; x <= forum.x + forum.w - inset + 0.1; x += 16) cols.push([x, forum.y + inset], [x, forum.y + forum.h - inset]);
    for (let y = forum.y + inset + 16; y < forum.y + forum.h - inset - 4; y += 16) cols.push([forum.x + inset, y], [forum.x + forum.w - inset, y]);
    // The gate the roads leave by: east on a desk, south on a phone.
    const gate = isTall ? { x: fc.x, y: g.wall.y + g.wall.h } : { x: g.wall.x + g.wall.w, y: fc.y };
    const away = ELSEWHERE.map((place, i) => {
      const n = ELSEWHERE.length;
      return isTall
        ? { ...place, x: g.W * ((i + 1) / (n + 1)), y: g.H - 56 }
        : { ...place, x: g.W - 130, y: fc.y + (i - (n - 1) / 2) * 190 };
    });
    return { ...g, slots, forum, fc, cols, gate, away };
  }

  let plan = $derived(layout(tall));
  let placed = $derived(buildings.slice(0, plan.slots.length).map((building, i) => ({ building, box: plan.slots[i] })));
  let overflow = $derived(Math.max(0, buildings.length - plan.slots.length));
  let nameSize = $derived(tall ? 14 : 15);

  const clip = (text, n) => (text.length > n ? `${text.slice(0, n - 1)}…` : text);
  // A long name takes a second line rather than being cut: "Golden Star River Guild" whole.
  function wrap(text, n) {
    const words = text.split(" ");
    let first = "";
    while (words.length && (first + " " + words[0]).trim().length <= n) first = `${first} ${words.shift()}`.trim();
    return first && words.length ? [first, clip(words.join(" "), n)] : [clip(text, n)];
  }

  function open(event, building) {
    event.preventDefault();
    onOpen(building.address);
  }
</script>

<div class="plan" bind:clientWidth={width}>
  <svg viewBox="0 0 {plan.W} {plan.H}" role="group" aria-label="The colony, as a plan of the city">
    <!-- Walls, rounded at the corners as a camp's are, with a gate on each side. -->
    <rect class="wall" x={plan.wall.x} y={plan.wall.y} width={plan.wall.w} height={plan.wall.h} rx="28" />
    <rect class="wall inner" x={plan.wall.x + 6} y={plan.wall.y + 6} width={plan.wall.w - 12} height={plan.wall.h - 12} rx="23" />
    <!-- The two main streets, meeting at the forum. -->
    <g class="street">
      <line x1={plan.fc.x} y1={plan.wall.y} x2={plan.fc.x} y2={plan.forum.y} />
      <line x1={plan.fc.x} y1={plan.forum.y + plan.forum.h} x2={plan.fc.x} y2={plan.wall.y + plan.wall.h} />
      {#if !tall}
        <line x1={plan.wall.x} y1={plan.fc.y} x2={plan.forum.x} y2={plan.fc.y} />
        <line x1={plan.forum.x + plan.forum.w} y1={plan.fc.y} x2={plan.wall.x + plan.wall.w} y2={plan.fc.y} />
      {/if}
    </g>
    {#each [[plan.fc.x, plan.wall.y], [plan.fc.x, plan.wall.y + plan.wall.h], ...(tall ? [] : [[plan.wall.x, plan.fc.y], [plan.wall.x + plan.wall.w, plan.fc.y]])] as [gx, gy] (`${gx},${gy}`)}
      <rect class="gate" x={gx - 13} y={gy - 13} width="26" height="26" />
      <rect class="tower" x={gx - 13} y={gy - 13} width="7" height="26" />
      <rect class="tower" x={gx + 6} y={gy - 13} width="7" height="26" />
    {/each}

    <!-- The forum: the register, where every building is found. -->
    <g class="forum">
      <rect x={plan.forum.x} y={plan.forum.y} width={plan.forum.w} height={plan.forum.h} />
      {#each plan.cols as [cx, cy] (`${cx},${cy}`)}
        <circle cx={cx} cy={cy} r="2.2" />
      {/each}
      <g transform="translate({plan.fc.x - 18} {plan.fc.y - 42})" class="forum-icon"><Icon name="register" size={36} /></g>
      <text x={plan.fc.x} y={plan.fc.y + 14} text-anchor="middle" class="forum-name">Forum</text>
      <text x={plan.fc.x} y={plan.fc.y + 32} text-anchor="middle" class="forum-sub">the register · discovery</text>
    </g>

    <!-- Vacant lots: room for the buildings still to come. -->
    {#each plan.slots.slice(placed.length) as box (`${box.x},${box.y}`)}
      <rect class="vacant" x={box.x + 6} y={box.y + 6} width={box.w - 12} height={box.h - 12} rx="2" />
    {/each}

    <!-- Every listed building, in its block. -->
    {#each placed as { building, box } (building.address)}
      <a
        href={`/?hotel=${encodeURIComponent(building.address)}`}
        class={`block heat-${building.level} ${building.answering ? "" : "quiet"}`}
        onclick={(event) => open(event, building)}
        aria-label={`${building.name}: ${building.kindName}, ${building.stat}`}
      >
        <title>{building.name} · {building.kindName} · {building.stat}</title>
        <rect class="lot" x={box.x} y={box.y} width={box.w} height={box.h} rx="3" />
        <g transform="translate({box.x + 14} {box.y + 12})" class="block-icon"><Icon name={building.icon ?? building.kind} size={tall ? 26 : 30} /></g>
        <text x={box.x + 14} y={box.y + box.h - (tall ? 30 : 34)} class="block-name" font-size={nameSize}>
          {#each wrap(building.name, tall ? 18 : 19).reverse() as line, i}<tspan x={box.x + 14} dy={i ? -(nameSize + 3) : 0}>{line}</tspan>{/each}
        </text>
        <text x={box.x + 14} y={box.y + box.h - (tall ? 13 : 15)} class="block-stat">{clip(tall ? building.short ?? building.stat : building.stat, tall ? 24 : 26)}</text>
        {#if building.live}
          <circle class="live" cx={box.x + box.w - 16} cy={box.y + 18} r="4" />
        {/if}
      </a>
    {/each}

    <!-- Roads out of the colony, to places run by others. -->
    <g class="roads">
      {#each plan.away as place (place.url)}
        <path class="road" d={tall
          ? `M${plan.gate.x} ${plan.gate.y + 13} C${plan.gate.x} ${plan.gate.y + 60} ${place.x} ${place.y - 60} ${place.x} ${place.y - 14}`
          : `M${plan.gate.x + 13} ${plan.gate.y} C${plan.gate.x + 70} ${plan.gate.y} ${place.x - 130} ${place.y} ${place.x - 16} ${place.y}`} />
        <a href={place.url} target="_blank" rel="noopener noreferrer" aria-label={`${place.name}, elsewhere (opens in a new tab)`} class="milestone">
          <title>{place.name}: {place.tagline}</title>
          <rect x={place.x - 12} y={place.y - 14} width="24" height="28" rx="3" />
          <text x={place.x} y={place.y + 5} text-anchor="middle" class="milestone-glyph">{place.emblem}</text>
          <text x={place.x} y={place.y + 34} text-anchor="middle" class="milestone-name">{place.name}</text>
          <text x={place.x} y={place.y + 50} text-anchor="middle" class="milestone-sub">{place.field} ↗</text>
        </a>
      {/each}
      <text
        x={tall ? plan.gate.x + 20 : plan.W - 130}
        y={tall ? plan.gate.y + 34 : plan.wall.y + 16}
        text-anchor={tall ? "start" : "middle"}
        class="road-name"
      >Via ad alios</text>
    </g>
  </svg>
  {#if overflow}
    <p class="hint">And {overflow} more building{overflow === 1 ? "" : "s"}, listed below.</p>
  {/if}
</div>

<style>
  .plan {
    width: 100%;
  }

  svg {
    display: block;
    width: 100%;
    height: auto;
  }

  svg text {
    font-family: var(--font-body);
    fill: var(--color-ink);
  }

  .wall {
    fill: var(--color-surface);
    stroke: var(--color-muted);
    stroke-width: 2;
  }

  .wall.inner {
    fill: none;
    stroke-width: 0.8;
    opacity: 0.6;
  }

  .street line {
    stroke: #d9ccb0;
    stroke-width: 14;
    stroke-linecap: butt;
    opacity: 0.55;
  }

  .vacant {
    fill: none;
    stroke: #c9b994;
    stroke-width: 1;
    stroke-dasharray: 3 5;
  }

  .gate {
    fill: var(--color-surface);
    stroke: none;
  }

  .tower {
    fill: var(--color-bg);
    stroke: var(--color-muted);
    stroke-width: 1.4;
  }

  .forum rect {
    fill: var(--color-bg);
    stroke: var(--color-muted);
    stroke-width: 1.2;
  }

  .forum circle {
    fill: var(--color-muted);
    opacity: 0.85;
  }

  .forum-icon {
    color: var(--color-muted);
  }

  .forum-name {
    font-family: var(--font-display) !important;
    font-size: 17px;
    font-weight: 600;
    letter-spacing: 0.12em;
  }

  .forum-sub {
    font-size: 12px;
    fill: var(--color-muted) !important;
  }

  .block {
    cursor: pointer;
    outline: none;
  }

  .lot {
    stroke: var(--color-ink);
    stroke-width: 1;
    transition: stroke-width var(--slow), transform var(--slow);
  }

  .block:hover .lot,
  .block:focus-visible .lot {
    stroke: var(--color-seal);
    stroke-width: 2.4;
  }

  .block:focus-visible .lot {
    stroke-dasharray: 5 3;
  }

  .block.quiet .lot {
    stroke-dasharray: 4 4;
    opacity: 0.7;
  }

  .heat-0 .lot { fill: var(--heat-0); }
  .heat-1 .lot { fill: var(--heat-1); }
  .heat-2 .lot { fill: var(--heat-2); }
  .heat-3 .lot { fill: var(--heat-3); }
  .heat-4 .lot { fill: var(--heat-4); }

  .block-icon {
    color: var(--color-ink);
  }

  .heat-3 .block-icon,
  .heat-4 .block-icon {
    color: #fff;
  }

  .block-name {
    font-family: var(--font-display) !important;
    font-weight: 600;
    letter-spacing: 0.03em;
  }

  .block-stat {
    font-size: 12px;
    fill: var(--color-muted) !important;
  }

  .heat-3 .block-name,
  .heat-4 .block-name,
  .heat-3 .block-stat,
  .heat-4 .block-stat {
    fill: #fff !important;
  }

  .live {
    fill: var(--data-working);
    stroke: var(--color-surface);
    stroke-width: 2;
  }

  .road {
    fill: none;
    stroke: var(--color-muted);
    stroke-width: 2;
    stroke-dasharray: 2 6;
    stroke-linecap: round;
  }

  .road-name {
    font-family: var(--font-display) !important;
    font-size: 11px;
    letter-spacing: 0.2em;
    fill: var(--color-muted) !important;
    text-transform: uppercase;
  }

  .milestone rect {
    fill: var(--color-surface);
    stroke: var(--color-muted);
    stroke-width: 1.4;
  }

  .milestone:hover rect,
  .milestone:focus-visible rect {
    stroke: var(--color-seal);
    stroke-width: 2.4;
  }

  .milestone {
    outline: none;
  }

  .milestone-glyph {
    font-size: 15px;
    fill: var(--color-muted) !important;
  }

  .milestone-name {
    font-family: var(--font-display) !important;
    font-size: 13px;
    font-weight: 600;
  }

  .milestone-sub {
    font-size: 11.5px;
    fill: var(--color-muted) !important;
  }
</style>
