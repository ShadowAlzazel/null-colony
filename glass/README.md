# Glass: Tinted Frosted Glass, Hyperclean Roman Gothic

The one look of the Null Colony sites: nullcolony.net, the Concierge desk and null-campus. Pale paper and clear frosted panes in front of blurred hills, by day and by night, coloured and geometric like Roman and Gothic stonework. This folder is the source. Other repositories keep a copy of it, never edited.

| File | What it is |
|---|---|
| `roman-glass.css` | Tokens (`--rg-*`), night, the six tints, then the pieces (`.rg-*`) |
| `fonts.css`, `fonts/` | The five fonts, Latin and Latin Extended, under the SIL Open Font License (texts beside them). Skip both if a site bundles its own |
| `faces.js` | Faces: stained glass in an arch. Make one from a name, cut it, paint it, draw it |
| `vista-day.svg`, `vista-night.svg` | The hills behind the glass |
| `check.py`, `MANIFEST` | Whether a copy is still the one made here |

## Rules

- **One ground, one tint.** Paper, ink and edges are fixed. The tint is the one colour that means "act here" or "you are here".
- **Red means it needs you.** `--rg-seal` stays red under every tint: unread marks, counts that wait on you, warnings.
- **Glass, not shadow.** A chosen thing, and the button that acts, is clear frosted glass: a shine across its top, a faint tint, the tint in its words and edge. No pressed look, no bar down its side, no solid fills.
- **Clean edges.** Everything you press has the same soft corner (`--rg-round`). No dovetails, ribbons or cut ends.
- **Stained glass is the ornament.** Geometric panes between lead lines: the faces, and a narrow strip of three panes at the far end of what is chosen.
- **Readable first.** Asked for less transparency, every pane turns solid; asked for less motion, nothing moves.

## Switches on `<html>`

| Attribute | Values |
|---|---|
| `data-theme` | `day` (default), `night` |
| `data-tint` | none (seal red), `clay`, `verdigris`, `ochre`, `slate`, `plum`, `olive`: a board's own colour |

A board saves its tint as one of those six words, or none, and sets `data-tint` when it opens. Nothing else changes with it.

## Tokens

| Token | Use |
|---|---|
| `--rg-tint-deep`, `--rg-tint-mid`, `--rg-tint-light` | The tint: deep for words and edges by day, light by night, mid for glass |
| `--rg-tint`, `--rg-accent`, `--rg-accent-soft` | The tint for words and edges, already set for day or night |
| `--rg-frost` | The shine on a pane |
| `--rg-seal` | The red that means "this needs you" |
| `--rg-round` | The corner of everything you press |
| `--rg-ground`, `--rg-glass`, `--rg-pane`, `--rg-edge`, `--rg-ink` | Paper, panes, edges and ink; night swaps them |

## Pieces

| Piece | Use |
|---|---|
| `body.rg`, `.rg-vista` | The ground, and the hills behind the glass |
| `.rg-glass` (+ `.rg-lifts`) | A panel of glass; lifts on hover |
| `.rg-button`, `.rg-button.rg-primary` | A quiet button; the one that acts, in the tint |
| `.rg-item`, `.rg-item.rg-chosen` | A row of a menu; where you are, with its stained strip |
| `.rg-field`, `.rg-chip`, `.rg-toggle` | Inputs and selects, a small tag, the day and night switch |
| `.rg-face` (+ `.lit`, `.away`) | Who: an arch of its own stained glass, no frame: slightly see-through panes over warm light, each catching it at its upper edge; a glint passes while it is here |
| `.rg-emblem` | Where: a space's one picture, in an arch |
| `.rg-bar` | How much, in glass tiles |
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

The arch is only its outline: `.rg-face` clips the panes to it, so the data stays a rectangle. There is no rim: colour and light carry it. The panes are slightly see-through (`fill-opacity` 0.84) over warm light behind the arch, each a shade lighter or darker by where it sits (`paneFill`), and each catches the light along its upper edges (its outline again, offset by `CATCH`, as `path.catch`), which mimics refraction at the lead. Over it, a glow from the upper left, a band of sheen and a soft shade at the foot. Asked for less transparency, the panes turn opaque. With no framework, put `faceSvg(face)` inside `<span class="rg-face"><span>…</span></span>`.

## Taking it into a site

1. Copy this folder whole, `MANIFEST` and `check.py` with it. nullcolony.net imports it from `../glass`.
2. Link `fonts.css` (unless the site has the fonts), then `roman-glass.css`, before the site's own styles.
3. Use the tokens and pieces. A site's old names (`--color-seal`, `.btn.primary`) become aliases of these, then go.
4. Add `python <copy>/check.py` to the site's checks. It fails when a file was edited, lost or added. `check.py --against <null-colony>/glass` says whether the copy is behind.

A change is made here first, then `python glass/check.py --write`, then copied again. Decisions: [DECISIONS.md](DECISIONS.md).
