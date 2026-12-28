# Glass: names and decisions

## Names
- The style: "Stained Liquid Glass" (the owner's templates, Dec 28 2026), after "Tinted Frosted Glass - Hyperclean Roman Gothic" (Dec 26). The file keeps the name roman-glass.css and the `--rg-*` and `.rg-*` names, so no site needs renames: it is Roman glass v3. The glass itself is the `--slg-*` tokens.
- Tints: clay, verdigris, ochre, slate, plum, olive. None is jade.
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

## Decided (owner, Dec 28 2026: the Stained Liquid Glass templates, NULY-11)
- Two tiers: clear glass at rest, jeweled liquid glass for what matters. Burgundy only for what needs you.
- Borderless: droplet buttons, low-alpha cards, liquid progress vessels, text-only underline tabs.
- Cinzel, EB Garamond and IBM Plex Mono.
- "You can add some Jade": the jewel, the default tint, is jade, a milky blue-green paler than the templates' emerald. Board tints still swap it.
- "Night and day can have different colorized buttons" (after the preview): with no board tint, night's jewel is lamplight amber, for the desk "with the lamp left on". A board's tint stays the same day and night.

## Decided (owner, Dec 28 2026, after a day of use: NULY-12)
- "The white glass should maybe be a little more opaque, just slightly, and maybe golden": clear glass by day goes from about a quarter to under half opaque, in honey rather than white, with a gold glow along its foot. Night's glass was already warm and stays.
- The phone layout is tidied on the website and the desk. The rules it left are in README.md, under Layout.
- Seen and approved by the owner before release. The choices within it were made while building: the Menu button, what leaves the desk's header, and the four tabs that stay.

## Chosen while building
- Fonts are in a file of their own, with Latin Extended, so a site that bundles its own fonts skips them and names like Jīnyào Yú keep their marks.
- Old 21-tile faces are drawn as 42 square panes (`fromTiles`), and become the start of a person's glass. No migration of the database.
- On NUMEN, glass is a table of its own, `numen_glass`, laid by `numen lay` like every table added later.
- In the designer a line drawn to the arch's edge runs on through the frame, so a cut near the curve cuts right through. Mirror is on at first; painting mirrors too.

- The jewel is made from the tint with color-mix, so a board's tint makes its own jewel.
- The three-pane strip on the chosen row is gone: the jewel says "you are here" alone.
- Faces keep their arch with no shine (Dec 26), though the templates' lancets shine.
- On a phone the hills are seen from further right, past the houses: behind text their blurred roofs looked like a stain.

## Not taken, and why
- Header links that slide sideways on a phone: the last ones were out of sight, with nothing to say so.
- Smaller type to keep a phone's header or a sprint in one row: it stays readable, and wraps.
- Shine on faces (a sheen band, a glint, light behind, bright edge lines): the owner didn't like the shine and wants the glass about half transparent.
- A stone frame around each face: at small sizes it swallowed the glass and looked messy.
- Seal glass (solid red) for the button that acts: the owner chose clear frosted glass.
- A repository of its own: the owner wants it inside null-colony.
- Arbitrary colours in a stored face: a palette index only, so a face can carry nothing but glass.
- A column added to `numen_look`: `numen lay` only creates what is missing, and a new column would need a step of its own on the live database.
