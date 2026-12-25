<script>
  // One building's front, drawn by its kind: a hotel is an insula, an exchange a temple-fronted stoa, an
  // office a sealed tabularium, a workshop an officina with its forge lit, and any other kind a plain house.
  import { FACADES, facadeOf } from "./facades.js";
  import { arch } from "./shapes.js";

  let { kind = "building", x = 0, y = 0, width = undefined, height = undefined } = $props();

  const id = $props.id();
  const paint = (name) => `url(#${id}-${name})`;
  let shape = $derived(facadeOf(kind));
  let size = $derived(FACADES[shape]);

  const range = (n) => Array.from({ length: n }, (_, i) => i);
  // Which of a hotel's rooms have a lamp lit, as row and column.
  const LIT = new Set(["0-1", "0-3", "1-0", "1-2", "2-1", "2-4"]);
  const rooms = range(15).map((i) => ({ row: Math.floor(i / 5), column: i % 5 }));
  const roomPath = (lit) => rooms
    .filter(({ row, column }) => LIT.has(`${row}-${column}`) === lit)
    .map(({ row, column }) => arch(34 + column * 41, 98 + row * 42, 20, 28)).join("");
  const courses = range(6).map((row) =>
    `M16 ${134 + row * 21}H254${range(6).map((i) => `M${16 + (row % 2) * 20 + i * 40} ${113 + row * 21}v21`).join("")}`).join("");
</script>

<svg {x} {y} width={width ?? size.width} height={height ?? size.height} viewBox="0 0 {size.width} {size.height}" aria-hidden="true" focusable="false">
  <defs>
    <linearGradient id="{id}-wall" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff3d3" /><stop offset="0.55" stop-color="#ecd5a5" /><stop offset="1" stop-color="#d6b378" /></linearGradient>
    <linearGradient id="{id}-side" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d5b581" /><stop offset="1" stop-color="#a47d48" /></linearGradient>
    <linearGradient id="{id}-stone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fffaea" /><stop offset="1" stop-color="#e6cf9f" /></linearGradient>
    <linearGradient id="{id}-roof" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#b9533a" /><stop offset="1" stop-color="#74261c" /></linearGradient>
    <linearGradient id="{id}-dark" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2c1a14" /><stop offset="1" stop-color="#6d4430" /></linearGradient>
    <linearGradient id="{id}-lamp" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e58a32" /><stop offset="1" stop-color="#ffe19a" /></linearGradient>
    <linearGradient id="{id}-bronze" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5f9c8a" /><stop offset="0.5" stop-color="#2f5a50" /><stop offset="1" stop-color="#1c3c35" /></linearGradient>
  </defs>

  {#if shape === "hotel"}
    <path d="M4 74 130 26 256 74Z" fill={paint("roof")} />
    <path d="M130 26 256 74H130Z" fill="#4e150f" opacity="0.5" />
    <path d="M4 74 130 26" stroke="#e08a63" stroke-width="3" />
    <path d="M18 74H186V300H18Z" fill={paint("wall")} />
    <path d="M186 74H242V300H186Z" fill={paint("side")} />
    <path d="M10 74H250V83H10ZM14 222H246V230H14Z" fill={paint("stone")} />
    <path d="M10 83H250V87H10ZM14 230H246V234H14ZM18 131H242V134H18ZM18 173H242V176H18ZM18 215H242V218H18Z" fill="#a98650" opacity="0.8" />
    <path d={roomPath(false)} fill={paint("dark")} />
    <path d={roomPath(true)} fill={paint("lamp")} />
    <path d={range(4).map((i) => arch(30 + i * 53, 244, 40, 56)).join("")} fill={paint("dark")} />
    <path d={range(3).map((i) => arch(37 + i * 53, 254, 26, 46)).join("")} fill={paint("lamp")} />
    <path d="M24 236h42l-5 14h-32zM130 236h42l-5 14h-32z" fill={paint("roof")} />
  {:else if shape === "exchange"}
    <path d="M8 78 180 10 352 78Z" fill={paint("stone")} />
    <path d="M44 72 180 20 316 72Z" fill={paint("roof")} />
    <path d="M180 10 352 78H338L180 16Z" fill="#a47d48" />
    <circle cx="180" cy="52" r="13" fill="none" stroke="#f0cf83" stroke-width="4" />
    <path d="M150 66c-14-4-22-12-24-20M210 66c14-4 22-12 24-20" stroke="#f0cf83" stroke-width="3" fill="none" />
    <path d="M12 78H348V86H12Z" fill={paint("stone")} />
    <path d="M18 86H342V102H18Z" fill={paint("wall")} />
    <path d={`M18 102H342V107H18Z${range(13).map((i) => `M${30 + i * 24} 89h8v10h-8Z`).join("")}`} fill="#a98650" />
    <path d="M26 107H334V214H26Z" fill={paint("dark")} />
    <path d={arch(158, 136, 44, 78)} fill={paint("lamp")} />
    {#each range(8) as i (i)}
      <path d="M{28 + i * 41.2} 113h11v95h-11z" fill={paint("stone")} />
      <path d="M{39 + i * 41.2} 113h7v95h-7z" fill={paint("side")} />
      <path d="M{24 + i * 41.2} 107h26v6h-26zM{24 + i * 41.2} 208h26v6h-26z" fill={paint("stone")} />
    {/each}
    <path d="M18 214H342V223H18Z" fill="#f7e8c4" />
    <path d="M10 223H350V232H10Z" fill="#dfc594" />
    <path d="M2 232H358V241H2Z" fill="#b9935a" />
  {:else if shape === "office"}
    <path d="M16 40H204V240H16Z" fill={paint("wall")} />
    <path d="M204 40H254V240H204Z" fill={paint("side")} />
    <path d={range(9).map((i) => `M${10 + i * 28} 16h20v14h-20Z`).join("")} fill={paint("wall")} />
    <path d="M6 30H264V40H6ZM12 102H258V109H12Z" fill={paint("stone")} />
    <path d="M6 40H264V45H6ZM12 109H258V113H12Z" fill="#a98650" />
    <path d={range(6).map((i) => arch(28 + i * 37, 56, 24, 40)).join("")} fill={paint("dark")} />
    <path d={range(6).map((i) => `M${40 + i * 37} 58v38`).join("")} stroke="#b08a3c" stroke-width="3" />
    <path d={courses} stroke="#a98650" stroke-width="2" opacity="0.7" />
    <path d={arch(92, 132, 86, 108)} fill={paint("stone")} />
    <path d={arch(101, 142, 68, 98)} fill={paint("bronze")} />
    <path d="M135 142v98" stroke="#1e3d36" stroke-width="3" />
    {#each [113, 125, 145, 157] as cx (cx)}{#each [176, 214, 230] as cy (cy)}<circle {cx} {cy} r="2.6" fill="#f0cf83" />{/each}{/each}
    <circle cx="135" cy="194" r="14" fill={paint("roof")} stroke="#f0cf83" stroke-width="3" />
  {:else if shape === "workshop"}
    <path d="M206 20h26v60h-26z" fill={paint("side")} />
    <path d="M202 14h34v9h-34z" fill={paint("stone")} />
    <path d="M22 92H200V220H22Z" fill={paint("wall")} />
    <path d="M200 92H258V220H200Z" fill={paint("side")} />
    <path d="M6 96 60 44H232L274 96Z" fill={paint("roof")} />
    <path d="M6 96H274V103H6Z" fill={paint("stone")} />
    <path d={`${arch(44, 122, 66, 98)}${arch(126, 122, 58, 98)}`} fill={paint("dark")} />
    <path d={arch(54, 146, 46, 74)} fill={paint("lamp")} />
    <path d="M136 192h38v7h-12v21h-14v-21h-12z" fill="#1d1611" />
    <path d={arch(218, 130, 22, 34)} fill={paint("lamp")} />
  {:else}
    <path d="M26 86H150V220H26Z" fill={paint("wall")} />
    <path d="M150 86H196V220H150Z" fill={paint("side")} />
    <path d="M10 90 88 34H210V90Z" fill={paint("roof")} />
    <path d="M10 88H210V95H10Z" fill={paint("stone")} />
    <path d={`${arch(66, 146, 44, 74)}${arch(164, 116, 18, 28)}`} fill={paint("dark")} />
    <path d={`${arch(38, 116, 18, 28)}${arch(118, 116, 18, 28)}`} fill={paint("lamp")} />
  {/if}
</svg>
