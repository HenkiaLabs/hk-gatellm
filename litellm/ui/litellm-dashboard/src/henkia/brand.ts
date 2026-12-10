/**
 * Henkia brand constants for the dashboard. Centralizing the product name here
 * keeps upstream merges clean: branded surfaces import from this module instead
 * of hardcoding the name inline, so re-applying branding after a merge is a
 * one-file change. The isotipo/logo images live under public/assets/logos with
 * their upstream filenames (swapped in place), so no image path changes here.
 */
// Brand colors are not defined here: they live in the Tailwind theme
// (src/app/globals.css, marked /* henkia */) and are documented in
// litellm/henkia/BRAND.md. Keeping one source of truth avoids drift.
export const HENKIA_BRAND_NAME = "Henkia GateLLM" as const;
export const HENKIA_PRODUCT_DESCRIPTION = "Henkia GateLLM Admin" as const;
