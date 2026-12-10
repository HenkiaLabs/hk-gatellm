#!/usr/bin/env bash
# Regenerate the Henkia-branded bundled assets from the canonical sources in
# litellm/henkia/branding/. Writes in place over the upstream LiteLLM asset
# filenames so no application code references change (keeps upstream merges clean).
#
# Requires ImageMagick 7 (`magick`). Idempotent: safe to re-run after an upstream
# merge to re-apply Henkia branding over any logo files upstream reintroduced.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
BR="$REPO_ROOT/litellm/henkia/branding"
SRC="$BR/logos/src"
FONT="$BR/fonts/sora/Sora-SemiBold.ttf"
UI_LOGOS="$REPO_ROOT/litellm/ui/litellm-dashboard/public/assets/logos"
UI_APP="$REPO_ROOT/litellm/ui/litellm-dashboard/src/app"
BACKEND="$REPO_ROOT/litellm/proxy"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

WORDMARK="Henkia GateLLM"
ISO="$SRC/Isotipo_principal@2x.png"   # green->sky gradient, reads on light and dark

build_horizontal() {
  # $1 text hex color, $2 output path
  local color="$1" out="$2"
  magick "$ISO" -trim +repage -resize x120 -background none -gravity East -splice 32x0 "$WORK/mark.png"
  magick -background none -fill "$color" -font "$FONT" -pointsize 96 \
    label:"$WORDMARK" -trim +repage "$WORK/word.png"
  magick "$WORK/mark.png" "$WORK/word.png" -background none -gravity Center +append +repage "$out"
}

echo "[1/4] horizontal logos (isotipo + '$WORDMARK')"
build_horizontal "#112F24" "$UI_LOGOS/litellm_logo.png"       # light theme: dark text
build_horizontal "#FFFFFF" "$UI_LOGOS/litellm_logo_dark.png"  # dark theme: white text
cp "$UI_LOGOS/litellm_logo.png"      "$BACKEND/logo.png"
cp "$UI_LOGOS/litellm_logo_dark.png" "$BACKEND/logo_dark.png"

echo "[2/4] monograms (isotipo)"
cp "$SRC/Isotipo_principal.svg" "$UI_LOGOS/litellm_monogram.svg"
cp "$SRC/Isotipo_principal.svg" "$UI_LOGOS/litellm_monogram_dark.svg"
magick "$ISO" -trim +repage -background none -gravity center -extent "%[fx:max(w,h)]x%[fx:max(w,h)]" \
  -resize 256x256 "$BACKEND/logo_monogram.png"
cp "$BACKEND/logo_monogram.png" "$BACKEND/logo_monogram_dark.png"

echo "[3/4] favicons"
magick "$ISO" -trim +repage -background none -gravity center -extent "%[fx:max(w,h)]x%[fx:max(w,h)]" \
  -define icon:auto-resize=16,32,48,64 "$UI_APP/favicon.ico"
cp "$UI_APP/favicon.ico" "$BACKEND/swagger/favicon.ico"
magick "$UI_APP/favicon.ico[1]" "$BACKEND/swagger/favicon.png"

echo "[4/4] done. Generated Henkia assets over bundled filenames."
