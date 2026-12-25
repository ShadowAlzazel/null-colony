// A face is 21 glass tiles, 7 rows of 3, mirrored when drawn: 0 dark, 1 red, 2 pale.
// With none chosen it is set from the name: the same name always gives the same mosaic.
export function faceOf(name) {
  let state = 2166136261;
  for (const letter of name) state = Math.imul(state ^ letter.charCodeAt(0), 16777619);
  let face = "";
  for (let tile = 0; tile < 21; tile++) {
    state = (Math.imul(state, 1103515245) + 12345) & 0x7fffffff;
    const roll = (state >> 16) % 10;
    face += roll < 5 ? "1" : roll < 7 ? "2" : "0";
  }
  return face;
}
