# Glass: Stained Liquid Glass over parchment

The one look of the Null Colony sites: nullcolony.net, the Concierge desk and null-campus. Warm parchment and honeyed, half clear glass in front of misty hills, by day and by night, with jewels of stained liquid glass for what matters. This folder is the source. Other repositories keep a copy of it, never edited.

| File | What it is |
|---|---|
| `roman-glass.css` | Tokens (`--slg-*` for the glass, `--rg-*` for the rest), night, the six tints, then the pieces (`.rg-*`) |
| `fonts.css`, `fonts/` | Cinzel, EB Garamond, IBM Plex Mono, Alegreya Sans and UnifrakturMaguntia, Latin and Latin Extended, under the SIL Open Font License (texts beside them). Skip both if a site bundles its own |
| `faces.js` | Faces: stained glass in an arch. Make one from a name, cut it, paint it, draw it |
| `vista-day.svg`, `vista-night.svg` | The hills behind the glass |
| `check.py`, `MANIFEST` | Whether a copy is still the one made here |

## Rules

- **Two tiers of glass.** At rest, clear glass: a little golden, about half see-through, no border, a bright rim and a soft shadow (sidebar, drawer, cards, fields, quiet buttons). What matters is a jewel: liquid stained glass in the tint (the selected card, where you are, the button that acts, done, how much is done).
- **Jade by day, amber by night.** With no board tint the jewel is jade by day and lamplight amber by night. A board may choose another of the six, the same day and night; nothing else changes with it.
- **Burgundy means it needs you.** `--rg-seal` and `.rg-urgent` stay burgundy under every tint: counts that wait on you, stuck, warnings. Nothing else.
- **No borders.** Edges are light and shadow, never a line around a pane. Buttons are droplets: pills.
- **Words, not icons.** Tabs are words with one underline in the tint. An icon earns its place only where words won't fit.
- **Type.** Cinzel for titles and tabs, EB Garamond for everything you read, IBM Plex Mono for keys and code.
- **Readable first.** Asked for less transparency, every pane turns solid; asked for less motion, nothing moves.

## Layout, on a phone first

- **The name comes first.** The title keeps the header's room. What can be reached elsewhere (who is in it, how far it is) leaves the header before the title is cut.
- **Nothing hides past the edge.** The website's pages are behind one Menu button. A desk shows the four tabs used most, and More holds the rest and wears the name of the one you are on.
- **A long name takes its own line.** Dates, progress and counts go below it, and never shrink under it.
- **A row that slides shows it.** A board is one column and the edge of the next, out to the screen's own edge.
- **Keys, counts and marks never shrink.** When a card is too narrow, they move to a second line together.
- **Commands wrap.** No one should scroll sideways to read a line they are about to copy.
- **A picture is a low, wide window**, so the place's name is on the first screen.
- **Glass over a busy picture is fuller.** Words that stand on a scene, such as the nameplates over the city, get a parchment fill under the clear glass, and the blur.
- **The hills stay quiet.** A narrow screen looks past the houses, whose blurred roofs read as a stain behind text.
- **What you press is 44 px high** for a finger.

## Switches on `<html>`

| Attribute | Values |
|---|---|
| `data-theme` | `day` (default), `night` |
| `data-tint` | none (jade by day, amber by night), `clay`, `verdigris`, `ochre`, `slate`, `plum`, `olive`: a board's own colour |

A board saves its tint as one of those six words, or none, and sets `data-tint` when it opens.

## Tokens

| Token | Use |
|---|---|
| `--slg-clear-bg`, `--slg-clear-shadow`, `--slg-clear-blur` | Tier 2: clear glass at rest |
| `--slg-jewel-bg`, `--slg-jewel-shadow`, `--slg-jewel-ink` | Tier 1: the jewel, made from the tint |
| `--slg-burgundy-bg`, `--slg-burgundy-shadow` | What needs you |
| `--slg-vessel`, `--slg-liquid` | A progress vessel and its liquid |
| `--rg-tint-deep`, `--rg-tint-mid`, `--rg-tint-light`, `--rg-tint`, `--rg-accent`, `--rg-accent-soft` | The tint, for words, lines and soft fills |
| `--rg-seal` | Burgundy, for what needs you |
| `--rg-round`, `--rg-radius` | The corner of a row or field, and of a card or panel |
| `--rg-ground`, `--rg-glass`, `--rg-glass-strong`, `--rg-pane`, `--rg-edge`, `--rg-ink` | Parchment, clear glass, solid glass (menus, dialogs), fills, hairlines, ink; night swaps them |

## Pieces

| Piece | Use |
|---|---|
| `body.rg`, `.rg-vista` | The ground, and the hills behind the glass |
| `.rg-glass` (+ `.rg-lifts`) | A panel of clear glass; lifts on hover |
| `.rg-jewel` | A jewel: the selected card or anything that matters most on a page |
| `.rg-button`, `.rg-primary`, `.rg-urgent` | A clear droplet; the jewel droplet that acts; burgundy for what needs you |
| `.rg-item`, `.rg-item.rg-chosen` | A row of a menu; where you are, as a jewel |
| `.rg-field`, `.rg-chip`, `.rg-toggle` | Inputs and selects, a small tag, the day and night switch |
| `.rg-face` (+ `.lit`, `.away`) | Who: an arch of its own stained glass, half see-through, no frame and no shine; glows while here, dims while away |
| `.rg-emblem` | Where: a space's one picture, in an arch |
| `.rg-bar` (+ `.rg-urgent`) | How much: a glass vessel with liquid in it, `<div class="rg-bar"><span style="width: 40%"></span></div>` |
| `.rg-title`, `.rg-label`, `.rg-mark`, `.rg-band` | Heading, small label, the Null Colony wordmark, the head of a window |
| `.rg-turn` | Fades up what has just come onto the page |

## Faces

A face is stained glass in a simple arch: convex panes between lead lines, on a 36 by 42 grid. Kept as `{ "panes": [{ "at": [[x, y], ...], "glass": 0-7 }] }`; `glass` indexes `GLASSES` (ruby, sapphire, emerald, amber, violet, teal, pale, night), never a colour, so a stored face can carry nothing but glass. NUMEN keeps it on the account as `glass`.

```
faceFor(account) ─▶ its glass ─┐
                   its old 21 tiles ─▶ fromTiles ─┼─▶ { panes } ─▶ faceSvg / paneOutline ─▶ .rg-face > span > svg
                   its name ─▶ faceOf ────────────┘
cutFace(face, a, b, { mirror })   a line cuts every pane it crosses edge to edge, so lines meet where drawn
paintPane(face, index, glass)     one pane takes another glass
```

The arch is only its outline: `.rg-face` clips the panes to it, so the data stays a rectangle. There is no rim and no shine: the panes are half see-through (`fill-opacity` 0.5), so what lies behind shows through them, each a shade lighter or darker by where it sits (`paneFill`), and faint lead lines carry the shape. Asked for less transparency, the panes turn opaque. With no framework, put `faceSvg(face)` inside `<span class="rg-face">…</span>`.

## Taking it into a site

1. Copy this folder whole, `MANIFEST` and `check.py` with it. nullcolony.net imports it from `../glass`.
2. Link `fonts.css` (unless the site has the fonts), then `roman-glass.css`, before the site's own styles.
3. Use the tokens and pieces. A site's old names (`--color-seal`, `.btn.primary`) become aliases of these, then go.
4. Add `python <copy>/check.py` to the site's checks. It fails when a file was edited, lost or added. `check.py --against <null-colony>/glass` says whether the copy is behind.

A change is made here first, then `python glass/check.py --write`, then copied again. Decisions: [DECISIONS.md](DECISIONS.md).
