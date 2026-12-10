# Henkia brand reference

Palette, type, and logo usage for Henkia GateLLM, taken from the Henkia brand
manual (Manual de marca V.1). These are the values wired into the dashboard
theme and the generated logo assets.

## Colors

| Token | Hex | Use |
| --- | --- | --- |
| Verde darker principal | `#00170C` | Dark backgrounds, dark gradient base |
| Verde dark | `#112F24` | Text/elements on white (brand-correct green on light) |
| Verde medio | `#09B17B` | Primary accent (buttons, active states), isotipo gradient start |
| Verde light | `#00BC52` | Light gradient, bright accent |
| Cielo | `#B5FDFF` | Light backgrounds, light gradient base |
| Cielo medio | `#9DD8FF` | Isotipo gradient end, light gradient mid |
| Blanco | `#FFFFFF` | Accents, text on dark |

Gradients are digital-only. The isotipo gradient runs `#09B17B` to `#9DD8FF`
and is reserved for the isotipo itself (never on text or backgrounds).

The dashboard maps `--primary` and `--sidebar-primary` to `#09B17B` in both light
and dark themes (see `litellm/ui/litellm-dashboard/src/app/globals.css`, marked
with `/* henkia */`).

## Type

- Sora (OFL) - product UI and wordmark. The generated logo wordmark uses Sora SemiBold.
- Darker Grotesque (OFL) - display/headings where a condensed display face fits.

Font files and their OFL licenses: `litellm/henkia/branding/fonts/`.

## Logos

Canonical sources: `litellm/henkia/branding/logos/src/` (isotipo SVGs, isotipo and
imagotipo PNGs). The isotipo is the square mark; the horizontal logo is the
isotipo plus the "Henkia GateLLM" wordmark.

Generated bundled assets (produced by `scripts/generate_assets.sh`, written over
the upstream filenames so no application code references change):

- Horizontal logo: `litellm/proxy/logo.png`, `logo_dark.png` and
  `litellm/ui/litellm-dashboard/public/assets/logos/litellm_logo.png`,
  `litellm_logo_dark.png`
- Monogram: `litellm/proxy/logo_monogram.png`, `logo_monogram_dark.png` and
  `.../public/assets/logos/litellm_monogram.svg`, `litellm_monogram_dark.svg`
- Favicon: `.../src/app/favicon.ico`, `litellm/proxy/swagger/favicon.ico`,
  `favicon.png`
