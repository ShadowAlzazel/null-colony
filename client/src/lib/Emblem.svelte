<script>
  // A place's one picture, in an arch: on its card, at the head of its page, and in its link preview.
  import { emblem, sceneOf, wordsFor } from "../city/emblem.js";

  let { kind = "building", name = "", said = false } = $props();
  const id = $props.id();
</script>

<span class="emblem" class:night={sceneOf(kind) === "concierge"} role={said ? "img" : undefined} aria-label={said ? wordsFor(kind) : undefined} aria-hidden={said ? undefined : "true"}>
  {@html emblem(kind, name, id)}
</span>

<style>
  .emblem {
    position: relative;
    display: block;
    width: 100%;
    height: 100%;
    overflow: hidden;
    border-radius: 50% 50% 0 0 / 34% 34% 0 0;
    background: linear-gradient(180deg, #fcf8ee, #d3c9a3);
  }

  .emblem.night { background: linear-gradient(180deg, #1d1715, #463029); }
  .emblem :global(svg) { display: block; width: 100%; height: 100%; }
  .emblem :global(.light) { animation: breathe 7s ease-in-out infinite alternate; }

  /* The glass over it: one soft gleam and a bright edge. */
  .emblem::after {
    content: "";
    position: absolute;
    inset: 0;
    border-radius: inherit;
    background: linear-gradient(120deg, rgba(255, 253, 246, 0.34) 0%, rgba(255, 253, 246, 0.05) 30%, transparent 31%);
    box-shadow: inset 0 0 0 1px rgba(255, 252, 242, 0.75), inset 0 0 0 2px rgba(74, 56, 40, 0.16);
  }

  @keyframes breathe { to { opacity: 0.72; } }

  @media (prefers-reduced-motion: reduce) {
    .emblem :global(.light) { animation: none; }
  }
</style>
