# Glass: names and decisions

## Names
- The style: "Tinted Frosted Glass - Hyperclean Roman Gothic" (the owner's name, Dec 26 2026). The file keeps the name roman-glass.css and the `--rg-*` and `.rg-*` names, so the desk needs no renames: it is Roman glass v2.
- Tints: clay, verdigris, ochre, slate, plum, olive. None is seal, the house red.
- Glasses: ruby, sapphire, emerald, amber, violet, teal, pale, night (0 to 7).

## Decided (owner, Dec 26 2026)
- The library lives in null-colony, in `glass/`. Others keep a copy and a check.
- Glass, not shadow: the chosen menu item is clear frosted glass in the tint, with a three-pane stained strip at its far end.
- The button that acts is clear frosted glass, the tint in its words and edge. Every old angled tablet button becomes this; no clip-path anywhere.
- Faces are stained-glass polygons in a simple arch. People lead their own lines and colour the panes they make, on their NUMEN page.
- No stone rim around a face (Dec 26, after seeing it): the glass fills the arch, and colour and light carry it.
- Panes half see-through, with no shine (Dec 26): what lies behind shows through, each pane its own shade (paneFill), faint lead. Opaque under reduced transparency.
- A face from a name is a mullion, a transom and three or four clean cuts on a 3-unit grid, mirrored, and touching panes never share a glass, so it reads at avatar size.
- Boards can be tinted. Red stays red under every tint for "needs you".
- Hyper modern: clean and easy to read, colourful and geometric like Roman and Gothic architecture. One corner for all you press.

## Chosen while building
- Fonts are in a file of their own, with Latin Extended, so a site that bundles its own fonts skips them and names like Jīnyào Yú keep their marks.
- Old 21-tile faces are drawn as 42 square panes (`fromTiles`), and become the start of a person's glass. No migration of the database.
- On NUMEN, glass is a table of its own, `numen_glass`, laid by `numen lay` like every table added later.
- In the designer a line drawn to the arch's edge runs on through the frame, so a cut near the curve cuts right through. Mirror is on at first; painting mirrors too.

## Not taken, and why
- Shine on faces (a sheen band, a glint, light behind, bright edge lines): the owner didn't like the shine and wants the glass about half transparent.
- A stone frame around each face: at small sizes it swallowed the glass and looked messy.
- Seal glass (solid red) for the button that acts: the owner chose clear frosted glass.
- A repository of its own: the owner wants it inside null-colony.
- Arbitrary colours in a stored face: a palette index only, so a face can carry nothing but glass.
- A column added to `numen_look`: `numen lay` only creates what is missing, and a new column would need a step of its own on the live database.
