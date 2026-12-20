"""
ColorFolder — Qovluq Üzərində Gözlədikdə Balaca Önizləmə Pəncərəsi (Hover Peek).
Masaüstü və File Explorer-də istənilən qovluğun üzərində ~0.5 saniyə dayandıqda,
həmin qovluğun içindəki fayl və alt-qovluqları göstərən yüngül tünd pəncərə açılır;
istənilən fayla tək kliklə birbaşa açmaq mümkündür.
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
RUN_VALUE_NAME = "ColorFolderHoverPeek"
PEEK_EXE_NAME = "QovluqOnizleme.exe"

CSHARP_PEEK_SOURCE = r"""
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[ComImport, Guid("618736E0-3C3D-11CF-810C-00AA00389B71"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
public interface IAcc {
    object accParent { get; }
    int accChildCount { get; }
    object get_accChild(object varChild);
    string get_accName(object varChild);
    string get_accValue(object varChild);
    string get_accDescription(object varChild);
    object get_accRole(object varChild);
    object get_accState(object varChild);
    string get_accHelp(object varChild);
    int get_accHelpTopic(out string pszHelpFile, object varChild);
    string get_accKeyboardShortcut(object varChild);
    object accFocus { get; }
    object accSelection { get; }
    string get_accDefaultAction(object varChild);
    void accSelect(int flagsSelect, object varChild);
    void accLocation(out int pxLeft, out int pyTop, out int pcxWidth, out int pcyHeight, object varChild);
    object accNavigate(int navDir, object varStart);
    object accHitTest(int xLeft, int yTop);
    void accDoDefaultAction(object varChild);
    void set_accName(object varChild, string szName);
    void set_accValue(object varChild, string szValue);
}

[ComImport, Guid("6D5140C1-7436-11CE-8034-00AA006009FA"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IServiceProvider {
    [PreserveSig] int QueryService(ref Guid guidService, ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppvObject);
}

[ComImport, Guid("00000114-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IOleWindow {
    [PreserveSig] int GetWindow(out IntPtr phwnd);
    [PreserveSig] int ContextSensitiveHelp([MarshalAs(UnmanagedType.Bool)] bool fEnterMode);
}

public static class Native {
    [StructLayout(LayoutKind.Sequential)]
    public struct POINT { public int X, Y; }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct SHFILEINFO {
        public IntPtr hIcon;
        public int iIcon;
        public uint dwAttributes;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)]
        public string szDisplayName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 80)]
        public string szTypeName;
    }

    public const int WS_EX_TOOLWINDOW = 0x00000080;
    public const int WS_EX_TOPMOST = 0x00000008;
    public const int WS_EX_NOACTIVATE = 0x08000000;
    public const uint GA_ROOT = 2;
    public const uint SHGFI_ICON = 0x100;
    public const uint SHGFI_LARGEICON = 0x0;
    public const uint SHGFI_SMALLICON = 0x1;
    public const int SW_SHOWNOACTIVATE = 4;
    public const int SW_HIDE = 0;

    [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT pt);
    [DllImport("user32.dll")] public static extern IntPtr GetAncestor(IntPtr hwnd, uint gaFlags);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassNameW(IntPtr hwnd, StringBuilder sb, int max);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool DestroyIcon(IntPtr hIcon);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr value);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT lpPoint);
    [DllImport("user32.dll")] public static extern uint GetDpiForWindow(IntPtr hwnd);

    public static void EnablePerMonitorDpi() {
        try {
            if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return;
        } catch { }
        try { SetProcessDPIAware(); } catch { }
    }

    public static float GetScaleForPoint(Point pt, IntPtr fallbackHwnd) {
        try {
            POINT np = new POINT { X = pt.X, Y = pt.Y };
            IntPtr h = WindowFromPoint(np);
            if (h == IntPtr.Zero) h = fallbackHwnd;
            if (h != IntPtr.Zero) {
                uint dpi = GetDpiForWindow(h);
                if (dpi >= 96 && dpi <= 480) return dpi / 96f;
            }
        } catch { }
        return 1.0f;
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr SHGetFileInfoW(string pszPath, uint dwFileAttributes, ref SHFILEINFO psfi, uint cbFileInfo, uint uFlags);
    [DllImport("oleacc.dll")]
    public static extern int AccessibleObjectFromPoint(long pt, [MarshalAs(UnmanagedType.Interface)] out IAcc ppacc, out object pvarChild);
    [DllImport("dwmapi.dll")]
    public static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int attrValue, int attrSize);
    [DllImport("kernel32.dll")] public static extern IntPtr GetCurrentProcess();
    [DllImport("kernel32.dll")] public static extern bool SetProcessWorkingSetSize(IntPtr hProcess, IntPtr min, IntPtr max);

    public static string GetClassName(IntPtr hwnd) {
        if (hwnd == IntPtr.Zero) return "";
        StringBuilder sb = new StringBuilder(64);
        GetClassNameW(hwnd, sb, 64);
        return sb.ToString();
    }

    public static Bitmap GetShellIcon(string path, bool large) {
        try {
            SHFILEINFO sfi = new SHFILEINFO();
            uint flags = SHGFI_ICON | (large ? SHGFI_LARGEICON : SHGFI_SMALLICON);
            IntPtr res = SHGetFileInfoW(path, 0, ref sfi, (uint)Marshal.SizeOf(typeof(SHFILEINFO)), flags);
            if (res != IntPtr.Zero && sfi.hIcon != IntPtr.Zero) {
                try {
                    using (Icon ic = Icon.FromHandle(sfi.hIcon)) {
                        return ic.ToBitmap();
                    }
                } finally {
                    DestroyIcon(sfi.hIcon);
                }
            }
        } catch { }
        return null;
    }

    public static bool EnableFluentWindowChrome(IntPtr hwnd, Color borderCol) {
        bool roundedOk = false;
        try {
            int pref = 2; // DWMWCP_ROUND
            roundedOk = (DwmSetWindowAttribute(hwnd, 33, ref pref, sizeof(int)) == 0);
            int dark = 1;
            DwmSetWindowAttribute(hwnd, 20, ref dark, sizeof(int));
            int colorRef = borderCol.R | (borderCol.G << 8) | (borderCol.B << 16);
            DwmSetWindowAttribute(hwnd, 34, ref colorRef, sizeof(int)); // DWMWA_BORDER_COLOR
        } catch { }
        return roundedOk;
    }
}

public static class FolderResolver {
    private static Guid SID_STopLevelBrowser = new Guid("4C96BE40-915C-11CF-99D3-00AA004AE837");
    private static Guid IID_IOleWindow = new Guid("00000114-0000-0000-C000-000000000046");

    private static bool IsActiveTab(object webBrowserItem) {
        object browserObj = null;
        try {
            IServiceProvider sp = webBrowserItem as IServiceProvider;
            if (sp == null) return true;
            if (sp.QueryService(ref SID_STopLevelBrowser, ref IID_IOleWindow, out browserObj) == 0 && browserObj != null) {
                IOleWindow ole = browserObj as IOleWindow;
                if (ole != null) {
                    IntPtr tabHwnd;
                    if (ole.GetWindow(out tabHwnd) == 0 && tabHwnd != IntPtr.Zero)
                        return Native.IsWindowVisible(tabHwnd);
                }
            }
        } catch {
        } finally {
            if (browserObj != null && Marshal.IsComObject(browserObj)) {
                try { Marshal.ReleaseComObject(browserObj); } catch { }
            }
        }
        return true;
    }

    private static string GetExplorerDirectory(IntPtr explorerHwnd) {
        dynamic shell = null;
        dynamic windows = null;
        try {
            Type t = Type.GetTypeFromProgID("Shell.Application");
            if (t == null) return null;
            shell = Activator.CreateInstance(t);
            windows = shell.Windows();
            int count = (int)windows.Count;
            for (int i = 0; i < count; i++) {
                dynamic item = null;
                try {
                    item = windows.Item(i);
                    if (item == null) continue;
                    IntPtr h = new IntPtr((long)item.HWND);
                    if (h != explorerHwnd) continue;
                    if (!IsActiveTab(item)) continue;
                    string p = (string)item.Document.Folder.Self.Path;
                    if (!string.IsNullOrEmpty(p) && Directory.Exists(p))
                        return p;
                } catch {
                } finally {
                    if (item != null && Marshal.IsComObject(item)) {
                        try { Marshal.ReleaseComObject(item); } catch { }
                    }
                }
            }
        } catch {
        } finally {
            if (windows != null && Marshal.IsComObject(windows)) { try { Marshal.ReleaseComObject(windows); } catch { } }
            if (shell != null && Marshal.IsComObject(shell)) { try { Marshal.ReleaseComObject(shell); } catch { } }
        }
        return null;
    }

    public static bool TryResolveHoveredFolder(Point pt, out string folderPath, out Rectangle itemBounds) {
        folderPath = null;
        itemBounds = Rectangle.Empty;

        Native.POINT npt = new Native.POINT { X = pt.X, Y = pt.Y };
        IntPtr under = Native.WindowFromPoint(npt);
        if (under == IntPtr.Zero) return false;
        IntPtr root = Native.GetAncestor(under, Native.GA_ROOT);
        if (root == IntPtr.Zero) root = under;

        string rootCls = Native.GetClassName(root);
        string underCls = Native.GetClassName(under);
        bool isDesktop = (rootCls == "Progman" || rootCls == "WorkerW" || underCls == "SysListView32" || underCls == "SHELLDLL_DefView");
        bool isExplorer = (rootCls == "CabinetWClass");
        if (!isDesktop && !isExplorer) return false;

        try {
            long packed = ((long)pt.Y << 32) | ((uint)pt.X);
            IAcc acc;
            object varChild;
            int hr = Native.AccessibleObjectFromPoint(packed, out acc, out varChild);
            if (hr != 0 || acc == null) return false;

            string name = "";
            try { name = (acc.get_accName(varChild) ?? "").Trim(); } catch { }
            if (string.IsNullOrEmpty(name)) {
                try {
                    IAcc parent = acc.accParent as IAcc;
                    if (parent != null) name = (parent.get_accName(0) ?? "").Trim();
                } catch { }
            }
            if (string.IsNullOrEmpty(name)) return false;

            int nl = name.IndexOfAny(new char[] { '\r', '\n' });
            if (nl > 0) name = name.Substring(0, nl).Trim();
            if (string.IsNullOrEmpty(name) || name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)
                return false;

            try {
                int lx, ly, lw, lh;
                acc.accLocation(out lx, out ly, out lw, out lh, varChild);
                if (lw > 8 && lh > 8 && lw < 600 && lh < 300) {
                    itemBounds = new Rectangle(lx, ly, lw, lh);
                } else {
                    itemBounds = new Rectangle(pt.X - 36, pt.Y - 36, 72, 72);
                }
            } catch {
                itemBounds = new Rectangle(pt.X - 36, pt.Y - 36, 72, 72);
            }

            if (isDesktop) {
                List<string> desktopRoots = new List<string>();
                desktopRoots.Add(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory));
                desktopRoots.Add(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory));
                string oneDrive = Environment.GetEnvironmentVariable("OneDrive");
                if (!string.IsNullOrEmpty(oneDrive)) {
                    desktopRoots.Add(Path.Combine(oneDrive, "Desktop"));
                    desktopRoots.Add(Path.Combine(oneDrive, "Masa\u00FCst\u00FC"));
                }
                foreach (string dr in desktopRoots) {
                    if (string.IsNullOrEmpty(dr)) continue;
                    string cand = Path.Combine(dr, name);
                    if (Directory.Exists(cand)) {
                        folderPath = cand;
                        return true;
                    }
                }
            } else if (isExplorer) {
                string curDir = GetExplorerDirectory(root);
                if (!string.IsNullOrEmpty(curDir)) {
                    string cand = Path.Combine(curDir, name);
                    if (Directory.Exists(cand)) {
                        folderPath = cand;
                        return true;
                    }
                }
            }
        } catch { }
        return false;
    }
}

public class PeekPopupForm : Form {
    private class EntryItem {
        public string Name;
        public string FullPath;
        public bool IsFolder;
        public string MetaText;
        public Bitmap Icon;
    }

    private readonly List<EntryItem> _items = new List<EntryItem>();
    private readonly Stack<string> _navStack = new Stack<string>();
    private Bitmap _folderHeroIcon = null;
    private string _currentFolder = "";
    private string _folderTitle = "";
    private string _subtitleText = "";
    private Color _accent = Color.FromArgb(99, 102, 241);
    private float _scale = 1.0f;
    private bool _dwmRounded = false;

    private int _hoverRow = -1;
    private bool _hoverRowDrill = false;
    private bool _hoverOpenBtn = false;
    private bool _hoverBackBtn = false;
    private int _scrollOffset = 0;
    private int _maxScroll = 0;

    private Rectangle _openBtnRect;
    private Rectangle _backBtnRect;
    private Rectangle _listAreaRect;
    private int _rowH;
    private int _rowStep;

    private readonly System.Windows.Forms.Timer _fadeTimer;

    private static readonly Color BgApp = Color.FromArgb(11, 16, 32);
    private static readonly Color BgCardTop = Color.FromArgb(19, 27, 50);
    private static readonly Color BgRowHover = Color.FromArgb(27, 38, 68);
    private static readonly Color BgPill = Color.FromArgb(24, 34, 62);
    private static readonly Color BorderDark = Color.FromArgb(42, 55, 88);
    private static readonly Color TextPrimary = Color.FromArgb(241, 245, 249);
    private static readonly Color TextSecondary = Color.FromArgb(148, 163, 192);
    private static readonly Color TextMuted = Color.FromArgb(100, 116, 139);
    private static readonly Color DefaultAccent = Color.FromArgb(99, 102, 241);

    private int S(float v) { return Math.Max(1, (int)Math.Round(v * _scale)); }

    public PeekPopupForm() {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        BackColor = BgApp;
        DoubleBuffered = true;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer, true);
        Size = new Size(320, 220);

        _fadeTimer = new System.Windows.Forms.Timer { Interval = 16 };
        _fadeTimer.Tick += (s, e) => {
            if (Opacity < 0.97) {
                Opacity = Math.Min(0.98, Opacity + 0.24);
            } else {
                Opacity = 0.98;
                _fadeTimer.Stop();
            }
        };
    }

    protected override CreateParams CreateParams {
        get {
            CreateParams cp = base.CreateParams;
            cp.ExStyle |= Native.WS_EX_TOOLWINDOW | Native.WS_EX_TOPMOST | Native.WS_EX_NOACTIVATE;
            return cp;
        }
    }

    protected override bool ShowWithoutActivation { get { return true; } }

    protected override void OnHandleCreated(EventArgs e) {
        base.OnHandleCreated(e);
        _dwmRounded = Native.EnableFluentWindowChrome(this.Handle, BorderDark);
    }

    private static GraphicsPath RoundRect(RectangleF r, float rad) {
        GraphicsPath gp = new GraphicsPath();
        float d = Math.Min(rad * 2f, Math.Min(r.Width, r.Height));
        if (d <= 1f) { gp.AddRectangle(r); return gp; }
        gp.AddArc(r.X, r.Y, d, d, 180, 90);
        gp.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        gp.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        gp.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        gp.CloseFigure();
        return gp;
    }

    private static Color DetectFolderAccent(string folderPath) {
        try {
            string[] icos = Directory.GetFiles(folderPath, ".qovluq_rengi_*.ico");
            if (icos != null && icos.Length > 0) {
                string fn = Path.GetFileName(icos[0]);
                const string pfx = ".qovluq_rengi_";
                if (fn.StartsWith(pfx) && fn.Length >= pfx.Length + 6) {
                    int rgb = Convert.ToInt32(fn.Substring(pfx.Length, 6), 16);
                    int r = (rgb >> 16) & 0xFF, g = (rgb >> 8) & 0xFF, b = rgb & 0xFF;
                    double lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0;
                    if (lum < 0.22) {
                        r = Math.Min(255, r + 75);
                        g = Math.Min(255, g + 85);
                        b = Math.Min(255, b + 115);
                    }
                    return Color.FromArgb(r, g, b);
                }
            }
        } catch { }
        return DefaultAccent;
    }

    private static string FormatSize(long bytes) {
        if (bytes < 1024) return bytes + " B";
        double kb = bytes / 1024.0;
        if (kb < 1024) return (kb < 10 ? kb.ToString("0.0") : ((int)Math.Round(kb)).ToString()) + " KB";
        double mb = kb / 1024.0;
        if (mb < 1024) return (mb < 10 ? mb.ToString("0.0") : ((int)Math.Round(mb)).ToString()) + " MB";
        double gb = mb / 1024.0;
        return gb.ToString("0.0") + " GB";
    }

    private void ClearData() {
        foreach (EntryItem it in _items) {
            if (it.Icon != null) { try { it.Icon.Dispose(); } catch { } }
        }
        _items.Clear();
        if (_folderHeroIcon != null) {
            try { _folderHeroIcon.Dispose(); } catch { }
            _folderHeroIcon = null;
        }
    }

    private void OpenExternal(string path) {
        HidePopup();
        if (string.IsNullOrEmpty(path)) return;
        try {
            ProcessStartInfo psi = new ProcessStartInfo(path);
            psi.UseShellExecute = true;
            Process.Start(psi);
        } catch { }
    }

    public void ShowForFolder(string folderPath, Rectangle anchorRect) {
        _navStack.Clear();
        Point center = new Point(anchorRect.Left + anchorRect.Width / 2, anchorRect.Top + anchorRect.Height / 2);
        _scale = Native.GetScaleForPoint(center, this.Handle);
        LoadFolderContent(folderPath, anchorRect, true);
    }

    private void LoadFolderContent(string folderPath, Rectangle anchorRect, bool reposition) {
        _currentFolder = folderPath;
        _hoverRow = -1;
        _hoverRowDrill = false;
        _hoverOpenBtn = false;
        _hoverBackBtn = false;
        _scrollOffset = 0;
        ClearData();

        _accent = DetectFolderAccent(folderPath);
        Color tintedBorder = Color.FromArgb(
            (BorderDark.R * 2 + _accent.R) / 3,
            (BorderDark.G * 2 + _accent.G) / 3,
            (BorderDark.B * 2 + _accent.B) / 3
        );
        _dwmRounded = Native.EnableFluentWindowChrome(this.Handle, tintedBorder);

        _folderHeroIcon = Native.GetShellIcon(folderPath, true);
        _folderTitle = Path.GetFileName(folderPath.TrimEnd('\\'));
        if (string.IsNullOrEmpty(_folderTitle)) _folderTitle = folderPath;

        List<DirectoryInfo> dirs = new List<DirectoryInfo>();
        List<FileInfo> files = new List<FileInfo>();
        try {
            DirectoryInfo di = new DirectoryInfo(folderPath);
            foreach (FileSystemInfo fsi in di.GetFileSystemInfos()) {
                try {
                    if ((fsi.Attributes & (FileAttributes.Hidden | FileAttributes.System)) != 0)
                        continue;
                    string low = fsi.Name.ToLowerInvariant();
                    if (low == "desktop.ini" || low.StartsWith(".qovluq_rengi_"))
                        continue;
                    if (fsi is DirectoryInfo) dirs.Add((DirectoryInfo)fsi);
                    else if (fsi is FileInfo) files.Add((FileInfo)fsi);
                } catch { }
            }
        } catch { }

        dirs.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));
        files.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));

        if (dirs.Count == 0 && files.Count == 0) {
            _subtitleText = "Bo\u015F qovluq";
        } else {
            List<string> parts = new List<string>();
            if (dirs.Count > 0) parts.Add(dirs.Count + " qovluq");
            if (files.Count > 0) parts.Add(files.Count + " fayl");
            _subtitleText = string.Join("  \u00B7  ", parts.ToArray());
        }

        const int MAX_ITEMS = 60;
        int count = 0;
        foreach (DirectoryInfo d in dirs) {
            if (count >= MAX_ITEMS) break;
            _items.Add(new EntryItem {
                Name = d.Name,
                FullPath = d.FullName,
                IsFolder = true,
                MetaText = "\u203A",
                Icon = Native.GetShellIcon(d.FullName, true)
            });
            count++;
        }
        foreach (FileInfo f in files) {
            if (count >= MAX_ITEMS) break;
            string sz = "";
            try { sz = FormatSize(f.Length); } catch { }
            _items.Add(new EntryItem {
                Name = f.Name,
                FullPath = f.FullName,
                IsFolder = false,
                MetaText = sz,
                Icon = Native.GetShellIcon(f.FullName, true)
            });
            count++;
        }

        int popupW = S(320);
        int headerH = S(62);
        int footerH = (_items.Count > 0) ? S(26) : 0;
        _rowH = S(36);
        _rowStep = S(38);

        int totalRowsH = (_items.Count == 0) ? S(76) : (_items.Count * _rowStep + S(8));
        int maxListH = S(276);
        int listH = Math.Min(maxListH, totalRowsH);
        _maxScroll = Math.Max(0, totalRowsH - listH);

        int popupH = headerH + listH + footerH;
        _listAreaRect = new Rectangle(S(8), headerH + S(4), popupW - S(16), listH - S(6));

        int btnW = S(58), btnH = S(28);
        _openBtnRect = new Rectangle(popupW - btnW - S(12), (headerH - btnH) / 2, btnW, btnH);
        _backBtnRect = (_navStack.Count > 0)
            ? new Rectangle(S(10), (headerH - S(28)) / 2, S(26), S(28))
            : Rectangle.Empty;

        Size = new Size(popupW, popupH);

        if (reposition) {
            Screen scr = Screen.FromPoint(new Point(anchorRect.Left + anchorRect.Width / 2, anchorRect.Top + anchorRect.Height / 2));
            Rectangle wa = scr.WorkingArea;
            int px = anchorRect.Right + S(10);
            if (px + popupW > wa.Right - S(8))
                px = anchorRect.Left - popupW - S(10);
            if (px < wa.Left + S(8))
                px = Math.Max(wa.Left + S(8), Math.Min(wa.Right - popupW - S(8), anchorRect.Left));

            int py = anchorRect.Top - S(6);
            if (py + popupH > wa.Bottom - S(8))
                py = wa.Bottom - popupH - S(8);
            if (py < wa.Top + S(8))
                py = wa.Top + S(8);

            Location = new Point(px, py);
            Opacity = 0.25;
            Native.ShowWindow(this.Handle, Native.SW_SHOWNOACTIVATE);
            _fadeTimer.Start();
        }
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e) {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;

        int w = Width, h = Height;
        int headerH = S(62);
        int footerH = (_items.Count > 0) ? S(26) : 0;

        g.Clear(BgApp);

        // 1. Yuxarı Başlıq Qradienti + Qovluq Rəngində Parıltı (Ambient Accent Glow)
        Rectangle hdrRect = new Rectangle(0, 0, w, headerH);
        using (LinearGradientBrush hdrGrad = new LinearGradientBrush(
            hdrRect,
            Color.FromArgb(42, _accent),
            Color.FromArgb(0, _accent),
            LinearGradientMode.Vertical)) {
            g.FillRectangle(hdrGrad, hdrRect);
        }
        using (Pen topAccentLine = new Pen(Color.FromArgb(140, _accent), S(2f))) {
            g.DrawLine(topAccentLine, S(16), 1, w - S(16), 1);
        }

        int leftX = S(12);
        if (!_backBtnRect.IsEmpty) {
            using (GraphicsPath bp = RoundRect(_backBtnRect, S(7)))
            using (SolidBrush bb = new SolidBrush(_hoverBackBtn ? Color.FromArgb(65, _accent) : BgPill))
            using (Pen bpen = new Pen(Color.FromArgb(_hoverBackBtn ? 150 : 60, _accent), 1f)) {
                g.FillPath(bb, bp);
                g.DrawPath(bpen, bp);
            }
            using (Font bf = new Font("Segoe UI Semibold", 11f, FontStyle.Bold))
            using (SolidBrush tf = new SolidBrush(TextPrimary)) {
                StringFormat sf = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                g.DrawString("\u2039", bf, tf, _backBtnRect, sf);
            }
            leftX = _backBtnRect.Right + S(8);
        }

        // Qovluğun öz 3D ikonu + şüşə kapsul fonu
        int icoBox = S(38);
        Rectangle icoBoxRect = new Rectangle(leftX, (headerH - icoBox) / 2, icoBox, icoBox);
        using (GraphicsPath ip = RoundRect(icoBoxRect, S(10)))
        using (SolidBrush ib = new SolidBrush(Color.FromArgb(34, _accent)))
        using (Pen ipen = new Pen(Color.FromArgb(75, _accent), 1f)) {
            g.FillPath(ib, ip);
            g.DrawPath(ipen, ip);
        }
        if (_folderHeroIcon != null) {
            int isz = S(26);
            g.DrawImage(_folderHeroIcon, icoBoxRect.X + (icoBox - isz) / 2, icoBoxRect.Y + (icoBox - isz) / 2, isz, isz);
        }

        // Başlıq və say mətni
        int textLeft = icoBoxRect.Right + S(10);
        int textMaxW = Math.Max(S(60), _openBtnRect.Left - textLeft - S(8));
        using (Font titleFont = new Font("Segoe UI Semibold", 10f, FontStyle.Bold))
        using (Font subFont = new Font("Segoe UI", 8f)) {
            TextRenderer.DrawText(
                g, _folderTitle, titleFont,
                new Rectangle(textLeft, S(11), textMaxW, S(22)),
                TextPrimary,
                TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix
            );
            TextRenderer.DrawText(
                g, _subtitleText, subFont,
                new Rectangle(textLeft, S(33), textMaxW, S(18)),
                TextSecondary,
                TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix
            );
        }

        // "Aç ↗" müasir həb (pill) düyməsi
        using (GraphicsPath op = RoundRect(_openBtnRect, S(8))) {
            Color btnFill1 = _hoverOpenBtn ? _accent : Color.FromArgb(38, _accent);
            Color btnFill2 = _hoverOpenBtn ? Color.FromArgb(Math.Max(0, _accent.R - 25), Math.Max(0, _accent.G - 25), Math.Min(255, _accent.B + 15)) : BgPill;
            using (LinearGradientBrush ob = new LinearGradientBrush(_openBtnRect, btnFill1, btnFill2, LinearGradientMode.Horizontal)) {
                g.FillPath(ob, op);
            }
            using (Pen openPen = new Pen(Color.FromArgb(_hoverOpenBtn ? 220 : 110, _accent), 1f)) {
                g.DrawPath(openPen, op);
            }
        }
        using (Font of = new Font("Segoe UI Semibold", 8.5f, FontStyle.Bold)) {
            TextRenderer.DrawText(
                g, "A\u00E7 \u2197", of, _openBtnRect,
                _hoverOpenBtn ? Color.White : Color.FromArgb(224, 231, 255),
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix
            );
        }

        // Ayırıcı incə xətt
        using (Pen sepPen = new Pen(Color.FromArgb(45, 148, 163, 192), 1f)) {
            g.DrawLine(sepPen, S(12), headerH, w - S(12), headerH);
        }

        // 2. Siyahı Sahəsi (Clipped & Custom-Scrolled)
        GraphicsState st = g.Save();
        g.SetClip(_listAreaRect);

        if (_items.Count == 0) {
            using (Font ef = new Font("Segoe UI", 9f)) {
                TextRenderer.DrawText(
                    g, "Bu qovluq hazırda bo\u015Fdur", ef, _listAreaRect, TextMuted,
                    TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix
                );
            }
        } else {
            using (Font rowFont = new Font("Segoe UI", 9f))
            using (Font rowBold = new Font("Segoe UI Semibold", 9f, FontStyle.Bold))
            using (Font metaFont = new Font("Segoe UI", 7.8f))
            using (Font arrowFont = new Font("Segoe UI Semibold", 10.5f, FontStyle.Bold)) {
                int rightMargin = (_maxScroll > 0) ? S(10) : S(2);
                int rowW = _listAreaRect.Width - rightMargin;

                for (int i = 0; i < _items.Count; i++) {
                    int ry = _listAreaRect.Top + i * _rowStep - _scrollOffset;
                    if (ry + _rowH < _listAreaRect.Top - 2 || ry > _listAreaRect.Bottom + 2)
                        continue;

                    EntryItem item = _items[i];
                    Rectangle rowRect = new Rectangle(_listAreaRect.Left, ry, rowW, _rowH);
                    bool isHov = (i == _hoverRow);

                    if (isHov) {
                        using (GraphicsPath rp = RoundRect(rowRect, S(8)))
                        using (SolidBrush rb = new SolidBrush(BgRowHover))
                        using (Pen rpen = new Pen(Color.FromArgb(75, _accent), 1f)) {
                            g.FillPath(rb, rp);
                            g.DrawPath(rpen, rp);
                        }
                        // Sol aksent indikator çubuğu
                        Rectangle barRect = new Rectangle(rowRect.X + S(3), rowRect.Y + S(8), S(3), rowRect.Height - S(16));
                        using (GraphicsPath barP = RoundRect(barRect, S(2)))
                        using (SolidBrush barB = new SolidBrush(_accent)) {
                            g.FillPath(barB, barP);
                        }
                    }

                    int icoSz = S(20);
                    int ix = rowRect.X + S(11);
                    int iy = rowRect.Y + (_rowH - icoSz) / 2;
                    if (item.Icon != null) {
                        g.DrawImage(item.Icon, ix, iy, icoSz, icoSz);
                    }

                    int metaW = item.IsFolder ? S(26) : S(54);
                    Rectangle metaRect = new Rectangle(rowRect.Right - metaW - S(6), rowRect.Y + S(5), metaW, _rowH - S(10));

                    if (item.IsFolder) {
                        bool drillHov = isHov && _hoverRowDrill;
                        using (GraphicsPath dp = RoundRect(metaRect, S(6)))
                        using (SolidBrush db = new SolidBrush(drillHov ? _accent : Color.FromArgb(isHov ? 45 : 22, 148, 163, 192))) {
                            g.FillPath(db, dp);
                        }
                        TextRenderer.DrawText(
                            g, "\u203A", arrowFont, metaRect,
                            drillHov ? Color.White : TextSecondary,
                            TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix
                        );
                    } else if (!string.IsNullOrEmpty(item.MetaText)) {
                        TextRenderer.DrawText(
                            g, item.MetaText, metaFont, metaRect,
                            isHov ? TextSecondary : TextMuted,
                            TextFormatFlags.Right | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix
                        );
                    }

                    int nameLeft = ix + icoSz + S(10);
                    int nameW = Math.Max(S(40), metaRect.Left - nameLeft - S(6));
                    Rectangle nameRect = new Rectangle(nameLeft, rowRect.Y, nameW, _rowH);
                    TextRenderer.DrawText(
                        g, item.Name, item.IsFolder ? rowBold : rowFont, nameRect,
                        isHov ? Color.White : (item.IsFolder ? Color.FromArgb(226, 232, 240) : TextPrimary),
                        TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix
                    );
                }
            }

            // İncə müasir tünd sürüşdürmə çubuğu (Custom Dark Pill Scrollbar)
            if (_maxScroll > 0) {
                int trackH = _listAreaRect.Height - S(4);
                int totalH = trackH + _maxScroll;
                int thumbH = Math.Max(S(24), (int)((float)trackH * trackH / totalH));
                int thumbY = _listAreaRect.Top + S(2) + (int)((float)_scrollOffset / _maxScroll * (trackH - thumbH));
                Rectangle thumbRect = new Rectangle(_listAreaRect.Right - S(5), thumbY, S(4), thumbH);
                using (GraphicsPath tp = RoundRect(thumbRect, S(2)))
                using (SolidBrush tb = new SolidBrush(Color.FromArgb(130, 148, 163, 192))) {
                    g.FillPath(tb, tp);
                }
            }
        }
        g.Restore(st);

        // 3. Alt Məlumat Sətri (Footer Hint)
        if (footerH > 0) {
            int fy = h - footerH;
            using (Pen fsep = new Pen(Color.FromArgb(32, 148, 163, 192), 1f)) {
                g.DrawLine(fsep, S(12), fy, w - S(12), fy);
            }
            using (Font ff = new Font("Segoe UI", 7.4f)) {
                TextRenderer.DrawText(
                    g, "Klik: Birba\u015Fa a\u00E7   \u00B7   \u203A : Qovlu\u011Fa bax   \u00B7   T\u0259k\u0259r: S\u00FCr\u00FC\u015Fd\u00FCr",
                    ff, new Rectangle(S(10), fy, w - S(20), footerH), TextMuted,
                    TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix
                );
            }
        }

        // Windows 10 üçün kənar çərçivə (Windows 11-də DWM özü anti-aliased çərçivə çəkir)
        if (!_dwmRounded) {
            using (Pen bp = new Pen(BorderDark, 1f)) {
                g.DrawRectangle(bp, 0, 0, w - 1, h - 1);
            }
        }
    }

    private void HitTestAt(Point p, out int rowIdx, out bool onDrill, out bool onOpen, out bool onBack) {
        rowIdx = -1;
        onDrill = false;
        onOpen = _openBtnRect.Contains(p);
        onBack = !_backBtnRect.IsEmpty && _backBtnRect.Contains(p);
        if (onOpen || onBack) return;

        if (_listAreaRect.Contains(p) && _items.Count > 0) {
            int rightMargin = (_maxScroll > 0) ? S(10) : S(2);
            int rowW = _listAreaRect.Width - rightMargin;
            int relY = p.Y - _listAreaRect.Top + _scrollOffset;
            int idx = relY / _rowStep;
            int inRowY = relY % _rowStep;
            if (idx >= 0 && idx < _items.Count && inRowY <= _rowH && p.X <= _listAreaRect.Left + rowW) {
                rowIdx = idx;
                if (_items[idx].IsFolder) {
                    int metaW = S(26);
                    int drillLeft = _listAreaRect.Left + rowW - metaW - S(8);
                    onDrill = (p.X >= drillLeft);
                }
            }
        }
    }

    protected override void OnMouseMove(MouseEventArgs e) {
        base.OnMouseMove(e);
        int r; bool drill, open, back;
        HitTestAt(e.Location, out r, out drill, out open, out back);
        if (r != _hoverRow || drill != _hoverRowDrill || open != _hoverOpenBtn || back != _hoverBackBtn) {
            _hoverRow = r;
            _hoverRowDrill = drill;
            _hoverOpenBtn = open;
            _hoverBackBtn = back;
            Cursor = (r >= 0 || open || back) ? Cursors.Hand : Cursors.Default;
            Invalidate();
        }
    }

    protected override void OnMouseLeave(EventArgs e) {
        base.OnMouseLeave(e);
        if (_hoverRow != -1 || _hoverOpenBtn || _hoverBackBtn) {
            _hoverRow = -1;
            _hoverRowDrill = false;
            _hoverOpenBtn = false;
            _hoverBackBtn = false;
            Cursor = Cursors.Default;
            Invalidate();
        }
    }

    protected override void OnMouseWheel(MouseEventArgs e) {
        base.OnMouseWheel(e);
        if (_maxScroll <= 0) return;
        int delta = (e.Delta > 0) ? -(_rowStep * 2) : (_rowStep * 2);
        int next = Math.Max(0, Math.Min(_maxScroll, _scrollOffset + delta));
        if (next != _scrollOffset) {
            _scrollOffset = next;
            Point clientPt = PointToClient(Cursor.Position);
            int r; bool drill, open, back;
            HitTestAt(clientPt, out r, out drill, out open, out back);
            _hoverRow = r;
            _hoverRowDrill = drill;
            Invalidate();
        }
    }

    protected override void OnMouseClick(MouseEventArgs e) {
        base.OnMouseClick(e);
        if (e.Button != MouseButtons.Left) return;
        int r; bool drill, open, back;
        HitTestAt(e.Location, out r, out drill, out open, out back);
        if (open) {
            OpenExternal(_currentFolder);
            return;
        }
        if (back && _navStack.Count > 0) {
            string prev = _navStack.Pop();
            LoadFolderContent(prev, this.Bounds, false);
            return;
        }
        if (r >= 0 && r < _items.Count) {
            EntryItem item = _items[r];
            if (item.IsFolder && drill) {
                _navStack.Push(_currentFolder);
                LoadFolderContent(item.FullPath, this.Bounds, false);
            } else {
                OpenExternal(item.FullPath);
            }
        }
    }

    public void HidePopup() {
        _fadeTimer.Stop();
        if (Native.IsWindowVisible(this.Handle)) {
            Native.ShowWindow(this.Handle, Native.SW_HIDE);
            ClearData();
            _navStack.Clear();
            try { Native.SetProcessWorkingSetSize(Native.GetCurrentProcess(), new IntPtr(-1), new IntPtr(-1)); } catch { }
        }
        _currentFolder = "";
    }
}

public static class Program {
    private static PeekPopupForm _popup;
    private static System.Windows.Forms.Timer _timer;
    private static Point _lastPt = Point.Empty;
    private static int _stillMs = 0;
    private static int _outsideMs = 0;
    private static Rectangle _anchorRect = Rectangle.Empty;
    private static string _activeFolder = "";
    private static bool _shown = false;
    private static bool _triedHere = false;

    [STAThread]
    public static void Main(string[] args) {
        Native.EnablePerMonitorDpi();
        bool createdNew;
        using (Mutex m = new Mutex(true, "Local\\ColorFolderHoverPeekService", out createdNew)) {
            if (!createdNew) return;

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _popup = new PeekPopupForm();
            IntPtr dummy = _popup.Handle;

            _timer = new System.Windows.Forms.Timer();
            _timer.Interval = 90;
            _timer.Tick += OnTick;
            _timer.Start();

            Application.Run();
        }
    }

    private static Point GetPhysicalCursor() {
        Native.POINT np;
        if (Native.GetCursorPos(out np)) return new Point(np.X, np.Y);
        return Cursor.Position;
    }

    private static bool AnyMouseButtonDown() {
        return (Native.GetAsyncKeyState(0x01) & 0x8000) != 0
            || (Native.GetAsyncKeyState(0x02) & 0x8000) != 0;
    }

    private static void OnTick(object sender, EventArgs e) {
        Point pt = GetPhysicalCursor();

        if (_shown) {
            if (!Native.IsWindowVisible(_popup.Handle)) {
                _shown = false;
                _activeFolder = "";
                _stillMs = 0;
                _triedHere = false;
                return;
            }
            // Escape basılsa və ya pəncərədən kənara kliklənərsə dərhal gizlət
            bool esc = (Native.GetAsyncKeyState(0x1B) & 0x8000) != 0;
            Rectangle popRect = _popup.Bounds;
            Rectangle popPadded = Rectangle.Inflate(popRect, 18, 18);
            Rectangle anchorPadded = Rectangle.Inflate(_anchorRect, 14, 14);

            if (esc || (AnyMouseButtonDown() && !popRect.Contains(pt))) {
                _popup.HidePopup();
                _shown = false;
                _activeFolder = "";
                _stillMs = 0;
                _triedHere = true;
                return;
            }

            // Siçan həm pəncərədən, həm qovluqdan çıxıbsa 280ms sonra bağla
            if (popPadded.Contains(pt) || anchorPadded.Contains(pt)) {
                _outsideMs = 0;
            } else {
                _outsideMs += _timer.Interval;
                if (_outsideMs >= 280) {
                    _popup.HidePopup();
                    _shown = false;
                    _activeFolder = "";
                    _stillMs = 0;
                    _outsideMs = 0;
                    _triedHere = false;
                }
            }
            return;
        }

        // Sürükləmə (drag) zamanı heç vaxt açma
        if (AnyMouseButtonDown()) {
            _stillMs = 0;
            _triedHere = false;
            _lastPt = pt;
            return;
        }

        int dx = Math.Abs(pt.X - _lastPt.X);
        int dy = Math.Abs(pt.Y - _lastPt.Y);
        if (dx > 6 || dy > 6) {
            _lastPt = pt;
            _stillMs = 0;
            _triedHere = false;
            return;
        }

        if (_triedHere) return;
        _stillMs += _timer.Interval;
        if (_stillMs >= 380) {
            _triedHere = true;
            string folder;
            Rectangle rect;
            if (FolderResolver.TryResolveHoveredFolder(pt, out folder, out rect)) {
                _activeFolder = folder;
                _anchorRect = rect;
                _outsideMs = 0;
                _shown = true;
                _popup.ShowForFolder(folder, rect);
            }
        }
    }
}
"""


def get_peek_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "QovluqRengi", "hover_peek")
    os.makedirs(path, exist_ok=True)
    return path


def _find_framework_dir() -> str:
    win_dir = os.environ.get("WINDIR") or r"C:\Windows"
    for arch in ("Framework64", "Framework"):
        d = os.path.join(win_dir, "Microsoft.NET", arch, "v4.0.30319")
        if os.path.exists(os.path.join(d, "csc.exe")):
            return d
    raise FileNotFoundError(".NET Framework 4.x C# kompilyatoru (csc.exe) tapılmadı.")


def build_hover_peek_exe() -> str:
    pdir = get_peek_dir()
    cs_path = os.path.join(pdir, "QovluqOnizleme.cs")
    exe_path = os.path.join(pdir, PEEK_EXE_NAME)
    hash_path = os.path.join(pdir, "peek.sha256")

    src_hash = hashlib.sha256(CSHARP_PEEK_SOURCE.encode("utf-8")).hexdigest()
    old_hash = ""
    if os.path.exists(hash_path):
        try:
            with open(hash_path, "r", encoding="utf-8") as hf:
                old_hash = hf.read().strip()
        except OSError:
            pass

    if not os.path.exists(exe_path) or old_hash != src_hash:
        subprocess.run(
            ["taskkill", "/F", "/IM", PEEK_EXE_NAME],
            capture_output=True,
            creationflags=CREATE_NO_WINDOW,
        )
        with open(cs_path, "w", encoding="utf-8") as f:
            f.write(CSHARP_PEEK_SOURCE)

        fw = _find_framework_dir()
        csc = os.path.join(fw, "csc.exe")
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
            raise RuntimeError(f"Qovluq Önizləmə kompilyasiya xətası:\n{res.stdout}\n{res.stderr}")

        with open(hash_path, "w", encoding="utf-8") as f:
            f.write(src_hash)

    return exe_path


def is_hover_peek_running() -> bool:
    if sys.platform != "win32":
        return False
    try:
        res = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {PEEK_EXE_NAME}", "/NH"],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
        )
        return PEEK_EXE_NAME.lower() in (res.stdout or "").lower()
    except Exception:
        return False


def ensure_hover_peek_running(register_autostart: bool = True) -> Tuple[bool, str]:
    if sys.platform != "win32":
        return False, "Yalnız Windows dəstəklənir."
    try:
        exe_path = build_hover_peek_exe()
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


def stop_hover_peek(remove_autostart: bool = True) -> None:
    if sys.platform != "win32":
        return
    subprocess.run(
        ["taskkill", "/F", "/IM", PEEK_EXE_NAME],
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
