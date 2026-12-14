"""
ColorFolder — Linux Desktop İnteqrasiya Mühərriki.
GNOME (Nautilus), KDE Plasma (Dolphin), Cinnamon (Nemo), XFCE (Thunar) və MATE (Caja)
üçün qovluq ikonu dəyişmə (GIO metadata + .directory) və sağ klik alt-menyusu dəstəyi.
"""

from __future__ import annotations

import glob
import os
import pathlib
import secrets
import shlex
import shutil
import stat
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

from icon_generator import BADGES, STYLES, normalize_hex, save_app_png, save_folder_png

LINUX_ICON_PREFIX = ".colorfolder_"

LINUX_QUICK_COLORS: List[Tuple[str, str, str]] = [
    ("Al Qırmızı", "ef4444", "#EF4444"),
    ("Narıncı", "f97316", "#F97316"),
    ("Qızılı Sarı", "eab308", "#EAB308"),
    ("Yaşıl", "22c55e", "#22C55E"),
    ("Zümrüd", "10b981", "#10B981"),
    ("Səma Mavisi", "06b6d4", "#06B6D4"),
    ("Klassik Mavi", "3b82f6", "#3B82F6"),
    ("Bənövşəyi", "8b5cf6", "#8B5CF6"),
    ("Çəhrayı", "ec4899", "#EC4899"),
    ("Gecə Qarası", "1e293b", "#1E293B"),
]


def get_linux_data_dir() -> str:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    path = os.path.join(base, "ColorFolder")
    os.makedirs(path, exist_ok=True)
    return path


def get_linux_app_icon_path() -> str:
    png_path = os.path.join(get_linux_data_dir(), "app_icon.png")
    if not os.path.exists(png_path):
        try:
            save_app_png(png_path, output_size=256)
        except Exception:
            pass
    return png_path


def _clear_old_linux_icons(folder_path: str, keep_filename: Optional[str] = None) -> None:
    pattern = os.path.join(glob.escape(folder_path), f"{LINUX_ICON_PREFIX}*.png")
    keep_low = keep_filename.lower() if keep_filename else None
    for old_png in glob.glob(pattern):
        if keep_low and os.path.basename(old_png).lower() == keep_low:
            continue
        try:
            os.remove(old_png)
        except OSError:
            pass


def _write_kde_directory_file(folder_path: str, icon_rel_name: str) -> None:
    """KDE Dolphin / freedesktop.org .directory faylını mövcud açarları qoruyaraq yeniləyir."""
    dir_file = os.path.join(folder_path, ".directory")
    existing: List[str] = []
    if os.path.exists(dir_file):
        try:
            with open(dir_file, "r", encoding="utf-8", errors="ignore") as f:
                existing = f.read().splitlines()
        except OSError:
            existing = []

    icon_line = f"Icon=./{icon_rel_name}"
    out: List[str] = []
    in_entry = False
    found_entry = False
    wrote_icon = False

    for line in existing:
        st = line.strip()
        if st.startswith("[") and st.endswith("]"):
            if in_entry and not wrote_icon:
                out.append(icon_line)
                wrote_icon = True
            in_entry = st == "[Desktop Entry]"
            if in_entry:
                found_entry = True
            out.append(line)
            continue
        if in_entry and st.lower().startswith("icon="):
            if not wrote_icon:
                out.append(icon_line)
                wrote_icon = True
            continue
        out.append(line)

    if found_entry and not wrote_icon:
        out.append(icon_line)
    elif not found_entry:
        if out and out[-1].strip():
            out.append("")
        out.extend(["[Desktop Entry]", icon_line])

    with open(dir_file, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")


def _clean_kde_directory_file(folder_path: str) -> None:
    """Sıfırlama zamanı .directory faylındakı Icon= sətrini silir, boş qalarsa faylı təmizləyir."""
    dir_file = os.path.join(folder_path, ".directory")
    if not os.path.exists(dir_file):
        return
    try:
        with open(dir_file, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.read().splitlines()
        kept: List[str] = []
        meaningful = 0
        for ln in lines:
            st = ln.strip()
            if st.lower().startswith("icon="):
                continue
            if st and not (st.startswith("[") and st.endswith("]")) and not st.startswith("#"):
                meaningful += 1
            kept.append(ln)
        if meaningful == 0:
            os.remove(dir_file)
        else:
            with open(dir_file, "w", encoding="utf-8") as f:
                f.write("\n".join(kept) + "\n")
    except OSError:
        pass


def _run_gio(args: List[str]) -> bool:
    gio = shutil.which("gio")
    if not gio:
        return False
    try:
        res = subprocess.run([gio] + args, capture_output=True, text=True)
        return res.returncode == 0
    except OSError:
        return False


def apply_linux_folder_color(
    folder_path: str,
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
) -> str:
    """Linux qovluğuna gizli 256px PNG ikonu yazır və GIO + KDE .directory ilə tətbiq edir."""
    norm = os.path.abspath(folder_path)
    if not os.path.isdir(norm):
        raise FileNotFoundError(f"Qovluq tapılmadı: {folder_path}")
    if norm == "/":
        raise ValueError("Kök qovluğa (/) rəng tətbiq edilə bilməz.")

    std_hex = normalize_hex(hex_color)
    clean_hex = std_hex.lstrip("#").lower()
    style = style if style in STYLES else "win11"
    badge = badge if badge in BADGES else "none"

    nonce = secrets.token_hex(2)
    png_name = f"{LINUX_ICON_PREFIX}{clean_hex}_{style}_{badge}_{nonce}.png"
    png_full = os.path.join(norm, png_name)

    save_folder_png(png_full, hex_color=std_hex, style=style, badge=badge, output_size=256)
    _clear_old_linux_icons(norm, keep_filename=png_name)

    # 1. KDE Plasma / Dolphin (.directory)
    _write_kde_directory_file(norm, png_name)

    # 2. GNOME Nautilus / Cinnamon Nemo / MATE Caja / XFCE Thunar (GIO metadata)
    icon_uri = pathlib.Path(png_full).as_uri()
    _run_gio(["set", "-t", "string", norm, "metadata::custom-icon", icon_uri])

    # Fayl menecerinin yenilənməsi üçün mtime toxunuşu
    try:
        os.utime(norm, None)
    except OSError:
        pass
    return png_full


def reset_linux_folder_color(folder_path: str) -> None:
    """Linux qovluğunu standart görünüşə qaytarır."""
    norm = os.path.abspath(folder_path)
    if not os.path.isdir(norm):
        raise FileNotFoundError(f"Qovluq tapılmadı: {folder_path}")

    _run_gio(["set", "-t", "unset", norm, "metadata::custom-icon"])
    _clean_kde_directory_file(norm)
    _clear_old_linux_icons(norm)
    try:
        os.utime(norm, None)
    except OSError:
        pass


def detect_linux_folder_color(folder_path: str) -> Optional[Dict[str, str]]:
    norm = os.path.abspath(folder_path)
    if not os.path.isdir(norm):
        return None
    pattern = os.path.join(glob.escape(norm), f"{LINUX_ICON_PREFIX}*.png")
    matches = glob.glob(pattern)
    if not matches:
        return None
    if len(matches) > 1:
        matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)

    fname = os.path.basename(matches[0])
    body = fname[len(LINUX_ICON_PREFIX) : -4]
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


def open_folder_linux(folder_path: str) -> None:
    if os.path.isdir(folder_path):
        subprocess.Popen(
            ["xdg-open", folder_path],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


# ---------------- Linux Sağ Klik Alt-Menyusu (Nautilus, Nemo, Caja, Dolphin) ---------------- #

def _linux_launch_cmd_parts(app_script_path: str) -> List[str]:
    if getattr(sys, "frozen", False):
        return [os.path.abspath(sys.executable)]
    return [os.path.abspath(sys.executable), os.path.abspath(app_script_path)]


def _linux_shell_exec_prefix(app_script_path: str) -> str:
    return " ".join(shlex.quote(p) for p in _linux_launch_cmd_parts(app_script_path))


def _linux_script_dirs() -> List[str]:
    home = os.path.expanduser("~")
    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return [
        os.path.join(xdg_data, "nautilus", "scripts", "ColorFolder"),
        os.path.join(xdg_data, "nemo", "scripts", "ColorFolder"),
        os.path.join(xdg_data, "caja", "scripts", "ColorFolder"),
    ]


def _kde_servicemenu_paths() -> List[str]:
    home = os.path.expanduser("~")
    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return [
        os.path.join(xdg_data, "kio", "servicemenus", "colorfolder.desktop"),
        os.path.join(xdg_data, "kservices5", "ServiceMenus", "colorfolder.desktop"),
    ]


def _make_executable(path: str) -> None:
    try:
        st = os.stat(path)
        os.chmod(path, st.st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass


def is_linux_context_menu_installed() -> bool:
    for d in _linux_script_dirs():
        if os.path.isdir(d) and os.path.exists(os.path.join(d, "99 - ColorFolder Aç")):
            return True
    for p in _kde_servicemenu_paths():
        if os.path.exists(p):
            return True
    return False


def install_linux_context_menu(app_script_path: str) -> None:
    """
    Root/sudo tələb etmədən GNOME Nautilus, Cinnamon Nemo, MATE Caja (scripts alt-menyusu)
    və KDE Dolphin (ServiceMenu kaskad alt-menyusu) üçün sağ klik menyusu qurur.
    """
    exec_prefix = _linux_shell_exec_prefix(app_script_path)
    icon_png = get_linux_app_icon_path()

    # 1. Nautilus / Nemo / Caja üçün kaskad skriptlər qovluğu
    for sdir in _linux_script_dirs():
        os.makedirs(sdir, exist_ok=True)
        for idx, (title, _slug, hx) in enumerate(LINUX_QUICK_COLORS, start=1):
            sp = os.path.join(sdir, f"{idx:02d} - {title}")
            body = (
                "#!/usr/bin/env bash\n"
                f'{exec_prefix} --apply "{hx}" "$@"\n'
            )
            with open(sp, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
            _make_executable(sp)

        rst_p = os.path.join(sdir, "90 - Standart Rəngə Qaytar")
        with open(rst_p, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#!/usr/bin/env bash\n{exec_prefix} --reset \"$@\"\n")
        _make_executable(rst_p)

        open_p = os.path.join(sdir, "99 - ColorFolder Aç")
        with open(open_p, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#!/usr/bin/env bash\n{exec_prefix} \"$@\" &\n")
        _make_executable(open_p)

    # 2. KDE Dolphin (Plasma 5 & Plasma 6) kaskad ServiceMenu (.desktop)
    action_ids = [f"cf_{slug}" for _, slug, _ in LINUX_QUICK_COLORS] + ["_SEPARATOR_", "cf_reset", "cf_open"]
    lines = [
        "[Desktop Entry]",
        "Type=Service",
        "MimeType=inode/directory;",
        "X-KDE-Submenu=ColorFolder",
        f"Icon={icon_png}",
        "Actions=" + ";".join(action_ids) + ";",
        "",
    ]
    for title, slug, hx in LINUX_QUICK_COLORS:
        lines.extend(
            [
                f"[Desktop Action cf_{slug}]",
                f"Name={title}",
                f"Icon={icon_png}",
                f"Exec={exec_prefix} --apply {hx} %F",
                "",
            ]
        )
    lines.extend(
        [
            "[Desktop Action cf_reset]",
            "Name=Standart Rəngə Qaytar",
            "Icon=folder",
            f"Exec={exec_prefix} --reset %F",
            "",
            "[Desktop Action cf_open]",
            "Name=ColorFolder Aç (Özəl Rəng və Nişan…)",
            f"Icon={icon_png}",
            f"Exec={exec_prefix} %F",
            "",
        ]
    )
    kde_content = "\n".join(lines)
    for kpath in _kde_servicemenu_paths():
        os.makedirs(os.path.dirname(kpath), exist_ok=True)
        with open(kpath, "w", encoding="utf-8", newline="\n") as f:
            f.write(kde_content)
        _make_executable(kpath)

    # 3. Tətbiq menyusu (.desktop qısayolu)
    home = os.path.expanduser("~")
    xdg_data = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    app_desktop = os.path.join(xdg_data, "applications", "colorfolder.desktop")
    try:
        os.makedirs(os.path.dirname(app_desktop), exist_ok=True)
        with open(app_desktop, "w", encoding="utf-8", newline="\n") as f:
            f.write(
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=ColorFolder\n"
                "Comment=Qovluqlarınıza fərdi rəng, 3D üslub və nişan verin\n"
                f"Exec={exec_prefix} %F\n"
                f"Icon={icon_png}\n"
                "Categories=Utility;FileTools;\n"
                "Terminal=false\n"
            )
    except OSError:
        pass


def uninstall_linux_context_menu() -> None:
    for sdir in _linux_script_dirs():
        if os.path.isdir(sdir):
            shutil.rmtree(sdir, ignore_errors=True)
    for kpath in _kde_servicemenu_paths():
        if os.path.exists(kpath):
            try:
                os.remove(kpath)
            except OSError:
                pass
