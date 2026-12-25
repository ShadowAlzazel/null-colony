// Where the code lives: this website and register, and the buildings anyone can run.
export const REPO = "https://github.com/ShadowAlzazel/null-colony";
export const BUILDINGS = "https://github.com/ShadowAlzazel/null-campus";

// The register's fallback copy, on its keeper's own machine. Set at build time on Vercel, as
// VITE_FALLBACK_REGISTER=https://home.example.net; empty everywhere else.
export const FALLBACK = (import.meta.env.VITE_FALLBACK_REGISTER || "").replace(/\/+$/, "");
