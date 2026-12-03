#!/usr/bin/env bash
# Builds the Linux AppImage from the PyInstaller folder.  Run from the project folder after PyInstaller:
#     bash installer/build-appimage.sh 1.0.0
# Result: dist/TwentyQuestions-<version>-x86_64.AppImage
# The player's data lives in ~/.config/twenty-questions (kept when the AppImage is replaced by a newer one).
set -euo pipefail

VERSION="${1:-1.0.0}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APPDIR="$ROOT/build/AppDir"
TOOL="$ROOT/build/appimagetool-x86_64.AppImage"

[ -x "$ROOT/dist/TwentyQuestions/TwentyQuestions" ] || { echo "Run PyInstaller first (installer/twenty.spec)"; exit 1; }

rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -r "$ROOT/dist/TwentyQuestions" "$APPDIR/usr/lib/twenty-questions"
cp "$ROOT/installer/icon.png" "$APPDIR/twenty-questions.png"
cp "$ROOT/installer/icon.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/twenty-questions.png"

cat > "$APPDIR/AppRun" <<'RUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/twenty-questions/TwentyQuestions" "$@"
RUN
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/twenty-questions.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Twenty Questions
Comment=A game of deduction against an AI host
Exec=TwentyQuestions
Icon=twenty-questions
Categories=Game;
Terminal=false
X-AppImage-Version=$VERSION
DESKTOP

if [ ! -x "$TOOL" ]; then
  mkdir -p "$ROOT/build"
  curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi
mkdir -p "$ROOT/dist"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "$ROOT/dist/TwentyQuestions-$VERSION-x86_64.AppImage"
echo "Built dist/TwentyQuestions-$VERSION-x86_64.AppImage"
