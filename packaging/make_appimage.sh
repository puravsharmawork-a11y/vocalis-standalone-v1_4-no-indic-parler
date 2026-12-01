#!/bin/bash
# DRAFT, NOT TESTED. Wraps the PyInstaller output into one Vocalis-x86_64.AppImage for Linux.
# Run on Linux after:  python build_exe.py   (needs: wget, FUSE or --appimage-extract-and-run)
set -e
cd "$(dirname "$0")/.."
APPDIR="dist/Vocalis.AppDir"
rm -rf "$APPDIR" && mkdir -p "$APPDIR/usr/bin"
cp -R dist/Vocalis/* "$APPDIR/usr/bin/"
cp assets/vocalis_512.png "$APPDIR/vocalis.png"
cat > "$APPDIR/vocalis.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Vocalis
Exec=Vocalis
Icon=vocalis
Categories=AudioVideo;Audio;
DESK
printf '#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\nexec "$HERE/usr/bin/Vocalis" "$@"\n' > "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
[ -f appimagetool ] || { wget -q -O appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage; chmod +x appimagetool; }
ARCH=x86_64 ./appimagetool --appimage-extract-and-run "$APPDIR" dist/Vocalis-x86_64.AppImage
echo "Built dist/Vocalis-x86_64.AppImage"
