<script>
  // The view from the Penthouse: the front page's city, whole and in focus, in the light of the hour you set.
  import City from "../city/City.svelte";
  import { splashOf } from "../register/site.js";
  import { daylight } from "./daylight.svelte.js";

  let { hotels = [], agents = 0 } = $props();

  let buildings = $derived(splashOf(hotels));

  // Past dusk the glass, the ink and the bars take the shared look's own night, until you leave.
  $effect(() => {
    const root = document.documentElement;
    root.classList.add("penthouse");
    root.dataset.theme = daylight.night > 0.5 ? "night" : "day";
    return () => {
      root.classList.remove("penthouse");
      delete root.dataset.theme;
    };
  });
</script>

<div class="outside" style:--night={daylight.night} aria-hidden="true">
  <div class="dark" class:up={daylight.night > 0.5}></div>
  <City view {buildings} {agents} />
</div>

<style>
  .outside {
    position: fixed;
    z-index: -1;
    inset: 0;
    overflow: hidden;
    /* A pale sky turns gold. Past dusk the dark one comes up over it at once, so words never lie on a middle tone. */
    --gold: calc(min(var(--night) * 2, 1) * 100%);
    --late: calc(max(var(--night) * 2 - 1, 0) * 100%);
    background: linear-gradient(
      color-mix(in srgb, #f4d3a4 var(--gold), #fcf8ee),
      color-mix(in srgb, #f0b683 var(--gold), #f3e6cd) 55%,
      color-mix(in srgb, #dd8a60 var(--gold), #e4d3b0)
    );
  }

  .dark {
    position: absolute;
    inset: 0;
    opacity: 0;
    transition: opacity 700ms ease;
    background: linear-gradient(
      color-mix(in srgb, #17110f var(--late), #35212c),
      color-mix(in srgb, #2b1f1d var(--late), #6a3036) 55%,
      color-mix(in srgb, #46302a var(--late), #a9523a)
    );
  }
  .dark.up { opacity: 1; }

  /* Below the talk, the view stays open down to the wall. */
  :global(:root.penthouse main) { min-height: 100vh; padding-bottom: 11rem; }
  @media (max-width: 800px) {
    :global(:root.penthouse .chat .log) { max-height: max(14rem, calc(100dvh - 36rem)); }
  }
  :global(:root.penthouse .colophon) { background: linear-gradient(180deg, #fbf5e8, #f0e5ce); }

  /* The view is in focus here, so what is read stands on thicker glass. */
  :global(:root.penthouse) { --glass-pale: linear-gradient(145deg, rgba(255, 250, 236, 0.86), rgba(251, 240, 214, 0.78)); }
  /* No star behind a letter of the key. */
  :global(:root.penthouse .place code) { padding: 0.05rem 0.4rem; border-radius: 0.4rem; background: var(--glass-pale), var(--color-bg); }
  :global(:root.penthouse[data-theme="night"]) {
    --glass-pale: linear-gradient(145deg, rgba(52, 40, 34, 0.84), rgba(34, 26, 22, 0.8));
    --color-surface: rgba(20, 15, 13, 0.55);
    --color-muted: #d3c4a2;
    --color-line: rgba(214, 192, 160, 0.24);
    --color-seal: var(--rg-tint-light);
  }
  :global(:root[data-theme="night"] .site-bar) {
    background: linear-gradient(180deg, rgba(43, 33, 29, 0.88), rgba(36, 28, 24, 0.74));
    box-shadow: 0 10px 24px -20px rgba(0, 0, 0, 0.8), inset 0 -1px 0 rgba(255, 240, 210, 0.12);
  }
  :global(:root.penthouse[data-theme="night"] .colophon) { background: linear-gradient(180deg, #2b211d, #1d1611); }
  :global(:root[data-theme="night"] .low-wall) { filter: brightness(0.42); }
</style>
