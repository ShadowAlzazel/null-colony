// The size each building is drawn at, on the city's own scale.
export const FACADES = {
  hotel: { width: 260, height: 300 },
  exchange: { width: 360, height: 241 },
  office: { width: 270, height: 240 },
  guild: { width: 270, height: 240 },
  workshop: { width: 280, height: 220 },
  building: { width: 220, height: 220 },
};
export const facadeOf = (kind) => (kind in FACADES ? kind : "building");
