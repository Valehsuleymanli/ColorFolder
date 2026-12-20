"""
ColorFolder (v2.5) — Müasir və ultra-sürətli Windows 10/11 & Linux masaüstü tətbiqi.
Qovluqlara fərdi rəng, 3D üslub və nişan vermək üçün tam həll.
"""

from __future__ import annotations

import argparse
import ctypes
import math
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
# ------------------------------------------------------------------ #
BG_APP = "#0B1020"
BG_CARD = "#121A2F"
BG_ELEV = "#1A2341"
BG_INPUT = "#0D1427"
BORDER = "#2A3558"
BORDER_SOFT = "#1E2845"
TEXT = "#F1F5F9"
TEXT_DIM = "#94A3C0"
TEXT_MUTED = "#64748B"
ACCENT = "#6366F1"
ACCENT_SOFT = "#A5B4FC"
SEL_BG = "#1E2456"
HOVER_BG = "#212C52"

ACCENT_GRAD = ("#6366F1", "#8B5CF6")
ACCENT_GRAD_H = ("#7C7FF7", "#A78BFA")
SUCCESS_GRAD = ("#10B981", "#14B8A6")
SUCCESS_GRAD_H = ("#34D399", "#2DD4BF")

STYLE_NAMES = {
    "win11": "Windows 11",
    "glossy": "Kristal",
    "glass": "Şəffaf",
    "xp": "Retro XP",
    "flat": "Minimal",
}
STYLE_SUBS = {
    "win11": "3D qradient",
    "glossy": "Parlaq şüşə",
    "glass": "Buzlu şəffaf",
    "xp": "Windows XP",
    "flat": "Mat və düz",
}
BADGE_NAMES = {
    "none": "Sadə",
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

SCALE = 1.0


def px(v: float) -> int:
    return max(1, int(round(v * SCALE)))


def _rgba(hex_color: str, a: int = 255) -> Tuple[int, int, int, int]:
    r, g, b = hex_to_rgb(hex_color)
    return (r, g, b, a)


# ------------------------------------------------------------------ #
#  Ultra-sürətli 9-dilimli (9-slice) yuvarlaq forma və effekt mühərriki
# ------------------------------------------------------------------ #
_IMG_CACHE: Dict[tuple, Image.Image] = {}
_TK_ROUNDED_CACHE: Dict[tuple, ImageTk.PhotoImage] = {}
_CORNER_CACHE: Dict[tuple, Tuple[Image.Image, Image.Image, Image.Image, Image.Image]] = {}
_GLOW_ALPHA_CACHE: Dict[int, Image.Image] = {}
_DOT_GRID_CACHE: Dict[Tuple[int, int, int], Image.Image] = {}
_CIRCLE_CACHE: Dict[tuple, Image.Image] = {}


def rounded_photo(w, h, r, fill=None, outline=None, ow=1, gradient=None) -> ImageTk.PhotoImage:
    """Yuvarlaq forma üçün keşlənmiş ImageTk.PhotoImage qaytarır (0 hover allocation!)."""
    w, h = max(4, int(w)), max(4, int(h))
    r = max(0, min(int(r), w // 2, h // 2))
    ow = max(0, int(ow)) if outline else 0
    key = (w, h, r, fill, outline, ow, gradient)
    cached = _TK_ROUNDED_CACHE.get(key)
    if cached is not None:
        return cached
    photo = ImageTk.PhotoImage(rounded_image(w, h, r, fill, outline, ow, gradient))
    if w * h <= 220_000:
        if len(_TK_ROUNDED_CACHE) > 260:
            _TK_ROUNDED_CACHE.clear()
        _TK_ROUNDED_CACHE[key] = photo
    return photo


def _get_9slice_corners(
    r: int, fill_rgba: Tuple[int, int, int, int], outline_rgba: Optional[Tuple[int, int, int, int]], ow: int
) -> Tuple[Image.Image, Image.Image, Image.Image, Image.Image]:
    """Künc qövslərini yalnız 1 dəfə 4x supersampling ilə çəkib 4 künc kəsiyi kimi keşləyir."""
    key = (r, fill_rgba, outline_rgba, ow)
    cached = _CORNER_CACHE.get(key)
    if cached is not None:
        return cached

    ss = 4
    box = 2 * r + 8
    B = box * ss
    mask = Image.new("L", (B, B), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, B - 1, B - 1], radius=r * ss, fill=255)
    tpl = Image.new("RGBA", (B, B), (0, 0, 0, 0))
    tpl.paste(Image.new("RGBA", (B, B), fill_rgba), (0, 0), mask)
    if outline_rgba and ow > 0:
        ImageDraw.Draw(tpl).rounded_rectangle(
            [0, 0, B - 1, B - 1], radius=r * ss, outline=outline_rgba, width=max(1, ow * ss)
        )
    small = tpl.resize((box, box), Image.Resampling.LANCZOS)
    tl = small.crop((0, 0, r, r))
    tr = small.crop((box - r, 0, box, r))
    bl = small.crop((0, box - r, r, box))
    br = small.crop((box - r, box - r, box, box))
    res = (tl, tr, bl, br)
    _CORNER_CACHE[key] = res
    return res


def rounded_image(w, h, r, fill=None, outline=None, ow=1, gradient=None) -> Image.Image:
    w, h = max(4, int(w)), max(4, int(h))
    r = max(0, min(int(r), w // 2, h // 2))
    ow = max(0, int(ow)) if outline else 0
    key = (w, h, r, fill, outline, ow, gradient)
    cached = _IMG_CACHE.get(key)
    if cached is not None:
        return cached

    # Böyük kartlar və düz rəngli düymələr üçün 9-slice üsulu (~80x daha sürətli!)
    if gradient is None and r >= 2 and w > 2 * r + 2 and h > 2 * r + 2:
        fill_rgba = _rgba(fill or BG_CARD)
        out_rgba = _rgba(outline) if outline else None
        tl, tr, bl, br = _get_9slice_corners(r, fill_rgba, out_rgba, ow)

        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle([r, 0, w - r - 1, h - 1], fill=fill_rgba)
        d.rectangle([0, r, r - 1, h - r - 1], fill=fill_rgba)
        d.rectangle([w - r, r, w - 1, h - r - 1], fill=fill_rgba)

        if out_rgba and ow > 0:
            d.rectangle([r, 0, w - r - 1, ow - 1], fill=out_rgba)
            d.rectangle([r, h - ow, w - r - 1, h - 1], fill=out_rgba)
            d.rectangle([0, r, ow - 1, h - r - 1], fill=out_rgba)
            d.rectangle([w - ow, r, w - 1, h - r - 1], fill=out_rgba)

        img.paste(tl, (0, 0))
        img.paste(tr, (w - r, 0))
        img.paste(bl, (0, h - r))
        img.paste(br, (w - r, h - r))

        if w * h <= 260_000:
            if len(_IMG_CACHE) > 400:
                _IMG_CACHE.clear()
            _IMG_CACHE[key] = img
        return img

    ss = 3 if w * h <= 90_000 else 2
    W, H = w * ss, h * ss
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=r * ss, fill=255)

    if gradient:
        c1, c2 = hex_to_rgb(gradient[0]), hex_to_rgb(gradient[1])
        grad = Image.linear_gradient("L").rotate(90).resize((W, H), Image.Resampling.BILINEAR)
        fill_img = Image.composite(
            Image.new("RGBA", (W, H), c2 + (255,)),
            Image.new("RGBA", (W, H), c1 + (255,)),
            grad,
        )
    else:
        fill_img = Image.new("RGBA", (W, H), _rgba(fill or BG_CARD))

    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.paste(fill_img, (0, 0), mask)
    if outline and ow > 0:
        ImageDraw.Draw(out).rounded_rectangle(
            [0, 0, W - 1, H - 1], radius=r * ss, outline=_rgba(outline), width=max(1, ow * ss)
        )
    img = out.resize((w, h), Image.Resampling.LANCZOS)

    if w * h <= 200_000:
        if len(_IMG_CACHE) > 400:
            _IMG_CACHE.clear()
        _IMG_CACHE[key] = img
    return img


def circle_image(size: int, c1: str, c2: Optional[str] = None, symbol: Optional[str] = None) -> Image.Image:
    size = max(8, int(size))
    ckey = (size, c1, c2, symbol)
    cached = _CIRCLE_CACHE.get(ckey)
    if cached is not None:
        return cached

    ss = 4
    S = size * ss
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, S - 1, S - 1], fill=255)
    if c2:
        grad = Image.linear_gradient("L").rotate(45, expand=False).resize((S, S))
        fill = Image.composite(Image.new("RGBA", (S, S), _rgba(c2)), Image.new("RGBA", (S, S), _rgba(c1)), grad)
    else:
        fill = Image.new("RGBA", (S, S), _rgba(c1))
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(fill, (0, 0), mask)

    if symbol:
        d = ImageDraw.Draw(out)
        fg = (255, 255, 255, 255)
        if symbol == "check":
            d.line(
                [(S * 0.28, S * 0.53), (S * 0.44, S * 0.68), (S * 0.74, S * 0.35)],
                fill=fg,
                width=max(3, int(S * 0.11)),
                joint="curve",
            )
        elif symbol == "error":
            d.rounded_rectangle([S * 0.44, S * 0.23, S * 0.56, S * 0.57], radius=int(S * 0.05), fill=fg)
            d.ellipse([S * 0.43, S * 0.66, S * 0.57, S * 0.80], fill=fg)
        elif symbol == "info":
            d.ellipse([S * 0.43, S * 0.22, S * 0.57, S * 0.36], fill=fg)
            d.rounded_rectangle([S * 0.44, S * 0.44, S * 0.56, S * 0.78], radius=int(S * 0.05), fill=fg)

    res = out.resize((size, size), Image.Resampling.LANCZOS)
    if len(_CIRCLE_CACHE) > 128:
        _CIRCLE_CACHE.clear()
    _CIRCLE_CACHE[ckey] = res
    return res


def radial_glow(diameter: int, hex_color: str, max_alpha: int = 95) -> Image.Image:
    """Kənarları tam sıfıra enən hamar radial Qaus parıltısı (sürətli LUT cədvəli ilə)."""
    diameter = max(16, int(diameter))
    alpha_mask = _GLOW_ALPHA_CACHE.get(diameter)
    if alpha_mask is None:
        s = 64
        m = Image.new("L", (s, s), 0)
        cx = (s - 1) / 2.0
        pix = []
        for y in range(s):
            dy = (y - cx) / cx
            for x in range(s):
                dx = (x - cx) / cx
                r2 = dx * dx + dy * dy
                if r2 >= 1.0:
                    pix.append(0)
                else:
                    pix.append(int(255 * math.exp(-3.2 * r2) * ((1.0 - r2) ** 1.5)))
        m.putdata(pix)
        alpha_mask = m.resize((diameter, diameter), Image.Resampling.BICUBIC)
        if len(_GLOW_ALPHA_CACHE) > 24:
            _GLOW_ALPHA_CACHE.clear()
        _GLOW_ALPHA_CACHE[diameter] = alpha_mask

    sc = max(0.0, min(1.0, max_alpha / 255.0))
    lut = [int(i * sc) for i in range(256)]
    img = Image.new("RGBA", (diameter, diameter), _rgba(hex_color))
    img.putalpha(alpha_mask.point(lut))
    return img


def _get_dot_grid(w: int, h: int, step: int) -> Image.Image:
    """Hero fonundakı nöqtə şəbəkəsini 1 dəfə yaradıb keşləyir."""
    key = (w, h, step)
    cached = _DOT_GRID_CACHE.get(key)
    if cached is not None:
        return cached
    dots = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    pts = [(x, y) for y in range(step, h, step) for x in range(step, w, step)]
    if pts:
        dd.point(pts, fill=(255, 255, 255, 18))
    if len(_DOT_GRID_CACHE) > 12:
        _DOT_GRID_CACHE.clear()
    _DOT_GRID_CACHE[key] = dots
    return dots


def h_gradient(w: int, h: int, stops) -> Image.Image:
    data = []
    for i in range(256):
        t = i / 255
        for j in range(len(stops) - 1):
            p0, c0 = stops[j]
            p1, c1 = stops[j + 1]
            if t <= p1 or j == len(stops) - 2:
                u = 0.0 if p1 == p0 else min(1.0, max(0.0, (t - p0) / (p1 - p0)))
                a, b = hex_to_rgb(c0), hex_to_rgb(c1)
                data.append(tuple(int(a[k] + (b[k] - a[k]) * u) for k in range(3)))
                break
    strip = Image.new("RGB", (256, 1))
    strip.putdata(data)
    return strip.resize((max(1, w), max(1, h)), Image.Resampling.BILINEAR).convert("RGBA")


def _is_light(hex_color: str) -> bool:
    r, g, b = hex_to_rgb(hex_color)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.68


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


def _enable_dark_titlebar(window: tk.Misc) -> None:
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        val = ctypes.c_int(1)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
        r, g, b = hex_to_rgb(BG_CARD)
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
class RoundButton(tk.Canvas):
    """Yuvarlaq künclü, qradientli, hover effektli sürətli düymə."""

    def __init__(
        self,
        master,
        text: str,
        command=None,
        *,
        parent_bg: str,
        bg: str = BG_ELEV,
        hover_bg: Optional[str] = None,
        fg: str = TEXT,
        hover_fg: Optional[str] = None,
        gradient=None,
        hover_gradient=None,
        outline: Optional[str] = BORDER,
        font=("Segoe UI Semibold", 10),
        height: int = 36,
        radius: int = 10,
        padx: int = 16,
        fill: bool = False,
    ):
        self._font = tkfont.Font(root=master, font=font)
        self._text = text
        self._padx = px(padx)
        self._fill = fill
        self._bh = px(height)
        self._bw = self._calc_w()
        super().__init__(
            master, width=self._bw, height=self._bh, bg=parent_bg,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self._cmd = command
        self._r = px(radius)
        self._hover = False
        self._pressed = False
        self.set_style(
            bg=bg, hover_bg=hover_bg, fg=fg, hover_fg=hover_fg,
            gradient=gradient, hover_gradient=hover_gradient, outline=outline, redraw=False,
        )

        self._img_id = self.create_image(0, 0, anchor="nw")
        self._txt_id = self.create_text(self._bw / 2, self._bh / 2, text=text, fill=fg, font=self._font)

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Configure>", self._on_configure)
        self._redraw()

    def _calc_w(self) -> int:
        return self._font.measure(self._text) + 2 * self._padx

    def set_style(
        self, *, bg=BG_ELEV, hover_bg=None, fg=TEXT, hover_fg=None,
        gradient=None, hover_gradient=None, outline=None, redraw=True
    ) -> None:
        self._bg = bg
        self._hover_bg = hover_bg or bg
        self._fg = fg
        self._hover_fg = hover_fg or fg
        self._grad = gradient
        self._hgrad = hover_gradient or gradient
        self._outline = outline
        if redraw:
            self._redraw()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self.itemconfigure(self._txt_id, text=text)
        if not self._fill:
            new_w = self._calc_w()
            if new_w != self._bw:
                self._bw = new_w
                self.configure(width=self._bw)
        self._redraw()

    def _redraw(self) -> None:
        w, h = max(4, self._bw), max(4, self._bh)
        hov = self._hover
        self._photo = rounded_photo(
            w, h, min(self._r, h // 2),
            fill=self._hover_bg if hov else self._bg,
            outline=None if (self._hgrad if hov else self._grad) else self._outline,
            gradient=self._hgrad if hov else self._grad,
        )
        self.itemconfigure(self._img_id, image=self._photo)
        self.coords(self._txt_id, w / 2, h / 2 + (1 if self._pressed else 0))
        self.itemconfigure(self._txt_id, fill=self._hover_fg if hov else self._fg)

    def _on_configure(self, e) -> None:
        if (e.width, e.height) != (self._bw, self._bh) and e.width > 4 and e.height > 4:
            self._bw, self._bh = e.width, e.height
            self._redraw()

    def _on_enter(self, _e) -> None:
        if not self._hover:
            self._hover = True
            self._redraw()

    def _on_leave(self, _e) -> None:
        if self._hover or self._pressed:
            self._hover = False
            self._pressed = False
            self._redraw()

    def _on_press(self, _e) -> None:
        self._pressed = True
        self._redraw()

    def _on_release(self, e) -> None:
        was = self._pressed
        self._pressed = False
        self._redraw()
        if was and 0 <= e.x <= self._bw and 0 <= e.y <= self._bh and callable(self._cmd):
            self._cmd()


class Card(tk.Canvas):
    """Yuvarlaq künclü 9-slice kart konteyneri (~0.35ms render)."""

    def __init__(
        self, master, *, parent_bg: str, fill: str = BG_CARD,
        border: str = BORDER_SOFT, radius: int = 18, pad: int = 18
    ):
        super().__init__(master, bg=parent_bg, highlightthickness=0, bd=0)
        self._fill, self._border = fill, border
        self._r, self._pad = px(radius), px(pad)
        self._bg_id = self.create_image(0, 0, anchor="nw")
        self.inner = tk.Frame(self, bg=fill)
        self._win = self.create_window(self._pad, self._pad, anchor="nw", window=self.inner)
        self._size = (0, 0)
        self._bg_job = None
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, e) -> None:
        if (e.width, e.height) == self._size:
            return
        self._size = (e.width, e.height)
        self.itemconfigure(
            self._win,
            width=max(1, e.width - 2 * self._pad),
            height=max(1, e.height - 2 * self._pad),
        )
        if e.width >= 8 and e.height >= 8:
            if self._bg_job:
                try:
                    self.after_cancel(self._bg_job)
                except Exception:
                    pass
            self._bg_job = self.after(14, self._redraw_bg)

    def _redraw_bg(self) -> None:
        self._bg_job = None
        w, h = self._size
        if w >= 8 and h >= 8:
            self._photo = rounded_photo(w, h, self._r, self._fill, self._border, 1)
            self.itemconfigure(self._bg_id, image=self._photo)


class Tile(tk.Canvas):
    """Ölçüyə uyğunlaşan seçilə bilən plitə (üslub və nişan seçimi üçün)."""

    def __init__(
        self, master, w: int, h: int, *, parent_bg: str, command,
        title: str = "", subtitle: str = "", radius: int = 12, on_hover=None, vertical: bool = False
    ):
        self._bw, self._bh = px(w), px(h)
        super().__init__(
            master, width=self._bw, height=self._bh, bg=parent_bg,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self._r = px(radius)
        self._cmd = command
        self._on_hover_cb = on_hover
        self._has_title = bool(title)
        self._has_sub = bool(subtitle)
        self._vertical = vertical
        self._sel = False
        self._hov = False
        self._bg_id = self.create_image(0, 0, anchor="nw")
        self._icon_id = self.create_image(self._bw / 2, self._bh / 2, anchor="center")
        self._title_id = None
        self._sub_id = None
        if title:
            self._title_id = self.create_text(
                0, 0, text=title, anchor="center" if vertical else "w",
                fill=TEXT, font=("Segoe UI Semibold", 9 if vertical else 10),
            )
            if subtitle and not vertical:
                self._sub_id = self.create_text(
                    0, 0, text=subtitle, anchor="w", fill=TEXT_MUTED, font=("Segoe UI", 8)
                )
        self._layout_items()
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Configure>", self._on_configure)
        self.bind("<Button-1>", lambda _e: self._cmd() if callable(self._cmd) else None)
        self._draw()

    def _layout_items(self) -> None:
        if self._has_title and self._vertical:
            self.coords(self._icon_id, self._bw / 2, self._bh * 0.38)
            if self._title_id:
                self.coords(self._title_id, self._bw / 2, self._bh * 0.78)
        elif self._has_title:
            self.coords(self._icon_id, self._bh / 2 + px(2), self._bh / 2)
            tx = self._bh + px(2)
            dy = px(8) if self._has_sub else 0
            if self._title_id:
                self.coords(self._title_id, tx, self._bh / 2 - dy)
            if self._sub_id:
                self.coords(self._sub_id, tx, self._bh / 2 + px(10))
        else:
            self.coords(self._icon_id, self._bw / 2, self._bh / 2)

    def _on_configure(self, e) -> None:
        if (e.width, e.height) != (self._bw, self._bh) and e.width > 4 and e.height > 4:
            self._bw, self._bh = e.width, e.height
            self._layout_items()
            if getattr(self, "_cfg_job", None):
                try:
                    self.after_cancel(self._cfg_job)
                except Exception:
                    pass
            self._cfg_job = self.after(14, self._draw)

    def set_icon(self, pil_img: Image.Image) -> None:
        self._icon = ImageTk.PhotoImage(pil_img)
        self.itemconfigure(self._icon_id, image=self._icon)

    def set_selected(self, value: bool) -> None:
        if value != self._sel:
            self._sel = value
            self._draw()

    def _draw(self) -> None:
        self._cfg_job = None
        if self._sel:
            fill, out, ow = SEL_BG, ACCENT, px(2)
        elif self._hov:
            fill, out, ow = HOVER_BG, BORDER, 1
        else:
            fill, out, ow = BG_ELEV, BORDER_SOFT, 1
        self._photo = rounded_photo(self._bw, self._bh, self._r, fill, out, ow)
        self.itemconfigure(self._bg_id, image=self._photo)
        if self._title_id:
            self.itemconfigure(self._title_id, fill=TEXT if self._sel else "#CBD5E1")
        if self._sub_id:
            self.itemconfigure(self._sub_id, fill=ACCENT_SOFT if self._sel else TEXT_MUTED)

    def _enter(self, _e) -> None:
        if not self._hov:
            self._hov = True
            self._draw()
        if self._on_hover_cb:
            self._on_hover_cb(True)

    def _leave(self, _e) -> None:
        if self._hov:
            self._hov = False
            self._draw()
        if self._on_hover_cb:
            self._on_hover_cb(False)


class Toast:
    """Pəncərənin altında pəncərə ilə birlikdə hərəkət edən təkrar-istifadəli sürətli bildiriş."""

    KEY = "#010203"
    KINDS = {
        "success": ("#10B981", "check"),
        "info": ("#6366F1", "info"),
        "error": ("#F43F5E", "error"),
    }

    def __init__(self, root: tk.Tk):
        self.root = root
        self.win: Optional[tk.Toplevel] = None
        self.canvas: Optional[tk.Canvas] = None
        self.job = None
        self._size = (0, 0)
        self._font = tkfont.Font(root=root, family="Segoe UI Semibold", size=10)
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
        y = self.root.winfo_rooty() + self.root.winfo_height() - h - px(52)
        try:
            self.win.geometry(f"{w}x{h}+{x}+{y}")
        except tk.TclError:
            pass

    def show(self, text: str, kind: str = "success") -> None:
        if self.job:
            try:
                self.root.after_cancel(self.job)
            except Exception:
                pass
            self.job = None
        if not self.root.winfo_ismapped() or self.root.state() == "iconic":
            return

        self._ensure_window()
        assert self.win is not None and self.canvas is not None

        accent, sym_kind = self.KINDS.get(kind, self.KINDS["info"])
        max_w = max(px(300), int(self.root.winfo_width() * 0.82))
        while self._font.measure(text) + px(82) > max_w and len(text) > 10:
            text = text[:-4] + "…"
        h = px(46)
        w = self._font.measure(text) + px(78)
        self._size = (w, h)

        self.canvas.configure(width=w, height=h)
        self.canvas.delete("all")
        self._bg = ImageTk.PhotoImage(rounded_image(w, h, h // 2, "#16203D", accent, 1))
        self.canvas.create_image(0, 0, image=self._bg, anchor="nw")
        d = px(26)
        self._dot = ImageTk.PhotoImage(circle_image(d, accent, symbol=sym_kind))
        self.canvas.create_image(px(12), h / 2, image=self._dot, anchor="w")
        self.canvas.create_text(
            px(12) + d + px(12), h / 2, text=text, anchor="w", fill=TEXT, font=self._font
        )

        self.win.deiconify()
        self._reposition()
        self.job = self.root.after(2600, self.hide)

    def hide(self) -> None:
        if self.job:
            try:
                self.root.after_cancel(self.job)
            except Exception:
                pass
            self.job = None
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
        root.title("ColorFolder")
        root.configure(bg=BG_APP)

        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        logical_sh = sh / SCALE
        self._compact = logical_sh < 880

        w = min(px(1220), int(sw * 0.94))
        h = min(px(830 if not self._compact else 745), int(sh * 0.92))
        root.geometry(f"{w}x{h}+{(sw - w) // 2}+{max(0, (sh - h) // 2 - px(18))}")
        root.minsize(min(px(1020), w), min(px(640), h))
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
        _enable_dark_titlebar(root)

        # Vəziyyət
        self.selected_hex = PRESET_COLORS[8][1]
        self.selected_color_name = PRESET_COLORS[8][0]
        self.selected_style = "win11"
        self.selected_badge = "none"
        self._rendered_tile_hex: Optional[str] = None
        self._rendered_badge_style: Optional[str] = None
        self._prev_selected_hex: Optional[str] = None
        self.folders: List[str] = []
        self.custom_colors: List[str] = load_custom_colors()

        self._refs: Dict[str, object] = {}
        self._tree_icons: Dict[str, ImageTk.PhotoImage] = {}
        self._swatch_imgs: Dict[str, ImageTk.PhotoImage] = {}
        self._swatches: Dict[str, tk.Label] = {}
        self._custom_swatch_lbls: List[tk.Label] = []
        self._style_tiles: Dict[str, Tile] = {}
        self._badge_tiles: Dict[str, Tile] = {}
        self._hover_swatch: Optional[str] = None
        self._hero_job = None
        self._tile_job = None
        self._fit_job = None
        self._last_hero_sig: Optional[tuple] = None
        self._busy = False
        self._closed = False
        self._hero_h = px(150 if self._compact else 184)
        self._hdr_size = (0, 0)
        self._updating_hex_var = False

        self.hex_var = tk.StringVar(value=self.selected_hex)
        self.hex_var.trace_add("write", self._on_hex_typed_live)
        self.status_var = tk.StringVar(
            value="Hazırdır — qovluqları pəncərəyə sürüşdürün və ya «+ Qovluq Əlavə Et» seçin."
        )

        self.toast = Toast(root)
        self._configure_ttk()
        self._build_header()
        self._build_statusbar()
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

        self._render_all_swatches_once()
        self._refresh_design(immediate_tiles=True)
        self._refresh_ctx_btn()
        if IS_WINDOWS:
            self._refresh_peek_btn()
        self._update_folder_state()

        root.update_idletasks()
        self._fit_hero_height()
        root.after(40, self._fit_hero_height)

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
        for widget, job in (
            (self.hero, self._hero_job),
            (self.root, self._tile_job),
            (self.root, self._fit_job),
        ):
            if job:
                try:
                    widget.after_cancel(job)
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
            bg=BG_ELEV,
            fg=TEXT,
            activebackground=ACCENT,
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9),
            bd=1,
            relief="flat",
        )
        self.tree_menu.add_command(label="📂  Explorer-də Aç", command=self._on_open_in_explorer)
        self.tree_menu.add_command(
            label="🎨  Bu Qovluğun Rəngini Seç", command=self._on_copy_selected_folder_design
        )
        self.tree_menu.add_separator()
        self.tree_menu.add_command(label="↺  Standart Rəngə Qaytar", command=self._on_reset_color)
        self.tree_menu.add_command(label="✕  Siyahıdan Çıxar", command=self._on_remove_selected)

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
            "Folder.Treeview", background=BG_INPUT, fieldbackground=BG_INPUT,
            foreground=TEXT, borderwidth=0, rowheight=px(36 if self._compact else 38),
            font=("Segoe UI", 10),
        )
        st.layout("Folder.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.map("Folder.Treeview", background=[("selected", SEL_BG)], foreground=[("selected", "#FFFFFF")])
        st.configure(
            "Folder.Treeview.Heading", background=BG_CARD, foreground=TEXT_MUTED,
            borderwidth=0, relief="flat", font=("Segoe UI Semibold", 9), padding=(px(10), px(7)),
        )
        st.map("Folder.Treeview.Heading", background=[("active", BG_ELEV)])
        st.configure(
            "Dark.Vertical.TScrollbar", gripcount=0, background="#2A3558",
            darkcolor="#2A3558", lightcolor="#2A3558", troughcolor=BG_INPUT,
            bordercolor=BG_INPUT, arrowcolor=TEXT_MUTED, relief="flat",
        )
        st.map("Dark.Vertical.TScrollbar", background=[("active", "#3B4877")])

    # ---------------- Başlıq ---------------- #
    def _build_header(self) -> None:
        hh = px(72 if self._compact else 82)
        self.header = tk.Canvas(self.root, height=hh, bg=BG_CARD, highlightthickness=0, bd=0)
        self.header.pack(fill="x", side="top")
        self._hdr_bg = self.header.create_image(0, 0, anchor="nw")

        logo_s = px(44 if self._compact else 50)
        self._refs["logo"] = ImageTk.PhotoImage(render_app_logo(output_size=logo_s))
        self.header.create_image(px(24), hh / 2, image=self._refs["logo"], anchor="w")
        tx = px(24) + logo_s + px(14)
        self.header.create_text(
            tx, hh / 2 - px(10), text="ColorFolder", anchor="w",
            fill=TEXT, font=("Segoe UI Bold", 16 if self._compact else 17),
        )
        self.header.create_text(
            tx, hh / 2 + px(13), anchor="w", fill=TEXT_DIM, font=("Segoe UI", 9),
            text="Qovluqlarınıza rəng, üslub və nişan verin — sürüşdürüb buraxın və ya bir kliklə seçin",
        )

        tools = tk.Frame(self.header, bg=BG_CARD)
        RoundButton(
            tools, "↻  İkonları Yenilə", self._on_refresh_cache, parent_bg=BG_CARD,
            bg=BG_ELEV, hover_bg=HOVER_BG, font=("Segoe UI Semibold", 9), height=34,
        ).pack(side="left", padx=(0, px(8)))
        if IS_WINDOWS:
            self.peek_btn = RoundButton(
                tools, "👁  Qovluq Önizləmə", self._toggle_peek,
                parent_bg=BG_CARD, font=("Segoe UI Semibold", 9), height=34,
            )
            self.peek_btn.pack(side="left", padx=(0, px(8)))
        self.ctx_btn = RoundButton(
            tools, "Sağ Klik Menyusuna Əlavə Et", self._toggle_ctx,
            parent_bg=BG_CARD, font=("Segoe UI Semibold", 9), height=34,
        )
        self.ctx_btn.pack(side="left")
        self._tools_win = self.header.create_window(0, hh / 2, anchor="e", window=tools)
        self.header.bind("<Configure>", self._on_header_configure)

    def _on_header_configure(self, e) -> None:
        if (e.width, e.height) == self._hdr_size or e.width < 20 or e.height < 20:
            return
        self._hdr_size = (e.width, e.height)
        self.header.coords(self._tools_win, e.width - px(24), e.height / 2)
        self._render_header(e.width, e.height)

    def _render_header(self, w: int, h: int) -> None:
        img = h_gradient(w, h, [(0, "#28286B"), (0.32, "#191E46"), (0.64, BG_CARD), (1, BG_CARD)])
        glow = radial_glow(px(280), "#8B5CF6", max_alpha=68)
        img.alpha_composite(glow, (-px(90), -px(140)))
        ImageDraw.Draw(img).line([(0, h - 1), (w, h - 1)], fill=_rgba(BORDER_SOFT), width=1)
        self._refs["hdr"] = ImageTk.PhotoImage(img)
        self.header.itemconfigure(self._hdr_bg, image=self._refs["hdr"])

    # ---------------- Status paneli ---------------- #
    def _build_statusbar(self) -> None:
        bar = tk.Frame(self.root, bg=BG_CARD)
        bar.pack(fill="x", side="bottom")
        tk.Frame(bar, bg=BORDER_SOFT, height=1).pack(fill="x", side="top")
        inner = tk.Frame(bar, bg=BG_CARD, padx=px(22), pady=px(6 if self._compact else 8))
        inner.pack(fill="x")
        self.status_dot = tk.Label(inner, text="●", bg=BG_CARD, fg=ACCENT, font=("Segoe UI", 9))
        self.status_dot.pack(side="left")
        self.status_lbl = tk.Label(
            inner, textvariable=self.status_var, bg=BG_CARD, fg=TEXT_DIM,
            font=("Segoe UI", 9), anchor="w",
        )
        self.status_lbl.pack(side="left", padx=(px(6), 0), fill="x", expand=True)
        tk.Label(
            inner, text=f"Ctrl+O: Qovluq  ·  Ctrl+Enter: Tətbiq  ·  v{APP_VERSION}",
            bg=BG_CARD, fg=TEXT_MUTED, font=("Segoe UI", 8),
        ).pack(side="right")

    # ---------------- Gövdə ---------------- #
    def _build_body(self) -> None:
        vpad = px(11 if self._compact else 15)
        body = tk.Frame(self.root, bg=BG_APP, padx=px(16), pady=vpad)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=9, uniform="col")
        body.columnconfigure(1, weight=11, uniform="col")
        body.rowconfigure(0, weight=1)

        cpad = 14 if self._compact else 18
        left = Card(body, parent_bg=BG_APP, pad=cpad)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(8)))
        right = Card(body, parent_bg=BG_APP, pad=cpad)
        right.grid(row=0, column=1, sticky="nsew", padx=(px(8), 0))

        self._build_left(left.inner)
        self._build_right(right.inner)

    def _section_title(self, parent, num: str, text: str) -> tk.Frame:
        f = tk.Frame(parent, bg=BG_CARD)
        key = f"num{num}"
        self._refs[key] = ImageTk.PhotoImage(circle_image(px(25), *ACCENT_GRAD))
        tk.Label(
            f, image=self._refs[key], text=num, compound="center", fg="white", bg=BG_CARD,
            font=("Segoe UI Bold", 10), bd=0,
        ).pack(side="left")
        tk.Label(
            f, text=text, fg=TEXT, bg=BG_CARD,
            font=("Segoe UI Bold", 12 if self._compact else 13),
        ).pack(side="left", padx=(px(10), 0))
        return f

    def _caption_row(self, parent, text: str) -> tk.Label:
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x")
        tk.Label(row, text=text, fg=TEXT_MUTED, bg=BG_CARD, font=("Segoe UI Bold", 8)).pack(side="left")
        right = tk.Label(row, text="", fg=ACCENT_SOFT, bg=BG_CARD, font=("Segoe UI Semibold", 9))
        right.pack(side="right")
        return right

    def _secondary_btn(self, parent, text, cmd, parent_bg=BG_CARD, **kw) -> RoundButton:
        opts = dict(
            parent_bg=parent_bg, bg=BG_ELEV, hover_bg=HOVER_BG,
            font=("Segoe UI Semibold", 9), height=32 if self._compact else 34,
        )
        opts.update(kw)
        return RoundButton(parent, text, cmd, **opts)

    def _primary_btn(self, parent, text, cmd, parent_bg=BG_CARD, **kw) -> RoundButton:
        opts = dict(
            parent_bg=parent_bg, gradient=ACCENT_GRAD, hover_gradient=ACCENT_GRAD_H,
            fg="#FFFFFF", font=("Segoe UI Semibold", 9), height=32 if self._compact else 34,
        )
        opts.update(kw)
        return RoundButton(parent, text, cmd, **opts)

    # ---------- Sol panel: qovluqlar ---------- #
    def _build_left(self, p: tk.Frame) -> None:
        head = tk.Frame(p, bg=BG_CARD)
        head.pack(fill="x")
        self._section_title(head, "1", "Qovluqları seçin").pack(side="left")
        self.count_lbl = tk.Label(
            head, text="0 qovluq", bg=BG_ELEV, fg=TEXT_DIM,
            font=("Segoe UI Semibold", 9), padx=px(10), pady=px(3),
        )
        self.count_lbl.pack(side="right")

        hint = tk.Label(
            p, bg=BG_CARD, fg=TEXT_DIM, font=("Segoe UI", 9), justify="left", anchor="w",
            text="Qovluqları bura sürüşdürün və ya düymə ilə əlavə edin. Sətir seçilməsə rəng hamısına tətbiq olunur.",
        )
        hint.pack(fill="x", pady=(px(6), px(10)))
        hint.bind("<Configure>", lambda e: hint.configure(wraplength=max(50, e.width)))

        row = tk.Frame(p, bg=BG_CARD)
        row.pack(fill="x", pady=(0, px(10)))
        self._primary_btn(row, "+  Qovluq Əlavə Et", self._on_add_folder, padx=13).pack(side="left", padx=(0, px(6)))
        self._secondary_btn(row, "Alt Qovluqlar", self._on_add_subfolders, padx=12).pack(side="left", padx=(0, px(6)))
        self._secondary_btn(row, "Tarixçə", self._on_load_history, padx=12).pack(side="left")

        bot = tk.Frame(p, bg=BG_CARD)
        bot.pack(fill="x", side="bottom", pady=(px(10), 0))
        self._secondary_btn(bot, "Explorer-də Aç", self._on_open_in_explorer, padx=12).pack(side="left", padx=(0, px(6)))
        self._secondary_btn(bot, "Siyahıdan Çıxar", self._on_remove_selected, padx=12).pack(side="left")
        self._secondary_btn(bot, "Təmizlə", self._on_clear_folders, hover_fg="#FDA4AF", padx=12).pack(side="right")

        wrap = tk.Frame(p, bg=BG_INPUT, highlightbackground=BORDER_SOFT, highlightthickness=1)
        wrap.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(
            wrap, columns=("status", "path"), show="tree headings",
            selectmode="extended", style="Folder.Treeview",
        )
        self.tree.heading("#0", text="  QOVLUQ", anchor="w")
        self.tree.heading("status", text="RƏNG", anchor="w")
        self.tree.heading("path", text="YOL", anchor="w")
        self.tree.column("#0", width=px(165), minwidth=px(115), anchor="w")
        self.tree.column("status", width=px(90), minwidth=px(76), anchor="w")
        self.tree.column("path", width=px(195), minwidth=px(115), anchor="w")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview, style="Dark.Vertical.TScrollbar")
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", lambda _e: self._on_open_in_explorer())
        self.tree.bind("<Delete>", lambda _e: self._on_remove_selected())
        self.tree.bind("<Button-1>", self._on_tree_left_click, add="+")
        self.tree.bind("<Button-3>", self._on_tree_right_click)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_apply_text())

        # Boş vəziyyət
        self.empty = tk.Frame(wrap, bg=BG_INPUT)
        content = tk.Frame(self.empty, bg=BG_INPUT)
        content.place(relx=0.5, rely=0.5, anchor="center")
        self.empty_icon = tk.Label(content, bg=BG_INPUT, bd=0)
        self.empty_icon.pack()
        tk.Label(
            content, text="Qovluqları bura sürüşdürüb buraxın", fg=TEXT, bg=BG_INPUT,
            font=("Segoe UI Bold", 12),
        ).pack(pady=(px(8), px(3)))
        tk.Label(
            content, text="və ya aşağıdakı düymə ilə kompüterdən seçin", fg=TEXT_DIM,
            bg=BG_INPUT, font=("Segoe UI", 9),
        ).pack()
        self._primary_btn(
            content, "+  Qovluq Seç", self._on_add_folder, parent_bg=BG_INPUT,
            height=40, font=("Segoe UI Semibold", 10), padx=24, radius=12,
        ).pack(pady=(px(14), 0))

    # ---------- Sağ panel: dizayn ---------- #
    def _build_right(self, p: tk.Frame) -> None:
        self._right_inner = p
        self._right_title = self._section_title(p, "2", "Rəng və dizaynı seçin")
        self._right_title.pack(anchor="w")

        btn_h = 44 if self._compact else 48
        gap = px(8 if self._compact else 11)
        self._right_gap = gap

        # Əməliyyat düymələri (aşağıda sabit)
        self._act_frame = tk.Frame(p, bg=BG_CARD)
        self._act_frame.pack(fill="x", side="bottom", pady=(gap, 0))
        RoundButton(
            self._act_frame, "↺  Sıfırla", self._on_reset_color, parent_bg=BG_CARD, bg=BG_ELEV,
            hover_bg="#3A1A2B", fg="#FDA4AF", outline="#3B2440", height=btn_h,
            radius=12, padx=20,
        ).pack(side="right", padx=(px(10), 0))
        self.apply_btn = RoundButton(
            self._act_frame, "✓  Rəngi Tətbiq Et", self._on_apply_color, parent_bg=BG_CARD,
            gradient=SUCCESS_GRAD, hover_gradient=SUCCESS_GRAD_H, fg="#FFFFFF",
            font=("Segoe UI Bold", 11), height=btn_h, radius=12, fill=True,
        )
        self.apply_btn.pack(side="left", fill="x", expand=True)
        self._act_sep = tk.Frame(p, bg=BORDER_SOFT, height=1)
        self._act_sep.pack(fill="x", side="bottom", pady=(gap, 0))

        # Canlı önizləmə
        self.hero = tk.Canvas(p, height=self._hero_h, bg=BG_CARD, highlightthickness=0, bd=0)
        self.hero.pack(fill="x", pady=(gap, gap))
        self._hero_bg = self.hero.create_image(0, 0, anchor="nw")
        self._hero_cap = self.hero.create_text(
            0, 0, text="CANLI ÖNİZLƏMƏ", anchor="w", fill=ACCENT_SOFT, font=("Segoe UI Bold", 8)
        )
        self._hero_name = self.hero.create_text(
            0, 0, text="", anchor="w", fill=TEXT, font=("Segoe UI Bold", 16 if self._compact else 18)
        )
        self._hero_desc = self.hero.create_text(
            0, 0, text="", anchor="w", fill=TEXT_DIM, font=("Segoe UI", 9)
        )

        hexrow = tk.Frame(self.hero, bg=BG_INPUT)
        box = tk.Frame(hexrow, bg=BG_ELEV, highlightbackground=BORDER, highlightthickness=1)
        box.pack(side="left")
        self.hex_dot_lbl = tk.Label(box, bg=BG_ELEV, bd=0)
        self.hex_dot_lbl.pack(side="left", padx=(px(8), px(4)))
        self.hex_entry = tk.Entry(
            box, textvariable=self.hex_var, width=8, font=("Consolas", 10, "bold"),
            bg=BG_ELEV, fg=TEXT, insertbackground=TEXT, relief="flat", bd=0,
        )
        self.hex_entry.pack(side="left", ipady=px(5), padx=(0, px(8)))
        self.hex_entry.bind("<Return>", self._on_hex_entered)

        self._secondary_btn(
            hexrow, "Özəl Rəng…", self._on_pick_custom_color,
            parent_bg=BG_INPUT, height=30, padx=12,
        ).pack(side="left", padx=(px(8), 0))

        self.custom_bar = tk.Frame(hexrow, bg=BG_INPUT)
        self.custom_bar.pack(side="left", padx=(px(6), 0))
        for _ in range(5):
            clbl = tk.Label(self.custom_bar, bg=BG_INPUT, bd=0, cursor="hand2")
            self._custom_swatch_lbls.append(clbl)

        self._hero_hex_win = self.hero.create_window(0, 0, anchor="w", window=hexrow)
        self.hero.bind("<Configure>", lambda _e: self._schedule_hero())

        # Palitra
        self._design_body = tk.Frame(p, bg=BG_CARD)
        self._design_body.pack(fill="x")

        self.palette_hint = self._caption_row(self._design_body, "RƏNG PALİTRASI")
        pal = tk.Frame(self._design_body, bg=BG_CARD)
        pal.pack(fill="x", pady=(px(4), gap))
        cols = 9
        for idx, (name, hx) in enumerate(PRESET_COLORS):
            r, c = divmod(idx, cols)
            pal.columnconfigure(c, weight=1)
            key = hx.upper()
            lbl = tk.Label(pal, bg=BG_CARD, bd=0, cursor="hand2")
            lbl.grid(row=r, column=c, pady=px(1))
            lbl.bind("<Button-1>", lambda _e, h=key, n=name: self._set_active_color(h, n))
            lbl.bind("<Enter>", lambda _e, h=key, n=name: self._swatch_hover(h, n, True))
            lbl.bind("<Leave>", lambda _e, h=key, n=name: self._swatch_hover(h, n, False))
            self._swatches[key] = lbl

        # Üslub (5 üslub — 1 sətirdə 5 bərabər adaptiv plitə: Win11, Kristal, Şəffaf, Retro XP, Minimal)
        self._caption_row(self._design_body, "ÜSLUB")
        srow = tk.Frame(self._design_body, bg=BG_CARD)
        srow.pack(fill="x", pady=(px(4), gap))
        tile_h = 68 if self._compact else 74
        style_keys = list(STYLES.keys())
        for idx, k in enumerate(style_keys):
            srow.columnconfigure(idx, weight=1, uniform="style_col")
            pad_r = px(6) if idx < len(style_keys) - 1 else 0
            t = Tile(
                srow, 96, tile_h, parent_bg=BG_CARD, command=lambda k=k: self._select_style(k),
                title=STYLE_NAMES[k], vertical=True,
            )
            t.grid(row=0, column=idx, sticky="ew", padx=(0, pad_r))
            self._style_tiles[k] = t

        # Nişan (10 bərabər sütunlu adaptiv plitə)
        self.badge_hint = self._caption_row(self._design_body, "NİŞAN")
        brow = tk.Frame(self._design_body, bg=BG_CARD)
        brow.pack(fill="x", pady=(px(4), 0))
        bh = 44 if self._compact else 48
        for i, k in enumerate(BADGES):
            brow.columnconfigure(i, weight=1, uniform="badge_col")
            pad_r = px(4) if i < len(BADGES) - 1 else 0
            t = Tile(
                brow, bh, bh, parent_bg=BG_CARD, command=lambda k=k: self._select_badge(k),
                on_hover=lambda on, k=k: self._badge_hover(k, on),
            )
            t.grid(row=0, column=i, sticky="ew", padx=(0, pad_r))
            self._badge_tiles[k] = t

        p.bind("<Configure>", self._on_right_configure)
        self._design_body.bind("<Configure>", self._on_right_configure)

    def _on_right_configure(self, _e=None) -> None:
        if self._fit_job:
            try:
                self.root.after_cancel(self._fit_job)
            except Exception:
                pass
        self._fit_job = self.root.after(18, self._fit_hero_height)

    def _fit_hero_height(self) -> None:
        self._fit_job = None
        if self._closed:
            return
        avail = self._right_inner.winfo_height()
        if avail < 200:
            return
        gap = self._right_gap
        used = (
            self._right_title.winfo_reqheight()
            + self._design_body.winfo_reqheight()
            + self._act_sep.winfo_reqheight()
            + self._act_frame.winfo_reqheight()
            + 4 * gap
            + px(6)
        )
        new_h = max(px(86), min(px(192), avail - used))
        if abs(new_h - self._hero_h) > 2:
            self._hero_h = new_h
            self.hero.configure(height=new_h)
            self._schedule_hero()

    # ---------------- Önizləmə ---------------- #
    def _schedule_hero(self) -> None:
        if self._hero_job:
            self.hero.after_cancel(self._hero_job)
        self._hero_job = self.hero.after(12, self._render_hero)

    def _render_hero(self) -> None:
        self._hero_job = None
        if self._closed:
            return
        w = self.hero.winfo_width()
        h = self.hero.winfo_height()
        if w < 50 or h < 50:
            return
        sig = (w, h, self.selected_hex, self.selected_style, self.selected_badge)
        if sig == self._last_hero_sig:
            return
        self._last_hero_sig = sig
        fs = max(px(58), h - px(18 if h < px(120) else 26))
        fx = px(20)
        base = rounded_image(w, h, px(16), BG_INPUT, BORDER_SOFT, 1).copy()
        alpha = base.getchannel("A")

        base.alpha_composite(_get_dot_grid(w, h, px(16)))

        glow_d = int(h * 1.15)
        glow = radial_glow(glow_d, self.selected_hex, max_alpha=115)
        gx = int(fx + fs / 2 - glow_d / 2)
        gy = int(h / 2 - glow_d / 2)
        sx, sy = max(0, -gx), max(0, -gy)
        ex, ey = min(glow_d, w - gx), min(glow_d, h - gy)
        if ex > sx and ey > sy:
            base.alpha_composite(glow.crop((sx, sy, ex, ey)), (gx + sx, gy + sy))
        base.putalpha(alpha)

        folder = render_folder_image(self.selected_hex, self.selected_style, self.selected_badge, output_size=fs)
        base.alpha_composite(folder, (fx, (h - fs) // 2 + px(2)))
        self._refs["hero"] = ImageTk.PhotoImage(base)
        self.hero.itemconfigure(self._hero_bg, image=self._refs["hero"])

        x0 = fx + fs + px(18)
        mid = h / 2
        if h >= px(146):
            self.hero.itemconfigure(self._hero_cap, state="normal")
            self.hero.coords(self._hero_cap, x0, mid - px(50))
            self.hero.coords(self._hero_name, x0, mid - px(24))
            self.hero.coords(self._hero_desc, x0, mid + px(2))
            self.hero.coords(self._hero_hex_win, x0, mid + px(36))
        else:
            self.hero.itemconfigure(self._hero_cap, state="hidden")
            self.hero.coords(self._hero_name, x0, mid - px(26))
            self.hero.coords(self._hero_desc, x0, mid - px(4))
            self.hero.coords(self._hero_hex_win, x0, mid + px(22))

    # ---------------- Dizayn yeniləməsi (Diferensial & Ultra-Sürətli) ---------------- #
    def _name_for_hex(self, hx: str) -> str:
        return next((n for n, h in PRESET_COLORS if h.upper() == hx.upper()), f"Özəl rəng ({hx.upper()})")

    def _refresh_design(self, update_entry: bool = True, immediate_tiles: bool = False) -> None:
        if update_entry:
            self._updating_hex_var = True
            try:
                self.hex_var.set(self.selected_hex)
            finally:
                self._updating_hex_var = False

        self._refs["hex_dot"] = ImageTk.PhotoImage(circle_image(px(14), self.selected_hex))
        self.hex_dot_lbl.configure(image=self._refs["hex_dot"])

        self.hero.itemconfigure(self._hero_name, text=self.selected_color_name)
        self.hero.itemconfigure(
            self._hero_desc,
            text=f"{STYLE_NAMES.get(self.selected_style, '')} üslubu   ·   "
                 f"Nişan: {BADGE_NAMES.get(self.selected_badge, '')}",
        )
        self.badge_hint.configure(text=BADGE_NAMES.get(self.selected_badge, ""))
        self.palette_hint.configure(text=self.selected_color_name)

        # Seçim çərçivələrini dərhal (<0.2ms) yenilə
        self._update_selected_swatch_diff()
        self._render_custom_swatches()
        for k, t in self._style_tiles.items():
            t.set_selected(k == self.selected_style)
        for k, t in self._badge_tiles.items():
            t.set_selected(k == self.selected_badge)

        # Əsas Hero önizləməni dərhal çək
        self._render_hero()

        # Plitə ikonlarını yalnız rəng və ya üslub həqiqətən dəyişdikdə yenilə!
        if immediate_tiles:
            self._refresh_tile_icons()
        else:
            if self._tile_job:
                self.root.after_cancel(self._tile_job)
            self._tile_job = self.root.after(6, self._refresh_tile_icons)

    def _refresh_tile_icons(self) -> None:
        self._tile_job = None
        cur_hex = self.selected_hex.upper()
        cur_style = self.selected_style

        st_icon_sz = px(38 if self._compact else 40)
        bd_icon_sz = px(32 if self._compact else 36)

        if self._rendered_tile_hex != cur_hex:
            for k, t in self._style_tiles.items():
                t.set_icon(render_folder_image(cur_hex, k, "none", output_size=st_icon_sz))

        if self._rendered_tile_hex != cur_hex or self._rendered_badge_style != cur_style:
            for k, t in self._badge_tiles.items():
                t.set_icon(render_folder_image(cur_hex, cur_style, k, output_size=bd_icon_sz))

        self._rendered_tile_hex = cur_hex
        self._rendered_badge_style = cur_style

        # Boş siyahı ikonunu yalnız siyahı boş olduqda yenilə!
        if not self.folders:
            self._update_empty_icon()

    def _update_empty_icon(self) -> None:
        self._refs["empty"] = ImageTk.PhotoImage(
            render_folder_image(self.selected_hex, self.selected_style, self.selected_badge, output_size=px(88))
        )
        self.empty_icon.configure(image=self._refs["empty"])

    def _render_custom_swatches(self) -> None:
        preset_set = {h.upper() for _, h in PRESET_COLORS}
        shown = [c for c in self.custom_colors if c.upper() not in preset_set][:5]
        for idx, lbl in enumerate(self._custom_swatch_lbls):
            if idx < len(shown):
                hx = shown[idx]
                is_sel = hx.upper() == self.selected_hex.upper()
                key = f"cust_{hx}_{is_sel}"
                photo = self._swatch_imgs.get(key)
                if photo is None:
                    photo = ImageTk.PhotoImage(
                        circle_image(px(20), hx, symbol="check" if is_sel else None)
                    )
                    self._swatch_imgs[key] = photo
                lbl.configure(image=photo)
                lbl.bind("<Button-1>", lambda _e, c=hx: self._set_active_color(c))
                lbl.pack(side="left", padx=px(2))
            else:
                lbl.pack_forget()

    def _swatch_image(self, hx: str, state: str) -> ImageTk.PhotoImage:
        key = f"{hx}_{state}_{self._compact}"
        cached = self._swatch_imgs.get(key)
        if cached is not None:
            return cached
        size = px(33 if self._compact else 36)
        ss = 4
        S = size * ss
        rgb = hex_to_rgb(hx)
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if state == "selected":
            d.ellipse([ss, ss, S - ss - 1, S - ss - 1], outline=(255, 255, 255, 255), width=int(2.2 * ss))
            ins = int(6 * ss)
        elif state == "hover":
            d.ellipse([ss, ss, S - ss - 1, S - ss - 1], outline=rgb + (175,), width=int(2 * ss))
            ins = int(5 * ss)
        else:
            ins = int(5 * ss)
        d.ellipse([ins, ins, S - ins - 1, S - ins - 1], fill=rgb + (255,))
        d.chord([ins + 3 * ss, ins + 2 * ss, S - ins - 3 * ss, S // 2], 180, 360, fill=(255, 255, 255, 40))
        if state == "selected":
            col = (15, 23, 42, 255) if _is_light(hx) else (255, 255, 255, 255)
            d.line(
                [(S * 0.36, S * 0.51), (S * 0.46, S * 0.61), (S * 0.65, S * 0.41)],
                fill=col, width=int(2.6 * ss), joint="curve",
            )
        tk_img = ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))
        self._swatch_imgs[key] = tk_img
        return tk_img

    def _update_single_swatch(self, hx: Optional[str]) -> None:
        if not hx or hx not in self._swatches:
            return
        active = self.selected_hex.upper()
        if hx == active:
            state = "selected"
        elif hx == self._hover_swatch:
            state = "hover"
        else:
            state = "normal"
        self._swatches[hx].configure(image=self._swatch_image(hx, state))

    def _render_all_swatches_once(self) -> None:
        self._prev_selected_hex = self.selected_hex.upper()
        for hx in self._swatches:
            self._update_single_swatch(hx)

    def _update_selected_swatch_diff(self) -> None:
        new_sel = self.selected_hex.upper()
        old_sel = self._prev_selected_hex
        self._prev_selected_hex = new_sel
        if old_sel and old_sel != new_sel:
            self._update_single_swatch(old_sel)
        self._update_single_swatch(new_sel)

    def _swatch_hover(self, hx: str, name: str, on: bool) -> None:
        prev_hov = self._hover_swatch
        new_hov = hx if on else (None if prev_hov == hx else prev_hov)
        if prev_hov == new_hov:
            return
        self._hover_swatch = new_hov
        self.palette_hint.configure(text=name if on else self.selected_color_name)
        self._update_single_swatch(prev_hov)
        self._update_single_swatch(new_hov)

    def _badge_hover(self, key: str, on: bool) -> None:
        self.badge_hint.configure(text=BADGE_NAMES[key] if on else BADGE_NAMES.get(self.selected_badge, ""))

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

    def _set_active_color(
        self, hex_color: str, name: Optional[str] = None, remember_custom: bool = False
    ) -> None:
        try:
            clean = normalize_hex(hex_color)
        except ValueError:
            self._set_status(f"Yanlış HEX kodu: {hex_color}  (nümunə: #EF4444)", "error")
            return
        if clean == self.selected_hex and not remember_custom:
            return
        self.selected_hex = clean
        self.selected_color_name = name or self._name_for_hex(clean)
        if remember_custom and clean.upper() not in {h.upper() for _, h in PRESET_COLORS}:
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

    def _row_visuals(self, path: str) -> Tuple[ImageTk.PhotoImage, str]:
        info = detect_folder_color(path)
        if info:
            return self._mini_icon(info["hex"], info["style"], info["badge"]), info["hex"]
        return self._mini_icon(DEFAULT_FOLDER_HEX, "win11", "none"), "Standart"

    def _insert_tree_row(self, path: str) -> None:
        name = os.path.basename(path) or path
        icon, status = self._row_visuals(path)
        self.tree.insert("", "end", iid=path, text=f"  {name}", image=icon, values=(status, path))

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
                self.tree.item(p, image=icon, values=(status, p))
        self._update_folder_state()

    def _update_folder_state(self) -> None:
        n = len(self.folders)
        self.count_lbl.configure(text=f"{n} qovluq")
        if n == 0:
            self._update_empty_icon()
            self.empty.place(relx=0, rely=0, relwidth=1, relheight=1)
        else:
            self.empty.place_forget()
        self._update_apply_text()

    def _update_apply_text(self) -> None:
        n_sel = len(self.tree.selection())
        n_all = len(self.folders)
        if n_all == 0:
            txt = "✓  Qovluq Seç və Rəngi Tətbiq Et"
        elif n_sel:
            txt = f"✓  Seçilmiş {n_sel} qovluğa tətbiq et"
        else:
            txt = f"✓  Rəngi Tətbiq Et  ·  {n_all} qovluq"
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
            self._set_status("Tarixçə boşdur — rənglədiyiniz qovluqlar burada saxlanılacaq.", "info")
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
                elif nh.upper() not in {h.upper() for _, h in PRESET_COLORS}:
                    self.custom_colors = save_custom_color(nh)
                    self._render_custom_swatches()
            except ValueError:
                self._set_status(f"Yanlış HEX rəng kodu: {typed}", "error")
                return

        targets = self._get_targets()
        if not targets:
            return

        sel_hex = self.selected_hex
        sel_style = self.selected_style
        sel_badge = self.selected_badge
        sel_name = self.selected_color_name

        self._busy = True
        self.root.configure(cursor="watch")
        self._set_status(f"{len(targets)} qovluğa rəng tətbiq edilir…", "neutral")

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
                self._set_status(f"{len(applied)} qovluğa «{sel_name}» rəngi tətbiq edildi!", "success")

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
        if not IS_WINDOWS or not hasattr(self, "peek_btn"):
            return
        if is_hover_peek_running():
            self.peek_btn.set_style(
                bg="#0F2E2A", hover_bg="#3A1A2B", fg="#6EE7B7", hover_fg="#FDA4AF",
                outline="#1F5148", redraw=False,
            )
            self.peek_btn.set_text("👁  Önizləmə Aktivdir")
        else:
            self.peek_btn.set_style(
                bg=BG_ELEV, hover_bg=HOVER_BG, fg=TEXT, hover_fg="#FFFFFF",
                outline=BORDER, redraw=False,
            )
            self.peek_btn.set_text("👁  Qovluq Önizləmə")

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
        if is_context_menu_installed():
            self.ctx_btn.set_style(
                bg="#0F2E2A", hover_bg="#3A1A2B", fg="#6EE7B7", hover_fg="#FDA4AF",
                outline="#1F5148", redraw=False,
            )
            self.ctx_btn.set_text("✓  Sağ Klik Menyusu Aktivdir")
        else:
            self.ctx_btn.set_style(
                gradient=ACCENT_GRAD, hover_gradient=ACCENT_GRAD_H, fg="#FFFFFF", redraw=False
            )
            self.ctx_btn.set_text("+  Sağ Klik Menyusuna Əlavə Et")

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
        colors = {"success": "#10B981", "error": "#F43F5E", "info": ACCENT, "neutral": TEXT_MUTED}
        self.status_var.set(message)
        self.status_dot.configure(fg=colors.get(kind, TEXT_MUTED))
        self.status_lbl.configure(fg=TEXT if kind in ("success", "error") else TEXT_DIM)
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
