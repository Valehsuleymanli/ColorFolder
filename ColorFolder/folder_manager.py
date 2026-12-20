"""
Kross-platforma (Windows 10/11 & Linux) Qovluq Rəngləmə və Fayl Meneceri İnteqrasiya Mühərriki.
- Windows: Rəsmi Shell32 API (SHGetSetFolderCustomSettings & SHChangeNotify) + Win11/Win10 menyu
- Linux: GIO metadata (Nautilus/Nemo/Caja/Thunar) + KDE .directory (Dolphin) + sağ klik menyusu
"""

from __future__ import annotations

import ctypes
import glob
import json
import os
import re
import secrets
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

IS_WINDOWS = sys.platform == "win32"

from icon_generator import BADGES, STYLES, normalize_hex, save_app_ico, save_folder_ico

if IS_WINDOWS:
    from ctypes import wintypes
    import winreg
    from win11_menu import (
        QUICK_MENU_COLORS,
        install_win11_modern_menu,
        is_win11_modern_menu_installed,
        is_windows_11,
        prepare_submenu_assets_and_helper,
        uninstall_win11_modern_menu,
    )
else:
    from linux_support import (
        apply_linux_folder_color,
        detect_linux_folder_color,
        get_linux_app_icon_path,
        get_linux_data_dir,
        install_linux_context_menu,
        is_linux_context_menu_installed,
        open_folder_linux,
        reset_linux_folder_color,
        uninstall_linux_context_menu,
    )

# Windows Fayl Atributları
FILE_ATTRIBUTE_READONLY = 0x00000001
FILE_ATTRIBUTE_HIDDEN = 0x00000002
FILE_ATTRIBUTE_SYSTEM = 0x00000004
FILE_ATTRIBUTE_NORMAL = 0x00000080
INVALID_FILE_ATTRIBUTES = 0xFFFFFFFF

# SHGetSetFolderCustomSettings sabitləri
FCS_READ = 0x00000001
FCS_FORCEWRITE = 0x00000002
FCSM_INFOTIP = 0x00000004
FCSM_ICONFILE = 0x00000010

# SHChangeNotify sabitləri
SHCNE_ATTRIBUTES = 0x00000800
SHCNE_UPDATEDIR = 0x00001000
SHCNE_UPDATEITEM = 0x00002000
SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST = 0x0000
SHCNF_PATHW = 0x0005
SHCNF_FLUSH = 0x1000
SHCNF_FLUSHNOWAIT = 0x3000

ICON_PREFIX = ".qovluq_rengi_"
CLASSIC_MENU_VERSION = "2.5"
REGISTRY_KEY_DIR = r"Software\Classes\Directory\shell\QovluqRengi"
REGISTRY_KEY_BG = r"Software\Classes\Directory\Background\shell\QovluqRengi"
EXTENDED_SUBKEY_DIR = r"Directory\ContextMenus\QovluqRengi"
EXTENDED_SUBKEY_BG = r"Directory\ContextMenus\QovluqRengiBg"
REGISTRY_CTX_DIR = "Software\\Classes\\" + EXTENDED_SUBKEY_DIR
REGISTRY_CTX_BG = "Software\\Classes\\" + EXTENDED_SUBKEY_BG
ECF_SEPARATORBEFORE = 0x00000020


if IS_WINDOWS:
    class SHFOLDERCUSTOMSETTINGS(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("dwMask", wintypes.DWORD),
            ("pvid", ctypes.c_void_p),
            ("pszWebViewTemplate", wintypes.LPWSTR),
            ("cchWebViewTemplate", wintypes.DWORD),
            ("pszWebViewTemplateVersion", wintypes.LPWSTR),
            ("pszInfoTip", wintypes.LPWSTR),
            ("cchInfoTip", wintypes.DWORD),
            ("pclsid", ctypes.c_void_p),
            ("dwFlags", wintypes.DWORD),
            ("pszIconFile", wintypes.LPWSTR),
            ("cchIconFile", wintypes.DWORD),
            ("iIconIndex", ctypes.c_int),
            ("pszLogo", wintypes.LPWSTR),
            ("cchLogo", wintypes.DWORD),
        ]


def normalize_folder_arg(raw_path: str) -> str:
    """Windows Explorer '%1'/'%V' və Linux URI arqumentlərini təmizləyir."""
    if not raw_path:
        return ""
    cleaned = raw_path.strip().strip('"').strip()
    if cleaned.startswith("file://"):
        from urllib.parse import unquote, urlparse
        parsed = urlparse(cleaned)
        cleaned = unquote(parsed.path)
    if cleaned.endswith(r"\.") or cleaned.endswith("/."):
        cleaned = cleaned[:-2]
    elif cleaned.endswith(".") and os.path.isdir(cleaned[:-1]) and not os.path.isdir(cleaned):
        cleaned = cleaned[:-1]
    return os.path.abspath(cleaned) if cleaned else ""


def get_app_data_dir() -> str:
    """Tətbiqin tənzimləmə və tarixçə qovluğunu qaytarır."""
    if not IS_WINDOWS:
        return get_linux_data_dir()
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "QovluqRengi")
    os.makedirs(path, exist_ok=True)
    return path


def get_app_icon_path() -> str:
    """Tətbiq loqosunun yolunu qaytarır (Windows: .ico, Linux: .png)."""
    if not IS_WINDOWS:
        return get_linux_app_icon_path()
    ico_path = os.path.join(get_app_data_dir(), "app_icon.ico")
    if not os.path.exists(ico_path):
        try:
            save_app_ico(ico_path)
        except Exception:
            pass
    return ico_path


def open_folder_in_file_manager(folder_path: str) -> None:
    """Qovluğu sistemin fayl menecerində açır (Windows Explorer / Linux xdg-open)."""
    if not folder_path or not os.path.isdir(folder_path):
        return
    if IS_WINDOWS:
        os.startfile(folder_path)
    else:
        open_folder_linux(folder_path)


def _is_drive_root(path: str) -> bool:
    norm = os.path.abspath(path)
    drive, tail = os.path.splitdrive(norm)
    return bool(drive) and tail in ("\\", "/")


def _unlock_desktop_ini(folder_path: str) -> str:
    """desktop.ini üzərində READONLY/HIDDEN/SYSTEM atributu varsa onu açır ki, Shell API yaza bilsin."""
    ini_path = os.path.join(folder_path, "desktop.ini")
    if os.path.exists(ini_path):
        attr = ctypes.windll.kernel32.GetFileAttributesW(ini_path)
        if attr != INVALID_FILE_ATTRIBUTES and (
            attr & (FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)
        ):
            ctypes.windll.kernel32.SetFileAttributesW(ini_path, FILE_ATTRIBUTE_NORMAL)
    return ini_path


def _ensure_unicode_desktop_ini(folder_path: str) -> str:
    """
    desktop.ini faylını UTF-16 LE BOM ilə hazırlayır.
    Windows WritePrivateProfileStringW (SHGetSetFolderCustomSettings) yalnız fayl artıq
    UTF-16 LE BOM ilə mövcud olduqda Azərbaycan/Unicode qovluq adlarını (ə, ö, ü, ğ, ş, İ)
    '?' işarəsinə çevirmədən düzgün saxlayır.
    """
    ini_path = _unlock_desktop_ini(folder_path)
    try:
        if not os.path.exists(ini_path):
            with open(ini_path, "wb") as f:
                f.write(b"\xff\xfe")
        else:
            with open(ini_path, "rb") as f:
                head = f.read(2)
            if head not in (b"\xff\xfe", b"\xfe\xff"):
                text = _read_ini_text(ini_path)
                with open(ini_path, "w", encoding="utf-16") as f:
                    f.write(text)
    except OSError:
        pass
    return ini_path


def _clear_old_icons(folder_path: str, keep_filename: Optional[str] = None) -> None:
    """Qovluqdakı köhnə gizli rəng ikonlarını təmizləyir (yeni yaradılanı saxlayır)."""
    pattern = os.path.join(glob.escape(folder_path), f"{ICON_PREFIX}*.ico")
    keep_low = keep_filename.lower() if keep_filename else None
    for old_ico in glob.glob(pattern):
        if keep_low and os.path.basename(old_ico).lower() == keep_low:
            continue
        try:
            ctypes.windll.kernel32.SetFileAttributesW(old_ico, FILE_ATTRIBUTE_NORMAL)
            os.remove(old_ico)
        except OSError:
            pass


def _notify_explorer(folder_path: str, flush_wait: bool = False) -> None:
    """Windows Explorer-ə qovluq ikonunun dəyişdiyini bildirir."""
    shell32 = ctypes.windll.shell32
    norm_path = os.path.abspath(folder_path)
    ini_path = os.path.join(norm_path, "desktop.ini")
    parent_path = os.path.dirname(norm_path)

    flags = SHCNF_PATHW | (SHCNF_FLUSH if flush_wait else SHCNF_FLUSHNOWAIT)
    if os.path.exists(ini_path):
        shell32.SHChangeNotify(SHCNE_ATTRIBUTES, flags, ini_path, None)
    shell32.SHChangeNotify(SHCNE_UPDATEITEM, flags, norm_path, None)
    if parent_path and parent_path != norm_path and os.path.exists(parent_path):
        shell32.SHChangeNotify(SHCNE_UPDATEDIR, flags, parent_path, None)


def batch_notify_explorer(folder_paths: List[str]) -> None:
    """Çoxlu qovluq əməliyyatında təkrarlanan üst qovluq bildirişlərini birləşdirib sürətlə göndərir."""
    if not IS_WINDOWS:
        return
    shell32 = ctypes.windll.shell32
    flags = SHCNF_PATHW | SHCNF_FLUSHNOWAIT
    parents: Set[str] = set()
    for p in folder_paths:
        norm = os.path.abspath(p)
        ini_path = os.path.join(norm, "desktop.ini")
        if os.path.exists(ini_path):
            shell32.SHChangeNotify(SHCNE_ATTRIBUTES, flags, ini_path, None)
        shell32.SHChangeNotify(SHCNE_ATTRIBUTES, flags, norm, None)
        shell32.SHChangeNotify(SHCNE_UPDATEITEM, flags, norm, None)
        parent = os.path.dirname(norm)
        if parent and parent != norm:
            parents.add(parent)
    for parent in parents:
        if os.path.exists(parent):
            shell32.SHChangeNotify(SHCNE_UPDATEDIR, flags, parent, None)


def refresh_icon_cache() -> None:
    """Bütün sistem ikon keşini yeniləmək üçün siqnal göndərir."""
    if not IS_WINDOWS:
        return
    ctypes.windll.shell32.SHChangeNotify(
        SHCNE_ASSOCCHANGED, SHCNF_IDLIST | SHCNF_FLUSHNOWAIT, None, None
    )


def apply_folder_color(
    folder_path: str,
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
    notify: bool = True,
    save_history: bool = True,
) -> str:
    """
    Qovluğa seçilmiş rəng, üslub və nişanı tətbiq edir.
    Yaradılan gizli ikon faylının yolunu qaytarır.
    """
    norm_folder = normalize_folder_arg(folder_path)
    if not norm_folder or not os.path.isdir(norm_folder):
        raise FileNotFoundError(f"Qovluq tapılmadı: {folder_path}")

    if not IS_WINDOWS:
        std_hex = normalize_hex(hex_color)
        style = style if style in STYLES else "win11"
        badge = badge if badge in BADGES else "none"
        out_png = apply_linux_folder_color(norm_folder, std_hex, style, badge)
        if save_history:
            record_history(norm_folder, std_hex, style, badge)
        return out_png

    if _is_drive_root(norm_folder):
        raise ValueError(
            "Disk kökünə (məsələn C:\\ və ya D:\\) qovluq rəngi tətbiq edilə bilməz. "
            "Zəhmət olmasa adi qovluq seçin."
        )

    std_hex = normalize_hex(hex_color)
    clean_hex = std_hex.lstrip("#").lower()
    style = style if style in STYLES else "win11"
    badge = badge if badge in BADGES else "none"

    nonce = secrets.token_hex(2)
    ico_filename = f"{ICON_PREFIX}{clean_hex}_{style}_{badge}_{nonce}.ico"
    ico_full_path = os.path.join(norm_folder, ico_filename)

    # Əvvəlcə yeni ikonu yaz (köhnəsini HƏLƏ silmə ki, Explorer sarı qovluğa düşməsin!)
    save_folder_ico(ico_full_path, hex_color=std_hex, style=style, badge=badge)
    ctypes.windll.kernel32.SetFileAttributesW(
        ico_full_path, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
    )

    ini_path = _ensure_unicode_desktop_ini(norm_folder)

    # Tam yol (absolute path) istifadə et: nisbi adlar (relative path) Windows 10/11-də
    # iconcache yenilənəndə və ya bir neçə dəfə açılıb-bağlananda standart sarı qovluğa qayıdır!
    fcs = SHFOLDERCUSTOMSETTINGS()
    fcs.dwSize = ctypes.sizeof(SHFOLDERCUSTOMSETTINGS)
    fcs.dwMask = FCSM_ICONFILE
    fcs.pszIconFile = ico_full_path
    fcs.cchIconFile = 0
    fcs.iIconIndex = 0

    hr = ctypes.windll.shell32.SHGetSetFolderCustomSettings(
        ctypes.byref(fcs), norm_folder, FCS_FORCEWRITE
    )
    need_fallback = hr != 0 or not os.path.exists(ini_path)
    if not need_fallback:
        try:
            ini_text = _read_ini_text(ini_path)
            if ico_full_path.lower() not in ini_text.lower():
                need_fallback = True
        except OSError:
            need_fallback = True
    if need_fallback:
        _fallback_write_desktop_ini(norm_folder, ico_full_path)

    if os.path.exists(ini_path):
        ctypes.windll.kernel32.SetFileAttributesW(
            ini_path, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
        )

    # Rəsmi Shell API (PathMakeSystemFolderW) + ReadOnly atributu — Explorer desktop.ini-ni heç vaxt atlamasın
    try:
        ctypes.windll.shlwapi.PathMakeSystemFolderW(norm_folder)
    except Exception:
        pass
    cur_attr = ctypes.windll.kernel32.GetFileAttributesW(norm_folder)
    if cur_attr != INVALID_FILE_ATTRIBUTES:
        ctypes.windll.kernel32.SetFileAttributesW(
            norm_folder, cur_attr | FILE_ATTRIBUTE_READONLY
        )

    # Yalnız desktop.ini yeniləndikdən sonra köhnə ikonları sil
    _clear_old_icons(norm_folder, keep_filename=ico_filename)

    if notify:
        _notify_explorer(norm_folder)
    if save_history:
        record_history(norm_folder, std_hex, style, badge)
    return ico_full_path


def _read_ini_text(ini_path: str) -> str:
    """Müxtəlif kodlaşdırmalarda (UTF-16 BOM, BOM-suz UTF-16LE, UTF-8, ANSI) olan desktop.ini-ni dəqiq oxuyur."""
    with open(ini_path, "rb") as f:
        raw = f.read()
    if not raw:
        return ""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="ignore")
    if b"\x00" in raw:
        return raw.decode("utf-16-le", errors="ignore")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeError:
            continue
    return ""


def _fallback_write_desktop_ini(folder_path: str, ico_filename: str) -> None:
    """Mövcud parametrləri (məs: LocalizedResourceName) itirmədən desktop.ini-ni yeniləyir."""
    ini_path = os.path.join(folder_path, "desktop.ini")
    existing_lines: List[str] = []
    if os.path.exists(ini_path):
        ctypes.windll.kernel32.SetFileAttributesW(ini_path, FILE_ATTRIBUTE_NORMAL)
        try:
            existing_lines = _read_ini_text(ini_path).splitlines()
        except OSError:
            existing_lines = []

    icon_line = f"IconResource={ico_filename},0"
    new_lines: List[str] = []
    in_shell_section = False
    found_section = False
    wrote_icon = False

    for line in existing_lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if in_shell_section and not wrote_icon:
                new_lines.append(icon_line)
                wrote_icon = True
            in_shell_section = stripped.lower() == "[.shellclassinfo]"
            if in_shell_section:
                found_section = True
            new_lines.append(line)
            continue

        if in_shell_section:
            low = stripped.lower()
            if low.startswith(("iconresource=", "iconfile=", "iconindex=")):
                if not wrote_icon:
                    new_lines.append(icon_line)
                    wrote_icon = True
                continue
        new_lines.append(line)

    if found_section and not wrote_icon:
        new_lines.append(icon_line)
    elif not found_section:
        if new_lines and new_lines[-1].strip():
            new_lines.append("")
        new_lines.extend(["[.ShellClassInfo]", icon_line])

    content = "\r\n".join(new_lines) + "\r\n"
    with open(ini_path, "w", encoding="utf-16-le") as f:
        f.write("\ufeff" + content)

    ctypes.windll.kernel32.SetFileAttributesW(
        ini_path, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
    )


def reset_folder_color(
    folder_path: str, notify: bool = True, update_history: bool = True
) -> None:
    """Qovluğu standart görünüşə qaytarır."""
    norm_folder = normalize_folder_arg(folder_path)
    if not norm_folder or not os.path.isdir(norm_folder):
        raise FileNotFoundError(f"Qovluq tapılmadı: {folder_path}")

    if not IS_WINDOWS:
        reset_linux_folder_color(norm_folder)
        if update_history:
            remove_from_history(norm_folder)
        return

    ini_path = _unlock_desktop_ini(norm_folder)

    fcs = SHFOLDERCUSTOMSETTINGS()
    fcs.dwSize = ctypes.sizeof(SHFOLDERCUSTOMSETTINGS)
    fcs.dwMask = FCSM_ICONFILE | FCSM_INFOTIP
    fcs.pszIconFile = None
    fcs.cchIconFile = 0
    fcs.iIconIndex = 0
    fcs.pszInfoTip = None
    fcs.cchInfoTip = 0
    ctypes.windll.shell32.SHGetSetFolderCustomSettings(
        ctypes.byref(fcs), norm_folder, FCS_FORCEWRITE
    )

    if os.path.exists(ini_path):
        try:
            text = _read_ini_text(ini_path)
            kept = []
            meaningful_keys = 0
            for ln in text.splitlines():
                st = ln.strip()
                low = st.lower()
                if low.startswith(("iconresource=", "iconfile=", "iconindex=", "infotip=")):
                    continue
                if st and not (st.startswith("[") and st.endswith("]")) and not st.startswith(";"):
                    meaningful_keys += 1
                kept.append(ln)
            ctypes.windll.kernel32.SetFileAttributesW(ini_path, FILE_ATTRIBUTE_NORMAL)
            if meaningful_keys == 0:
                os.remove(ini_path)
            else:
                with open(ini_path, "w", encoding="utf-16-le") as f:
                    f.write("\ufeff" + "\r\n".join(kept) + "\r\n")
                ctypes.windll.kernel32.SetFileAttributesW(
                    ini_path, FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM
                )
        except OSError:
            pass

    _clear_old_icons(norm_folder)

    if not os.path.exists(ini_path):
        cur_attr = ctypes.windll.kernel32.GetFileAttributesW(norm_folder)
        if cur_attr != INVALID_FILE_ATTRIBUTES and (cur_attr & FILE_ATTRIBUTE_READONLY):
            ctypes.windll.kernel32.SetFileAttributesW(
                norm_folder, cur_attr & ~FILE_ATTRIBUTE_READONLY
            )

    if notify:
        _notify_explorer(norm_folder)
    if update_history:
        remove_from_history(norm_folder)


def detect_folder_color(folder_path: str) -> Optional[Dict[str, str]]:
    """
    Qovluqda tətbiq edilmiş rəng olub-olmadığını yoxlayır.
    Varsa {'hex': '#RRGGBB', 'style': '...', 'badge': '...'} qaytarır.
    """
    norm_folder = normalize_folder_arg(folder_path)
    if not norm_folder or not os.path.isdir(norm_folder):
        return None
    if not IS_WINDOWS:
        return detect_linux_folder_color(norm_folder)
    pattern = os.path.join(glob.escape(norm_folder), f"{ICON_PREFIX}*.ico")
    matches = glob.glob(pattern)
    if not matches:
        return None
    if len(matches) > 1:
        matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)

    fname = os.path.basename(matches[0])
    body = fname[len(ICON_PREFIX) : -4]
    parts = body.split("_")
    if len(parts) >= 3 and len(parts[0]) == 6:
        try:
            hx = normalize_hex(parts[0])
        except ValueError:
            return None
        return {
            "hex": hx,
            "style": parts[1] if parts[1] in STYLES else "win11",
            "badge": parts[2] if parts[2] in BADGES else "none",
        }
    return None


# ---------------- Tarixçə və Tənzimləmələr ---------------- #

def _history_file() -> str:
    return os.path.join(get_app_data_dir(), "history.json")


def _settings_file() -> str:
    return os.path.join(get_app_data_dir(), "settings.json")


def load_history() -> List[Dict[str, Any]]:
    path = _history_file()
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict) and "path" in item]
    except Exception:
        pass
    return []


def record_history(folder_path: str, hex_color: str, style: str, badge: str) -> None:
    record_history_batch([(folder_path, hex_color, style, badge)])


def record_history_batch(entries: List[Tuple[str, str, str, str]]) -> None:
    if not entries:
        return
    updated_lows = {os.path.abspath(p).lower() for p, _, _, _ in entries}
    items = [
        i for i in load_history() if os.path.abspath(i.get("path", "")).lower() not in updated_lows
    ]
    new_records = [
        {
            "path": os.path.abspath(p),
            "hex": hx.upper(),
            "style": st,
            "badge": bd,
        }
        for p, hx, st, bd in entries
    ]
    items = (new_records + items)[:40]
    try:
        with open(_history_file(), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def remove_from_history(folder_path: str) -> None:
    remove_from_history_batch([folder_path])


def remove_from_history_batch(folder_paths: List[str]) -> None:
    if not folder_paths:
        return
    rem_set = {os.path.abspath(p).lower() for p in folder_paths}
    items = [i for i in load_history() if os.path.abspath(i.get("path", "")).lower() not in rem_set]
    try:
        with open(_history_file(), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_custom_colors() -> List[str]:
    """İstifadəçinin seçdiyi son özəl rəngləri qaytarır."""
    path = _settings_file()
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            raw = data.get("custom_colors", []) if isinstance(data, dict) else []
            out: List[str] = []
            for h in raw:
                try:
                    nh = normalize_hex(str(h))
                    if nh not in out:
                        out.append(nh)
                except ValueError:
                    continue
            return out[:9]
    except Exception:
        return []


def save_custom_color(hex_color: str) -> List[str]:
    """Özəl rəngi yadda saxlayır (maksimum 9 ədəd)."""
    nh = normalize_hex(hex_color)
    cols = [c for c in load_custom_colors() if c.upper() != nh.upper()]
    cols.insert(0, nh)
    cols = cols[:9]
    try:
        with open(_settings_file(), "w", encoding="utf-8") as f:
            json.dump({"custom_colors": cols}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return cols


# ---------------- Sağ Klik Menyusu (Context Menu) ---------------- #

def _build_launch_command(
    app_script_path: str, arg_placeholder: str, cli_flags: str = ""
) -> str:
    safe_arg = f"{arg_placeholder}." if arg_placeholder == "%V" else arg_placeholder
    extra = f" {cli_flags}" if cli_flags else ""
    if getattr(sys, "frozen", False):
        exe_path = os.path.abspath(sys.executable)
        return f'"{exe_path}"{extra} "{safe_arg}"'

    py_exe = sys.executable
    pyw_exe = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
    runner = pyw_exe if os.path.exists(pyw_exe) else py_exe
    script = os.path.abspath(app_script_path)
    return f'"{runner}" "{script}"{extra} "{safe_arg}"'


def _extract_quoted_paths(cmd: str) -> List[str]:
    return re.findall(r'"([^"]+)"', cmd)


def _delete_reg_tree(root_hive: int, sub_key: str) -> None:
    """Reyestr ağacını bütün alt açarları ilə birlikdə təhlükəsiz silir."""
    try:
        with winreg.OpenKey(root_hive, sub_key, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                    _delete_reg_tree(root_hive, f"{sub_key}\\{child}")
                except OSError:
                    break
        winreg.DeleteKey(root_hive, sub_key)
    except (FileNotFoundError, OSError):
        pass


def _is_classic_menu_installed(require_current_version: bool = False) -> bool:
    """Windows 10 kaskad sağ-klik alt-menyusunun tam və işlək qurulduğunu yoxlayır."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY_DIR) as anchor:
            ext_val, _ = winreg.QueryValueEx(anchor, "ExtendedSubCommandsKey")
            if str(ext_val) != EXTENDED_SUBKEY_DIR:
                return False
            if require_current_version:
                ver_val, _ = winreg.QueryValueEx(anchor, "MenuVersion")
                if str(ver_val) != CLASSIC_MENU_VERSION:
                    return False
        open_cmd_key = REGISTRY_CTX_DIR + r"\shell\99_open\command"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, open_cmd_key) as key:
            cmd, _ = winreg.QueryValueEx(key, "")
            quoted = _extract_quoted_paths(str(cmd))
            if not quoted or not os.path.exists(quoted[0]):
                return False
            if getattr(sys, "frozen", False):
                if os.path.abspath(quoted[0]).lower() != os.path.abspath(sys.executable).lower():
                    return False
            elif len(quoted) >= 3 and not quoted[1].startswith("%") and not os.path.exists(quoted[1]):
                return False
            return True
    except (FileNotFoundError, OSError):
        return False


def _uninstall_classic_menu() -> None:
    for tree in (REGISTRY_KEY_DIR, REGISTRY_KEY_BG, REGISTRY_CTX_DIR, REGISTRY_CTX_BG):
        _delete_reg_tree(winreg.HKEY_CURRENT_USER, tree)


def _install_classic_cascading_menu(app_script_path: str) -> None:
    """Windows 10 (və klassik Explorer menyusu) üçün HKEY_CURRENT_USER daxilində kaskad alt-menyu qurur."""
    _uninstall_classic_menu()

    menu_dir, host_exe = prepare_submenu_assets_and_helper(app_script_path)
    icons_dir = os.path.join(menu_dir, "icons")
    app_ico = os.path.join(menu_dir, "app_icon.ico")
    if not os.path.exists(app_ico):
        app_ico = get_app_icon_path()

    if getattr(sys, "frozen", False):
        main_icon_ref = f'"{os.path.abspath(sys.executable)}",0'
    else:
        main_icon_ref = f'"{app_ico}",0'

    targets = [
        (REGISTRY_KEY_DIR, EXTENDED_SUBKEY_DIR, REGISTRY_CTX_DIR, "%1"),
        (REGISTRY_KEY_BG, EXTENDED_SUBKEY_BG, REGISTRY_CTX_BG, "%V"),
    ]

    for anchor_key, ext_rel, ctx_base, arg_ph in targets:
        safe_arg = f"{arg_ph}." if arg_ph == "%V" else arg_ph

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, anchor_key) as key:
            winreg.SetValueEx(key, "MUIVerb", 0, winreg.REG_SZ, "Qovluq Rəngini Dəyiş")
            winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, main_icon_ref)
            winreg.SetValueEx(key, "ExtendedSubCommandsKey", 0, winreg.REG_SZ, ext_rel)
            winreg.SetValueEx(key, "MenuVersion", 0, winreg.REG_SZ, CLASSIC_MENU_VERSION)

        shell_base = ctx_base + r"\shell"

        for idx, (title, slug, hx) in enumerate(QUICK_MENU_COLORS, start=1):
            item_key = f"{shell_base}\\{idx:02d}_{slug}"
            color_ico = os.path.join(icons_dir, f"color_{slug}.ico")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, item_key) as ikey:
                winreg.SetValueEx(ikey, "MUIVerb", 0, winreg.REG_SZ, title)
                if os.path.exists(color_ico):
                    winreg.SetValueEx(ikey, "Icon", 0, winreg.REG_SZ, f'"{color_ico}",0')

            if host_exe:
                cmd_str = f'"{host_exe}" --apply {slug} "{safe_arg}"'
            else:
                cmd_str = _build_launch_command(app_script_path, arg_ph, f"--apply {hx}")

            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, item_key + r"\command") as ckey:
                winreg.SetValueEx(ckey, "", 0, winreg.REG_SZ, cmd_str)

        reset_key = f"{shell_base}\\90_reset"
        def_ico = os.path.join(icons_dir, "default_yellow.ico")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reset_key) as rkey:
            winreg.SetValueEx(rkey, "MUIVerb", 0, winreg.REG_SZ, "Standart Rəngə Qaytar")
            winreg.SetValueEx(rkey, "CommandFlags", 0, winreg.REG_DWORD, ECF_SEPARATORBEFORE)
            if os.path.exists(def_ico):
                winreg.SetValueEx(rkey, "Icon", 0, winreg.REG_SZ, f'"{def_ico}",0')

        if host_exe:
            rst_cmd = f'"{host_exe}" --reset "{safe_arg}"'
        else:
            rst_cmd = _build_launch_command(app_script_path, arg_ph, "--reset")

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reset_key + r"\command") as rckey:
            winreg.SetValueEx(rckey, "", 0, winreg.REG_SZ, rst_cmd)

        open_key = f"{shell_base}\\99_open"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, open_key) as okey:
            winreg.SetValueEx(
                okey, "MUIVerb", 0, winreg.REG_SZ, "Tətbiqi Aç (Özəl Rəng və Nişan…)"
            )
            winreg.SetValueEx(okey, "Icon", 0, winreg.REG_SZ, main_icon_ref)

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, open_key + r"\command") as ockey:
            winreg.SetValueEx(
                ockey, "", 0, winreg.REG_SZ, _build_launch_command(app_script_path, arg_ph)
            )


def is_context_menu_installed() -> bool:
    """Sağ klik menyusunun aktivliyini yoxlayır (Windows 11/10 və Linux)."""
    if not IS_WINDOWS:
        return is_linux_context_menu_installed()
    if is_win11_modern_menu_installed():
        return True
    return _is_classic_menu_installed()


def sync_context_menu_if_installed(app_script_path: str) -> None:
    """
    Əgər sağ klik menyusu aktivdirsə, açılışda gecikmə və ya ikon sayrışması yaratmadan
    yalnız lazım olduqda hədəf ünvanını yeniləyir.
    """
    if not IS_WINDOWS:
        return
    if is_win11_modern_menu_installed():
        prepare_submenu_assets_and_helper(app_script_path)
        _uninstall_classic_menu()
        return

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY_KEY_DIR):
            pass
    except (FileNotFoundError, OSError):
        return

    if _is_classic_menu_installed(require_current_version=True):
        return

    try:
        if is_windows_11():
            ok, _ = install_win11_modern_menu(app_script_path, allow_uac_prompt=False)
            if ok:
                _uninstall_classic_menu()
                return
        _install_classic_cascading_menu(app_script_path)
    except OSError:
        pass


def install_context_menu(app_script_path: str, allow_uac_prompt: bool = True) -> None:
    """Windows 11/10 və ya Linux (Nautilus/Nemo/Caja/Dolphin) sağ klik alt-menyusunu qurur."""
    if not IS_WINDOWS:
        install_linux_context_menu(app_script_path)
        return
    if is_windows_11():
        ok, _msg = install_win11_modern_menu(app_script_path, allow_uac_prompt=allow_uac_prompt)
        if ok:
            _uninstall_classic_menu()
            refresh_icon_cache()
            return

    _install_classic_cascading_menu(app_script_path)
    refresh_icon_cache()


def uninstall_context_menu() -> None:
    """Sağ klik menyusundan tamamilə silir (Windows və Linux)."""
    if not IS_WINDOWS:
        uninstall_linux_context_menu()
        return
    _uninstall_classic_menu()
    uninstall_win11_modern_menu()
    refresh_icon_cache()
