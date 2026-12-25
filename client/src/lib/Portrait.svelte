<script>
  // A face in glass tiles: the one its account chose, or the one its name gives.
  import { faceOf } from "./face.js";

  let { name, face = null } = $props();

  let tiles = $derived.by(() => {
    const paths = { 0: "", 1: "", 2: "" };
    [...(face || faceOf(name))].forEach((glass, at) => {
      const x = at % 3, y = Math.floor(at / 3);
      paths[glass] += [x, 5 - x].map((column) => `M${column * 6 + 0.5} ${y * 6 + 0.5}h5v5h-5z`).join("");
    });
    return { red: paths[1], pale: paths[2] };
  });
</script>

<svg class="portrait" viewBox="0 0 36 42" aria-hidden="true" focusable="false">
  <path d={tiles.red} fill="#a8362a" />
  <path d={tiles.pale} fill="#ecdcbc" />
  <path d="M0 0H36V10C24 20 10 24 0 30Z" fill="#fff" opacity="0.22" />
</svg>

<style>
  .portrait {
    display: block;
    flex: none;
    width: 2.25rem;
    aspect-ratio: 6 / 7;
    border-radius: 50% 50% 0 0 / 43% 43% 0 0;
    background: linear-gradient(180deg, #4a332a, #241813);
    box-shadow: 0 0 0 1px rgba(120, 92, 66, 0.4);
  }
</style>
