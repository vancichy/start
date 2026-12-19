#!/bin/bash
# Buduje Przepisy.app (macOS). Uruchom w tym folderze: ./build_mac.sh
set -euo pipefail
cd "$(dirname "$0")"

python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements-dev.txt

# ikona: PNG 1024 px → zestaw rozmiarów → .icns
rm -rf build/icon.iconset && mkdir -p build/icon.iconset
QT_QPA_PLATFORM=offscreen python -m przepisy_app.icon build/icon-1024.png 1024
for s in 16 32 128 256 512; do
  sips -z $s $s build/icon-1024.png --out build/icon.iconset/icon_${s}x${s}.png >/dev/null
  sips -z $((s*2)) $((s*2)) build/icon-1024.png --out build/icon.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns build/icon.iconset -o build/Przepisy.icns

# Kod programu (przepisy_app) idzie do aplikacji jako zwykłe pliki, a nie wkompilowany –
# dzięki temu „Sprawdź aktualizacje” może go podmienić bez ponownego budowania.
find przepisy_app -name __pycache__ -type d -prune -exec rm -rf {} +
rm -rf dist/Przepisy.app
pyinstaller --noconfirm --clean --windowed --name Przepisy \
  --icon build/Przepisy.icns \
  --osx-bundle-identifier pl.przepisy.laczona-lista \
  --exclude-module przepisy_app \
  --add-data "przepisy_app:przepisy_app" \
  przepisy.py

echo
echo "Gotowe: dist/Przepisy.app"
echo "Przenieś do Aplikacji:  rm -rf /Applications/Przepisy.app && mv dist/Przepisy.app /Applications/"
