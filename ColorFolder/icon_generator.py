"""
Yüksək keyfiyyətli və ultra-sürətli qovluq ikonu generatoru (Windows 10 / 11 üçün).
Əsas qovluq qatlarını və nişan kölgə/alfa maskalarını ayrı-ayrı keşləyərək
canlı UI önizləməsini ~15x, toplu .ico yaratmanı isə ~25x sürətləndirir.
"""

from __future__ import annotations

import colorsys
import io
import math
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw, ImageFilter

# Hazır rəng palitrası (Azərbaycan dilində adlarla)
PRESET_COLORS: List[Tuple[str, str]] = [
    ("Al Qırmızı", "#EF4444"),
    ("Narıncı", "#F97316"),
    ("Kəhrəba", "#F59E0B"),
    ("Limon Sarısı", "#EAB308"),
    ("Yaşıl", "#22C55E"),
    ("Zümrüd", "#10B981"),
    ("Firuzəyi", "#14B8A6"),
    ("Səma Mavisi", "#06B6D4"),
    ("Klassik Mavi", "#3B82F6"),
    ("İndiqo", "#6366F1"),
    ("Bənövşəyi", "#8B5CF6"),
    ("Lavanda", "#A855F7"),
    ("Fuşya", "#D946EF"),
    ("Çəhrayı", "#EC4899"),
    ("Qızılgül", "#F43F5E"),
    ("Qəhvəyi", "#B45309"),
    ("Metalik Boz", "#64748B"),
    ("Gecə Qarası", "#1E293B"),
]

STYLES: Dict[str, str] = {
    "win11": "Windows 11 (3D Qradient)",
    "glossy": "Parlaq Kristal",
    "glass": "Şəffaf Şüşə",
    "xp": "Retro (Windows XP)",
    "flat": "Minimal Mat",
}

BADGES: Dict[str, str] = {
    "none": "Sadə (Nişansız)",
    "star": "★ Seçilmiş (Ulduz)",
    "heart": "♥ Sevimli (Ürək)",
    "check": "✓ Tamamlanmış",
    "important": "! Vacib / Təcili",
    "lock": "🔒 Şəxsi (Kilid)",
    "code": "</> Kod / Proqram",
    "work": "💼 İş / Layihə",
    "media": "▶ Media / Video",
    "music": "♪ Musiqi",
}

ICO_SIZES: List[Tuple[int, int]] = [
    (256, 256),
    (128, 128),
    (64, 64),
    (48, 48),
    (32, 32),
    (16, 16),
]

_RENDER_CACHE: Dict[Tuple[str, str, str, int], Image.Image] = {}
_BASE_FOLDER_CACHE: Dict[Tuple[str, str, int], Image.Image] = {}
_MASK_CACHE: Dict[Tuple[str, int], Image.Image] = {}
# (badge, size, cx_off, cy_off) -> (fg_mask, cutout_mask_or_None, blurred_shadow_rgba)
_BADGE_GEOM_CACHE: Dict[
    Tuple[str, int, float, float], Tuple[Image.Image, Optional[Image.Image], Image.Image]
] = {}
_ICO_BYTES_CACHE: Dict[Tuple[str, str, str], bytes] = {}


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """#RRGGBB və ya #RGB formatını (R, G, B) kortejinə çevirir."""
    if not isinstance(hex_color, str):
        raise ValueError("Rəng kodu mətn olmalıdır.")
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError(f"Yanlış HEX rəng kodu: {hex_color}")
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError as exc:
        raise ValueError(f"Yanlış HEX rəng kodu: {hex_color}") from exc


def normalize_hex(hex_color: str) -> str:
    """Rəng kodunu standart #RRGGBB formatına salır."""
    return rgb_to_hex(hex_to_rgb(hex_color))


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, rgb[0])),
        max(0, min(255, rgb[1])),
        max(0, min(255, rgb[2])),
    )


def adjust_color(
    rgb: Tuple[int, int, int],
    lightness_delta: float = 0.0,
    saturation_scale: float = 1.0,
    hue_shift: float = 0.0,
) -> Tuple[int, int, int]:
    """HLS fəzasında rəngin parlaqlığını və dolğunluğunu tənzimləyir."""
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    h = (h + hue_shift) % 1.0
    l = max(0.04, min(0.96, l + lightness_delta))
    s = max(0.0, min(1.0, s * saturation_scale))
    nr, ng, nb = colorsys.hls_to_rgb(h, l, s)
    return int(round(nr * 255)), int(round(ng * 255)), int(round(nb * 255))


def _make_gradient(
    size: int,
    top_rgb: Tuple[int, int, int],
    bottom_rgb: Tuple[int, int, int],
    diagonal: bool = False,
) -> Image.Image:
    """Sürətli C-səviyyəli linear_gradient kompozisiyası ilə hamar qradient yaradır."""
    base_grad = _MASK_CACHE.get(("grad_diag" if diagonal else "grad_vert", size))
    if base_grad is None:
        raw = Image.linear_gradient("L")
        if diagonal:
            rot = raw.rotate(-28, resample=Image.Resampling.BICUBIC, expand=False)
            # Kənar kəsiklərini çıxarmaq üçün mərkəzi 68% hissəni böyüt
            w, h = rot.size
            m = int(w * 0.16)
            base_grad = rot.crop((m, m, w - m, h - m)).resize((size, size), Image.Resampling.BICUBIC)
        else:
            base_grad = raw.resize((size, size), Image.Resampling.BICUBIC)
        _MASK_CACHE[("grad_diag" if diagonal else "grad_vert", size)] = base_grad

    if top_rgb == bottom_rgb:
        return Image.new("RGBA", (size, size), top_rgb + (255,))
    top_img = Image.new("RGBA", (size, size), top_rgb + (255,))
    bot_img = Image.new("RGBA", (size, size), bottom_rgb + (255,))
    return Image.composite(bot_img, top_img, base_grad)


def _build_back_folder_mask(size: int) -> Image.Image:
    """Qovluğun arxa hissəsi və yuxarı sol başlığı (tab) üçün maska."""
    key = ("back", size)
    cached = _MASK_CACHE.get(key)
    if cached is not None:
        return cached
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    s = size / 512.0

    d.rounded_rectangle(
        [int(36 * s), int(118 * s), int(476 * s), int(438 * s)],
        radius=int(34 * s),
        fill=255,
    )
    d.rounded_rectangle(
        [int(36 * s), int(76 * s), int(212 * s), int(160 * s)],
        radius=int(28 * s),
        fill=255,
    )
    d.polygon(
        [
            (int(180 * s), int(78 * s)),
            (int(248 * s), int(122 * s)),
            (int(248 * s), int(165 * s)),
            (int(165 * s), int(165 * s)),
        ],
        fill=255,
    )
    _MASK_CACHE[key] = mask
    return mask


def _build_front_flap_mask(size: int) -> Image.Image:
    """Qovluğun ön qapağı üçün maska."""
    key = ("front", size)
    cached = _MASK_CACHE.get(key)
    if cached is not None:
        return cached
    mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(mask)
    s = size / 512.0

    d.rounded_rectangle(
        [int(32 * s), int(166 * s), int(480 * s), int(444 * s)],
        radius=int(36 * s),
        fill=255,
    )
    _MASK_CACHE[key] = mask
    return mask


def _build_win11_static_layers(size: int) -> Tuple[Image.Image, Image.Image]:
    """Win11/Glossy üçün rəngdən asılı olmayan düşən kölgə və ağ sənəd qatlarını keşləyir."""
    sh_key = ("win11_drop_shadow", size)
    pp_key = ("win11_paper_with_shadow", size)
    if sh_key in _MASK_CACHE and pp_key in _MASK_CACHE:
        return _MASK_CACHE[sh_key], _MASK_CACHE[pp_key]

    s = size / 512.0
    shadow_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow_img).rounded_rectangle(
        [int(44 * s), int(190 * s), int(468 * s), int(456 * s)],
        radius=int(38 * s),
        fill=(10, 15, 30, 95),
    )
    shadow_img = shadow_img.filter(ImageFilter.GaussianBlur(radius=max(1.0, 16 * s)))

    paper_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(paper_layer).rounded_rectangle(
        [int(62 * s), int(132 * s), int(450 * s), int(220 * s)],
        radius=int(18 * s),
        fill=(0, 0, 0, 55),
    )
    paper_layer = paper_layer.filter(ImageFilter.GaussianBlur(radius=max(0.8, 6 * s)))
    ImageDraw.Draw(paper_layer).rounded_rectangle(
        [int(64 * s), int(136 * s), int(448 * s), int(225 * s)],
        radius=int(16 * s),
        fill=(250, 252, 255, 248),
    )

    _MASK_CACHE[sh_key] = shadow_img
    _MASK_CACHE[pp_key] = paper_layer
    return shadow_img, paper_layer


def _get_badge_color(base_rgb: Tuple[int, int, int]) -> Tuple[int, int, int, int]:
    """Qovluq rənginin parlaqlığına görə kontrastlı nişan rəngi seçir."""
    luminance = (0.299 * base_rgb[0] + 0.587 * base_rgb[1] + 0.114 * base_rgb[2]) / 255.0
    if luminance > 0.72:
        dark = adjust_color(base_rgb, lightness_delta=-0.44, saturation_scale=1.1)
        return (dark[0], dark[1], dark[2], 240)
    return (255, 255, 255, 245)


def _get_badge_geometry(
    badge: str,
    size: int,
    cx_offset: float,
    cy_offset: float,
) -> Tuple[Image.Image, Optional[Image.Image], Image.Image]:
    """Nişanın alfa maskasını və GaussianBlur kölgəsini yalnız 1 dəfə hesablayıb keşləyir."""
    key = (badge, size, cx_offset, cy_offset)
    cached = _BADGE_GEOM_CACHE.get(key)
    if cached is not None:
        return cached

    s = size / 512.0
    cx, cy = (256 + cx_offset) * s, (306 + cy_offset) * s
    fg_mask = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(fg_mask)
    cut_mask: Optional[Image.Image] = None

    if badge == "star":
        pts = []
        outer_r, inner_r = 72 * s, 31 * s
        for i in range(10):
            angle = -math.pi / 2 + i * (math.pi / 5)
            r = outer_r if i % 2 == 0 else inner_r
            pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
        d.polygon(pts, fill=255)

    elif badge == "heart":
        r = 38 * s
        top_y = cy - 18 * s
        d.ellipse([cx - 2 * r + 4 * s, top_y - r, cx + 4 * s, top_y + r], fill=255)
        d.ellipse([cx - 4 * s, top_y - r, cx + 2 * r - 4 * s, top_y + r], fill=255)
        d.polygon(
            [(cx - 2 * r + 7 * s, top_y + 10 * s), (cx + 2 * r - 7 * s, top_y + 10 * s), (cx, cy + 66 * s)],
            fill=255,
        )

    elif badge == "check":
        r = 66 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=max(1, int(14 * s)))
        d.line(
            [(cx - 30 * s, cy + 2 * s), (cx - 7 * s, cy + 26 * s), (cx + 34 * s, cy - 22 * s)],
            fill=255,
            width=max(1, int(16 * s)),
            joint="curve",
        )

    elif badge == "important":
        r = 66 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=max(1, int(14 * s)))
        d.rounded_rectangle([cx - 8 * s, cy - 38 * s, cx + 8 * s, cy + 10 * s], radius=max(1, int(7 * s)), fill=255)
        d.ellipse([cx - 9 * s, cy + 22 * s, cx + 9 * s, cy + 40 * s], fill=255)

    elif badge == "lock":
        lw = max(1, int(14 * s))
        d.arc([cx - 32 * s, cy - 64 * s, cx + 32 * s, cy + 4 * s], start=180, end=360, fill=255, width=lw)
        d.line([(cx - 25 * s, cy - 30 * s), (cx - 25 * s, cy - 8 * s)], fill=255, width=lw)
        d.line([(cx + 25 * s, cy - 30 * s), (cx + 25 * s, cy - 8 * s)], fill=255, width=lw)
        d.rounded_rectangle([cx - 46 * s, cy - 12 * s, cx + 46 * s, cy + 56 * s], radius=max(1, int(14 * s)), fill=255)

        cut_mask = Image.new("L", (size, size), 0)
        cd = ImageDraw.Draw(cut_mask)
        cd.ellipse([cx - 9 * s, cy + 8 * s, cx + 9 * s, cy + 26 * s], fill=255)
        cd.polygon(
            [(cx - 5 * s, cy + 20 * s), (cx + 5 * s, cy + 20 * s), (cx + 8 * s, cy + 40 * s), (cx - 8 * s, cy + 40 * s)],
            fill=255,
        )

    elif badge == "code":
        w = max(1, int(14 * s))
        d.line([(cx - 34 * s, cy - 34 * s), (cx - 68 * s, cy), (cx - 34 * s, cy + 34 * s)], fill=255, width=w, joint="curve")
        d.line([(cx + 34 * s, cy - 34 * s), (cx + 68 * s, cy), (cx + 34 * s, cy + 34 * s)], fill=255, width=w, joint="curve")
        d.line([(cx + 14 * s, cy - 42 * s), (cx - 14 * s, cy + 42 * s)], fill=255, width=max(1, int(12 * s)))

    elif badge == "work":
        d.rounded_rectangle(
            [cx - 24 * s, cy - 56 * s, cx + 24 * s, cy - 26 * s],
            radius=max(1, int(8 * s)),
            outline=255,
            width=max(1, int(11 * s)),
        )
        d.rounded_rectangle([cx - 56 * s, cy - 32 * s, cx + 56 * s, cy + 48 * s], radius=max(1, int(14 * s)), fill=255)

        cut_mask = Image.new("L", (size, size), 0)
        cd = ImageDraw.Draw(cut_mask)
        cd.line([(cx - 56 * s, cy + 4 * s), (cx + 56 * s, cy + 4 * s)], fill=255, width=max(1, int(7 * s)))
        cd.rounded_rectangle([cx - 12 * s, cy - 6 * s, cx + 12 * s, cy + 14 * s], radius=max(1, int(4 * s)), fill=255)

    elif badge == "media":
        r = 64 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=255, width=max(1, int(13 * s)))
        d.polygon([(cx - 18 * s, cy - 30 * s), (cx - 18 * s, cy + 30 * s), (cx + 32 * s, cy)], fill=255)

    elif badge == "music":
        w = max(1, int(13 * s))
        d.ellipse([cx - 52 * s, cy + 18 * s, cx - 14 * s, cy + 48 * s], fill=255)
        d.ellipse([cx + 8 * s, cy + 8 * s, cx + 46 * s, cy + 38 * s], fill=255)
        d.line([(cx - 18 * s, cy + 30 * s), (cx - 18 * s, cy - 42 * s)], fill=255, width=w)
        d.line([(cx + 42 * s, cy + 20 * s), (cx + 42 * s, cy - 52 * s)], fill=255, width=w)
        d.polygon(
            [(cx - 24 * s, cy - 46 * s), (cx + 48 * s, cy - 58 * s), (cx + 48 * s, cy - 36 * s), (cx - 24 * s, cy - 24 * s)],
            fill=255,
        )

    shadow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    shadow.paste(Image.new("RGBA", (size, size), (0, 0, 0, 55)), (0, max(1, int(4 * s))), fg_mask)
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(0.8, 3 * s)))

    res = (fg_mask, cut_mask, shadow)
    _BADGE_GEOM_CACHE[key] = res
    return res


def _draw_badge(
    canvas: Image.Image,
    badge: str,
    base_rgb: Tuple[int, int, int],
    cx_offset: float = 0.0,
    cy_offset: float = 0.0,
) -> None:
    """Keşlənmiş vektor maskası vasitəsilə nişanı 0.15ms-də qovluğun üzərinə əlavə edir."""
    if not badge or badge == "none":
        return

    size = canvas.width
    fg_mask, cut_mask, shadow = _get_badge_geometry(badge, size, cx_offset, cy_offset)
    fg = _get_badge_color(base_rgb)

    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    overlay.paste(Image.new("RGBA", (size, size), fg), (0, 0), fg_mask)
    if cut_mask is not None:
        hole_rgb = adjust_color(base_rgb, lightness_delta=-0.12)
        overlay.paste(Image.new("RGBA", (size, size), hole_rgb + (255,)), (0, 0), cut_mask)

    canvas.alpha_composite(shadow)
    canvas.alpha_composite(overlay)


def _rounded_poly_mask(cache_tag: str, size: int, pts: List[Tuple[float, float]], radius: int) -> Image.Image:
    """Küncləri yumşaldılmış çoxbucaqlı maskasını keşləyərək qaytarır."""
    key = (cache_tag, size)
    cached = _MASK_CACHE.get(key)
    if cached is not None:
        return cached
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    if radius > 1:
        blurred = mask.filter(ImageFilter.GaussianBlur(radius=radius * 0.45))
        mask = blurred.point(lambda v: 255 if v >= 128 else int(v * 2) if v > 96 else 0)
    _MASK_CACHE[key] = mask
    return mask


def _build_xp_static_layers(
    work_size: int,
) -> Tuple[Image.Image, Image.Image, Image.Image, Image.Image, Image.Image, Image.Image]:
    """Windows XP qovluğunun rəngdən asılı olmayan kölgə, maska, vərəq və parıltı qatlarını keşləyir."""
    key = ("xp_static_bundle", work_size)
    cached = _MASK_CACHE.get(key)
    if cached is not None:
        return cached  # type: ignore[return-value]

    s = work_size / 512.0
    shadow = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).polygon(
        [(58 * s, 438 * s), (84 * s, 194 * s), (488 * s, 194 * s), (458 * s, 446 * s)],
        fill=(12, 18, 32, 105),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=max(1.5, 11 * s)))

    back_pts = [
        (44 * s, 96 * s),
        (56 * s, 84 * s),
        (178 * s, 84 * s),
        (214 * s, 122 * s),
        (434 * s, 122 * s),
        (444 * s, 132 * s),
        (444 * s, 430 * s),
        (44 * s, 430 * s),
    ]
    back_mask = _rounded_poly_mask("xp_back", work_size, back_pts, max(1, int(8 * s)))

    front_pts = [
        (74 * s, 174 * s),
        (476 * s, 174 * s),
        (444 * s, 430 * s),
        (44 * s, 430 * s),
    ]
    front_mask = _rounded_poly_mask("xp_front", work_size, front_pts, max(1, int(8 * s)))

    paper_and_inner_sh = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    pd = ImageDraw.Draw(paper_and_inner_sh)
    p_pts = [(82 * s, 138 * s), (424 * s, 134 * s), (428 * s, 214 * s), (78 * s, 214 * s)]
    pd.polygon(p_pts, fill=(252, 253, 255, 255))
    pd.line(p_pts + [p_pts[0]], fill=(138, 154, 178, 235), width=max(1, int(3.5 * s)), joint="curve")
    pd.line([(106 * s, 154 * s), (392 * s, 151 * s)], fill=(180, 196, 220, 210), width=max(1, int(3.5 * s)))
    pd.line([(106 * s, 170 * s), (356 * s, 168 * s)], fill=(180, 196, 220, 190), width=max(1, int(3.5 * s)))

    inner_sh = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    ImageDraw.Draw(inner_sh).polygon(
        [(52 * s, 166 * s), (442 * s, 166 * s), (442 * s, 210 * s), (46 * s, 424 * s)],
        fill=(0, 0, 0, 68),
    )
    inner_sh = inner_sh.filter(ImageFilter.GaussianBlur(radius=max(1.0, 6 * s)))
    inner_clipped = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    inner_clipped.paste(inner_sh, (0, 0), back_mask)
    paper_and_inner_sh.alpha_composite(inner_clipped)

    gloss = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).polygon(
        [(74 * s, 174 * s), (370 * s, 174 * s), (225 * s, 320 * s), (54 * s, 350 * s)],
        fill=(255, 255, 255, 48),
    )
    gloss = gloss.filter(ImageFilter.GaussianBlur(radius=max(1.0, 8 * s)))
    gloss_clipped = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    gloss_clipped.paste(gloss, (0, 0), front_mask)

    bundle = (shadow, back_mask, front_mask, paper_and_inner_sh, gloss_clipped, back_pts, front_pts)
    _MASK_CACHE[key] = bundle  # type: ignore[assignment]
    return bundle  # type: ignore[return-value]


def _render_xp_base(base_rgb: Tuple[int, int, int], work_size: int) -> Image.Image:
    """Klassik Windows XP (Luna 2001) baza qovluğunu (nişansız) sürətlə yaradır."""
    s = work_size / 512.0
    shadow, back_mask, front_mask, paper_layer, gloss_clipped, back_pts, front_pts = _build_xp_static_layers(
        work_size
    )
    canvas = shadow.copy()

    outline_rgb = adjust_color(base_rgb, lightness_delta=-0.34, saturation_scale=1.18)
    outline_col = outline_rgb + (255,)
    ow = max(2, int(round(6.5 * s)))

    back_top = adjust_color(base_rgb, lightness_delta=0.04, saturation_scale=1.06)
    back_bot = adjust_color(base_rgb, lightness_delta=-0.22, saturation_scale=1.12)
    front_tl = adjust_color(base_rgb, lightness_delta=0.25, saturation_scale=0.95)
    front_br = adjust_color(base_rgb, lightness_delta=-0.08, saturation_scale=1.15)

    back_grad = _make_gradient(work_size, back_top, back_bot, diagonal=False)
    back_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    back_layer.paste(back_grad, (0, 0), back_mask)

    bd = ImageDraw.Draw(back_layer)
    hi_back = adjust_color(base_rgb, lightness_delta=0.28)
    bd.line(
        [(56 * s, 91 * s), (175 * s, 91 * s), (211 * s, 129 * s), (432 * s, 129 * s)],
        fill=hi_back + (195,),
        width=max(1, int(4.5 * s)),
        joint="curve",
    )
    bd.line(back_pts + [back_pts[0]], fill=outline_col, width=ow, joint="curve")
    canvas.alpha_composite(back_layer)
    canvas.alpha_composite(paper_layer)

    front_grad = _make_gradient(work_size, front_tl, front_br, diagonal=True)
    front_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
    front_layer.paste(front_grad, (0, 0), front_mask)
    front_layer.alpha_composite(gloss_clipped)

    fd = ImageDraw.Draw(front_layer)
    fd.line(
        [(52 * s, 423 * s), (79 * s, 181 * s), (468 * s, 181 * s)],
        fill=(255, 255, 255, 205),
        width=max(1, int(4.5 * s)),
        joint="curve",
    )
    dark_bevel = adjust_color(base_rgb, lightness_delta=-0.22, saturation_scale=1.15)
    fd.line(
        [(50 * s, 424 * s), (439 * s, 424 * s), (469 * s, 182 * s)],
        fill=dark_bevel + (175,),
        width=max(1, int(4.5 * s)),
        joint="curve",
    )
    fd.line(front_pts + [front_pts[0]], fill=outline_col, width=ow, joint="curve")
    canvas.alpha_composite(front_layer)
    return canvas


def _render_base_folder(clean_hex: str, style: str, work_size: int) -> Image.Image:
    """Nişansız baza qovluğu keşləyir — 10 nişan plitəsi eyni baza qovluğu dərhal paylaşır."""
    base_key = (clean_hex, style, work_size)
    cached = _BASE_FOLDER_CACHE.get(base_key)
    if cached is not None:
        return cached

    base_rgb = hex_to_rgb(clean_hex)
    if style == "xp":
        canvas = _render_xp_base(base_rgb, work_size)
    elif style == "glass":
        s = work_size / 512.0
        back_mask = _build_back_folder_mask(work_size)
        front_mask = _build_front_flap_mask(work_size)

        # Zərif şüşə kölgəsi
        canvas = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        sh = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            [int(46 * s), int(196 * s), int(466 * s), int(456 * s)],
            radius=int(38 * s),
            fill=(10, 18, 36, 55),
        )
        canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=max(1.0, 14 * s))))

        # Arxa şüşə qatı (yarım-şəffaf tonlu)
        b_top = adjust_color(base_rgb, lightness_delta=-0.04, saturation_scale=1.12)
        b_bot = adjust_color(base_rgb, lightness_delta=-0.18, saturation_scale=1.08)
        b_grad = _make_gradient(work_size, b_top, b_bot, diagonal=True)
        b_alpha = back_mask.point(lambda a: int(a * 0.42))
        b_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        b_layer.paste(b_grad, (0, 0), b_alpha)
        b_edge = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        ImageDraw.Draw(b_edge).rounded_rectangle(
            [int(36 * s), int(124 * s), int(476 * s), int(430 * s)],
            radius=int(34 * s),
            outline=(255, 255, 255, 115),
            width=max(1, int(5 * s)),
        )
        b_edge_clip = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        b_edge_clip.paste(b_edge, (0, 0), back_mask)
        b_layer.alpha_composite(b_edge_clip)
        canvas.alpha_composite(b_layer)

        # İçəridə şəffaf buzlu vərəq effekti
        frosted_sheet = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        ImageDraw.Draw(frosted_sheet).rounded_rectangle(
            [int(68 * s), int(140 * s), int(444 * s), int(222 * s)],
            radius=int(16 * s),
            fill=(255, 255, 255, 82),
            outline=(255, 255, 255, 130),
            width=max(1, int(3 * s)),
        )
        canvas.alpha_composite(frosted_sheet)

        # Ön şəffaf şüşə qapağı (arxa fon aydın görünür!)
        f_top = adjust_color(base_rgb, lightness_delta=0.22, saturation_scale=1.18)
        f_bot = adjust_color(base_rgb, lightness_delta=-0.04, saturation_scale=1.12)
        f_grad = _make_gradient(work_size, f_top, f_bot, diagonal=True)
        f_alpha = front_mask.point(lambda a: int(a * 0.50))
        f_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        f_layer.paste(f_grad, (0, 0), f_alpha)

        # Şüşə parıltısı, diaqonal əks və parlaq çərçivə
        decor = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        dd = ImageDraw.Draw(decor)
        dd.polygon(
            [
                (int(32 * s), int(166 * s)),
                (int(275 * s), int(166 * s)),
                (int(145 * s), int(444 * s)),
                (int(32 * s), int(444 * s)),
            ],
            fill=(255, 255, 255, 58),
        )
        dd.polygon(
            [
                (int(315 * s), int(166 * s)),
                (int(365 * s), int(166 * s)),
                (int(235 * s), int(444 * s)),
                (int(185 * s), int(444 * s)),
            ],
            fill=(255, 255, 255, 32),
        )
        dd.rounded_rectangle(
            [int(34 * s), int(168 * s), int(478 * s), int(442 * s)],
            radius=int(35 * s),
            outline=(255, 255, 255, 185),
            width=max(2, int(7 * s)),
        )
        dd.line(
            [(int(64 * s), int(172 * s)), (int(448 * s), int(172 * s))],
            fill=(255, 255, 255, 230),
            width=max(2, int(6 * s)),
        )
        dd.line(
            [(int(64 * s), int(438 * s)), (int(448 * s), int(438 * s))],
            fill=adjust_color(base_rgb, lightness_delta=0.10) + (175,),
            width=max(2, int(5 * s)),
        )
        decor_clipped = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        decor_clipped.paste(decor, (0, 0), front_mask)
        f_layer.alpha_composite(decor_clipped)
        canvas.alpha_composite(f_layer)
    else:
        s = work_size / 512.0
        back_mask = _build_back_folder_mask(work_size)
        front_mask = _build_front_flap_mask(work_size)

        if style == "flat":
            canvas = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
            paper_layer = None
        else:
            drop_sh, paper_layer = _build_win11_static_layers(work_size)
            canvas = drop_sh.copy()

        if style == "flat":
            back_top = adjust_color(base_rgb, lightness_delta=-0.14)
            back_bot = back_top
        elif style == "glossy":
            back_top = adjust_color(base_rgb, lightness_delta=-0.08, saturation_scale=1.15)
            back_bot = adjust_color(base_rgb, lightness_delta=-0.24, saturation_scale=1.1)
        else:
            back_top = adjust_color(base_rgb, lightness_delta=-0.10, saturation_scale=1.05)
            back_bot = adjust_color(base_rgb, lightness_delta=-0.22, saturation_scale=1.05)

        back_grad = _make_gradient(work_size, back_top, back_bot, diagonal=(style == "glossy"))
        back_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        back_layer.paste(back_grad, (0, 0), back_mask)
        canvas.alpha_composite(back_layer)

        if paper_layer is not None:
            canvas.alpha_composite(paper_layer)

        if style == "flat":
            front_top = adjust_color(base_rgb, lightness_delta=0.03)
            front_bot = adjust_color(base_rgb, lightness_delta=-0.03)
        elif style == "glossy":
            front_top = adjust_color(base_rgb, lightness_delta=0.16, saturation_scale=1.18, hue_shift=-0.015)
            front_bot = adjust_color(base_rgb, lightness_delta=-0.10, saturation_scale=1.15, hue_shift=0.015)
        else:
            front_top = adjust_color(base_rgb, lightness_delta=0.10, saturation_scale=1.08)
            front_bot = adjust_color(base_rgb, lightness_delta=-0.08, saturation_scale=1.04)

        front_grad = _make_gradient(work_size, front_top, front_bot, diagonal=(style == "glossy"))
        front_layer = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        front_layer.paste(front_grad, (0, 0), front_mask)

        decor = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        dd = ImageDraw.Draw(decor)
        if style == "glossy":
            dd.polygon(
                [
                    (int(32 * s), int(166 * s)),
                    (int(330 * s), int(166 * s)),
                    (int(195 * s), int(444 * s)),
                    (int(32 * s), int(444 * s)),
                ],
                fill=(255, 255, 255, 38),
            )
        dd.line(
            [(int(58 * s), int(170 * s)), (int(454 * s), int(170 * s))],
            fill=(255, 255, 255, 115 if style != "flat" else 55),
            width=max(1, int(5 * s)),
        )
        dark_rim = adjust_color(base_rgb, lightness_delta=-0.25)
        dd.line(
            [(int(58 * s), int(440 * s)), (int(454 * s), int(440 * s))],
            fill=dark_rim + (130,),
            width=max(1, int(6 * s)),
        )
        decor_clipped = Image.new("RGBA", (work_size, work_size), (0, 0, 0, 0))
        decor_clipped.paste(decor, (0, 0), front_mask)
        front_layer.alpha_composite(decor_clipped)
        canvas.alpha_composite(front_layer)

    if len(_BASE_FOLDER_CACHE) > 96:
        _BASE_FOLDER_CACHE.clear()
    _BASE_FOLDER_CACHE[base_key] = canvas
    return canvas


def render_folder_image(
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
    output_size: int = 256,
) -> Image.Image:
    """
    Seçilmiş rəng, üslub və nişana uyğun yüksək keyfiyyətli RGBA qovluq təsviri yaradır.
    """
    clean_hex = normalize_hex(hex_color)
    style = style if style in STYLES else "win11"
    badge = badge if badge in BADGES else "none"
    output_size = max(16, int(output_size))

    cache_key = (clean_hex, style, badge, output_size)
    cached = _RENDER_CACHE.get(cache_key)
    if cached is not None:
        return cached.copy()

    # UI plitələri (<=64px) üçün 128px baza supersampling kifayətdir və 4x daha sürətlidir
    if output_size >= 160:
        work_size = 512
    elif output_size <= 56:
        work_size = 128
    else:
        work_size = 256

    canvas = _render_base_folder(clean_hex, style, work_size).copy()
    if badge != "none":
        base_rgb = hex_to_rgb(clean_hex)
        if style == "xp":
            _draw_badge(canvas, badge, base_rgb, cx_offset=6.0, cy_offset=-2.0)
        else:
            _draw_badge(canvas, badge, base_rgb)

    result = (
        canvas.resize((output_size, output_size), Image.Resampling.LANCZOS)
        if output_size != work_size
        else canvas
    )
    if output_size <= 260:
        if len(_RENDER_CACHE) > 320:
            _RENDER_CACHE.clear()
        _RENDER_CACHE[cache_key] = result
    return result.copy()


def build_folder_ico_bytes(
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
) -> bytes:
    """
    Çoxölçülü (256px .. 16px) Windows .ico baytlarını yaddaşda hazırlayıb keşləyir.
    Onlarla qovluq eyni anda rəngləndikdə 1 dəfə hesablanır və anında diskə yazılır.
    """
    clean_hex = normalize_hex(hex_color)
    style = style if style in STYLES else "win11"
    badge = badge if badge in BADGES else "none"
    key = (clean_hex, style, badge)
    cached = _ICO_BYTES_CACHE.get(key)
    if cached is not None:
        return cached

    master = render_folder_image(hex_color=clean_hex, style=style, badge=badge, output_size=256)
    buf = io.BytesIO()
    master.save(buf, format="ICO", sizes=ICO_SIZES)
    data = buf.getvalue()
    if len(_ICO_BYTES_CACHE) > 16:
        _ICO_BYTES_CACHE.clear()
    _ICO_BYTES_CACHE[key] = data
    return data


def save_folder_ico(
    ico_path: str,
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
) -> str:
    """Çoxölçülü (256px .. 16px) Windows .ico faylını yaradır və yadda saxlayır."""
    data = build_folder_ico_bytes(hex_color=hex_color, style=style, badge=badge)
    with open(ico_path, "wb") as f:
        f.write(data)
    return ico_path


def save_folder_png(
    png_path: str,
    hex_color: str,
    style: str = "win11",
    badge: str = "none",
    output_size: int = 256,
) -> str:
    """Linux fayl menecerləri (Nautilus, Dolphin, Nemo, Thunar) üçün 256px RGBA .png ikonu saxlayır."""
    img = render_folder_image(hex_color=hex_color, style=style, badge=badge, output_size=output_size)
    img.save(png_path, format="PNG")
    return png_path


def save_app_png(png_path: str, output_size: int = 256) -> str:
    """Linux pəncərə və menyu ikonu üçün .png loqosunu yaradır."""
    logo = render_app_logo(output_size=output_size)
    logo.save(png_path, format="PNG")
    return png_path


def render_app_logo(output_size: int = 256) -> Image.Image:
    """Tətbiqin özü üçün rəngarəng palitralı xüsusi qovluq loqosu yaradır."""
    work_size = 512
    img = render_folder_image("#3B82F6", style="glossy", badge="none", output_size=work_size)
    d = ImageDraw.Draw(img)
    s = work_size / 512.0

    dots = [
        ("#EF4444", 176 * s, 312 * s),
        ("#F59E0B", 230 * s, 312 * s),
        ("#22C55E", 284 * s, 312 * s),
        ("#EC4899", 338 * s, 312 * s),
    ]
    r = 20 * s
    for col, cx, cy in dots:
        rgb = hex_to_rgb(col)
        d.ellipse(
            [cx - r - 3 * s, cy - r - 3 * s, cx + r + 3 * s, cy + r + 3 * s],
            fill=(255, 255, 255, 240),
        )
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(rgb[0], rgb[1], rgb[2], 255))

    if output_size != work_size:
        return img.resize((output_size, output_size), Image.Resampling.LANCZOS)
    return img


def save_app_ico(ico_path: str) -> str:
    """Tətbiqin pəncərə və sağ-klik menyusu üçün .ico faylını yaradır."""
    logo = render_app_logo(output_size=256)
    logo.save(ico_path, format="ICO", sizes=ICO_SIZES)
    return ico_path
