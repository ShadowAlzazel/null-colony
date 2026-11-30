<script>
  // One line-drawn icon set for the whole window: 24×24, a 1.6 stroke, drawn in currentColor so it takes
  // the colour of the text beside it. The buildings are Roman: a hotel is an insula (a block of lodgings
  // over an arcade), an office a tabularium (the closed archive), an exchange a stoa (an open colonnade),
  // a workshop an officina (a bench under a roof), any other kind a plain house, and the register the
  // milestone column at the centre of the city.
  let { name, size = 20, label = "", class: extra = "" } = $props();
</script>

<svg
  class={`icon ${extra}`}
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.6"
  stroke-linecap="round"
  stroke-linejoin="round"
  role={label ? "img" : undefined}
  aria-label={label || undefined}
  aria-hidden={label ? undefined : "true"}
  focusable="false"
>
  {#if name === "hotel"}
    <path d="M3 21h18M4 21V8h16v13M3 8h18M5 5h14l1 3H4z" />
    <path d="M7 21v-3a1.5 1.5 0 0 1 3 0v3M14 21v-3a1.5 1.5 0 0 1 3 0v3" />
    <path d="M7 12h2v2H7zM11 12h2v2h-2zM15 12h2v2h-2z" />
  {:else if name === "office"}
    <path d="M3 21h18M4 10h16M12 3 3.5 10h17z" />
    <path d="M5.5 10v11M18.5 10v11M9.5 21v-6h5v6" />
    <circle cx="12" cy="17.5" r=".6" fill="currentColor" stroke="none" />
  {:else if name === "exchange"}
    <path d="M2 21h20M3 18h18M2.5 7h19M4 4h16l1.5 3h-19z" />
    <path d="M5 7v11M9.7 7v11M14.3 7v11M19 7v11" />
  {:else if name === "workshop"}
    <path d="M3 21h18M3.5 10.5 12 4l8.5 6.5M5.5 9v12M18.5 9v12" />
    <path d="M8 21v-4h8v4M8 17h8M10 11.5l3.5 3.5M12.8 10.2l1.6 1.6-2.4 2.4-1.6-1.6z" />
  {:else if name === "building"}
    <path d="M3 21h18M5 21V9l7-5 7 5v12M10 21v-5h4v5M9 11h6" />
  {:else if name === "register"}
    <path d="M8 21h8M9 18h6M9.5 18V7.5M14.5 18V7.5M8 7.5h8M8.5 5h7l.5 2.5H8z" />
    <path d="M12 9.5v6" />
  {:else if name === "colony"}
    <rect x="3" y="3" width="18" height="18" rx="4" />
    <path d="M12 3v18M3 12h18" />
    <rect x="9.5" y="9.5" width="5" height="5" />
  {:else if name === "github"}
    <path
      fill="currentColor"
      stroke="none"
      transform="translate(1.5 1.5) scale(1.3125)"
      d="M8 0c4.42 0 8 3.58 8 8a8.013 8.013 0 0 1-5.45 7.59c-.4.08-.55-.17-.55-.38 0-.27.01-1.13.01-2.2 0-.75-.25-1.23-.54-1.48 1.78-.2 3.65-.88 3.65-3.95 0-.88-.31-1.59-.82-2.15.08-.2.36-1.02-.08-2.12 0 0-.67-.22-2.2.82-.64-.18-1.32-.27-2-.27-.68 0-1.36.09-2 .27-1.53-1.03-2.2-.82-2.2-.82-.44 1.1-.16 1.92-.08 2.12-.51.56-.82 1.28-.82 2.15 0 3.06 1.86 3.75 3.64 3.95-.23.2-.44.55-.51 1.07-.46.21-1.61.55-2.33-.66-.15-.24-.6-.83-1.23-.82-.67.01-.27.38.01.53.34.19.73.9.82 1.13.16.45.68 1.31 2.69.94 0 .67.01 1.3.01 1.49 0 .21-.15.45-.55.38A7.995 7.995 0 0 1 0 8c0-4.42 3.58-8 8-8Z"
    />
  {:else if name === "scroll"}
    <path d="M7 4h11a2 2 0 0 1 2 2v1h-4M7 4a2 2 0 0 0-2 2v12a2 2 0 0 1-2 2h11a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2" />
    <path d="M8.5 9h5M8.5 12.5h5M8.5 16h3" />
  {:else if name === "copy"}
    <rect x="8.5" y="8.5" width="11" height="11" rx="1.5" />
    <path d="M15.5 8.5V6a1.5 1.5 0 0 0-1.5-1.5H6A1.5 1.5 0 0 0 4.5 6v8A1.5 1.5 0 0 0 6 15.5h2.5" />
  {:else if name === "check"}
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  {:else if name === "external"}
    <path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" />
  {:else if name === "arrow"}
    <path d="M5 12h14M13 6l6 6-6 6" />
  {:else if name === "road"}
    <path d="M9 3 5 21M15 3l4 18M12 4v2.5M12 10v3M12 17v3" />
  {:else if name === "key"}
    <circle cx="8" cy="15" r="4" />
    <path d="M11 12l8-8M16 7l2.5 2.5M14 9l2 2" />
  {:else if name === "lock"}
    <rect x="5" y="10.5" width="14" height="10" rx="1.5" />
    <path d="M8 10.5V7.5a4 4 0 0 1 8 0v3" />
  {:else if name === "agent"}
    <circle cx="12" cy="8.5" r="3.5" />
    <path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5" />
  {:else if name === "book"}
    <path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H11v16H5.5A1.5 1.5 0 0 1 4 18.5zM20 5.5A1.5 1.5 0 0 0 18.5 4H13v16h5.5a1.5 1.5 0 0 0 1.5-1.5z" />
  {/if}
</svg>
