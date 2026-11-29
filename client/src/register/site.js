// Where the code lives. Change it here if the repository moves.
export const REPO = "https://github.com/ShadowAlzazel/null-colony";

// The register's fallback copy, on its keeper's own machine. Set at build time on Vercel, as
// VITE_FALLBACK_REGISTER=https://home.example.net; empty everywhere else.
export const FALLBACK = (import.meta.env.VITE_FALLBACK_REGISTER || "").replace(/\/+$/, "");
