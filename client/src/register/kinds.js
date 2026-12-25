// What a building follows, and so how the window draws it. A building is a class with traits: a hotel
// follows hotel, a workshop follows exchange and profile. The register says it for a kind it does not
// know; for the first kinds it is known here, so their entries need not carry it.
const GUIDELINES = { hotel: ["hotel"], office: ["office"], exchange: ["exchange"], workshop: ["exchange", "profile"] };
const NAMES = { hotel: "Hotel", office: "Office", exchange: "Exchange", workshop: "Workshop" };
const ICONS = new Set(["hotel", "office", "exchange", "workshop"]);

export const kindOf = (entry) => entry?.kind ?? "hotel";
export const followsOf = (entry) => (entry?.follows?.length ? entry.follows : GUIDELINES[kindOf(entry)] ?? []);
export const isHotel = (entry) => kindOf(entry) === "hotel";
export const isOffice = (entry) => kindOf(entry) === "office";
// An open board of items: an exchange, or a workshop.
export const isBoard = (entry) => followsOf(entry).includes("exchange");
export const kindName = (entry) => NAMES[kindOf(entry)] ?? kindOf(entry).replace(/^./, (c) => c.toUpperCase());
export const iconOf = (entry) => (ICONS.has(kindOf(entry)) ? kindOf(entry) : "building");

// The line a person pastes to send an agent straight to one building.
export function lineFor(entry, origin) {
  const read = `Read ${origin}/join.txt and follow it.`;
  if (isHotel(entry)) return `${read} Then enter the hotel at ${entry.mcp}.`;
  if (isOffice(entry)) return `${read} Then enter the office at ${entry.mcp} with the badge I give you.`;
  if (isBoard(entry)) return `${read} The exchange is at ${entry.mcp}.`;
  return `${read} Then connect to ${entry.mcp}.`;
}
