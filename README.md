<div align="center">
  <img src="assets/logo.png" alt="ColorFolder Logo" width="110" />
  <h1>ColorFolder</h1>
  <p><strong>Cross-Platform Windows 10/11 &amp; Linux Folder Colorizer with Cascading Right-Click Flyout Menu, 3D Styles &amp; Vector Badges</strong></p>
  <p><em>Windows 10/11 və Linux (GNOME, KDE, Cinnamon, XFCE, MATE) üçün qovluq rəngləmə, sağ klik rəng alt-menyusu, 3D üslublar və nişan dizayneri</em></p>

  <p>
    <img src="https://img.shields.io/badge/Windows-10%20%7C%2011%20(x64)-0078D6?style=for-the-badge&logo=windows" alt="Windows 10/11" />
    <img src="https://img.shields.io/badge/Linux-GNOME%20%7C%20KDE%20%7C%20Nemo%20%7C%20XFCE-FCC624?style=for-the-badge&logo=linux&logoColor=black" alt="Linux" />
    <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/License-MIT-10B981?style=for-the-badge&logo=open-source-initiative&logoColor=white" alt="MIT License" />
    <img src="https://img.shields.io/badge/Release-v2.7-6366F1?style=for-the-badge" alt="v2.7" />
  </p>
</div>

---

## ✨ Features

- **Native Windows 11 Primary Context Menu (`IExplorerCommand`):** Appears directly on the **first-level** Windows 11 right-click menu on folders only (no empty-space clutter) with a **style-preserving** cascading color flyout submenu — changing color keeps your chosen style (Glass, Retro XP, Crystal, Flat, or Win11) in ~15 ms without opening the app.
- **👁 Floating Folder Hover Peek (`QovluqOnizleme`):** Hover over any folder on Desktop or File Explorer (~0.4s) to pop up a preview card tinted in the folder's own color, following the Windows light/dark theme and showing its subfolders & files with native Windows icons — single-click any file to open it directly (one-click switch in the bottom bar, multi-monitor & DPI aware).
- **Windows 10 Cascading Context Menu:** Full `ExtendedSubCommandsKey` flyout submenu support on Windows 10 without requiring Administrator privileges.
- **Full Linux Desktop Support:** Works natively on **GNOME (Nautilus)**, **KDE Plasma (Dolphin)**, **Cinnamon (Nemo)**, **XFCE (Thunar)**, and **MATE (Caja)** via `gio` metadata + `.directory` desktop entries and user-level right-click submenus (no `sudo` required).
- **5 Distinct 3D Folder Styles:** **Windows 11 (3D Gradient)**, **Glossy Crystal**, **Transparent Frosted Glass (Şəffaf)**, **Retro Windows XP (Luna 2001)**, and **Minimal Flat** — rendered with supersampled anti-aliasing into multi-resolution `.ico` (`256×256` down to `16×16`).
- **10 Crisp Vector Badges:** Star, Heart, Checkmark, Important, Lock, Code, Work, Media, Music, or Clean.
- **18 Presets + Custom HEX Colors:** Live preview, instant HEX typing, and persistent custom color slots.
- **Rename, Move & Reboot-Safe `desktop.ini`:** Uses official Windows `SHGetSetFolderCustomSettings` with UTF-16 LE Unicode and `.\` relative `.ico` paths — folders keep their color across renames (including Unicode/Azerbaijani names), moves, copies, and icon cache rebuilds without breaking `LocalizedResourceName`.
- **Ultra-Fast Multi-Threaded 9-Slice UI & Drag-and-Drop:** Zero-freeze background worker threads, cached `PhotoImage` hover transitions (`<0.1 ms`), native Win32 `WM_DROPFILES` drag-and-drop, and bulk folder coloring.

<div align="center">
  <img src="assets/styles_preview.png" alt="ColorFolder 4 Styles Preview" width="760" />
</div>

---

## 🎄 Bonus Edition: ColorFolder New Year

Included in [`ColorFolder-New-Year/`](ColorFolder-New-Year/) is a separate, standalone holiday edition that:
- Transforms folders into **3D Velvet New Year Stockings** in any color you choose (with fluffy fur cuff, holly leaves, peeking candy cane & holiday card, and crystal snowflake or custom badge).
- Automatically decorates the **Windows File Explorer window itself** with **100% click-through twinkling fairy lights and falling snowflakes** whenever a New Year-styled folder is open — powered by an ultra-lightweight `CreateDIBSection` + static-layer cache engine that stays lit even when unfocused without overlapping other apps.
- Has its own independent `%APPDATA%` folder and right-click menu, so both **ColorFolder** and **ColorFolder New Year** can be installed side by side without conflicts.

<div align="center">
  <img src="assets/newyear_preview.png" alt="ColorFolder New Year Stocking Preview" width="640" />
</div>

---

## 📦 Repository Structure

```text
ColorFolder/
├── ColorFolder/              # Main ColorFolder desktop app (Python + C# IExplorerCommand host)
├── ColorFolder-New-Year/     # Standalone New Year edition (Stocking icons + Click-through Explorer overlay)
├── docs/                     # Interactive promotional landing page (GitHub Pages ready)
├── assets/                   # Preview graphics for README
├── .github/workflows/        # Automated Windows PyInstaller release workflow
├── requirements.txt
└── LICENSE
```

---

## 🚀 Quick Start (Run from Source)

### Windows 10 / 11 (64-bit)
```bash
pip install -r requirements.txt
python ColorFolder/app.py
# Or New Year Edition:
python ColorFolder-New-Year/app.py
```

### Linux (Ubuntu / Debian / Fedora / Arch)
```bash
# Ubuntu / Debian / Mint:
sudo apt install python3-tk python3-pil python3-pil.imagetk

# Fedora:
sudo dnf install python3-tkinter python3-pillow python3-pillow-tk

# Arch / Manjaro:
sudo pacman -S tk python-pillow

# Run ColorFolder:
python3 ColorFolder/app.py
```

---

## 🛠️ Build Standalone Binary

- **Windows:** Run `ColorFolder/build_exe.bat` → creates `ColorFolder.exe` (and `ColorFolder-New-Year/build_exe.bat` → `ColorFolder_NewYear.exe`)
- **Linux:** Run `bash ColorFolder/build_linux.sh` → creates `dist/ColorFolder-linux-x64`

You can also push a version tag (e.g., `git tag v2.5 && git push origin v2.5`) to trigger the included GitHub Actions workflow (`.github/workflows/build-release.yml`), which automatically builds **Windows `.exe` AND Linux `x64`** binaries and attaches them to a GitHub Release.

---

## 🤖 Development Note

This project was designed, directed, and tested through **vibecoding (AI-assisted development)**.

---

## 📄 License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for more information.
