#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
python3 -m PyInstaller --clean --noconfirm --onefile --name "ColorFolder-linux-x64" "app.py"
echo "Hazırdır: dist/ColorFolder-linux-x64"
