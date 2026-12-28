// Cuts the city's drawings into pieces, so they can be built the way Rome was: course on course, ground up.
// A piece is { d, fill, y, how }: y is how high it sits, which sets its turn.
import { arch, seeded, times } from "./shapes.js";

const parse = (hex) => [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
const n = (value) => Math.round(value * 10) / 10;

// The color at t (0 to 1) along a row of colors, lightened or darkened a touch by `by`.
function shade(colors, t, by) {
  const along = Math.min(0.999, Math.max(0, t)) * (colors.length - 1), i = Math.floor(along);
  const from = parse(colors[i]), to = parse(colors[i + 1]);
  return `rgb(${from.map((c, k) => Math.round(Math.min(255, (c + (to[k] - c) * (along - i)) * (1 + by)))).join(" ")})`;
}

// Fills four corners (bottom left, bottom right, top right, top left) with stones, each course set half a
// stone over the last. Two corners in one place make a triangle, as in a roof.
export function lay([a, b, c, d], across, up, colors, { rough = 0.03, bond = true, seed = 7 } = {}) {
  const pick = seeded(seed + across * 31 + up);
  const at = (u, v) => [0, 1].map((k) => (a[k] * (1 - u) + b[k] * u) * (1 - v) + (d[k] * (1 - u) + c[k] * u) * v);
  const stones = [];
  for (let row = 0; row < up; row += 1) {
    const cuts = bond && row % 2 ? [0, ...times(across, (i) => (i + 0.5) / across), 1] : times(across + 1, (i) => i / across);
    for (let i = 0; i + 1 < cuts.length; i += 1) {
      const [u, w, v, z] = [cuts[i], cuts[i + 1], row / up, (row + 1) / up];
      const corners = [at(u, v), at(w, v), at(w, z), at(u, z)];
      stones.push({
        d: `M${corners.map(([x, y]) => `${n(x)} ${n(y)}`).join("L")}Z`,
        fill: shade(colors, ((u + w) / 2 + 1 - (v + z) / 2) / 2, pick(-rough, rough)),
        y: (corners[0][1] + corners[1][1]) / 2,
        stone: true,
      });
    }
  }
  return stones;
}

const box = (x, y, w, h) => [[x, y + h], [x + w, y + h], [x + w, y], [x, y]];

const WALL = ["#fff3d3", "#ecd5a5", "#d6b378"], SIDE = ["#d5b581", "#a47d48"], STONE = ["#fffaea", "#e6cf9f"];
const ROOF = ["#b9533a", "#74261c"], ROOF_SHADE = ["#843424", "#5a1a12"];
const LINE = "#a98650", GOLD = "#f0cf83";

// A part that is set whole. y defaults to the height it is drawn at, so an opening waits for its wall.
const part = (d, fill, y, more) => ({ d, fill, y, ...more });
const lamp = (d) => ({ d, fill: "lamp", y: -1000, how: "light" });

// The office's walls, windows and doorframe: an office seals the door, a guild opens it.
function tabularium() {
  const heavy = { rough: 0.035, bond: true };
  return [
    ...lay(box(16, 113, 188, 127), 5, 6, WALL, heavy).map((stone) => ({ ...stone, joint: true })),
    ...lay(box(204, 113, 50, 127), 1, 6, SIDE, heavy).map((stone) => ({ ...stone, joint: true })),
    ...lay(box(16, 40, 188, 62), 6, 4, WALL), ...lay(box(204, 40, 50, 62), 2, 4, SIDE),
    ...times(9, (i) => part(`M${10 + i * 28} 16h20v14h-20Z`, "wall", 29 - i / 10)),
    ...lay(box(6, 30, 258, 10), 8, 1, STONE), ...lay(box(12, 102, 246, 7), 8, 1, STONE),
    part("M6 40H264V45H6Z", LINE, 41), part("M12 109H258V113H12Z", LINE, 112),
    ...times(6, (i) => part(arch(28 + i * 37, 56, 24, 40), "dark", 55)),
    ...times(6, (i) => part(`M${40 + i * 37} 58v38`, null, 54, { stroke: "#b08a3c", thick: 3 })),
    part(arch(92, 132, 86, 108), "stone", 128),
  ];
}

const star = (x, y, r) => `M${times(10, (i) => {
  const angle = (Math.PI * i) / 5 - Math.PI / 2, reach = i % 2 ? r * 0.42 : r;
  return `${n(x + reach * Math.cos(angle))} ${n(y + reach * Math.sin(angle))}`;
}).join("L")}Z`;

const BUILDINGS = {
  hotel() {
    const LIT = new Set(["0-1", "0-3", "1-0", "1-2", "2-1", "2-4"]);
    const rooms = times(15, (i) => [Math.floor(i / 5), i % 5]);
    const room = ([row, column]) => arch(34 + column * 41, 98 + row * 42, 20, 28);
    return [
      ...lay(box(18, 74, 168, 226), 6, 16, WALL),
      ...lay(box(186, 74, 56, 226), 2, 16, SIDE),
      ...lay([[4, 74], [130, 74], [130, 26], [130, 26]], 6, 5, ROOF, { rough: 0.07 }),
      ...lay([[130, 74], [256, 74], [130, 26], [130, 26]], 6, 5, ROOF_SHADE, { rough: 0.07 }),
      part("M4 74 130 26", null, 24, { stroke: "#e08a63", thick: 3 }),
      ...lay(box(10, 74, 240, 9), 8, 1, STONE),
      ...lay(box(14, 222, 232, 8), 8, 1, STONE),
      part("M10 83H250V87H10Z", LINE, 80), part("M14 230H246V234H14Z", LINE, 229),
      ...[131, 173, 215].map((y) => part(`M18 ${y}H242V${y + 3}H18Z`, LINE, y)),
      ...rooms.map((at) => part(room(at), "dark", 97 + at[0] * 42)),
      ...rooms.filter((at) => LIT.has(at.join("-"))).map((at) => lamp(room(at))),
      ...times(4, (i) => part(arch(30 + i * 53, 244, 40, 56), "dark", 243)),
      ...times(3, (i) => lamp(arch(37 + i * 53, 254, 26, 46))),
      part("M24 236h42l-5 14h-32z", "roof", 200), part("M130 236h42l-5 14h-32z", "roof", 200),
    ];
  },
  exchange() {
    return [
      ...lay([[8, 78], [180, 78], [180, 10], [180, 10]], 7, 4, STONE),
      ...lay([[180, 78], [352, 78], [180, 10], [180, 10]], 7, 4, SIDE),
      ...lay([[44, 72], [180, 72], [180, 20], [180, 20]], 5, 4, ["#b9533a", "#94392a"], { rough: 0.07 }).map((tile) => ({ ...tile, y: tile.y - 70 })),
      ...lay([[180, 72], [316, 72], [180, 20], [180, 20]], 5, 4, ["#a04531", "#74261c"], { rough: 0.07 }).map((tile) => ({ ...tile, y: tile.y - 70 })),
      part("M180 39a13 13 0 1 1-.1 0Z", null, -70, { stroke: GOLD, thick: 4 }),
      part("M150 66c-14-4-22-12-24-20", null, -71, { stroke: GOLD, thick: 3 }), part("M210 66c14-4 22-12 24-20", null, -71, { stroke: GOLD, thick: 3 }),
      ...lay(box(12, 78, 336, 8), 9, 1, STONE),
      ...lay(box(18, 86, 324, 16), 9, 1, WALL),
      part("M18 102H342V107H18Z", LINE, 106),
      ...times(13, (i) => part(`M${30 + i * 24} 89h8v10h-8Z`, LINE, 88)),
      part("M26 107H334V214H26Z", "dark", -900, { how: "light" }),
      lamp(arch(158, 136, 44, 78)),
      ...times(8, (i) => i * 41.2).flatMap((x) => [
        ...lay(box(28 + x, 113, 11, 95), 1, 4, STONE), ...lay(box(39 + x, 113, 7, 95), 1, 4, SIDE),
        part(`M${n(24 + x)} 107h26v6h-26z`, "stone", 112), part(`M${n(24 + x)} 208h26v6h-26z`, "stone", 213),
      ]),
      ...lay(box(18, 214, 324, 9), 9, 1, ["#fbeecd", "#f0dcb2"]),
      ...lay(box(10, 223, 340, 9), 8, 1, ["#e6cfa0", "#d5b985"]),
      ...lay(box(2, 232, 356, 9), 9, 1, ["#c4a066", "#ab854d"]),
    ];
  },
  office() {
    const bolts = [113, 125, 145, 157].flatMap((x) => [176, 214, 230].map((y) => `M${x} ${y - 2.6}a2.6 2.6 0 1 1-.1 0Z`)).join("");
    return [
      ...tabularium(),
      part(arch(101, 142, 68, 98), "bronze", -900, { how: "light" }),
      part("M135 142v98", null, -900, { stroke: "#1e3d36", thick: 3, how: "light" }),
      part(bolts, GOLD, -950, { how: "light" }),
      part("M135 180a14 14 0 1 1-.1 0Z", "roof", -1000, { stroke: GOLD, thick: 3 }),
    ];
  },
  // The office's stone with its door open and lit, and a gold star over it.
  guild() {
    return [
      ...tabularium(),
      part(arch(101, 142, 68, 98), "dark", 141),
      lamp(arch(109, 152, 52, 88)),
      part(star(135, 123, 8), GOLD, -1000, { stroke: "#b08a3c", thick: 1 }),
    ];
  },
  workshop() {
    return [
      ...lay(box(206, 20, 26, 60), 2, 5, SIDE), part("M202 14h34v9h-34z", "stone", 14),
      ...lay(box(22, 92, 178, 128), 6, 9, WALL), ...lay(box(200, 92, 58, 128), 2, 9, SIDE),
      ...lay([[6, 96], [274, 96], [232, 44], [60, 44]], 9, 4, ROOF, { rough: 0.07 }),
      ...lay(box(6, 96, 268, 7), 8, 1, STONE),
      part(arch(44, 122, 66, 98), "dark", 121), part(arch(126, 122, 58, 98), "dark", 121),
      lamp(arch(54, 146, 46, 74)),
      part("M136 192h38v7h-12v21h-14v-21h-12z", "#1d1611", -900),
      lamp(arch(218, 130, 22, 34)),
    ];
  },
  building() {
    return [
      ...lay(box(26, 86, 124, 134), 4, 9, WALL), ...lay(box(150, 86, 46, 134), 2, 9, SIDE),
      ...lay([[10, 90], [210, 90], [210, 34], [88, 34]], 7, 4, ROOF, { rough: 0.07 }),
      ...lay(box(10, 88, 200, 7), 6, 1, STONE),
      part(arch(66, 146, 44, 74), "dark", 145), part(arch(164, 116, 18, 28), "dark", 115),
      lamp(arch(38, 116, 18, 28)), lamp(arch(118, 116, 18, 28)),
    ];
  },
};

const made = {};

// A building's pieces in the order they are drawn. `turn`, 0 to 1, is when each one is set.
export function piecesOf(shape) {
  if (made[shape]) return made[shape];
  const pieces = BUILDINGS[shape]();
  const queue = pieces.map((_, i) => i).sort((a, b) => pieces[b].y - pieces[a].y || a - b);
  queue.forEach((i, place) => (pieces[i].turn = n((100 * place) / queue.length) / 100));
  return (made[shape] = pieces);
}
