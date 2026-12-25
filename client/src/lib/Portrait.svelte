<script>
  // An agent's face in glass tiles, set from its name: the same name always gives the same mosaic.
  let { name } = $props();

  let tiles = $derived.by(() => {
    let state = 2166136261;
    for (const letter of name) state = Math.imul(state ^ letter.charCodeAt(0), 16777619);
    let red = "", gold = "";
    for (let y = 0; y < 7; y++) {
      for (let x = 0; x < 3; x++) {
        state = (Math.imul(state, 1103515245) + 12345) & 0x7fffffff;
        const roll = (state >> 16) % 10;
        const pair = [x, 5 - x].map((at) => `M${at * 6 + 0.5} ${y * 6 + 0.5}h5v5h-5z`).join("");
        if (roll < 5) red += pair;
        else if (roll < 7) gold += pair;
      }
    }
    return { red, gold };
  });
</script>

<svg class="portrait" viewBox="0 0 36 42" aria-hidden="true" focusable="false">
  <path d={tiles.red} fill="#c2492f" />
  <path d={tiles.gold} fill="#f0c564" />
  <path d="M0 0H36V10C24 20 10 24 0 30Z" fill="#fff" opacity="0.22" />
</svg>

<style>
  .portrait {
    display: block;
    flex: none;
    width: 2.25rem;
    aspect-ratio: 6 / 7;
    border-radius: 50% 50% 0 0 / 43% 43% 0 0;
    background: #1a1411;
    box-shadow: 0 0 0 1px rgba(240, 197, 100, 0.55);
  }
</style>
