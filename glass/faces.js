// A face is stained glass in an arch: panes of coloured glass between lead lines, on a 36 by 42 grid.
// A face someone made is { panes: [{ at: [[x, y], ...], glass }] }; with none made, one is set from the name.

export const GLASSES = ["#b5342a", "#2f5fa8", "#2e7d5b", "#c98a1c", "#6d47a0", "#2f8186", "#efdeb2", "#2a1d33"];
export const GLASS_NAMES = ["ruby", "sapphire", "emerald", "amber", "violet", "teal", "pale", "night"];
export const MOST_PANES = 160;
export const PALE = 6;
export const NIGHT = 7;
export const WIDTH = 36;
export const HEIGHT = 42;

const round = (n) => Math.round(n * 10) / 10;

function random(name) {
  let state = 2166136261;
  for (const letter of name) state = Math.imul(state ^ letter.charCodeAt(0), 16777619);
  return () => {
    state = (Math.imul(state, 1103515245) + 12345) & 0x7fffffff;
    return (state >> 8) / 0x800000;
  };
}

// Which side of the line from a to b a point lies on: above zero is the left.
const side = (a, b, p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);

function area(points) {
  let sum = 0;
  points.forEach((p, i) => { const q = points[(i + 1) % points.length]; sum += p[0] * q[1] - q[0] * p[1]; });
  return Math.abs(sum) / 2;
}

// A convex pane cut by the whole line through a and b: the two panes, or the one if the line misses it.
export function splitPane(points, a, b) {
  const left = [], right = [];
  points.forEach((p, i) => {
    const q = points[(i + 1) % points.length];
    const sp = side(a, b, p), sq = side(a, b, q);
    if (sp >= 0) left.push(p);
    if (sp <= 0) right.push(p);
    if ((sp > 0 && sq < 0) || (sp < 0 && sq > 0)) {
      const t = sp / (sp - sq);
      const cross = [round(p[0] + t * (q[0] - p[0])), round(p[1] + t * (q[1] - p[1]))];
      left.push(cross);
      right.push(cross);
    }
  });
  return area(left) > 0.5 && area(right) > 0.5 ? [left, right] : [points];
}

// A line someone draws cuts only the panes it crosses from edge to edge, so lines meet as drawn.
function crosses(points, a, b, reach) {
  const length = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  const along = (p) => ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / length;
  const [one, two] = splitPane(points, a, b);
  if (!two) return false;
  const cut = one.filter((p) => two.some((q) => q[0] === p[0] && q[1] === p[1]));
  return cut.every((p) => along(p) >= -reach && along(p) <= length + reach);
}

export function cutFace(face, a, b, { mirror = false, reach = 1.5 } = {}) {
  const lines = mirror ? [[a, b], [[WIDTH - a[0], a[1]], [WIDTH - b[0], b[1]]]] : [[a, b]];
  let panes = face.panes;
  for (const [from, to] of lines) {
    panes = panes.flatMap((pane) => {
      if (!crosses(pane.at, from, to, reach)) return [pane];
      return splitPane(pane.at, from, to).map((at) => ({ at, glass: pane.glass }));
    });
  }
  return { panes };
}

export function paintPane(face, index, glass) {
  return { panes: face.panes.map((pane, i) => (i === index ? { ...pane, glass } : pane)) };
}

export const blankFace = () => ({ panes: [{ at: [[0, 0], [WIDTH, 0], [WIDTH, HEIGHT], [0, HEIGHT]], glass: PALE }] });

// Two panes touch when they share an edge, which is two of their corners.
const touching = (one, two) => one.filter((p) => two.some((q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.2)).length >= 2;

// A face from a name: a mullion down the middle, a transom, three or four clean cuts on a 3 unit grid, mirrored.
export function faceOf(name) {
  const next = random(name);
  const half = WIDTH / 2;
  const of = (list) => list[Math.floor(next() * list.length)];
  const main = Math.floor(next() * 6);
  const second = (main + 1 + Math.floor(next() * 5)) % 6;
  const family = [
    () => { const y = of([9, 12, 33, 36]); return [[0, y], [half, y]]; },
    () => { const x = of([6, 9, 12]); return [[x, 0], [x, HEIGHT]]; },
    () => [[0, of([6, 12, 18])], [half, of([21, 27, 33])]],
    () => [[of([0, 6]), 0], [half, of([12, 15, 18])]],
    () => [[0, of([30, 36, 42])], [half, of([27, 33])]],
  ];
  let panes = [[[0, 0], [half, 0], [half, HEIGHT], [0, HEIGHT]]];
  const cuts = [[[0, of([21, 24, 27])], [half, of([21, 24, 27])]]];
  for (let n = 3 + Math.floor(next() * 2); n > 0; n--) cuts.push(of(family)());
  for (const [a, b] of cuts) panes = panes.flatMap((pane) => splitPane(pane, a, b));
  const left = [];
  for (const at of panes) {
    const taken = left.filter((pane) => touching(pane.at, at)).map((pane) => pane.glass);
    const free = [main, second, PALE].filter((glass) => !taken.includes(glass));
    left.push({ at, glass: free.length ? of(free) : main });
  }
  const right = left.map((pane) => ({ at: pane.at.map(([x, y]) => [round(WIDTH - x), y]).reverse(), glass: pane.glass }));
  return { panes: [...left, ...right] };
}

// Real glass is never even: each pane is a little lighter or darker by where it sits, the same every time.
export function paneFill(pane) {
  const [x, y] = pane.at.reduce(([sx, sy], [px, py]) => [sx + px / pane.at.length, sy + py / pane.at.length], [0, 0]);
  const shift = ((Math.round(x * 7 + y * 13) % 9) - 4) * 0.035;
  const channels = GLASSES[pane.glass].slice(1).match(/../g).map((hex) => parseInt(hex, 16));
  const moved = channels.map((c) => Math.round(shift > 0 ? c + (255 - c) * shift : c * (1 + shift)));
  return `#${moved.map((c) => c.toString(16).padStart(2, "0")).join("")}`;
}

export const paneOutline = (points) => `M${points.map(([x, y]) => `${x} ${y}`).join("L")}Z`;

// The first faces were 21 square tiles, 7 rows of 3, mirrored: 0 dark, 1 red, 2 pale. Each becomes two square panes.
const TILE_GLASS = { 0: NIGHT, 1: 0, 2: PALE };

export function fromTiles(tiles) {
  const panes = [];
  [...tiles].forEach((tile, at) => {
    const y = Math.floor(at / 3) * 6;
    for (const column of [at % 3, 5 - (at % 3)]) {
      const x = column * 6;
      panes.push({ at: [[x, y], [x + 6, y], [x + 6, y + 6], [x, y + 6]], glass: TILE_GLASS[tile] });
    }
  });
  return { panes };
}

// The face to draw for an account: the glass it made, else its old tiles, else the one its name gives.
export function faceFor({ name = "", glass = null, face = null }) {
  if (glass?.panes?.length) return glass;
  if (face) return fromTiles(face);
  return faceOf(name);
}

// Where each pane catches the light: its outline again, a hair down and right (path.catch in roman-glass.css).
export const CATCH = "translate(0.4 0.4)";

// The face as SVG markup, for a page with no framework: inside .rg-face. Only numbers and the palette.
export function faceSvg(face) {
  const panes = face.panes.map((pane) => `<path d="${paneOutline(pane.at)}" fill="${paneFill(pane)}"/>`).join("");
  const catches = face.panes.map((pane) => `<path class="catch" d="${paneOutline(pane.at)}"/>`).join("");
  return `<svg viewBox="0 0 ${WIDTH} ${HEIGHT}" aria-hidden="true" focusable="false">${panes}<g transform="${CATCH}">${catches}</g></svg>`;
}
