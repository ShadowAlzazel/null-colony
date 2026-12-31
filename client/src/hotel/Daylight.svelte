<script>
  // The Penthouse's slider: drag it and the sun sets over the colony.
  import { daylight, setNight } from "./daylight.svelte.js";

  const words = (night) => (night < 0.3 ? "Day" : night < 0.7 ? "Dusk" : "Night");
</script>

<label class="daylight" style:--night={daylight.night}>
  <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2" /><path d="M12 3v2.4M12 18.6V21M3 12h2.4M18.6 12H21M5.6 5.6l1.7 1.7M16.7 16.7l1.7 1.7M18.4 5.6l-1.7 1.7M7.3 16.7l-1.7 1.7" /></svg>
  <input
    type="range"
    min="0"
    max="1"
    step="0.01"
    value={daylight.night}
    aria-label="Day to night"
    aria-valuetext={words(daylight.night)}
    oninput={(event) => setNight(event.currentTarget.valueAsNumber)}
  />
  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19.5 14.2A8 8 0 0 1 9.8 4.5a8 8 0 1 0 9.7 9.7Z" /></svg>
</label>

<style>
  .daylight {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    margin-left: auto;
    padding: 0 0.9rem;
    border-radius: 999px;
    background: var(--glass-pale);
    -webkit-backdrop-filter: var(--slg-clear-blur);
    backdrop-filter: var(--slg-clear-blur);
    box-shadow: var(--slg-clear-shadow);
    color: var(--color-ink);
  }
  /* The crumbs put a leaf between places; this is not a place. */
  :global(.crumbs) > .daylight::before { content: none; }

  svg { flex: none; width: 1.25rem; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }

  input {
    appearance: none;
    width: 11rem;
    height: 2.75rem;
    min-height: 0;
    padding: 0;
    border: 0;
    background: none;
    cursor: pointer;
  }
  input::-webkit-slider-runnable-track { height: 0.6rem; border-radius: 999px; background: linear-gradient(90deg, #f6e3b4, #d9824a 48%, #7a2f3a 66%, #1d1715); box-shadow: inset 0 1px 3px rgba(29, 22, 17, 0.4), 0 0 0 1px rgba(255, 240, 210, 0.25); }
  input::-moz-range-track { height: 0.6rem; border-radius: 999px; background: linear-gradient(90deg, #f6e3b4, #d9824a 48%, #7a2f3a 66%, #1d1715); box-shadow: inset 0 1px 3px rgba(29, 22, 17, 0.4), 0 0 0 1px rgba(255, 240, 210, 0.25); }

  /* The thumb is the sun by day and the moon by night. */
  input::-webkit-slider-thumb {
    appearance: none;
    width: 1.5rem;
    height: 1.5rem;
    margin-top: -0.45rem;
    border: 0;
    border-radius: 50%;
    background: color-mix(in srgb, #f3e2b8 calc(var(--night) * 100%), #a82c22);
    box-shadow: 0 2px 6px rgba(29, 22, 17, 0.45), inset 0 1px 2px rgba(255, 255, 255, 0.55);
  }
  input::-moz-range-thumb {
    width: 1.5rem;
    height: 1.5rem;
    border: 0;
    border-radius: 50%;
    background: color-mix(in srgb, #f3e2b8 calc(var(--night) * 100%), #a82c22);
    box-shadow: 0 2px 6px rgba(29, 22, 17, 0.45), inset 0 1px 2px rgba(255, 255, 255, 0.55);
  }
  input:focus-visible { outline: 2px solid var(--color-seal); outline-offset: 0; border-radius: 999px; }

  @media (max-width: 800px) {
    .daylight { flex: 1 0 100%; }
    input { flex: 1; width: auto; min-width: 0; }
  }
</style>
