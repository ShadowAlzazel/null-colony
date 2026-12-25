<script>
  // The country outside the walls, out of focus: green hills under a gold sky, or the same hills by night.
  // It is what the glass is set in front of, so it is drawn soft and never carries meaning.
  let { night = false } = $props();
  const id = $props.id();
  const DAY = { sky: ["#fdf3d8", "#f8d999"], far: ["#c9d3a4", "#aebf88"], mid: ["#b3c178", "#8ba75a"], near: ["#9db35c", "#73924a"], tree: "#5f7a42", light: "#fff3c9", house: "#fbe9c4", roof: "#c96a4c" };
  const NIGHT = { sky: ["#1c1512", "#5a2a20"], far: ["#3d3a30", "#2c342b"], mid: ["#2b3a31", "#1f2c26"], near: ["#1d2823", "#121a17"], tree: "#0f1613", light: "#e5a04c", house: "#6b4a30", roof: "#4e150f" };
  let tone = $derived(night ? NIGHT : DAY);
  const TREES = [[120, 470, 130], [164, 492, 100], [410, 540, 150], [1010, 470, 120], [1048, 490, 92], [1290, 540, 170], [1340, 560, 130]];
</script>

<svg class="vista" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">
  <defs>
    {#each ["sky", "far", "mid", "near"] as part (part)}
      <linearGradient id="{id}-{part}" x1="0" y1="0" x2="0.3" y2="1"><stop offset="0" stop-color={tone[part][0]} /><stop offset="1" stop-color={tone[part][1]} /></linearGradient>
    {/each}
    <radialGradient id="{id}-light"><stop offset="0" stop-color={tone.light} /><stop offset="0.45" stop-color={tone.light} stop-opacity="0.35" /><stop offset="1" stop-color={tone.light} stop-opacity="0" /></radialGradient>
  </defs>
  <rect width="1440" height="900" fill="url(#{id}-sky)" />
  <circle cx="1080" cy="250" r="420" fill="url(#{id}-light)" />
  <path d="M0 400C180 300 330 330 520 380 720 430 860 290 1080 300 1240 306 1350 360 1440 330V900H0Z" fill="url(#{id}-far)" />
  <path d="M0 560C220 430 400 470 620 540 840 610 980 460 1200 470 1320 476 1400 520 1440 510V900H0Z" fill="url(#{id}-mid)" />
  <path d="M700 512h74v44h-74zM774 526h46v34h-46z" fill={tone.house} />
  <path d="M692 512 712 494h58l12 18zM772 526l10-13h36l10 13z" fill={tone.roof} />
  {#each TREES as [x, y, h] (x)}
    <path transform="translate({x} {y}) scale({h / 160})" d="M20 0C32 40 38 90 32 160H8C2 90 8 40 20 0Z" fill={tone.tree} />
  {/each}
  <path d="M0 700C260 600 480 640 760 690 1040 740 1240 620 1440 640V900H0Z" fill="url(#{id}-near)" />
  <path d="M0 790C300 700 560 760 800 800M180 720C420 690 640 730 900 790M1040 720C1180 670 1300 660 1440 690M980 780C1140 730 1300 720 1440 750" fill="none" stroke={tone.light} stroke-width="10" opacity={night ? 0.12 : 0.4} />
</svg>

<style>
  .vista {
    position: absolute;
    inset: -4%;
    width: 108%;
    height: 108%;
    filter: blur(7px);
  }
</style>
