// The hour outside the Penthouse: 0 is day, 1 is night. This browser keeps it.
const KEPT = "nuly.daylight";

function kept() {
  try {
    return Math.min(1, Math.max(0, Number(localStorage.getItem(KEPT)) || 0));
  } catch {
    return 0;
  }
}

export const daylight = $state({ night: kept() });

export function setNight(night) {
  daylight.night = night;
  try {
    localStorage.setItem(KEPT, String(night));
  } catch {
    // Private windows may refuse storage. The hour then lasts as long as this page.
  }
}
