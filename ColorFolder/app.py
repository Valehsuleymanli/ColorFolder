"""
ColorFolder (v2.5) — Müasir və ultra-sürətli Windows 10/11 & Linux masaüstü tətbiqi.
Qovluqlara fərdi rəng, 3D üslub və nişan vermək üçün tam həll.
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import threading
import traceback
import tkinter as tk
import tkinter.font as tkfont
from tkinter import colorchooser, filedialog, messagebox, ttk
from typing import Callable, Dict, Iterable, List, Optional, Tuple

IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS:
    from ctypes import wintypes

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    _r = tk.Tk()
    _r.withdraw()
    messagebox.showerror(
        "ColorFolder",
        "Pillow kitabxanası tapılmadı.\n\nTerminalda bu əmri işlədin:\n\npython -m pip install pillow",
    )
    raise SystemExit(1)

from folder_manager import (
    apply_folder_color,
    batch_notify_explorer,
    detect_folder_color,
    get_app_data_dir,
    get_app_icon_path,
    install_context_menu,
    is_context_menu_installed,
    load_custom_colors,
    load_history,
    normalize_folder_arg,
    open_folder_in_file_manager,
    record_history_batch,
    refresh_icon_cache,
    remove_from_history_batch,
    reset_folder_color,
    save_custom_color,
    sync_context_menu_if_installed,
    uninstall_context_menu,
)
from icon_generator import (
    BADGES,
    PRESET_COLORS,
    STYLES,
    build_folder_ico_bytes,
    hex_to_rgb,
    normalize_hex,
    render_app_logo,
    render_folder_image,
)
if IS_WINDOWS:
    from hover_peek import (
        ensure_hover_peek_running,
        is_hover_peek_running,
        stop_hover_peek,
    )

APP_VERSION = "2.5"

# ------------------------------------------------------------------ #
#  Dizayn sistemi
#  Fikir: kartoteka şkafı. İnterfeys neytral metal/kağız tonlarındadır,
#  yeganə canlı rəng istifadəçinin seçdiyi qovluq rəngidir.
# ------------------------------------------------------------------ #
THEMES = {
    "light": dict(
        PANE="#E3E7E9", SHEET="#FAFBFB", CTRL="#FFFFFF", HOVER="#EDF0F1", LINE="#C5CDD1",
        INK="#1A2124", GRAPHITE="#536067", SEL="#CDD5D9",
        OK="#157347", ERR="#B4232F", FIELD_MIX=0.26,
    ),
    "dark": dict(
        PANE="#1F2528", SHEET="#293034", CTRL="#353E43", HOVER="#414B51", LINE="#465157",
        INK="#EFF2F3", GRAPHITE="#A9B4B9", SEL="#3C474D",
        OK="#5CC795", ERR="#FF8F98", FIELD_MIX=0.30,
    ),
}
DARK = False
PANE = SHEET = CTRL = HOVER = LINE = INK = GRAPHITE = SEL = OK = ERR = ""
FIELD_MIX = 0.0

FONT_HEAD = "Bahnschrift SemiBold"
FONT_UI = "Segoe UI"
FONT_UI_B = "Segoe UI Semibold"

STYLE_NAMES = {
    "win11": "Windows 11",
    "glossy": "Kristal",
    "glass": "Şəffaf",
    "xp": "Retro XP",
    "flat": "Minimal",
}
BADGE_NAMES = {
    "none": "Nişansız",
    "star": "Ulduz",
    "heart": "Ürək",
    "check": "Tamamlanıb",
    "important": "Vacib",
    "lock": "Şəxsi",
    "code": "Kod",
    "work": "İş",
    "media": "Media",
    "music": "Musiqi",
}
DEFAULT_FOLDER_HEX = "#FACC15"
PRESET_NAMES = {h.upper(): n for n, h in PRESET_COLORS}

SCALE = 1.0


def apply_theme(dark: bool) -> None:
    """Rəng tokenlərini seçir. Vidjetlər qurulmazdan əvvəl çağırılmalıdır."""
    globals().update(THEMES["dark" if dark else "light"], DARK=dark)


apply_theme(False)


def system_prefers_dark() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        ) as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def system_animations_enabled() -> bool:
    if not IS_WINDOWS:
        return True
    try:
        val = wintypes.BOOL(True)
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(val), 0)
        return bool(val.value)
    except Exception:
        return True


def px(v: float) -> int:
    return max(1, int(round(v * SCALE)))


# ------------------------------------------------------------------ #
#  Rəng hesablamaları və keşlənmiş formalar
# ------------------------------------------------------------------ #
def mix(a: str, b: str, t: float) -> str:
    """a rənginin t payı ilə b rənginin qarışığı."""
    ca, cb = hex_to_rgb(a), hex_to_rgb(b)
    return "#{:02X}{:02X}{:02X}".format(*(round(x * t + y * (1 - t)) for x, y in zip(ca, cb)))


def _luminance(hex_color: str) -> float:
    def lin(c: int) -> float:
        v = c / 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = hex_to_rgb(hex_color)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def text_on(bg: str) -> str:
    """Ağ mətn iri şrift üçün kifayət qədər kontrastlıdırsa (3:1) ağ, əks halda tünd."""
    return "#FFFFFF" if contrast(bg, "#FFFFFF") >= 3 else "#12181A"


_PHOTO_CACHE: Dict[tuple, ImageTk.PhotoImage] = {}


def _cached_photo(key: tuple, draw: Callable[[], Image.Image]) -> ImageTk.PhotoImage:
    photo = _PHOTO_CACHE.get(key)
    if photo is None:
        if len(_PHOTO_CACHE) > 400:
            _PHOTO_CACHE.clear()  # aktiv şəkillərin istinadını vidjetlər özü saxlayır
        photo = _PHOTO_CACHE[key] = ImageTk.PhotoImage(draw())
    return photo


def rounded_photo(w, h, r, fill, outline=None, ow=1) -> ImageTk.PhotoImage:
    w, h = max(4, int(w)), max(4, int(h))
    r = max(0, min(int(r), w // 2, h // 2))

    def draw() -> Image.Image:
        ss = 3
        img = Image.new("RGBA", (w * ss, h * ss), hex_to_rgb(outline or fill) + (0,))
        ImageDraw.Draw(img).rounded_rectangle(
            [0, 0, w * ss - 1, h * ss - 1], radius=r * ss, fill=fill,
            outline=outline, width=ow * ss if outline else 0,
        )
        return img.reduce(ss)

    return _cached_photo(("round", w, h, r, fill, outline, ow), draw)


def dot_photo(size: int, color: str, symbol: Optional[str] = None) -> ImageTk.PhotoImage:
    def draw() -> Image.Image:
        S = size * 4
        img = Image.new("RGBA", (S, S), hex_to_rgb(color) + (0,))
        d = ImageDraw.Draw(img)
        d.ellipse([0, 0, S - 1, S - 1], fill=color)
        fg = text_on(color)
        if symbol == "check":
            d.line(
                [(S * 0.28, S * 0.53), (S * 0.44, S * 0.68), (S * 0.74, S * 0.35)],
                fill=fg, width=int(S * 0.11), joint="curve",
            )
        elif symbol in ("error", "info"):
            bar, dot = ((0.23, 0.57), (0.66, 0.80)) if symbol == "error" else ((0.44, 0.78), (0.22, 0.36))
            d.rounded_rectangle([S * 0.44, S * bar[0], S * 0.56, S * bar[1]], radius=int(S * 0.05), fill=fg)
            d.ellipse([S * 0.43, S * dot[0], S * 0.57, S * dot[1]], fill=fg)
        return img.reduce(4)

    return _cached_photo(("dot", size, color, symbol), draw)


def drawer_folder_photo(w: int, h: int, color: str, checked: bool, mark_x: int) -> ImageTk.PhotoImage:
    """Siyirtmədə dik duran qovluq: sol üstündə dili olan vərəq."""

    def draw() -> Image.Image:
        ss = 3
        W, H = w * ss, h * ss
        r, lip, edge = px(5) * ss, px(6) * ss, px(1) * ss
        img = Image.new("RGBA", (W, H), hex_to_rgb(color) + (0,))
        d = ImageDraw.Draw(img)

        def sheet(inset: int, fill: str) -> None:
            d.rounded_rectangle([inset, inset, int(W * 0.46) - inset, H], radius=r, fill=fill)
            d.rounded_rectangle([inset, lip + inset, W - 1 - inset, H + r], radius=r, fill=fill)
            d.rectangle([inset, lip + r, inset + r, H], fill=fill)

        sheet(0, mix(color, "#000000", 0.72))
        sheet(edge, color)
        if checked:
            cx, cy, u = mark_x * ss, lip + px(15) * ss, px(5) * ss
            d.line(
                [(cx - u, cy), (cx - u * 0.25, cy + u * 0.75), (cx + u, cy - u * 0.7)],
                fill=text_on(color), width=px(2) * ss, joint="curve",
            )
        return img.reduce(ss)

    return _cached_photo(("drawer", w, h, color, checked, mark_x), draw)


# ------------------------------------------------------------------ #
#  Windows inteqrasiyası (Per-Monitor DPI V2, Dark Titlebar, Drag & Drop)
# ------------------------------------------------------------------ #
def _enable_high_dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _style_titlebar(window: tk.Misc) -> None:
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        val = ctypes.c_int(1 if DARK else 0)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
        r, g, b = hex_to_rgb(PANE)
        caption = ctypes.c_int(r | (g << 8) | (b << 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption))
    except Exception:
        pass


class Win32FileDropTarget:
    """Əlavə kitabxana olmadan pəncərəyə Explorer-dən qovluq sürüşdürüb-buraxma dəstəyi."""

    WM_DROPFILES = 0x0233
    GWLP_WNDPROC = -4

    def __init__(self, root: tk.Tk, on_drop: Callable[[List[str]], None]):
        self._root = root
        self._on_drop = on_drop
        self._hwnd: Optional[int] = None
        self._old_proc: Optional[int] = None
        self._wndproc_ref = None

        if sys.platform != "win32":
            return
        try:
            self._install()
        except Exception:
            pass

    def _install(self) -> None:
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(
            LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )

        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        SetWindowLongPtrW = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        SetWindowLongPtrW.restype = ctypes.c_void_p

        CallWindowProcW = user32.CallWindowProcW
        CallWindowProcW.argtypes = [
            ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        ]
        CallWindowProcW.restype = LRESULT

        DragAcceptFiles = shell32.DragAcceptFiles
        DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]

        DragQueryFileW = shell32.DragQueryFileW
        DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        DragQueryFileW.restype = wintypes.UINT

        DragFinish = shell32.DragFinish
        DragFinish.argtypes = [wintypes.HANDLE]

        self._SetWindowLongPtrW = SetWindowLongPtrW
        self._DragAcceptFiles = DragAcceptFiles

        self._root.update_idletasks()
        hwnd = user32.GetParent(self._root.winfo_id()) or self._root.winfo_id()
        self._hwnd = hwnd

        def _wndproc(h, msg, wp, lp):
            if msg == self.WM_DROPFILES:
                hdrop = wintypes.HANDLE(wp)
                paths: List[str] = []
                try:
                    count = DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                    for idx in range(count):
                        length = DragQueryFileW(hdrop, idx, None, 0) + 1
                        buf = ctypes.create_unicode_buffer(length)
                        DragQueryFileW(hdrop, idx, buf, length)
                        if buf.value:
                            paths.append(buf.value)
                finally:
                    DragFinish(hdrop)
                if paths:
                    self._root.after(1, lambda p=paths: self._on_drop(p))
                return 0
            return CallWindowProcW(self._old_proc, h, msg, wp, lp)

        self._wndproc_ref = WNDPROC(_wndproc)
        self._old_proc = SetWindowLongPtrW(
            hwnd, self.GWLP_WNDPROC, ctypes.cast(self._wndproc_ref, ctypes.c_void_p)
        )
        DragAcceptFiles(hwnd, True)

    def uninstall(self) -> None:
        if self._hwnd and self._old_proc:
            try:
                self._DragAcceptFiles(self._hwnd, False)
                self._SetWindowLongPtrW(self._hwnd, self.GWLP_WNDPROC, self._old_proc)
            except Exception:
                pass
            self._old_proc = None
            self._hwnd = None


# ------------------------------------------------------------------ #
#  Xüsusi vidjetlər
# ------------------------------------------------------------------ #
class Control(tk.Canvas):
    """Hover, basılma, klaviatura fokusu və Space ilə işləyən vidjetlərin əsası."""

    def __init__(self, master, w: int, h: int, parent_bg: str, command):
        super().__init__(
            master, width=w, height=h, bg=parent_bg, highlightthickness=0, bd=0,
            cursor="hand2", takefocus=1,
        )
        self._bw, self._bh = w, h
        self._cmd = command
        self._hover = self._pressed = self._focused = False
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda _e: self._set(pressed=True))
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<FocusIn>", lambda _e: self._set(focused=True))
        self.bind("<FocusOut>", lambda _e: self._set(focused=False))
        self.bind("<space>", lambda _e: self._invoke())
        self.bind("<Configure>", self._on_configure)

    def _set(self, **state) -> None:
        changed = False
        for k, v in state.items():
            if getattr(self, "_" + k) != v:
                setattr(self, "_" + k, v)
                changed = True
        if changed:
            self._draw()

    def _invoke(self) -> None:
        if callable(self._cmd):
            self._cmd()

    def _on_release(self, e) -> None:
        was = self._pressed
        self._set(pressed=False)
        if was and 0 <= e.x <= self._bw and 0 <= e.y <= self._bh:
            self._invoke()

    def _on_configure(self, e) -> None:
        if (e.width, e.height) != (self._bw, self._bh) and e.width > 4 and e.height > 4:
            self._bw, self._bh = e.width, e.height
            self._draw()

    def _draw(self) -> None:
        raise NotImplementedError


class Button(Control):
    """Mətn düyməsi. `hint` sağ kənarda göstərilən qısayoldur."""

    def __init__(
        self, master, text: str, command=None, *, parent_bg: str, bg: Optional[str] = None,
        hover_bg: Optional[str] = None, fg: Optional[str] = None, outline: Optional[str] = None,
        font=(FONT_UI_B, 9), height: int = 34, radius: int = 6, padx: int = 14, hint: str = "",
    ):
        self._font = tkfont.Font(root=master, font=font)
        self._text, self._padx, self._r = text, px(padx), px(radius)
        super().__init__(master, self._font.measure(text) + 2 * self._padx, px(height), parent_bg, command)
        self._img_id = self.create_image(0, 0, anchor="nw")
        self._txt_id = self.create_text(0, 0, text=text, font=self._font)
        self._hint_id = self.create_text(0, 0, text=hint, font=(FONT_UI, 9), anchor="e") if hint else None
        self.set_style(bg or CTRL, hover_bg or HOVER, fg or INK, outline if bg else LINE)

    def set_style(self, bg: str, hover_bg: str, fg: str, outline: Optional[str] = None) -> None:
        self._bg, self._hover_bg, self._fg, self._outline = bg, hover_bg, fg, outline
        self._draw()

    def set_text(self, text: str) -> None:
        self._text = text
        self.itemconfigure(self._txt_id, text=text)
        self._draw()

    def _draw(self) -> None:
        w, h = self._bw, self._bh
        # Fokus halqası düymənin öz mətn rəngindədir, ona görə hər fonda görünür
        outline, ow = (self._fg, px(2)) if self._focused else (self._outline, px(1))
        self._photo = rounded_photo(w, h, self._r, self._hover_bg if self._hover else self._bg, outline, ow)
        self.itemconfigure(self._img_id, image=self._photo)
        dy = 1 if self._pressed else 0
        self.coords(self._txt_id, w / 2, h / 2 + dy)
        self.itemconfigure(self._txt_id, fill=self._fg)
        if self._hint_id:
            room = w - self._font.measure(self._text) > px(200)
            self.coords(self._hint_id, w - self._padx, h / 2 + dy)
            self.itemconfigure(self._hint_id, fill=self._fg, state="normal" if room else "hidden")


class Switch(Control):
    """Vəziyyəti açıq göstərən açar: ad + sürüşən düymə."""

    def __init__(self, master, text: str, command, *, parent_bg: str):
        font = tkfont.Font(root=master, font=(FONT_UI, 9))
        self._tw, self._th = px(32), px(18)
        self._tx = font.measure(text) + px(8)
        self._on = False
        super().__init__(master, self._tx + self._tw + px(3), px(26), parent_bg, command)
        self._font = font
        self._lbl = self.create_text(0, px(13), text=text, anchor="w", font=font)
        self._track = self.create_image(self._tx, px(13), anchor="w")
        self._knob = self.create_image(0, px(13), anchor="center")
        self._draw()

    def set_on(self, value: bool) -> None:
        self._on = value
        self._draw()

    def _draw(self) -> None:
        edge = INK if (self._on or self._focused or self._hover) else GRAPHITE
        self._track_img = rounded_photo(
            self._tw, self._th, self._th // 2, INK if self._on else PANE, edge, px(2 if self._focused else 1)
        )
        self._knob_img = dot_photo(px(10), PANE if self._on else edge)
        self.itemconfigure(self._track, image=self._track_img)
        self.itemconfigure(self._knob, image=self._knob_img)
        self.coords(self._knob, self._tx + (self._tw - px(9) if self._on else px(9)), px(13))
        self.itemconfigure(self._lbl, fill=INK if (self._hover or self._focused) else GRAPHITE)


class Tile(Control):
    """Üslub və nişan üçün seçilə bilən plitə."""

    def __init__(self, master, w: int, h: int, *, parent_bg: str, command, title: str = "", on_hover=None):
        super().__init__(master, px(w), px(h), parent_bg, command)
        self._sel = False
        self._bg_id = self.create_image(0, 0, anchor="nw")
        self._icon_id = self.create_image(0, 0, anchor="center")
        self._title_id = self.create_text(0, 0, text=title, font=(FONT_UI, 9)) if title else None
        if on_hover:
            for ev, on in (("<Enter>", True), ("<FocusIn>", True), ("<Leave>", False), ("<FocusOut>", False)):
                self.bind(ev, lambda _e, on=on: on_hover(on), add="+")
        self._draw()

    def set_icon(self, pil_img: Image.Image) -> None:
        self._icon = ImageTk.PhotoImage(pil_img)
        self.itemconfigure(self._icon_id, image=self._icon)

    def set_selected(self, value: bool) -> None:
        self._set(sel=value)

    def _draw(self) -> None:
        w, h = self._bw, self._bh
        if self._sel:
            fill, out, ow = CTRL, INK, px(2)
        elif self._focused:
            fill, out, ow = HOVER, GRAPHITE, px(2)
        else:
            fill, out, ow = (HOVER if self._hover else SHEET), LINE, px(1)
        self._photo = rounded_photo(w, h, px(6), fill, out, ow)
        self.itemconfigure(self._bg_id, image=self._photo)
        self.coords(self._icon_id, w / 2, h * 0.39 if self._title_id else h / 2)
        if self._title_id:
            self.coords(self._title_id, w / 2, h - px(14))
            self.itemconfigure(self._title_id, fill=INK if self._sel else GRAPHITE)


class ColorDrawer:
    """Rəng palitrası: siyirtmədə dik duran qovluqlar. Seçilən qovluq yuxarı qalxır."""

    REST, HOVERED, PICKED = 42, 52, 68  # görünən hündürlük
    ZONE = 96  # etiketlə birlikdə səhnənin altında tutduğu yer

    def __init__(self, canvas: tk.Canvas, on_pick: Callable[[str], None], animate: bool):
        self.c = canvas
        self._on_pick = on_pick
        self._animate = animate
        self._colors: List[Tuple[str, str]] = []  # (ad, hex)
        self._items: List[int] = []
        self._photos: List[ImageTk.PhotoImage] = []
        self._xs: List[float] = []
        self._vis: List[float] = []
        self._hover = -1
        self._selected = ""
        self._focused = False
        self._w = self._h = 0
        self._sheet_w = 0
        self._job = None
        self._ring = canvas.create_rectangle(0, 0, 0, 0, outline=INK, width=px(2), state="hidden")
        self._label = canvas.create_text(0, 0, font=(FONT_UI_B, 9), anchor="s", state="hidden")
        canvas.bind("<Motion>", self._on_motion)
        canvas.bind("<Leave>", lambda _e: self._set_hover(-1))
        canvas.bind("<Button-1>", self._on_click)
        canvas.bind("<Left>", lambda _e: self._step(-1))
        canvas.bind("<Right>", lambda _e: self._step(1))
        canvas.bind("<FocusIn>", lambda _e: self._set_focus(True))
        canvas.bind("<FocusOut>", lambda _e: self._set_focus(False))

    def set_colors(self, colors: List[Tuple[str, str]]) -> None:
        if colors == self._colors:
            return
        self._colors = list(colors)
        self._hover = -1
        for it in self._items:
            self.c.delete(it)
        self._items = [self.c.create_image(0, 0, anchor="nw") for _ in colors]
        self._vis = [float(px(self.REST))] * len(colors)
        self._layout()

    def set_selected(self, hex_color: str) -> None:
        if hex_color.upper() != self._selected:
            self._selected = hex_color.upper()
            self._paint()
            self._move()

    def resize(self, w: int, h: int) -> None:
        if (w, h) != (self._w, self._h):
            self._w, self._h = w, h
            self._layout()

    def cancel(self) -> None:
        if self._job:
            self.c.after_cancel(self._job)
            self._job = None

    def _layout(self) -> None:
        n = len(self._colors)
        if not n or self._w < 50:
            return
        margin = px(28)
        extra = n > len(PRESET_COLORS)  # özəl rənglər kiçik ara ilə ayrılır
        pitch = (self._w - 2 * margin) / (n + 0.45 + (0.4 if extra else 0))
        self._pitch = pitch
        self._sheet_w = int(pitch * 1.45)
        self._xs = [
            margin + pitch * (i + (0.4 if i >= len(PRESET_COLORS) else 0)) for i in range(n)
        ]
        self._paint()
        self._vis = [float(self._target(i)) for i in range(n)]
        self._place()

    def _target(self, i: int) -> int:
        if self._colors[i][1] == self._selected:
            return px(self.PICKED)
        return px(self.HOVERED if i == self._hover else self.REST)

    def _paint(self) -> None:
        if not self._sheet_w:
            return
        self._photos = [
            drawer_folder_photo(
                self._sheet_w, px(self.PICKED + 6), hx, hx == self._selected, int(self._pitch / 2)
            )
            for _n, hx in self._colors
        ]
        for it, ph in zip(self._items, self._photos):
            self.c.itemconfigure(it, image=ph)

    def _place(self) -> None:
        for it, x, v in zip(self._items, self._xs, self._vis):
            self.c.coords(it, int(x), int(self._h - v))
        i = self._hover
        if i < 0 and self._focused:
            i = self._selected_index()
        if 0 <= i < len(self._xs):
            self.c.itemconfigure(self._label, text=self._colors[i][0], fill=INK, state="normal")
            self.c.coords(self._label, 0, 0)
            box = self.c.bbox(self._label)
            half = (box[2] - box[0]) / 2
            x = self._xs[i] + self._sheet_w * 0.23
            x = min(max(x, px(28) + half), self._w - px(28) - half)
            self.c.coords(self._label, x, self._h - self._target(i) - px(5))
            self.c.tag_raise(self._label)
        else:
            self.c.itemconfigure(self._label, state="hidden")

    def _move(self) -> None:
        if not self._xs:
            return
        if not self._animate:
            self._vis = [float(self._target(i)) for i in range(len(self._vis))]
            self._place()
        elif self._job is None:
            self._tick()

    def _tick(self) -> None:
        self._job = None
        moving = False
        for i, v in enumerate(self._vis):
            goal = self._target(i)
            if abs(goal - v) < 0.6:
                self._vis[i] = float(goal)
            else:
                self._vis[i] = v + (goal - v) * 0.38
                moving = True
        self._place()
        if moving:
            self._job = self.c.after(14, self._tick)

    def _index_at(self, x: int, y: int) -> int:
        for i in range(len(self._xs) - 1, -1, -1):
            if self._xs[i] <= x < self._xs[i] + self._sheet_w and y >= self._h - self._vis[i]:
                return i
        return -1

    def _on_motion(self, e) -> None:
        self._set_hover(self._index_at(e.x, e.y))

    def _set_hover(self, i: int) -> None:
        if i != self._hover:
            self._hover = i
            self.c.configure(cursor="hand2" if i >= 0 else "")
            self._place() if self._xs else None
            self._move()

    def _set_focus(self, on: bool) -> None:
        self._focused = on
        self.c.coords(self._ring, px(14), self._h - px(self.ZONE), self._w - px(14), self._h - 1)
        self.c.itemconfigure(self._ring, state="normal" if on else "hidden")
        self._place()

    def _on_click(self, e) -> None:
        i = self._index_at(e.x, e.y)
        if i >= 0:
            self._on_pick(self._colors[i][1])

    def _selected_index(self) -> int:
        return next((i for i, (_n, h) in enumerate(self._colors) if h == self._selected), -1)

    def _step(self, d: int) -> None:
        i = self._selected_index()
        n = len(self._colors)
        self._on_pick(self._colors[(i + d) % n if i >= 0 else 0][1])


class AutoScrollbar(ttk.Scrollbar):
    """Yalnız siyahı sığmayanda görünən sürüşdürmə zolağı."""

    def set(self, lo, hi) -> None:
        if float(lo) <= 0 and float(hi) >= 1:
            self.grid_remove()
        else:
            self.grid()
        super().set(lo, hi)


class Toast:
    """Pəncərənin yuxarısında onunla birlikdə hərəkət edən bildiriş."""

    KEY = "#010203"
    SYMBOLS = {"success": "check", "info": "info", "error": "error"}

    def __init__(self, root: tk.Tk):
        self.root = root
        self.win: Optional[tk.Toplevel] = None
        self.canvas: Optional[tk.Canvas] = None
        self.job = None
        self._size = (0, 0)
        self._font = tkfont.Font(root=root, family=FONT_UI_B, size=10)
        root.bind("<Unmap>", lambda _e: self.hide(), add="+")
        root.bind("<Configure>", lambda _e: self._reposition(), add="+")

    def _ensure_window(self) -> None:
        if self.win is not None and self.win.winfo_exists():
            return
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.overrideredirect(True)
        win.configure(bg=self.KEY)
        try:
            win.attributes("-transparentcolor", self.KEY)
            win.attributes("-topmost", True)
        except tk.TclError:
            pass
        c = tk.Canvas(win, width=10, height=10, bg=self.KEY, highlightthickness=0, bd=0)
        c.pack()
        win.bind("<Button-1>", lambda _e: self.hide())
        self.win = win
        self.canvas = c

    def _reposition(self) -> None:
        if self.win is None or not self.win.winfo_ismapped() or not self.root.winfo_ismapped():
            return
        w, h = self._size
        x = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_rooty() + px(12)
        try:
            self.win.geometry(f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            pass

    def _cancel_job(self) -> None:
        if self.job:
            try:
                self.root.after_cancel(self.job)
            except Exception:
                pass
            self.job = None

    def show(self, text: str, kind: str = "success") -> None:
        self._cancel_job()
        if not self.root.winfo_ismapped() or self.root.state() == "iconic":
            return
        self._ensure_window()
        assert self.win is not None and self.canvas is not None

        max_w = max(px(300), int(self.root.winfo_width() * 0.82))
        while self._font.measure(text) + px(60) > max_w and len(text) > 10:
            text = text[:-4] + "…"
        d, h = px(20), px(42)
        w = self._font.measure(text) + d + px(38)
        self._size = (w, h)

        # Bildiriş interfeysin tərsinə boyanır: açıq mövzuda tünd, tünddə açıq
        other = THEMES["light" if DARK else "dark"]
        mark = {"success": other["OK"], "error": other["ERR"]}.get(kind, other["GRAPHITE"])
        self.canvas.configure(width=w, height=h)
        self.canvas.delete("all")
        self._bg = rounded_photo(w, h, px(8), other["PANE"])
        self._dot = dot_photo(d, mark, self.SYMBOLS.get(kind, "info"))
        self.canvas.create_image(0, 0, image=self._bg, anchor="nw")
        self.canvas.create_image(px(13), h / 2, image=self._dot, anchor="w")
        self.canvas.create_text(
            px(23) + d, h / 2, text=text, anchor="w", fill=other["INK"], font=self._font
        )
        self.win.deiconify()
        self._reposition()
        self.job = self.root.after(2600, self.hide)

    def hide(self) -> None:
        self._cancel_job()
        if self.win is not None and self.win.winfo_exists():
            try:
                self.win.withdraw()
            except Exception:
                pass

    def destroy(self) -> None:
        self.hide()
        if self.win is not None:
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None


# ------------------------------------------------------------------ #
#  Əsas tətbiq
# ------------------------------------------------------------------ #
class ColorFolderApp:
    def __init__(self, root: tk.Tk, initial_folders: Optional[List[str]] = None):
        self.root = root
        root.title(f"ColorFolder {APP_VERSION}")
        root.configure(bg=PANE)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        logical_sh = sh / SCALE
        self._compact = logical_sh < 880

        w = min(px(1200), int(sw * 0.94))
        h = min(px(800 if not self._compact else 720), int(sh * 0.92))
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - px(18))}")
        root.minsize(min(px(1000), w), min(px(620), h))
        if logical_sh < 770:
            try:
                root.state("zoomed")
            except tk.TclError:
                pass

        try:
            if IS_WINDOWS:
                ico = get_app_icon_path()
                if os.path.exists(ico):
                    root.iconbitmap(default=ico)
            else:
                self._win_icon_ref = ImageTk.PhotoImage(render_app_logo(output_size=64))
                root.iconphoto(True, self._win_icon_ref)
        except Exception:
            pass
        _style_titlebar(root)

        # Vəziyyət
        self.selected_hex = PRESET_COLORS[8][1]
        self.selected_color_name = PRESET_COLORS[8][0]
        self.selected_style = "win11"
        self.selected_badge = "none"
        self._rendered_tile_hex: Optional[str] = None
        self._rendered_badge_style: Optional[str] = None
        self.folders: List[str] = []
        self.custom_colors: List[str] = load_custom_colors()

        self._refs: Dict[str, object] = {}
        self._tree_icons: Dict[str, ImageTk.PhotoImage] = {}
        self._style_tiles: Dict[str, Tile] = {}
        self._badge_tiles: Dict[str, Tile] = {}
        self._stage_job = None
        self._tile_job = None
        self._last_stage_sig: Optional[tuple] = None
        self._busy = False
        self._closed = False
        self._updating_hex_var = False

        self.hex_var = tk.StringVar(value=self.selected_hex)
        self.hex_var.trace_add("write", self._on_hex_typed_live)
        self.status_var = tk.StringVar(value="Hazırdır")

        self.toast = Toast(root)
        self._configure_ttk()
        self._build_footer()
        self._build_body()
        self._build_tree_context_menu()
        self._bind_shortcuts()

        # Win32 Drag & Drop
        self._drop_target = Win32FileDropTarget(root, self._on_files_dropped)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        if initial_folders:
            for p in initial_folders:
                clean = normalize_folder_arg(p)
                if clean and os.path.isdir(clean):
                    self._add_folder_to_list(clean)
            if len(self.folders) == 1:
                self._adopt_folder_design(self.folders[0], notify_toast=False)

        self._refresh_design(immediate_tiles=True)
        self._refresh_ctx_btn()
        if IS_WINDOWS:
            self._refresh_peek_btn()
        self._update_folder_state()

        # Açılışı ləngitməmək üçün sağ klik sinxronizasiyasını ilk kadrdan sonra icra et
        root.after(120, self._deferred_startup_sync)

    def _deferred_startup_sync(self) -> None:
        script_path = os.path.abspath(__file__)

        def _worker() -> None:
            try:
                sync_context_menu_if_installed(script_path)
            except Exception:
                return
            if not self._closed:
                try:
                    self.root.after(0, self._refresh_ctx_btn)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def _on_close(self) -> None:
        self._closed = True
        self.drawer.cancel()
        for job in (self._stage_job, self._tile_job):
            if job:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
        self.toast.destroy()
        if hasattr(self, "_drop_target"):
            self._drop_target.uninstall()
        self.root.destroy()

    # ---------------- Qısayollar və Kontekst Menyusu ---------------- #
    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self._on_add_folder())
        self.root.bind("<Control-O>", lambda _e: self._on_add_folder())
        self.root.bind("<Control-Return>", lambda _e: self._on_apply_color())
        self.root.bind("<F5>", lambda _e: self._on_refresh_cache())
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("<Control-a>", self._on_select_all)
        self.root.bind("<Control-A>", self._on_select_all)

    def _on_escape(self, _e=None) -> None:
        if self.tree.selection():
            self.tree.selection_remove(*self.tree.selection())
            self._update_apply_text()

    def _on_select_all(self, e) -> Optional[str]:
        if e.widget == self.hex_entry:
            return None
        items = self.tree.get_children()
        if items:
            self.tree.selection_set(items)
            self._update_apply_text()
        return "break"

    def _build_tree_context_menu(self) -> None:
        self.tree_menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=CTRL,
            fg=INK,
            activebackground=SEL,
            activeforeground=INK,
            font=(FONT_UI, 9),
            bd=1,
            relief="flat",
        )
        self.tree_menu.add_command(label="Explorer-də aç", command=self._on_open_in_explorer)
        self.tree_menu.add_command(
            label="Bu qovluğun dizaynını götür", command=self._on_copy_selected_folder_design
        )
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="Standarta qaytar", command=self._on_reset_color)
        self.tree_menu.add_command(label="Siyahıdan çıxar", command=self._on_remove_selected)

    def _on_tree_right_click(self, e) -> None:
        row = self.tree.identify_row(e.y)
        if row:
            if row not in self.tree.selection():
                self.tree.selection_set(row)
                self._update_apply_text()
            try:
                self.tree_menu.tk_popup(e.x_root, e.y_root)
            finally:
                self.tree_menu.grab_release()

    def _on_tree_left_click(self, e) -> None:
        row = self.tree.identify_row(e.y)
        if not row and self.tree.selection():
            self.tree.selection_remove(*self.tree.selection())
            self._update_apply_text()

    def _adopt_folder_design(self, folder_path: str, notify_toast: bool = True) -> None:
        info = detect_folder_color(folder_path)
        if not info:
            if notify_toast:
                self._set_status("Bu qovluq standart Windows rəngindədir.", "info")
            return
        self.selected_hex = info["hex"]
        self.selected_color_name = self._name_for_hex(info["hex"])
        if info["style"] in STYLES:
            self.selected_style = info["style"]
        if info["badge"] in BADGES:
            self.selected_badge = info["badge"]
        self._refresh_design()
        if notify_toast:
            self._set_status(f"«{os.path.basename(folder_path)}» dizaynı seçildi ({info['hex']}).", "info")

    def _on_copy_selected_folder_design(self) -> None:
        sel = self.tree.selection()
        if sel:
            self._adopt_folder_design(sel[0], notify_toast=True)

    # ---------------- Drag & Drop ---------------- #
    def _on_files_dropped(self, paths: List[str]) -> None:
        added = 0
        already = 0
        ignored_files = 0
        last_added = ""
        for raw in paths:
            clean = normalize_folder_arg(raw)
            if os.path.isdir(clean):
                if self._add_folder_to_list(clean, update_ui=False):
                    added += 1
                    last_added = clean
                else:
                    already += 1
            else:
                ignored_files += 1

        if added > 0:
            self._update_folder_state()
        if added == 1 and len(self.folders) == 1 and last_added:
            self._adopt_folder_design(last_added, notify_toast=False)

        if added > 0:
            self._set_status(f"{added} qovluq sürüşdürülərək əlavə edildi.", "success")
        elif already > 0:
            self._set_status("Sürüşdürülən qovluq artıq siyahıdadır.", "info")
        elif ignored_files > 0:
            self._set_status("Yalnız qovluqları sürüşdürüb buraxa bilərsiniz (faylları yox).", "error")

    # ---------------- ttk üslubları ---------------- #
    def _configure_ttk(self) -> None:
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure(
            "Folder.Treeview", background=PANE, fieldbackground=PANE, foreground=INK,
            borderwidth=0, rowheight=px(38), font=(FONT_UI, 10),
        )
        st.layout("Folder.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.map("Folder.Treeview", background=[("selected", SEL)], foreground=[("selected", INK)])
        st.configure(
            "Folder.Treeview.Heading", background=PANE, foreground=GRAPHITE,
            borderwidth=0, relief="flat", font=(FONT_UI, 9), padding=(px(4), px(6)),
        )
        st.map("Folder.Treeview.Heading", background=[("active", PANE)])
        st.layout("Slim.Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"}),
            ]}),
        ])
        bar = mix(GRAPHITE, PANE, 0.5)
        st.configure(
            "Slim.Vertical.TScrollbar", gripcount=0, background=bar, darkcolor=bar, lightcolor=bar,
            troughcolor=PANE, bordercolor=PANE, relief="flat", arrowsize=px(9),
        )
        st.map("Slim.Vertical.TScrollbar", **{
            k: [("active", GRAPHITE)] for k in ("background", "darkcolor", "lightcolor")
        })

    # ---------------- Alt zolaq: status və sistem açarları ---------------- #
    def _build_footer(self) -> None:
        bar = tk.Frame(self.root, bg=PANE)
        bar.pack(fill="x", side="bottom")
        tk.Frame(bar, bg=LINE, height=px(1)).pack(fill="x", side="top")
        inner = tk.Frame(bar, bg=PANE, padx=px(20), pady=px(7))
        inner.pack(fill="x")

        self.ctx_switch = Switch(inner, "Sağ klik menyusu", self._toggle_ctx, parent_bg=PANE)
        self.ctx_switch.pack(side="right")
        if IS_WINDOWS:
            self.peek_switch = Switch(inner, "Qovluq önizləməsi", self._toggle_peek, parent_bg=PANE)
            self.peek_switch.pack(side="right", padx=(0, px(20)))
        Button(
            inner, "İkonları yenilə", self._on_refresh_cache, parent_bg=PANE, bg=PANE, hover_bg=SEL,
            fg=GRAPHITE, font=(FONT_UI, 9), height=26, padx=8,
        ).pack(side="right", padx=(px(12), px(14)))

        self.status_lbl = tk.Label(
            inner, textvariable=self.status_var, bg=PANE, fg=GRAPHITE, font=(FONT_UI, 9), anchor="w",
        )
        self.status_lbl.pack(side="left", fill="x", expand=True)

    # ---------------- Gövdə ---------------- #
    def _build_body(self) -> None:
        body = tk.Frame(self.root, bg=PANE)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=37, uniform="col")
        body.columnconfigure(1, weight=63, uniform="col")
        body.rowconfigure(0, weight=1)

        left = tk.Frame(body, bg=PANE, padx=px(20), pady=px(18))
        left.grid(row=0, column=0, sticky="nsew")
        right = tk.Frame(body, bg=SHEET)
        right.grid(row=0, column=1, sticky="nsew")
        self._build_list(left)
        self._build_design(right)

    # ---------- Sol: qovluq siyahısı ---------- #
    def _build_list(self, p: tk.Frame) -> None:
        head = tk.Frame(p, bg=PANE)
        head.pack(fill="x")
        tk.Label(head, text="Qovluqlar", bg=PANE, fg=INK, font=(FONT_HEAD, 17), bd=0, padx=0).pack(side="left")
        self.count_lbl = tk.Label(head, bg=PANE, fg=GRAPHITE, font=(FONT_HEAD, 17), bd=0)
        self.count_lbl.pack(side="left", padx=(px(6), 0))

        row = tk.Frame(p, bg=PANE)
        row.pack(fill="x", pady=(px(12), px(8)))
        Button(
            row, "Qovluq əlavə et", self._on_add_folder, parent_bg=PANE, bg=INK,
            hover_bg=mix(INK, PANE, 0.85), fg=PANE,
        ).pack(side="left", padx=(0, px(6)))
        Button(row, "Alt qovluqlar", self._on_add_subfolders, parent_bg=PANE, padx=12).pack(
            side="left", padx=(0, px(6)))
        Button(row, "Tarixçə", self._on_load_history, parent_bg=PANE, padx=12).pack(side="left")

        self.row_actions = tk.Frame(p, bg=PANE)
        self.row_actions.pack(fill="x", side="bottom", pady=(px(8), 0))
        quiet = dict(parent_bg=PANE, bg=PANE, hover_bg=SEL, padx=8, height=30, font=(FONT_UI, 9))
        Button(self.row_actions, "Explorer-də aç" if IS_WINDOWS else "Qovluğu aç",
               self._on_open_in_explorer, **quiet).pack(side="left")
        Button(self.row_actions, "Siyahıdan çıxar", self._on_remove_selected, **quiet).pack(side="left")
        Button(self.row_actions, "Siyahını təmizlə", self._on_clear_folders, **quiet).pack(side="right")

        wrap = tk.Frame(p, bg=PANE)
        wrap.pack(fill="both", expand=True)
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            wrap, columns=("status", "path"), show="tree headings",
            selectmode="extended", style="Folder.Treeview",
        )
        self.tree.heading("#0", text="Ad", anchor="w")
        self.tree.heading("status", text="Rəng", anchor="w")
        self.tree.heading("path", text="Yer", anchor="w")
        self.tree.column("#0", width=px(170), minwidth=px(120), anchor="w")
        self.tree.column("status", width=px(100), minwidth=px(80), anchor="w")
        self.tree.column("path", width=px(110), minwidth=px(80), anchor="w")
        vsb = AutoScrollbar(wrap, orient="vertical", command=self.tree.yview, style="Slim.Vertical.TScrollbar")
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=vsb.set)

        self.tree.bind("<Double-1>", lambda _e: self._on_open_in_explorer())
        self.tree.bind("<Delete>", lambda _e: self._on_remove_selected())
        self.tree.bind("<Button-1>", self._on_tree_left_click, add="+")
        self.tree.bind("<Button-3>", self._on_tree_right_click)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_apply_text())

        # Boş vəziyyət: qırıq xətli buraxma sahəsi
        self.empty = tk.Canvas(wrap, bg=PANE, highlightthickness=0, bd=0, cursor="hand2")
        self._empty_box = self.empty.create_rectangle(0, 0, 0, 0, outline=GRAPHITE, dash=(6, 5))
        self._empty_icon = self.empty.create_image(0, 0)
        self._empty_t1 = self.empty.create_text(
            0, 0, text="Qovluqları bura sürüşdürün", fill=INK, font=(FONT_HEAD, 13))
        self._empty_t2 = self.empty.create_text(
            0, 0, text="Seçmək üçün klikləyin və ya Ctrl+O basın", fill=GRAPHITE, font=(FONT_UI, 9))
        self.empty.bind("<Button-1>", lambda _e: self._on_add_folder())
        self.empty.bind("<Configure>", self._layout_empty)

    def _layout_empty(self, e) -> None:
        cx, cy = e.width / 2, e.height / 2
        self.empty.coords(self._empty_box, 1, 1, e.width - 2, e.height - 2)
        self.empty.coords(self._empty_icon, cx, cy - px(36))
        self.empty.coords(self._empty_t1, cx, cy + px(28))
        self.empty.coords(self._empty_t2, cx, cy + px(52))

    # ---------- Sağ: səhnə və dizayn seçimi ---------- #
    def _build_design(self, p: tk.Frame) -> None:
        margin = px(28)

        act = tk.Frame(p, bg=SHEET)
        act.pack(fill="x", side="bottom", padx=margin, pady=(px(18), px(18)))
        Button(
            act, "Standarta qaytar", self._on_reset_color, parent_bg=SHEET, height=46, padx=18,
            font=(FONT_UI_B, 10),
        ).pack(side="right", padx=(px(10), 0))
        self.apply_btn = Button(
            act, "Rənglə", self._on_apply_color, parent_bg=SHEET, height=46, padx=18,
            font=(FONT_HEAD, 13), hint="Ctrl+Enter",
        )
        self.apply_btn.pack(side="left", fill="x", expand=True)

        opts = tk.Frame(p, bg=SHEET)
        opts.pack(fill="x", side="bottom", padx=margin, pady=(px(16), 0))

        self._option_label(opts, "Üslub")
        srow = tk.Frame(opts, bg=SHEET)
        srow.pack(fill="x", pady=(px(6), px(14)))
        keys = list(STYLES)
        for i, k in enumerate(keys):
            srow.columnconfigure(i, weight=1, uniform="style_col")
            t = Tile(
                srow, 90, 70 if self._compact else 78, parent_bg=SHEET, title=STYLE_NAMES[k],
                command=lambda k=k: self._select_style(k),
            )
            t.grid(row=0, column=i, sticky="ew", padx=(0, px(6) if i < len(keys) - 1 else 0))
            self._style_tiles[k] = t

        self.badge_hint = self._option_label(opts, "Nişan")
        brow = tk.Frame(opts, bg=SHEET)
        brow.pack(fill="x", pady=(px(6), 0))
        for i, k in enumerate(BADGES):
            brow.columnconfigure(i, weight=1, uniform="badge_col")
            t = Tile(
                brow, 46, 46 if self._compact else 52, parent_bg=SHEET,
                command=lambda k=k: self._select_badge(k), on_hover=lambda on, k=k: self._badge_hover(k, on),
            )
            t.grid(row=0, column=i, sticky="ew", padx=(0, px(6) if i < len(BADGES) - 1 else 0))
            self._badge_tiles[k] = t

        # Səhnə: fonu seçilmiş rəngə boyanır, altında rəng siyirtməsi durur
        self.stage = tk.Canvas(
            p, height=px(240), bg=SHEET, bd=0, takefocus=1, highlightthickness=0,
        )
        self.stage.pack(fill="both", expand=True, side="top")
        self._st_folder = self.stage.create_image(0, 0, anchor="w")
        self._st_name = self.stage.create_text(0, 0, anchor="w", fill=INK, font=(FONT_HEAD, 27))
        self._st_desc = self.stage.create_text(0, 0, anchor="w", fill=INK, font=(FONT_UI, 11))
        self.drawer = ColorDrawer(self.stage, self._set_active_color, system_animations_enabled())

        self._hexrow = tk.Frame(self.stage, bg=SHEET)
        self._hexbox = tk.Frame(
            self._hexrow, bg=CTRL, highlightbackground=LINE, highlightcolor=INK, highlightthickness=px(1),
        )
        self._hexbox.pack(side="left", fill="y")
        self.hex_entry = tk.Entry(
            self._hexbox, textvariable=self.hex_var, width=9, font=(FONT_UI_B, 10),
            bg=CTRL, fg=INK, insertbackground=INK, selectbackground=INK, selectforeground=PANE,
            relief="flat", bd=0, justify="center",
        )
        self.hex_entry.pack(side="left", fill="y", expand=True, padx=px(6))
        self.hex_entry.bind("<Return>", self._on_hex_entered)
        self.pick_btn = Button(
            self._hexrow, "Başqa rəng seç", self._on_pick_custom_color, parent_bg=SHEET, padx=12,
        )
        self.pick_btn.pack(side="left", padx=(px(8), 0))
        self._st_hex_win = self.stage.create_window(0, 0, anchor="w", window=self._hexrow)
        self.stage.bind("<Configure>", lambda _e: self._schedule_stage())

    def _option_label(self, parent, text: str) -> tk.Label:
        row = tk.Frame(parent, bg=SHEET)
        row.pack(fill="x")
        tk.Label(row, text=text, fg=INK, bg=SHEET, font=(FONT_HEAD, 11), bd=0, padx=0).pack(side="left")
        value = tk.Label(row, text="", fg=GRAPHITE, bg=SHEET, font=(FONT_UI, 10), bd=0)
        value.pack(side="left", padx=(px(8), 0))
        return value

    # ---------------- Səhnə ---------------- #
    def _schedule_stage(self) -> None:
        if self._stage_job:
            self.root.after_cancel(self._stage_job)
        self._stage_job = self.root.after(12, self._render_stage)

    def _render_stage(self) -> None:
        self._stage_job = None
        if self._closed:
            return
        w, h = self.stage.winfo_width(), self.stage.winfo_height()
        if w < 50 or h < 50:
            return
        self.drawer.resize(w, h)
        sig = (w, h, self.selected_hex, self.selected_style, self.selected_badge)
        if sig == self._last_stage_sig:
            return
        self._last_stage_sig = sig

        free = h - px(ColorDrawer.ZONE)
        size = max(px(72), min(free - px(20), int(w * 0.36), px(320)))
        mid = px(8) + free / 2
        self._refs["folder"] = ImageTk.PhotoImage(
            render_folder_image(self.selected_hex, self.selected_style, self.selected_badge, output_size=size)
        )
        x = px(28)
        self.stage.itemconfigure(self._st_folder, image=self._refs["folder"])
        self.stage.coords(self._st_folder, x, mid)
        tx = x + size + px(28)
        self.stage.coords(self._st_name, tx, mid - px(44))
        self.stage.coords(self._st_desc, tx, mid - px(8))
        self.stage.coords(self._st_hex_win, tx, mid + px(34))

    def _paint_field(self) -> None:
        """Səhnəni və əsas düyməni seçilmiş rəngə boyayır."""
        hx = self.selected_hex
        field = mix(hx, SHEET, FIELD_MIX)
        self.stage.configure(bg=field)
        self._hexrow.configure(bg=field)
        self.pick_btn.configure(bg=field)
        fg = text_on(hx)
        # Fona çox yaxın rənglərdə düymənin sərhədi itməsin
        edge = GRAPHITE if contrast(hx, SHEET) < 1.6 else None
        self.apply_btn.set_style(hx, mix(hx, "#000000" if fg == "#FFFFFF" else "#FFFFFF", 0.88), fg, edge)

    # ---------------- Dizayn yeniləməsi ---------------- #
    def _name_for_hex(self, hx: str) -> str:
        return PRESET_NAMES.get(hx.upper(), "Özəl rəng")

    def _refresh_design(self, update_entry: bool = True, immediate_tiles: bool = False) -> None:
        if update_entry:
            self._updating_hex_var = True
            try:
                self.hex_var.set(self.selected_hex)
            finally:
                self._updating_hex_var = False

        style = f"{STYLE_NAMES.get(self.selected_style, '')} üslubu"
        badge = BADGE_NAMES.get(self.selected_badge, "")
        self.stage.itemconfigure(self._st_name, text=self.selected_color_name)
        self.stage.itemconfigure(
            self._st_desc,
            text=f"{style}, nişansız" if self.selected_badge == "none" else f"{style}, «{badge}» nişanı",
        )
        self.badge_hint.configure(text=badge)

        self._paint_field()
        self._sync_drawer()
        self.drawer.set_selected(self.selected_hex)
        for k, t in self._style_tiles.items():
            t.set_selected(k == self.selected_style)
        for k, t in self._badge_tiles.items():
            t.set_selected(k == self.selected_badge)
        self._render_stage()

        # Plitə ikonları yalnız rəng və ya üslub dəyişdikdə yenilənir
        if self._tile_job:
            self.root.after_cancel(self._tile_job)
            self._tile_job = None
        if immediate_tiles:
            self._refresh_tile_icons()
        else:
            self._tile_job = self.root.after(6, self._refresh_tile_icons)

    def _sync_drawer(self) -> None:
        custom = [c.upper() for c in self.custom_colors if c.upper() not in PRESET_NAMES][:5]
        self.drawer.set_colors(
            [(n, h.upper()) for n, h in PRESET_COLORS] + [(f"Özəl {c}", c) for c in custom]
        )

    def _refresh_tile_icons(self) -> None:
        self._tile_job = None
        cur_hex = self.selected_hex.upper()
        cur_style = self.selected_style
        if self._rendered_tile_hex != cur_hex:
            for k, t in self._style_tiles.items():
                t.set_icon(render_folder_image(cur_hex, k, "none", output_size=px(40)))
        if self._rendered_tile_hex != cur_hex or self._rendered_badge_style != cur_style:
            for k, t in self._badge_tiles.items():
                t.set_icon(render_folder_image(cur_hex, cur_style, k, output_size=px(34 if self._compact else 38)))
        self._rendered_tile_hex = cur_hex
        self._rendered_badge_style = cur_style
        if not self.folders:
            self._update_empty_icon()

    def _update_empty_icon(self) -> None:
        self._refs["empty"] = ImageTk.PhotoImage(
            render_folder_image(self.selected_hex, self.selected_style, self.selected_badge, output_size=px(84))
        )
        self.empty.itemconfigure(self._empty_icon, image=self._refs["empty"])

    def _badge_hover(self, key: str, on: bool) -> None:
        self.badge_hint.configure(text=BADGE_NAMES[key if on else self.selected_badge])

    def _on_hex_typed_live(self, *_args) -> None:
        if self._updating_hex_var:
            return
        raw = self.hex_var.get().strip().lstrip("#")
        if len(raw) == 6:
            try:
                rgb = hex_to_rgb(raw)
            except ValueError:
                return
            clean = "#{:02X}{:02X}{:02X}".format(*rgb)
            if clean != self.selected_hex:
                self.selected_hex = clean
                self.selected_color_name = self._name_for_hex(clean)
                self._refresh_design(update_entry=False)

    def _set_active_color(self, hex_color: str, remember_custom: bool = False) -> None:
        try:
            clean = normalize_hex(hex_color)
        except ValueError:
            self._set_status(f"Yanlış HEX kodu: {hex_color}. Nümunə: #EF4444", "error")
            return
        if clean == self.selected_hex and not remember_custom:
            return
        self.selected_hex = clean
        self.selected_color_name = self._name_for_hex(clean)
        if remember_custom and clean.upper() not in PRESET_NAMES:
            self.custom_colors = save_custom_color(clean)
        self._refresh_design()

    def _on_hex_entered(self, _e=None) -> None:
        val = self.hex_var.get().strip()
        if val and not val.startswith("#"):
            val = "#" + val
        self._set_active_color(val, remember_custom=True)

    def _on_pick_custom_color(self) -> None:
        _, hx = colorchooser.askcolor(color=self.selected_hex, title="Qovluq üçün rəng seçin")
        if hx:
            self._set_active_color(hx.upper(), remember_custom=True)

    def _select_style(self, key: str) -> None:
        if key == self.selected_style:
            return
        self.selected_style = key
        if IS_WINDOWS:
            try:
                from win11_menu import save_active_menu_style
                save_active_menu_style(key)
            except Exception:
                pass
        self._refresh_design()

    def _select_badge(self, key: str) -> None:
        if key == self.selected_badge:
            return
        self.selected_badge = key
        self._refresh_design()

    # ---------------- Qovluq siyahısı ---------------- #
    def _mini_icon(self, hx: str, style: str, badge: str) -> ImageTk.PhotoImage:
        key = f"{hx}_{style}_{badge}"
        cached = self._tree_icons.get(key)
        if cached is not None:
            return cached
        if len(self._tree_icons) > 128:
            self._tree_icons.clear()
        photo = ImageTk.PhotoImage(
            render_folder_image(hx, style=style, badge=badge, output_size=px(24))
        )
        self._tree_icons[key] = photo
        return photo

    @staticmethod
    def _color_label(hx: str) -> str:
        return PRESET_NAMES.get(hx.upper(), hx.upper())

    @staticmethod
    def _location_label(path: str) -> str:
        """Ad ayrıca sütunda olduğu üçün yalnız üst qovluğun son hissəsi göstərilir."""
        parent = os.path.dirname(path)
        return os.path.basename(parent) or parent

    def _row_visuals(self, path: str) -> Tuple[ImageTk.PhotoImage, str]:
        info = detect_folder_color(path)
        if info:
            return self._mini_icon(info["hex"], info["style"], info["badge"]), self._color_label(info["hex"])
        return self._mini_icon(DEFAULT_FOLDER_HEX, "win11", "none"), "Standart"

    def _insert_tree_row(self, path: str) -> None:
        name = os.path.basename(path) or path
        icon, status = self._row_visuals(path)
        self.tree.insert("", "end", iid=path, text=f"  {name}", image=icon, values=(status, self._location_label(path)))

    def _add_folder_to_list(self, folder: str, update_ui: bool = True) -> bool:
        norm = normalize_folder_arg(folder)
        if not norm or not os.path.isdir(norm) or norm.lower() in {p.lower() for p in self.folders}:
            return False
        self.folders.append(norm)
        self._insert_tree_row(norm)
        if update_ui:
            self._update_folder_state()
        return True

    def _update_tree_rows_inplace(self, target_paths: Optional[Iterable[str]] = None) -> None:
        """Scroll mövqeyini və seçimi itirmədən yalnız dəyişən sətirləri yerindəcə yeniləyir."""
        missing = [p for p in self.folders if not os.path.isdir(p)]
        if missing:
            miss_set = set(missing)
            self.folders = [p for p in self.folders if p not in miss_set]
            for m in missing:
                if self.tree.exists(m):
                    self.tree.delete(m)

        paths_to_check = list(target_paths) if target_paths is not None else list(self.folders)
        for p in paths_to_check:
            if self.tree.exists(p) and os.path.isdir(p):
                icon, status = self._row_visuals(p)
                self.tree.item(p, image=icon, values=(status, self._location_label(p)))
        self._update_folder_state()

    def _update_folder_state(self) -> None:
        n = len(self.folders)
        self.count_lbl.configure(text=str(n) if n else "")
        if n == 0:
            self._update_empty_icon()
            self.empty.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.row_actions.pack_forget()
        else:
            self.empty.place_forget()
            if not self.row_actions.winfo_manager():
                self.row_actions.pack(fill="x", side="bottom", pady=(px(8), 0), before=self.tree.master)
        self._update_apply_text()

    def _update_apply_text(self) -> None:
        n_sel = len(self.tree.selection())
        n_all = len(self.folders)
        if n_all == 0:
            txt = "Qovluq seç və rənglə"
        elif n_sel:
            txt = f"Seçilmiş {n_sel} qovluğu rənglə"
        else:
            txt = f"{n_all} qovluğu rənglə"
        self.apply_btn.set_text(txt)

    def _on_add_folder(self) -> None:
        chosen = filedialog.askdirectory(title="Rəngləmək istədiyiniz qovluğu seçin")
        if chosen:
            if self._add_folder_to_list(chosen):
                self._set_status(f"Əlavə edildi: {os.path.abspath(chosen)}")
            else:
                self._set_status("Bu qovluq artıq siyahıdadır.", "info")

    def _on_add_subfolders(self) -> None:
        parent = filedialog.askdirectory(title="Alt qovluqları gətiriləcək əsas qovluğu seçin")
        if not parent:
            return
        added = 0
        try:
            for entry in sorted(os.scandir(parent), key=lambda e: e.name.lower()):
                if entry.is_dir() and not entry.name.startswith(".") and self._add_folder_to_list(
                    entry.path, update_ui=False
                ):
                    added += 1
        except OSError as exc:
            self._set_status(f"Qovluq oxuna bilmədi: {exc}", "error")
            return
        if added > 0:
            self._update_folder_state()
            self._set_status(
                f"«{os.path.basename(parent) or parent}» daxilindən {added} alt qovluq əlavə edildi.",
                "success",
            )
        else:
            self._set_status("Yeni alt qovluq tapılmadı.", "info")

    def _on_load_history(self) -> None:
        hist = load_history()
        if not hist:
            self._set_status("Tarixçə boşdur. Rənglədiyiniz qovluqlar burada saxlanacaq.", "info")
            return
        added = sum(
            1 for item in hist
            if os.path.isdir(item.get("path", "")) and self._add_folder_to_list(item["path"], update_ui=False)
        )
        if added > 0:
            self._update_folder_state()
            self._set_status(f"Tarixçədən {added} qovluq gətirildi.", "info")
        else:
            self._set_status("Tarixçədəki qovluqlar artıq siyahıdadır.", "info")

    def _on_remove_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            self._set_status("Əvvəlcə siyahıdan çıxarılacaq qovluğu seçin.", "info")
            return
        sel_set = set(sel)
        self.folders = [p for p in self.folders if p not in sel_set]
        self.tree.delete(*sel)
        self._update_folder_state()
        self._set_status(f"{len(sel)} qovluq siyahıdan çıxarıldı.")

    def _on_clear_folders(self) -> None:
        if not self.folders:
            return
        self.folders.clear()
        self.tree.delete(*self.tree.get_children())
        self._update_folder_state()
        self._set_status("Siyahı təmizləndi.")

    def _on_open_in_explorer(self) -> None:
        targets = self._get_targets(prompt=False)
        if targets and os.path.isdir(targets[0]):
            open_folder_in_file_manager(targets[0])

    def _get_targets(self, prompt: bool = True) -> List[str]:
        sel = list(self.tree.selection())
        if sel:
            return sel
        if self.folders:
            return list(self.folders)
        if prompt:
            chosen = filedialog.askdirectory(title="Rəngləmək istədiyiniz qovluğu seçin")
            if chosen:
                norm = normalize_folder_arg(chosen)
                self._add_folder_to_list(norm)
                return [norm]
        return []

    # ---------------- Tətbiq və sıfırlama (Arxa plan axını — 0 donma!) ---------------- #
    def _on_apply_color(self) -> None:
        if self._busy:
            self._set_status("Əməliyyat davam edir, bir saniyə gözləyin…", "info")
            return
        typed = self.hex_var.get().strip()
        if typed:
            if not typed.startswith("#"):
                typed = "#" + typed
            try:
                nh = normalize_hex(typed)
                if nh != self.selected_hex:
                    self._set_active_color(nh, remember_custom=True)
                elif nh.upper() not in PRESET_NAMES:
                    self.custom_colors = save_custom_color(nh)
                    self._sync_drawer()
            except ValueError:
                self._set_status(f"Yanlış HEX rəng kodu: {typed}", "error")
                return

        targets = self._get_targets()
        if not targets:
            return

        sel_hex = self.selected_hex
        sel_style = self.selected_style
        sel_badge = self.selected_badge
        sel_name = self._color_label(sel_hex)

        self._busy = True
        self.root.configure(cursor="watch")
        self._set_status(f"{len(targets)} qovluq rənglənir…", "neutral")

        def _worker() -> None:
            applied: List[str] = []
            errors: List[str] = []
            try:
                if IS_WINDOWS:
                    build_folder_ico_bytes(sel_hex, sel_style, sel_badge)
                for folder in targets:
                    try:
                        apply_folder_color(
                            folder,
                            sel_hex,
                            sel_style,
                            sel_badge,
                            notify=False,
                            save_history=False,
                        )
                        applied.append(folder)
                    except Exception as exc:
                        errors.append(f"• {folder}: {exc}")

                if applied:
                    record_history_batch([(p, sel_hex, sel_style, sel_badge) for p in applied])
                    batch_notify_explorer(applied)
                    if IS_WINDOWS and sel_badge != "none":
                        try:
                            from win11_menu import ensure_badge_menu_icons
                            ensure_badge_menu_icons(sel_style, sel_badge)
                        except Exception:
                            pass
            finally:
                if not self._closed:
                    self.root.after(0, lambda: _finish(applied, errors))

        def _finish(applied: List[str], errors: List[str]) -> None:
            self._busy = False
            if self._closed:
                return
            self.root.configure(cursor="")
            self._update_tree_rows_inplace(applied)
            if errors:
                messagebox.showwarning(
                    "Bəzi qovluqlarda xəta",
                    f"{len(applied)} qovluq rəngləndi, xətalar:\n\n" + "\n".join(errors[:6]),
                )
                self._set_status(f"{len(applied)} qovluq rəngləndi, {len(errors)} xəta.", "error")
            else:
                self._set_status(f"{len(applied)} qovluq rəngləndi: {sel_name}", "success")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_reset_color(self) -> None:
        if self._busy:
            self._set_status("Əməliyyat davam edir, bir saniyə gözləyin…", "info")
            return
        targets = self._get_targets()
        if not targets:
            return

        self._busy = True
        self.root.configure(cursor="watch")
        self._set_status(f"{len(targets)} qovluq sıfırlanır…", "neutral")

        def _worker() -> None:
            reset_ok: List[str] = []
            errors: List[str] = []
            try:
                for folder in targets:
                    try:
                        reset_folder_color(folder, notify=False, update_history=False)
                        reset_ok.append(folder)
                    except Exception as exc:
                        errors.append(f"• {folder}: {exc}")
                if reset_ok:
                    remove_from_history_batch(reset_ok)
                    batch_notify_explorer(reset_ok)
            finally:
                if not self._closed:
                    self.root.after(0, lambda: _finish(reset_ok, errors))

        def _finish(reset_ok: List[str], errors: List[str]) -> None:
            self._busy = False
            if self._closed:
                return
            self.root.configure(cursor="")
            self._update_tree_rows_inplace(reset_ok)
            if errors:
                messagebox.showwarning("Xəta", "Bəzi qovluqlar sıfırlanmadı:\n\n" + "\n".join(errors[:6]))
                self._set_status(f"{len(reset_ok)} qovluq sıfırlandı, {len(errors)} xəta.", "error")
            else:
                self._set_status(f"{len(reset_ok)} qovluq standart görünüşə qaytarıldı.", "success")

        threading.Thread(target=_worker, daemon=True).start()

    # ---------------- Sistem ---------------- #
    def _on_refresh_cache(self) -> None:
        refresh_icon_cache()
        self._update_tree_rows_inplace()
        msg = "Windows Explorer ikon keşi yeniləndi." if IS_WINDOWS else "Fayl meneceri ikonları yeniləndi."
        self._set_status(msg, "info")

    def _refresh_peek_btn(self) -> None:
        if IS_WINDOWS:
            self.peek_switch.set_on(is_hover_peek_running())

    def _toggle_peek(self) -> None:
        if not IS_WINDOWS or self._busy:
            return
        self._busy = True
        self.root.configure(cursor="watch")
        was_running = is_hover_peek_running()

        def _worker() -> None:
            ok, msg = True, ""
            if was_running:
                stop_hover_peek(remove_autostart=True)
            else:
                ok, msg = ensure_hover_peek_running(register_autostart=True)
            if not self._closed:
                self.root.after(0, lambda: _finish(ok, msg))

        def _finish(ok: bool, msg: str) -> None:
            self._busy = False
            if self._closed:
                return
            self.root.configure(cursor="")
            if was_running:
                self._set_status("Qovluq üzərində önizləmə dayandırıldı.", "info")
            elif ok:
                self._set_status(
                    "Qovluq Önizləmə aktivdir! İstənilən qovluğun üzərində ~0.5 saniyə dayanın.",
                    "success",
                )
            else:
                self._set_status(f"Önizləmə işə düşmədi: {msg}", "error")
            self._refresh_peek_btn()

        threading.Thread(target=_worker, daemon=True).start()

    def _refresh_ctx_btn(self) -> None:
        self.ctx_switch.set_on(is_context_menu_installed())

    def _toggle_ctx(self) -> None:
        if self._busy:
            self._set_status("Əməliyyat davam edir, bir saniyə gözləyin…", "info")
            return
        self._busy = True
        self.root.configure(cursor="watch")
        was_installed = is_context_menu_installed()
        script_path = os.path.abspath(__file__)
        self._set_status(
            "Sağ klik menyusu silinir…" if was_installed else "Sağ klik menyusu quraşdırılır…",
            "neutral",
        )

        def _worker() -> None:
            err: Optional[Exception] = None
            try:
                if was_installed:
                    uninstall_context_menu()
                else:
                    install_context_menu(script_path)
            except Exception as exc:
                err = exc
            finally:
                if not self._closed:
                    self.root.after(0, lambda: _finish(err))

        def _finish(err: Optional[Exception]) -> None:
            self._busy = False
            if self._closed:
                return
            self.root.configure(cursor="")
            if err is not None:
                messagebox.showerror("Sağ klik xətası", f"Sağ klik menyusu yenilənə bilmədi:\n{err}")
                return
            if was_installed:
                self._set_status("Sağ klik menyusundan silindi.", "info")
            else:
                if IS_WINDOWS:
                    ok_msg = "Hazırdır! İstənilən qovluğa sağ klikləyib birbaşa «Qovluq Rəngini Dəyiş» seçin."
                else:
                    ok_msg = "Hazırdır! Nautilus/Nemo/Dolphin-də qovluğa sağ klikləyib «ColorFolder» seçin."
                self._set_status(ok_msg, "success")
            self._refresh_ctx_btn()

        threading.Thread(target=_worker, daemon=True).start()

    def _set_status(self, message: str, kind: str = "neutral") -> None:
        self.status_var.set(message)
        self.status_lbl.configure(fg={"success": OK, "error": ERR}.get(kind, GRAPHITE))
        if kind in ("success", "error", "info"):
            self.toast.show(message, kind)


# ------------------------------------------------------------------ #
#  Giriş nöqtəsi
# ------------------------------------------------------------------ #
def _parse_cli() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ColorFolder")
    parser.add_argument("folders", nargs="*", help="Qovluq yolları")
    parser.add_argument("--apply", metavar="HEX", help="Pəncərəsiz rəng tətbiqi (məs: --apply #EF4444)")
    parser.add_argument("--style", default="win11", choices=list(STYLES.keys()))
    parser.add_argument("--badge", default="none", choices=list(BADGES.keys()))
    parser.add_argument("--reset", action="store_true", help="Standart rəngə qaytar")
    return parser.parse_args()


def _report_fatal(exc: BaseException) -> None:
    tb = traceback.format_exc()
    log_path = ""
    try:
        d = get_app_data_dir()
        log_path = os.path.join(d, "error.log")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(tb)
    except Exception:
        pass
    try:
        r = tk.Tk()
        r.withdraw()
        messagebox.showerror(
            "ColorFolder — Xəta",
            f"Tətbiq açılarkən xəta baş verdi:\n\n{exc}\n\nƏtraflı: {log_path}",
        )
        r.destroy()
    except Exception:
        print(tb, file=sys.stderr)


def main() -> int:
    global SCALE
    args = _parse_cli()

    if args.apply and args.folders:
        applied = []
        for folder in args.folders:
            apply_folder_color(
                folder, args.apply, style=args.style, badge=args.badge, notify=False, save_history=False
            )
            applied.append(folder)
        record_history_batch([(p, normalize_hex(args.apply), args.style, args.badge) for p in applied])
        batch_notify_explorer(applied)
        if IS_WINDOWS and args.badge != "none":
            try:
                from win11_menu import ensure_badge_menu_icons
                ensure_badge_menu_icons(args.style, args.badge)
            except Exception:
                pass
        return 0
    if args.reset and args.folders:
        reset_ok = []
        for folder in args.folders:
            reset_folder_color(folder, notify=False, update_history=False)
            reset_ok.append(folder)
        remove_from_history_batch(reset_ok)
        batch_notify_explorer(reset_ok)
        return 0

    try:
        _enable_high_dpi()
        apply_theme(system_prefers_dark())
        root = tk.Tk()
        SCALE = max(1.0, root.winfo_fpixels("1i") / 96.0)
        ColorFolderApp(root, initial_folders=args.folders)
        root.mainloop()
    except Exception as exc:
        _report_fatal(exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
