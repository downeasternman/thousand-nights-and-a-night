#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if command -v ebook-convert >/dev/null 2>&1; then
  EBOOK_CONVERT=ebook-convert
elif [[ -x /Applications/calibre.app/Contents/MacOS/ebook-convert ]]; then
  EBOOK_CONVERT=/Applications/calibre.app/Contents/MacOS/ebook-convert
else
  echo "ebook-convert not found; install Calibre." >&2
  exit 1
fi

for i in 1 2 3 4 5 6; do
  dir="$ROOT/volumes/supp-0$i"
  epub="$dir/Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-$i.epub"
  kepub="$dir/Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-$i.kepub.epub"
  tmp="$dir/Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-$i.kepub"
  echo "Converting Supp Vol $i to KEPUB..."
  "$EBOOK_CONVERT" "$epub" "$tmp" >/dev/null
  mv -f "$tmp" "$kepub"
  ls -lh "$kepub"
done
echo "All 6 Supplemental KEPUBs built."
