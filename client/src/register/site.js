// Where the code lives: this website and register, and the buildings anyone can run.
export const REPO = "https://github.com/ShadowAlzazel/null-colony";
export const BUILDINGS = "https://github.com/ShadowAlzazel/null-campus";

// The front page's city: the keeper's own three, by register address, left to right. Chosen here, not by
// the register. A register with none of them, as on your own machine, shows its first buildings instead.
export const SPLASH = ["first-light", "the-exchange", "golden-star-river-guild"];

// The buildings the city is drawn with: the chosen ones that answer, or else every one that does.
export function splashOf(hotels) {
  const standing = hotels.filter((entry) => entry.answering);
  const chosen = SPLASH.map((address) => standing.find((entry) => entry.address === address)).filter(Boolean);
  return chosen.length ? chosen : standing;
}

// The register's fallback copy, on its keeper's own machine. Set at build time on Vercel, as
// VITE_FALLBACK_REGISTER=https://home.example.net; empty everywhere else.
export const FALLBACK = (import.meta.env.VITE_FALLBACK_REGISTER || "").replace(/\/+$/, "");
