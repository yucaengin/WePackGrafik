#!/bin/zsh
# WePack Grafik.app'i derler ve ~/Applications altına kurar.
set -e
cd "$(dirname "$0")"
APP="$HOME/Applications/WePack Grafik.app"
rm -rf build && mkdir -p "build/WePack Grafik.app/Contents/MacOS" "build/WePack Grafik.app/Contents/Resources"
swiftc -O -o "build/WePack Grafik.app/Contents/MacOS/WePackGrafik" main.swift -framework Cocoa -framework WebKit
cp ikon.icns "build/WePack Grafik.app/Contents/Resources/ikon.icns"
cat > "build/WePack Grafik.app/Contents/Info.plist" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>WePack Grafik</string>
  <key>CFBundleDisplayName</key><string>WePack Grafik</string>
  <key>CFBundleIdentifier</key><string>com.wepack.grafik</string>
  <key>CFBundleExecutable</key><string>WePackGrafik</string>
  <key>CFBundleIconFile</key><string>ikon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleVersion</key><string>1</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
  <key>NSAppleEventsUsageDescription</key><string>WePack Grafik, baskı dosyalarını ve onay PDF'lerini hazırlamak için Adobe Illustrator'ı yönetir.</string>
  <key>NSDesktopFolderUsageDescription</key><string>Bıçak izleri ve grafik çalışmaları Masaüstü'ndeki MÜŞTERİ VERİLERİ klasöründe.</string>
  <key>NSDocumentsFolderUsageDescription</key><string>Grafik dosyalarını açmak için.</string>
  <key>NSDownloadsFolderUsageDescription</key><string>İndirilen logo ve bıçak izlerini eklemek için.</string>
</dict></plist>
PL
codesign --force --deep -s - "build/WePack Grafik.app"
mkdir -p "$HOME/Applications"
rm -rf "$APP"
cp -R "build/WePack Grafik.app" "$APP"
echo "Kuruldu: $APP"
