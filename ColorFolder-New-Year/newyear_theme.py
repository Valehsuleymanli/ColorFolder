"""
Qovluq Rəngləyici Yeni İl — File Explorer Qarlı & İşıqlı Pəncərə Mühərriki.
İstifadəçi 'Yeni İl (Corab)' üslublu qovluğu Explorer-də açdıqda, həmin pəncərənin
üzərində klikləri əngəlləməyən (100% click-through, WS_EX_LAYERED | WS_EX_TRANSPARENT)
yanıb-sönən bayram işıqları (girlyanda), yağan qar dənəcikləri və şaxtalı çərçivə göstərir.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import winreg
from typing import Tuple

CREATE_NO_WINDOW = 0x08000000
RUN_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "QovluqRengiYeniIl"
WATCHER_EXE_NAME = "QovluqYeniIlEfekti.exe"

CSHARP_OVERLAY_SOURCE = r"""
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

[ComImport, Guid("6D5140C1-7436-11CE-8034-00AA006009FA"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IServiceProvider {
    [PreserveSig] int QueryService(ref Guid guidService, ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppvObject);
}

[ComImport, Guid("00000114-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IOleWindow {
    [PreserveSig] int GetWindow(out IntPtr phwnd);
    [PreserveSig] int ContextSensitiveHelp([MarshalAs(UnmanagedType.Bool)] bool fEnterMode);
}

public static class Win32 {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT { public int Left, Top, Right, Bottom; }

    [StructLayout(LayoutKind.Sequential)]
    public struct POINT { public int X, Y; public POINT(int x, int y) { X = x; Y = y; } }

    [StructLayout(LayoutKind.Sequential)]
    public struct SIZE { public int cx, cy; public SIZE(int x, int y) { cx = x; cy = y; } }

    [StructLayout(LayoutKind.Sequential, Pack = 1)]
    public struct BLENDFUNCTION {
        public byte BlendOp;
        public byte BlendFlags;
        public byte SourceConstantAlpha;
        public byte AlphaFormat;
    }

    public const int WS_POPUP = unchecked((int)0x80000000);
    public const int WS_EX_LAYERED = 0x00080000;
    public const int WS_EX_TRANSPARENT = 0x00000020;
    public const int WS_EX_TOOLWINDOW = 0x00000080;
    public const int WS_EX_NOACTIVATE = 0x08000000;

    public const int GWLP_HWNDPARENT = -8;
    public const int SW_SHOWNOACTIVATE = 4;
    public const int SW_HIDE = 0;

    public const byte AC_SRC_OVER = 0x00;
    public const byte AC_SRC_ALPHA = 0x01;
    public const int ULW_ALPHA = 0x00000002;

    [DllImport("user32.dll")] public static extern bool IsWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassNameW(IntPtr hWnd, System.Text.StringBuilder lpClassName, int nMaxCount);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll", EntryPoint = "SetWindowLongPtrW")] public static extern IntPtr SetWindowLongPtr(IntPtr hWnd, int nIndex, IntPtr dwNewLong);
    [DllImport("user32.dll", ExactSpelling = true, SetLastError = true)]
    public static extern bool UpdateLayeredWindow(IntPtr hwnd, IntPtr hdcDst, ref POINT pptDst, ref SIZE psize, IntPtr hdcSrc, ref POINT pptSrc, int crKey, ref BLENDFUNCTION pblend, int dwFlags);
    [DllImport("user32.dll")] public static extern IntPtr GetDC(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern int ReleaseDC(IntPtr hWnd, IntPtr hDC);

    [DllImport("gdi32.dll")] public static extern IntPtr CreateCompatibleDC(IntPtr hDC);
    [DllImport("gdi32.dll")] public static extern bool DeleteDC(IntPtr hdc);
    [DllImport("gdi32.dll")] public static extern IntPtr SelectObject(IntPtr hDC, IntPtr hObject);
    [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr hObject);

    [DllImport("dwmapi.dll")]
    public static extern int DwmGetWindowAttribute(IntPtr hwnd, int dwAttribute, out RECT pvAttribute, int cbAttribute);

    public static RECT GetVisibleBounds(IntPtr hwnd) {
        RECT r;
        if (DwmGetWindowAttribute(hwnd, 9, out r, Marshal.SizeOf(typeof(RECT))) == 0)
            return r;
        GetWindowRect(hwnd, out r);
        return r;
    }
}

public class Snowflake {
    public float X, Y, SpeedY, AmpX, FreqX, Phase, Angle, Spin, Size;
    public bool IsCrystal;
}

public class FestiveOverlayForm : Form {
    private IntPtr _ownerExplorer = IntPtr.Zero;
    private readonly List<Snowflake> _flakes = new List<Snowflake>();
    private readonly Random _rnd = new Random();
    private Color _accentColor = Color.FromArgb(239, 68, 68);
    private string _folderTitle = "Yeni \u0130l Qovlu\u011Fu";
    private float _tick = 0f;
    private readonly Font _badgeFont = new Font("Segoe UI Semibold", 8.8f, FontStyle.Bold);

    private static readonly Color[] BulbPalette = new Color[] {
        Color.FromArgb(255, 75, 85),
        Color.FromArgb(255, 202, 58),
        Color.FromArgb(34, 211, 138),
        Color.FromArgb(56, 189, 248),
        Color.FromArgb(244, 114, 182)
    };

    public FestiveOverlayForm() {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        Bounds = new Rectangle(-32000, -32000, 10, 10);
        InitFlakes(1000, 700);
    }

    protected override CreateParams CreateParams {
        get {
            CreateParams cp = base.CreateParams;
            cp.Style = Win32.WS_POPUP;
            cp.ExStyle = Win32.WS_EX_LAYERED | Win32.WS_EX_TRANSPARENT | Win32.WS_EX_TOOLWINDOW | Win32.WS_EX_NOACTIVATE;
            return cp;
        }
    }

    protected override bool ShowWithoutActivation { get { return true; } }

    private void InitFlakes(int w, int h) {
        _flakes.Clear();
        for (int i = 0; i < 42; i++) {
            _flakes.Add(new Snowflake {
                X = (float)(_rnd.NextDouble() * Math.Max(400, w)),
                Y = (float)(_rnd.NextDouble() * Math.Max(300, h)),
                SpeedY = 0.85f + (float)_rnd.NextDouble() * 1.55f,
                AmpX = 0.35f + (float)_rnd.NextDouble() * 0.75f,
                FreqX = 0.025f + (float)_rnd.NextDouble() * 0.03f,
                Phase = (float)(_rnd.NextDouble() * Math.PI * 2),
                Angle = (float)(_rnd.NextDouble() * 360),
                Spin = -1.2f + (float)_rnd.NextDouble() * 2.4f,
                Size = (i % 3 == 0) ? (6.5f + (float)_rnd.NextDouble() * 5.0f) : (2.2f + (float)_rnd.NextDouble() * 3.0f),
                IsCrystal = (i % 3 == 0)
            });
        }
    }

    public void AttachAndRender(IntPtr explorerHwnd, Color accent, string folderName) {
        _accentColor = accent;
        if (!string.IsNullOrEmpty(folderName)) _folderTitle = folderName;

        Win32.RECT r = Win32.GetVisibleBounds(explorerHwnd);
        int w = r.Right - r.Left;
        int h = r.Bottom - r.Top;
        if (w < 160 || h < 120) {
            HideOverlay();
            return;
        }

        if (_ownerExplorer != explorerHwnd) {
            _ownerExplorer = explorerHwnd;
            Win32.SetWindowLongPtr(this.Handle, Win32.GWLP_HWNDPARENT, explorerHwnd);
        }

        if (!this.Visible) {
            Win32.ShowWindow(this.Handle, Win32.SW_SHOWNOACTIVATE);
        }

        _tick += 1f;
        StepSnow(w, h);
        RenderLayeredBitmap(r.Left, r.Top, w, h);
    }

    public void HideOverlay() {
        if (this.Visible) {
            Win32.ShowWindow(this.Handle, Win32.SW_HIDE);
        }
        if (_ownerExplorer != IntPtr.Zero) {
            Win32.SetWindowLongPtr(this.Handle, Win32.GWLP_HWNDPARENT, IntPtr.Zero);
            _ownerExplorer = IntPtr.Zero;
        }
    }

    private void StepSnow(int w, int h) {
        foreach (Snowflake f in _flakes) {
            f.Y += f.SpeedY;
            f.X += (float)Math.Sin(_tick * f.FreqX + f.Phase) * f.AmpX;
            f.Angle += f.Spin;
            if (f.Y > h - 8) {
                f.Y = 44f;
                f.X = 16f + (float)(_rnd.NextDouble() * Math.Max(60, w - 32));
            }
            if (f.X < 10) f.X = w - 14;
            if (f.X > w - 10) f.X = 14;
        }
    }

    private void RenderLayeredBitmap(int screenX, int screenY, int w, int h) {
        using (Bitmap bmp = new Bitmap(w, h, PixelFormat.Format32bppArgb)) {
            using (Graphics g = Graphics.FromImage(bmp)) {
                g.SmoothingMode = SmoothingMode.AntiAlias;
                g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                g.Clear(Color.Transparent);

                using (Pen outerGlow = new Pen(Color.FromArgb(52, _accentColor), 6f)) {
                    DrawRoundedRect(g, outerGlow, 3, 3, w - 6, h - 6, 10);
                }
                using (Pen goldRim = new Pen(Color.FromArgb(135, 251, 191, 36), 1.8f)) {
                    DrawRoundedRect(g, goldRim, 2, 2, w - 4, h - 4, 10);
                }

                DrawFairyGarland(g, w);
                if (w > 460) {
                    DrawHolidayBadge(g, w);
                }
                DrawSnowflakes(g);
                DrawBottomSnowCorners(g, w, h);
            }

            IntPtr screenDc = Win32.GetDC(IntPtr.Zero);
            IntPtr memDc = Win32.CreateCompatibleDC(screenDc);
            IntPtr hBitmap = IntPtr.Zero;
            IntPtr oldBitmap = IntPtr.Zero;
            try {
                hBitmap = bmp.GetHbitmap(Color.FromArgb(0));
                oldBitmap = Win32.SelectObject(memDc, hBitmap);
                Win32.SIZE size = new Win32.SIZE(w, h);
                Win32.POINT ptDst = new Win32.POINT(screenX, screenY);
                Win32.POINT ptSrc = new Win32.POINT(0, 0);
                Win32.BLENDFUNCTION blend = new Win32.BLENDFUNCTION {
                    BlendOp = Win32.AC_SRC_OVER,
                    BlendFlags = 0,
                    SourceConstantAlpha = 255,
                    AlphaFormat = Win32.AC_SRC_ALPHA
                };
                Win32.UpdateLayeredWindow(this.Handle, screenDc, ref ptDst, ref size, memDc, ref ptSrc, 0, ref blend, Win32.ULW_ALPHA);
            } finally {
                if (oldBitmap != IntPtr.Zero) Win32.SelectObject(memDc, oldBitmap);
                if (hBitmap != IntPtr.Zero) Win32.DeleteObject(hBitmap);
                Win32.DeleteDC(memDc);
                Win32.ReleaseDC(IntPtr.Zero, screenDc);
            }
        }
    }

    private void DrawFairyGarland(Graphics g, int w) {
        int span = 128;
        int baseY = 36;
        int sag = 15;
        int bulbIdx = 0;

        using (Pen wirePen = new Pen(Color.FromArgb(185, 20, 83, 45), 2.2f))
        using (Pen pinePen = new Pen(Color.FromArgb(165, 22, 163, 74), 3.2f))
        using (Brush berry = new SolidBrush(Color.FromArgb(225, 239, 68, 68)))
        using (Brush socketB = new SolidBrush(Color.FromArgb(210, 51, 65, 85))) {
            for (int x0 = 12; x0 < w - 20; x0 += span) {
                int x1 = Math.Min(w - 12, x0 + span);
                g.DrawBezier(wirePen, x0, baseY, x0 + (x1 - x0) / 3, baseY + sag, x0 + 2 * (x1 - x0) / 3, baseY + sag, x1, baseY);

                if (x0 < w - 165) {
                    g.DrawLine(pinePen, x0 - 6, baseY + 3, x0 + 6, baseY - 2);
                    g.DrawLine(pinePen, x0 - 5, baseY - 2, x0 + 6, baseY + 4);
                    g.FillEllipse(berry, x0 - 3, baseY - 3, 6, 6);
                }

                float[] ts = new float[] { 0.33f, 0.67f };
                foreach (float u in ts) {
                    float bx = x0 + (x1 - x0) * u;
                    if (bx > w - 160) {
                        // Pəncərə idarə düymələrinin (Min/Max/Close) üstünü tam təmiz saxla
                        bulbIdx++;
                        continue;
                    }
                    float parabola = 4f * u * (1f - u);
                    float by = baseY + sag * 0.78f * parabola + 4f;

                    Color c = BulbPalette[bulbIdx % BulbPalette.Length];
                    float wave = 0.42f + 0.58f * (0.5f + 0.5f * (float)Math.Sin(_tick * 0.14f + bulbIdx * 1.35f));

                    int haloR = (int)(12 + 5 * wave);
                    using (GraphicsPath gp = new GraphicsPath()) {
                        gp.AddEllipse(bx - haloR, by - haloR, haloR * 2, haloR * 2);
                        using (PathGradientBrush pgb = new PathGradientBrush(gp)) {
                            pgb.CenterColor = Color.FromArgb((int)(125 * wave), c);
                            pgb.SurroundColors = new Color[] { Color.FromArgb(0, c) };
                            g.FillPath(pgb, gp);
                        }
                    }

                    g.FillRectangle(socketB, bx - 2.2f, by - 6f, 4.4f, 3.5f);
                    using (Brush bulbB = new SolidBrush(Color.FromArgb((int)(185 + 70 * wave), c))) {
                        g.FillEllipse(bulbB, bx - 4.2f, by - 3f, 8.4f, 10.2f);
                    }
                    using (Brush specB = new SolidBrush(Color.FromArgb((int)(190 * wave), 255, 255, 255))) {
                        g.FillEllipse(specB, bx - 2.0f, by - 1.2f, 3.0f, 3.5f);
                    }
                    bulbIdx++;
                }
            }
        }
    }

    private void DrawHolidayBadge(Graphics g, int w) {
        string label = "\u2744  Yeni \u0130l Qovlu\u011Fu";
        SizeF sz = g.MeasureString(label, _badgeFont);
        float bw = sz.Width + 24f;
        float bh = 24f;
        float bx = w - bw - 156f;
        float by = 7f;
        if (bx < 180) return;

        using (GraphicsPath path = RoundedPath(bx, by, bw, bh, 12f)) {
            using (LinearGradientBrush bg = new LinearGradientBrush(
                new RectangleF(bx, by, bw, bh),
                Color.FromArgb(215, 15, 46, 38),
                Color.FromArgb(215, 30, 27, 75),
                LinearGradientMode.Horizontal)) {
                g.FillPath(bg, path);
            }
            using (Pen border = new Pen(Color.FromArgb(190, 251, 191, 36), 1.2f)) {
                g.DrawPath(border, path);
            }
        }
        using (Brush dot = new SolidBrush(Color.FromArgb(240, 239, 68, 68))) {
            g.FillEllipse(dot, bx + 8f, by + 8f, 8f, 8f);
        }
        using (Brush tb = new SolidBrush(Color.FromArgb(245, 254, 243, 199))) {
            g.DrawString(label, _badgeFont, tb, bx + 18f, by + (bh - sz.Height) / 2f);
        }
    }

    private void DrawSnowflakes(Graphics g) {
        using (Pen crystalPen = new Pen(Color.FromArgb(195, 240, 249, 255), 1.4f))
        using (Brush dotBrush = new SolidBrush(Color.FromArgb(165, 241, 245, 249))) {
            foreach (Snowflake f in _flakes) {
                if (!f.IsCrystal) {
                    g.FillEllipse(dotBrush, f.X - f.Size, f.Y - f.Size, f.Size * 2, f.Size * 2);
                } else {
                    GraphicsState st = g.Save();
                    g.TranslateTransform(f.X, f.Y);
                    g.RotateTransform(f.Angle);
                    float r = f.Size;
                    for (int k = 0; k < 3; k++) {
                        double a = k * Math.PI / 3.0;
                        float dx = (float)(Math.Cos(a) * r);
                        float dy = (float)(Math.Sin(a) * r);
                        g.DrawLine(crystalPen, -dx, -dy, dx, dy);
                    }
                    g.Restore(st);
                }
            }
        }
    }

    private void DrawBottomSnowCorners(Graphics g, int w, int h) {
        using (SolidBrush snow = new SolidBrush(Color.FromArgb(85, 241, 245, 249))) {
            g.FillEllipse(snow, -25, h - 18, 130, 32);
            g.FillEllipse(snow, w - 115, h - 18, 140, 32);
        }
    }

    private static GraphicsPath RoundedPath(float x, float y, float w, float h, float r) {
        GraphicsPath p = new GraphicsPath();
        float d = r * 2f;
        p.AddArc(x, y, d, d, 180, 90);
        p.AddArc(x + w - d, y, d, d, 270, 90);
        p.AddArc(x + w - d, y + h - d, d, d, 0, 90);
        p.AddArc(x, y + h - d, d, d, 90, 90);
        p.CloseFigure();
        return p;
    }

    private static void DrawRoundedRect(Graphics g, Pen pen, float x, float y, float w, float h, float r) {
        using (GraphicsPath p = RoundedPath(x, y, w, h, r)) {
            g.DrawPath(pen, p);
        }
    }
}

public static class ExplorerScanner {
    private static Guid SID_STopLevelBrowser = new Guid("4C96BE40-915C-11CF-99D3-00AA004AE837");
    private static Guid IID_IOleWindow = new Guid("00000114-0000-0000-C000-000000000046");

    private static void SafeReleaseCom(object obj) {
        if (obj != null && Marshal.IsComObject(obj)) {
            try { Marshal.FinalReleaseComObject(obj); } catch { }
        }
    }

    private static bool IsActiveTab(object webBrowserItem) {
        object browserObj = null;
        try {
            IServiceProvider sp = webBrowserItem as IServiceProvider;
            if (sp == null) return true;
            if (sp.QueryService(ref SID_STopLevelBrowser, ref IID_IOleWindow, out browserObj) == 0 && browserObj != null) {
                IOleWindow ole = browserObj as IOleWindow;
                if (ole != null) {
                    IntPtr tabHwnd;
                    if (ole.GetWindow(out tabHwnd) == 0 && tabHwnd != IntPtr.Zero) {
                        return Win32.IsWindowVisible(tabHwnd);
                    }
                }
            }
        } catch {
        } finally {
            SafeReleaseCom(browserObj);
        }
        return true;
    }

    public static bool FindOpenNewYearExplorer(out IntPtr bestHwnd, out Color accent, out string folderName) {
        bestHwnd = IntPtr.Zero;
        accent = Color.FromArgb(239, 68, 68);
        folderName = "";

        dynamic shell = null;
        dynamic windows = null;
        try {
            Type shellType = Type.GetTypeFromProgID("Shell.Application");
            if (shellType == null) return false;
            shell = Activator.CreateInstance(shellType);
            windows = shell.Windows();
            int count = (int)windows.Count;

            for (int i = 0; i < count; i++) {
                dynamic item = null;
                try {
                    item = windows.Item(i);
                    if (item == null) continue;
                    IntPtr hwnd = new IntPtr((long)item.HWND);
                    if (hwnd == IntPtr.Zero || !Win32.IsWindow(hwnd) || !Win32.IsWindowVisible(hwnd) || Win32.IsIconic(hwnd))
                        continue;

                    if (!IsActiveTab(item))
                        continue;

                    string path = (string)item.Document.Folder.Self.Path;
                    if (string.IsNullOrEmpty(path) || !Directory.Exists(path))
                        continue;

                    string[] matches = Directory.GetFiles(path, ".qovluq_rengi_*_newyear_*.ico");
                    if (matches != null && matches.Length > 0) {
                        bestHwnd = hwnd;
                        folderName = Path.GetFileName(path.TrimEnd('\\'));
                        accent = ParseHexFromIconName(Path.GetFileName(matches[0]));
                        return true;
                    }
                } catch {
                } finally {
                    SafeReleaseCom(item);
                }
            }
        } catch {
        } finally {
            SafeReleaseCom(windows);
            SafeReleaseCom(shell);
        }
        return false;
    }

    private static Color ParseHexFromIconName(string fname) {
        try {
            string prefix = ".qovluq_rengi_";
            if (fname.StartsWith(prefix) && fname.Length >= prefix.Length + 6) {
                string hx = fname.Substring(prefix.Length, 6);
                int val = Convert.ToInt32(hx, 16);
                return Color.FromArgb((val >> 16) & 255, (val >> 8) & 255, val & 255);
            }
        } catch { }
        return Color.FromArgb(239, 68, 68);
    }
}

public static class Program {
    private static FestiveOverlayForm _overlay;
    private static System.Windows.Forms.Timer _timer;
    private static int _scanCounter = 0;
    private static IntPtr _cachedHwnd = IntPtr.Zero;
    private static Color _cachedAccent = Color.FromArgb(239, 68, 68);
    private static string _cachedTitle = "";

    [STAThread]
    public static void Main(string[] args) {
        bool createdNew;
        using (Mutex mutex = new Mutex(true, "Local\\QovluqRengiYeniIlOverlayWatcher", out createdNew)) {
            if (!createdNew) return;

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _overlay = new FestiveOverlayForm();
            IntPtr dummy = _overlay.Handle;

            _timer = new System.Windows.Forms.Timer();
            _timer.Interval = 350;
            _timer.Tick += OnTick;
            _timer.Start();

            Application.Run();
        }
    }

    private static bool IsExplorerFocused(IntPtr explorerHwnd) {
        IntPtr fg = Win32.GetForegroundWindow();
        if (fg == explorerHwnd) return true;
        if (fg == IntPtr.Zero) return false;
        System.Text.StringBuilder sb = new System.Text.StringBuilder(64);
        Win32.GetClassNameW(fg, sb, 64);
        string cls = sb.ToString();
        return cls == "#32768" || cls.IndexOf("Popup", StringComparison.OrdinalIgnoreCase) >= 0;
    }

    private static void OnTick(object sender, EventArgs e) {
        _scanCounter++;
        bool needRescan = (_cachedHwnd == IntPtr.Zero) || (_scanCounter % 10 == 0);
        if (needRescan) {
            IntPtr foundHwnd;
            Color col;
            string title;
            if (ExplorerScanner.FindOpenNewYearExplorer(out foundHwnd, out col, out title)) {
                _cachedHwnd = foundHwnd;
                _cachedAccent = col;
                _cachedTitle = title;
            } else {
                _cachedHwnd = IntPtr.Zero;
                _overlay.HideOverlay();
                if (_timer.Interval != 420) _timer.Interval = 420;
                return;
            }
        }

        if (_cachedHwnd != IntPtr.Zero) {
            if (!Win32.IsWindow(_cachedHwnd) || !Win32.IsWindowVisible(_cachedHwnd) || Win32.IsIconic(_cachedHwnd)) {
                _cachedHwnd = IntPtr.Zero;
                _overlay.HideOverlay();
                _timer.Interval = 420;
                return;
            }
            if (!IsExplorerFocused(_cachedHwnd)) {
                _overlay.HideOverlay();
                if (_timer.Interval != 250) _timer.Interval = 250;
                return;
            }
            if (_timer.Interval != 34) _timer.Interval = 34;
            _overlay.AttachAndRender(_cachedHwnd, _cachedAccent, _cachedTitle);
        }
    }
}
"""


def get_theme_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "QovluqRengiYeniIl", "newyear_theme")
    os.makedirs(path, exist_ok=True)
    return path


def _find_csc() -> str:
    win_dir = os.environ.get("WINDIR") or r"C:\Windows"
    candidates = [
        os.path.join(win_dir, "Microsoft.NET", "Framework64", "v4.0.30319", "csc.exe"),
        os.path.join(win_dir, "Microsoft.NET", "Framework", "v4.0.30319", "csc.exe"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(".NET Framework C# kompilyatoru (csc.exe) tapılmadı.")


def build_newyear_watcher_exe() -> str:
    """QovluqYeniIlEfekti.exe fon xidmətini kompilyasiya edir (yalnız dəyişiklik olduqda)."""
    tdir = get_theme_dir()
    cs_path = os.path.join(tdir, "QovluqYeniIlEfekti.cs")
    exe_path = os.path.join(tdir, WATCHER_EXE_NAME)
    hash_path = os.path.join(tdir, "watcher.sha256")

    src_hash = hashlib.sha256(CSHARP_OVERLAY_SOURCE.encode("utf-8")).hexdigest()
    old_hash = ""
    if os.path.exists(hash_path):
        try:
            with open(hash_path, "r", encoding="utf-8") as hf:
                old_hash = hf.read().strip()
        except OSError:
            pass

    if not os.path.exists(exe_path) or old_hash != src_hash:
        subprocess.run(
            ["taskkill", "/F", "/IM", WATCHER_EXE_NAME],
            capture_output=True,
            creationflags=CREATE_NO_WINDOW,
        )
        with open(cs_path, "w", encoding="utf-8") as f:
            f.write(CSHARP_OVERLAY_SOURCE)

        csc = _find_csc()
        res = subprocess.run(
            [
                csc,
                "/nologo",
                "/optimize+",
                "/target:winexe",
                "/platform:x64",
                "/r:System.Windows.Forms.dll",
                "/r:System.Drawing.dll",
                "/r:Microsoft.CSharp.dll",
                f"/out:{exe_path}",
                cs_path,
            ],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not os.path.exists(exe_path):
            raise RuntimeError(f"Yeni İl pəncərə mühərriki xətası:\n{res.stdout}\n{res.stderr}")

        with open(hash_path, "w", encoding="utf-8") as f:
            f.write(src_hash)

    return exe_path


def is_newyear_watcher_running() -> bool:
    """Qarlı Explorer pəncərə xidmətinin hazırda aktiv olub-olmadığını yoxlayır."""
    if sys.platform != "win32":
        return False
    try:
        res = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {WATCHER_EXE_NAME}", "/NH"],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
        )
        return WATCHER_EXE_NAME.lower() in (res.stdout or "").lower()
    except Exception:
        return False


def ensure_newyear_watcher_running(register_autostart: bool = True) -> Tuple[bool, str]:
    """Yeni İl qovluğu yaradıldıqda Explorer pəncərə effektini avtomatik işə salır."""
    if sys.platform != "win32":
        return False, "Yalnız Windows dəstəklənir."
    try:
        exe_path = build_newyear_watcher_exe()
        if register_autostart:
            try:
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_REG_KEY) as key:
                    winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
            except OSError:
                pass

        DETACHED_PROCESS = 0x00000008
        subprocess.Popen(
            [exe_path],
            cwd=os.path.dirname(exe_path),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
        )
        return True, exe_path
    except Exception as exc:
        return False, str(exc)


def stop_newyear_watcher(remove_autostart: bool = True) -> None:
    """Yeni İl pəncərə effektini dayandırır."""
    if sys.platform != "win32":
        return
    subprocess.run(
        ["taskkill", "/F", "/IM", WATCHER_EXE_NAME],
        capture_output=True,
        creationflags=CREATE_NO_WINDOW,
    )
    if remove_autostart:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, RUN_REG_KEY, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, RUN_VALUE_NAME)
        except (FileNotFoundError, OSError):
            pass
