<script>
  // Make your own stained glass: drag across the arch to lead a line, tap a pane to set its glass.
  import { CATCH, GLASSES, GLASS_NAMES, HEIGHT, MOST_PANES, WIDTH, blankFace, cutFace, faceOf, paintPane, paneFill, paneOutline } from "../../../glass/faces.js";

  let { glass = $bindable(), name } = $props();

  const ARCH = `M0 ${HEIGHT}V${WIDTH / 2}A${WIDTH / 2} ${WIDTH / 2} 0 0 1 ${WIDTH} ${WIDTH / 2}V${HEIGHT}Z`;
  const TAP = 1.2;

  let chosen = $state(0);
  let mirror = $state(true);
  let history = $state([]);
  let line = $state(null);
  let said = $state("");
  let svg;

  function keep(next) {
    history = [...history, glass].slice(-40);
    glass = next;
    said = "";
  }

  function undo() {
    glass = history.at(-1);
    history = history.slice(0, -1);
  }

  function at(event) {
    const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
    return [point.x, point.y];
  }

  // A line drawn to the arch's edge, or past it, runs on to the frame, so it cuts right through.
  function nearEdge([x, y]) {
    const half = WIDTH / 2;
    const inside = y < half ? half - Math.hypot(x - half, y - half) : Math.min(x, WIDTH - x, HEIGHT - y);
    return inside < 3;
  }

  function toFrame(a, b) {
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const past = (from, to) => [to[0] + ((to[0] - from[0]) / length) * 60, to[1] + ((to[1] - from[1]) / length) * 60];
    return [nearEdge(a) ? past(b, a) : a, nearEdge(b) ? past(a, b) : b];
  }

  function paneAt([x, y]) {
    return glass.panes.findIndex(({ at: corners }) => {
      const turns = corners.map((p, i) => {
        const q = corners[(i + 1) % corners.length];
        return (q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0]);
      });
      return turns.every((turn) => turn >= -0.01) || turns.every((turn) => turn <= 0.01);
    });
  }

  function paint(point) {
    let next = glass;
    for (const where of mirror ? [point, [WIDTH - point[0], point[1]]] : [point]) {
      const pane = paneAt(where);
      if (pane >= 0) next = paintPane(next, pane, chosen);
    }
    if (next !== glass) keep(next);
  }

  function cut([a, b]) {
    const next = cutFace(glass, ...toFrame(a, b), { mirror });
    if (next.panes.length > MOST_PANES) said = `That would make more than ${MOST_PANES} panes. Paint or undo instead.`;
    else if (next.panes.length !== glass.panes.length) keep(next);
  }

  function press(event) {
    if (event.button > 0) return;
    svg.setPointerCapture(event.pointerId);
    const start = at(event);
    line = [start, start];
  }

  function drag(event) {
    if (line) line = [line[0], at(event)];
  }

  function lift() {
    if (!line) return;
    const [a, b] = line;
    line = null;
    if (Math.hypot(b[0] - a[0], b[1] - a[1]) < TAP) paint(a);
    else cut([a, b]);
  }

  function centre(corners) {
    const sum = corners.reduce(([x, y], p) => [x + p[0], y + p[1]], [0, 0]);
    return [sum[0] / corners.length, sum[1] / corners.length];
  }

  function key(event, corners) {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    paint(centre(corners));
  }
</script>

<div class="glazier">
  <div class="window">
    <svg
      bind:this={svg}
      viewBox="-1.5 -1.5 {WIDTH + 3} {HEIGHT + 3}"
      role="group"
      aria-label="Your stained glass. Drag across it to lead a line; tap a pane to set its glass."
      onpointerdown={press}
      onpointermove={drag}
      onpointerup={lift}
      onpointercancel={() => (line = null)}
    >
      <defs>
        <clipPath id="arch"><path d={ARCH} /></clipPath>
        <radialGradient id="behind" cx="0.3" cy="0.08" r="1" gradientTransform="translate(0.3 0.08) scale(1.2 0.9) translate(-0.3 -0.08)">
          <stop offset="0" stop-color="#fff3d0" />
          <stop offset="0.42" stop-color="#c9a46a" />
          <stop offset="1" stop-color="#3a2a20" />
        </radialGradient>
        <radialGradient id="glow" cx="0.32" cy="0.06" r="0.62" gradientTransform="translate(0.32 0.06) scale(1 0.6) translate(-0.32 -0.06)">
          <stop offset="0" stop-color="#fff6dc" stop-opacity="0.55" />
          <stop offset="1" stop-color="#fff6dc" stop-opacity="0" />
        </radialGradient>
        <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="0.55">
          <stop offset="0.38" stop-color="#fffcf0" stop-opacity="0" />
          <stop offset="0.47" stop-color="#fffcf0" stop-opacity="0.3" />
          <stop offset="0.56" stop-color="#fffcf0" stop-opacity="0" />
        </linearGradient>
        <linearGradient id="foot" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.85" stop-color="#140a04" stop-opacity="0" />
          <stop offset="1" stop-color="#140a04" stop-opacity="0.3" />
        </linearGradient>
      </defs>
      <g clip-path="url(#arch)">
        <rect x="0" y="0" width={WIDTH} height={HEIGHT} fill="url(#behind)" />
        {#each glass.panes as pane, index (index)}
          <path
            class="pane"
            d={paneOutline(pane.at)}
            fill={paneFill(pane)}
            tabindex="0"
            role="button"
            aria-label={`Pane ${index + 1}: ${GLASS_NAMES[pane.glass]}. Set it to ${GLASS_NAMES[chosen]}.`}
            onkeydown={(event) => key(event, pane.at)}
          />
        {/each}
        <g class="light" transform={CATCH}>{#each glass.panes as pane, index (index)}<path class="catch" d={paneOutline(pane.at)} />{/each}</g>
        <g class="light">
          <rect width={WIDTH} height={HEIGHT} fill="url(#foot)" />
          <rect class="screen" width={WIDTH} height={HEIGHT} fill="url(#glow)" />
          <rect class="screen" width={WIDTH} height={HEIGHT} fill="url(#sheen)" />
        </g>
        {#if line}<line class="drawing" x1={line[0][0]} y1={line[0][1]} x2={line[1][0]} y2={line[1][1]} />{/if}
        {#if line && mirror}<line class="drawing" x1={WIDTH - line[0][0]} y1={line[0][1]} x2={WIDTH - line[1][0]} y2={line[1][1]} />{/if}
      </g>
    </svg>
  </div>

  <div class="tools">
    <fieldset class="glasses">
      <legend>Glass</legend>
      {#each GLASSES as colour, index (index)}
        <button
          type="button"
          class="jewel"
          style:--jewel={colour}
          aria-pressed={chosen === index}
          aria-label={GLASS_NAMES[index]}
          title={GLASS_NAMES[index]}
          onclick={() => (chosen = index)}
        ></button>
      {/each}
    </fieldset>
    <p class="hint">Drag across the arch to lead a line. It cuts every pane it crosses, and stops where it meets another line. Tap a pane to set its glass.</p>
    <div class="actions">
      <button type="button" class="btn" aria-pressed={mirror} onclick={() => (mirror = !mirror)}>{mirror ? "Mirrored" : "Not mirrored"}</button>
      <button type="button" class="btn" disabled={!history.length} onclick={undo}>Undo</button>
      <button type="button" class="btn text" onclick={() => keep(blankFace())}>Start from clear glass</button>
      <button type="button" class="btn text" onclick={() => keep(faceOf(name))}>Start from your name's glass</button>
    </div>
    <p class="panes" role="status">{said || `${glass.panes.length} ${glass.panes.length === 1 ? "pane" : "panes"}`}</p>
  </div>
</div>

<style>
  .glazier { display: grid; grid-template-columns: minmax(0, 17rem) minmax(0, 1fr); gap: var(--space-4); align-items: start; }
  svg { display: block; width: 100%; touch-action: none; user-select: none; cursor: crosshair; filter: drop-shadow(0 0.9rem 1.4rem rgba(74, 48, 28, 0.26)); }
  .pane { fill-opacity: 0.84; stroke: rgba(28, 16, 10, 0.5); stroke-width: 0.5; stroke-linejoin: round; transition: fill var(--slow), filter var(--slow); outline: none; }
  .pane:hover { filter: brightness(1.15); }
  .pane:focus-visible { stroke: #fff3da; stroke-width: 0.9; }
  .light { pointer-events: none; }
  .screen { mix-blend-mode: screen; }
  .catch { fill: none; stroke: rgba(255, 250, 235, 0.4); stroke-width: 0.25; }

  @media (prefers-reduced-transparency: reduce) {
    .pane { fill-opacity: 1; }
  }
  .drawing { stroke: #f4d48a; stroke-width: 0.5; stroke-dasharray: 1.2 0.8; stroke-linecap: round; pointer-events: none; }
  .tools { display: grid; gap: var(--space-2); align-content: start; }
  .glasses { display: flex; flex-wrap: wrap; gap: 0.6rem; margin: 0; padding: 0; border: 0; }
  .glasses legend { margin-bottom: 0.5rem; font: 600 var(--text-sm) var(--font-ui); color: var(--color-muted); }
  .jewel {
    width: 2.75rem;
    height: 2.75rem;
    padding: 0;
    border-radius: 50% 50% var(--rg-round) var(--rg-round) / 46% 46% var(--rg-round) var(--rg-round);
    border: 1px solid rgba(34, 22, 15, 0.55);
    background: var(--rg-frost), var(--jewel);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.5);
    transition: transform var(--slow), box-shadow var(--slow);
  }
  .jewel[aria-pressed="true"] { transform: translateY(-3px); box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.5), 0 0 0 2px var(--rg-ground), 0 0 0 4px var(--color-ink); }
  .btn[aria-pressed="true"] { color: var(--rg-tint); border-color: color-mix(in srgb, var(--rg-tint-deep) 42%, transparent); background: var(--rg-frost), color-mix(in srgb, var(--rg-tint-mid) 13%, var(--rg-pane)); }
  .panes { color: var(--color-muted); font: 500 var(--text-sm) var(--font-ui); }

  @media (max-width: 800px) {
    .glazier { grid-template-columns: minmax(0, 1fr); }
    .window { width: min(100%, 17rem); justify-self: center; }
  }
</style>
