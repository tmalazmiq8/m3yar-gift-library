#!/usr/bin/env bash
# Installer for Mac / Linux. Safe: never deletes or overwrites existing skills.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SK="$HOME/.claude/skills"; LIB="$HOME/m3yar-library"
mkdir -p "$SK" "$LIB"
added=0; skipped=0
for d in "$HERE"/skills/*/*/; do
  n="$(basename "$d")"
  if [ -e "$SK/$n" ]; then skipped=$((skipped+1)); else cp -R "$d" "$SK/$n"; added=$((added+1)); fi
done
cp -R "$HERE/perfume-library" "$HERE/sound-library" "$LIB/"
# our own perfume skill is always refreshed so updates arrive
rm -rf "$SK/perfume-library"; cp -R "$HERE/skills/07-perfume/perfume-library" "$SK/perfume-library"
cp "$HERE/m3yar-logo.png" "$LIB/"
if [ "$(uname)" = "Darwin" ]; then FD="$HOME/Library/Fonts"; else FD="$HOME/.local/share/fonts"; fi
mkdir -p "$FD"; cp "$HERE"/fonts/*.ttf "$FD/" 2>/dev/null || true
command -v fc-cache >/dev/null && fc-cache -f >/dev/null 2>&1 || true
echo "Skills added: $added | already there (kept): $skipped"
echo "Perfume library + sounds: $LIB"
echo "Fonts installed to: $FD"
echo "Done. Open a NEW Claude Code session."
