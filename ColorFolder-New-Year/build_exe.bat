@echo off
cd /d "%~dp0"
python -m PyInstaller --clean --noconfirm --noconsole --onefile --noupx --name "ColorFolder_NewYear" --icon "app_icon.ico" --version-file "version_info.txt" "app.py"
pause
