#!/bin/bash
set -euo pipefail
[[ $(uname -s) == Darwin ]] || { echo 'Requires macOS and Xcode Command Line Tools'; exit 1; }
base=$(cd "$(dirname "$0")" && pwd)
out=${1:?Specify a new output directory}
[[ ! -e "$out" ]] || { echo 'Output already exists'; exit 1; }
mkdir -p "$out/Spyder Connect.app/Contents/MacOS"
app="$out/Spyder Connect.app"
sdk=$(xcrun --sdk macosx --show-sdk-path)
for arch in x86_64 arm64; do
  xcrun swiftc -parse-as-library -O -sdk "$sdk" -target "${arch}-apple-macos13.0" "$base/SpyderConnect.swift" -o "$out/SpyderConnect-$arch"
done
xcrun lipo -create "$out/SpyderConnect-x86_64" "$out/SpyderConnect-arm64" -output "$app/Contents/MacOS/SpyderConnect"
xcrun lipo -verify_arch x86_64 arm64 "$app/Contents/MacOS/SpyderConnect"
rm "$out/SpyderConnect-x86_64" "$out/SpyderConnect-arm64"
cat > "$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleExecutable</key><string>SpyderConnect</string><key>CFBundleIdentifier</key><string>com.spyder.connect.review</string><key>CFBundleName</key><string>Spyder Connect</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.1.0</string><key>CFBundleVersion</key><string>1</string><key>LSMinimumSystemVersion</key><string>13.0</string></dict></plist>
PLIST
codesign --force --sign - "$app"
codesign --verify --strict "$app"
echo "$app"
