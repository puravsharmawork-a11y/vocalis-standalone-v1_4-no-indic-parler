#!/bin/bash
# DRAFT, NOT TESTED (needs a Mac). Wraps the PyInstaller output into Vocalis.app and a .dmg.
# Run on macOS after:  python build_exe.py
# Signing / notarising needs an Apple Developer account ($99/year); without it users see a "can't verify developer" warning
# (right-click -> Open the first time).
set -e
cd "$(dirname "$0")/.."
APP="dist/Vocalis.app"
if [ -x "$APP/Contents/MacOS/Vocalis" ]; then
  echo "Using the app bundle PyInstaller made (its layout keeps code signing valid)."
else
  echo "No PyInstaller bundle found; building Vocalis.app by hand."
  rm -rf "$APP" && mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  cp -R dist/Vocalis/* "$APP/Contents/MacOS/"
  cp assets/vocalis.icns "$APP/Contents/Resources/vocalis.icns"
  cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Vocalis</string>
<key>CFBundleDisplayName</key><string>Vocalis</string>
<key>CFBundleIdentifier</key><string>app.vocalis.standalone</string>
<key>CFBundleVersion</key><string>1.4.0</string>
<key>CFBundleExecutable</key><string>Vocalis</string>
<key>CFBundleIconFile</key><string>vocalis.icns</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
fi
# Free "ad-hoc" signature: Apple Silicon Macs refuse to start unsigned apps. This is NOT a developer signature, so users still see
# the "unidentified developer" warning once (right-click -> Open). A real signature needs an Apple Developer account:
#   codesign --deep --force --sign "Developer ID Application: NAME (TEAMID)" "$APP"
codesign --force --deep --sign - "$APP"     # no "|| true": an unsigned app will not start on Apple Silicon, so stop here
codesign --verify --deep "$APP" && echo "Signature OK"
hdiutil create -volname Vocalis -srcfolder "$APP" -ov -format UDZO "dist/Vocalis-$(uname -m).dmg"
echo "Built dist/Vocalis-$(uname -m).dmg  (Intel and Apple Silicon need separate builds)"
