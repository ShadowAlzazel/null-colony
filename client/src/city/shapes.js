// Shapes shared by the drawings of the city: arches, the aqueduct, and the houses on the hill.

// An opening with a round head, standing on y + h.
export function arch(x, y, w, h) {
  const r = w / 2;
  return `M${x} ${y + h}V${y + r}A${r} ${r} 0 0 1 ${x + w} ${y + r}V${y + h}Z`;
}

const times = (n, make) => Array.from({ length: n }, (_, i) => make(i));

// One wall with its openings cut out (fill-rule: evenodd), so whatever stands behind shows through.
export function aqueduct(width, top, base) {
  const low = times(Math.ceil(width / 74) + 1, (i) => arch(i * 74 - 5, top + 62, 56, base - top - 60));
  const high = times(Math.ceil(width / 24.5) + 1, (i) => arch(i * 24.5 - 9, top + 20, 15, 30));
  return `M-20 ${top}H${width + 20}V${base}H-20Z${low.join("")}${high.join("")}`;
}

// The same houses on every visit: a small seeded generator, never Math.random.
function seeded(seed) {
  let state = seed;
  return (from, to) => {
    state = (state * 1103515245 + 12345) & 0x7fffffff;
    return from + ((state >> 8) / 0x7fffff) * (to - from);
  };
}

export function houses({ count, from, to, ground, scale, seed }) {
  const pick = seeded(seed);
  return times(count, () => {
    const x = pick(from, to);
    const w = pick(44, 78) * scale, h = pick(34, 62) * scale, y = ground(x) + pick(-10, 14);
    const top = y - h, rise = w * 0.2, turn = x + w * 0.64;
    return {
      y,
      tone: Math.floor(pick(0, 3)),
      lit: pick(0, 1) > 0.6,
      wall: `M${x} ${y + 30}V${top}H${turn}V${y + 30}Z`,
      side: `M${turn} ${y + 30}V${top}H${x + w}V${y + 30}Z`,
      roof: `M${x - 4} ${top}L${x + w * 0.32} ${top - rise}H${x + w}L${x + w + 4} ${top}Z`,
      eave: `M${turn} ${top}L${x + w} ${top - rise}L${x + w + 4} ${top}Z`,
      windows: [0.2, 0.58].map((at) => `M${x + w * 0.64 * at} ${top + h * 0.38}h${5 * scale}v${9 * scale}h${-5 * scale}Z`).join(""),
    };
  }).sort((a, b) => a.y - b.y);
}
