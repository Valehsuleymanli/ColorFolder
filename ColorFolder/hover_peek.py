"""
ColorFolder — Qovluq Üzərində Gözlədikdə Balaca Önizləmə Pəncərəsi (Hover Peek).
Masaüstü və File Explorer-də istənilən qovluğun üzərində ~0.5 saniyə dayandıqda,
həmin qovluğun içindəki fayl və alt-qovluqları göstərən yüngül pəncərə açılır
(başlığı qovluğun öz rəngindədir, açıq/tünd mövzunu Windows-dan götürür);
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
    [DllImport("user32.dll")] public static extern bool DrawIconEx(IntPtr hdc, int xLeft, int yTop, IntPtr hIcon, int cxWidth, int cyWidth, uint istepIfAniCur, IntPtr hbrFlickerFreeDraw, uint diFlags);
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
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern IntPtr LoadImageW(IntPtr hInst, string name, uint type, int cx, int cy, uint load);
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

    public static IntPtr GetShellIconHandle(string path, bool large) {
        try {
            SHFILEINFO sfi = new SHFILEINFO();
            uint flags = SHGFI_ICON | (large ? SHGFI_LARGEICON : SHGFI_SMALLICON);
            IntPtr res = SHGetFileInfoW(path, 0, ref sfi, (uint)Marshal.SizeOf(typeof(SHFILEINFO)), flags);
            if (res != IntPtr.Zero && sfi.hIcon != IntPtr.Zero) {
                return sfi.hIcon;
            }
        } catch { }
        return IntPtr.Zero;
    }

    public static void DrawAlphaIcon(Graphics g, IntPtr hIcon, int x, int y, int size) {
        if (hIcon == IntPtr.Zero) return;
        IntPtr hdc = g.GetHdc();
        try {
            DrawIconEx(hdc, x, y, hIcon, size, size, 0, IntPtr.Zero, 0x0003); // DI_NORMAL = 3
        } catch {
        } finally {
            g.ReleaseHdc(hdc);
        }
    }

    public static bool EnableFluentWindowChrome(IntPtr hwnd, Color borderCol, bool isDark) {
        bool roundedOk = false;
        try {
            int pref = 2; // DWMWCP_ROUND
            roundedOk = (DwmSetWindowAttribute(hwnd, 33, ref pref, sizeof(int)) == 0);
            int dark = isDark ? 1 : 0;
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
        public IntPtr HIcon;
    }

    private readonly List<EntryItem> _items = new List<EntryItem>();
    private readonly Stack<string> _navStack = new Stack<string>();
    private IntPtr _folderHeroHIcon = IntPtr.Zero;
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
    private int _headerH;
    private int _heroSize;

    // Rəng tokenləri app.py-dakı THEMES ilə eynidir
    private bool _dark;
    private Color _sheet, _ctrl, _hover, _line, _ink, _graphite, _field;
    private static readonly Color DefaultAccent = Color.FromArgb(250, 204, 21);

    private static bool SystemPrefersDark() {
        try {
            object v = Microsoft.Win32.Registry.GetValue(
                @"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme", 1);
            return v is int && (int)v == 0;
        } catch { return false; }
    }

    private void ApplyTheme(bool dark) {
        _dark = dark;
        _sheet = ColorTranslator.FromHtml(dark ? "#293034" : "#FAFBFB");
        _ctrl = ColorTranslator.FromHtml(dark ? "#353E43" : "#FFFFFF");
        _hover = ColorTranslator.FromHtml(dark ? "#3C474D" : "#E6EAEC");
        _line = ColorTranslator.FromHtml(dark ? "#465157" : "#C5CDD1");
        _ink = ColorTranslator.FromHtml(dark ? "#EFF2F3" : "#1A2124");
        _graphite = ColorTranslator.FromHtml(dark ? "#A9B4B9" : "#536067");
        BackColor = _sheet;
    }

    private static Color Mix(Color a, Color b, float t) {
        return Color.FromArgb(
            (int)Math.Round(a.R * t + b.R * (1 - t)),
            (int)Math.Round(a.G * t + b.G * (1 - t)),
            (int)Math.Round(a.B * t + b.B * (1 - t)));
    }

    private static double Lin(int c) {
        double v = c / 255.0;
        return v <= 0.04045 ? v / 12.92 : Math.Pow((v + 0.055) / 1.055, 2.4);
    }

    // Ağ mətn 3:1 kontrast verirsə ağ, əks halda tünd
    private static Color TextOn(Color bg) {
        double lum = 0.2126 * Lin(bg.R) + 0.7152 * Lin(bg.G) + 0.0722 * Lin(bg.B);
        return 1.05 / (lum + 0.05) >= 3.0 ? Color.White : Color.FromArgb(18, 24, 26);
    }

    // Ölçü pikseldədir: monitorlar fərqli DPI-də olsa da mətn çərçivəyə uyğun qalır
    private Font UiFont(string family, float size) {
        return new Font(family, size * _scale, FontStyle.Regular, GraphicsUnit.Pixel);
    }

    private static string FirstFont(params string[] names) {
        foreach (string n in names) {
            try { using (FontFamily f = new FontFamily(n)) { return n; } } catch { }
        }
        return "Segoe UI";
    }
    private static readonly string HeadFont = FirstFont("Bahnschrift SemiBold", "Segoe UI Semibold");

    private void DrawChevron(Graphics g, Rectangle r, int dir, Color col) {
        float cx = r.X + r.Width / 2f, cy = r.Y + r.Height / 2f, u = 4f * _scale;
        using (Pen pen = new Pen(col, 1.6f * _scale)) {
            pen.StartCap = pen.EndCap = LineCap.Round;
            pen.LineJoin = LineJoin.Round;
            g.DrawLines(pen, new PointF[] {
                new PointF(cx - dir * u / 2, cy - u), new PointF(cx + dir * u / 2, cy), new PointF(cx - dir * u / 2, cy + u)
            });
        }
    }

    private int S(float v) { return Math.Max(1, (int)Math.Round(v * _scale)); }

    public PeekPopupForm() {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        ApplyTheme(SystemPrefersDark());
        DoubleBuffered = true;
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
        Size = new Size(332, 220);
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
        _dwmRounded = Native.EnableFluentWindowChrome(this.Handle, _line, _dark);
    }

    protected override void OnFormClosed(FormClosedEventArgs e) {
        ClearData();
        base.OnFormClosed(e);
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

    private static string FindFolderIco(string folderPath) {
        try {
            string[] icos = Directory.GetFiles(folderPath, ".qovluq_rengi_*.ico");
            if (icos.Length > 0) return icos[0];
        } catch { }
        return null;
    }

    private static Color AccentFromIco(string ico) {
        try {
            const string pfx = ".qovluq_rengi_";
            string fn = Path.GetFileName(ico);
            if (fn.Length >= pfx.Length + 6)
                return Color.FromArgb(255, Color.FromArgb(Convert.ToInt32(fn.Substring(pfx.Length, 6), 16)));
        } catch { }
        return DefaultAccent;
    }

    // Rənglənmiş qovluğun .ico faylı dəqiq ölçüdə yüklənir ki, ikon bulanıq olmasın
    private static IntPtr LoadIco(string ico, int size) {
        if (ico == null) return IntPtr.Zero;
        try { return Native.LoadImageW(IntPtr.Zero, ico, 1, size, size, 0x10); } catch { return IntPtr.Zero; }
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
            if (it.HIcon != IntPtr.Zero) { try { Native.DestroyIcon(it.HIcon); } catch { } }
        }
        _items.Clear();
        if (_folderHeroHIcon != IntPtr.Zero) {
            try { Native.DestroyIcon(_folderHeroHIcon); } catch { }
            _folderHeroHIcon = IntPtr.Zero;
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

        ApplyTheme(SystemPrefersDark());
        string ownIco = FindFolderIco(folderPath);
        _accent = ownIco != null ? AccentFromIco(ownIco) : DefaultAccent;
        _field = Mix(_accent, _sheet, _dark ? 0.30f : 0.26f);
        _dwmRounded = Native.EnableFluentWindowChrome(this.Handle, _line, _dark);

        _heroSize = S(44);
        _folderHeroHIcon = LoadIco(ownIco, _heroSize);
        if (_folderHeroHIcon == IntPtr.Zero) {
            _heroSize = S(32);
            _folderHeroHIcon = Native.GetShellIconHandle(folderPath, true);
        }
        _folderTitle = Path.GetFileName(folderPath.TrimEnd('\\'));
        if (string.IsNullOrEmpty(_folderTitle)) _folderTitle = folderPath;

        List<DirectoryInfo> dirs = new List<DirectoryInfo>();
        List<FileInfo> files = new List<FileInfo>();
        bool unreadable = false;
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
        } catch { unreadable = true; }

        dirs.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));
        files.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));

        if (unreadable) {
            _subtitleText = "Bu qovlu\u011Fu oxumaq olmur";
        } else if (dirs.Count == 0 && files.Count == 0) {
            _subtitleText = "Bo\u015F qovluq";
        } else {
            List<string> parts = new List<string>();
            if (dirs.Count > 0) parts.Add(dirs.Count + " qovluq");
            if (files.Count > 0) parts.Add(files.Count + " fayl");
            _subtitleText = string.Join(", ", parts.ToArray());
        }

        const int MAX_ITEMS = 60;
        int count = 0;
        bool useLargeItemIcons = (_scale > 1.15f);
        foreach (DirectoryInfo d in dirs) {
            if (count >= MAX_ITEMS) break;
            IntPtr sub = LoadIco(FindFolderIco(d.FullName), S(16));
            if (sub == IntPtr.Zero) sub = Native.GetShellIconHandle(d.FullName, useLargeItemIcons);
            _items.Add(new EntryItem {
                Name = d.Name,
                FullPath = d.FullName,
                IsFolder = true,
                MetaText = "",
                HIcon = sub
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
                HIcon = Native.GetShellIconHandle(f.FullName, useLargeItemIcons)
            });
            count++;
        }

        int popupW = S(320);
        _headerH = S(72);
        _rowH = S(32);
        _rowStep = S(33);

        // Boş qovluqda yalnız başlıq qalır
        int totalRowsH = _items.Count * _rowStep;
        int listH = Math.Min(_rowStep * 8, totalRowsH);
        _maxScroll = Math.Max(0, totalRowsH - listH);

        int popupH = _headerH + (listH > 0 ? listH + S(16) : 0);
        _listAreaRect = new Rectangle(S(8), _headerH + S(8), popupW - S(16), listH);

        int btnW = S(48), btnH = S(30);
        _openBtnRect = new Rectangle(popupW - btnW - S(14), (_headerH - btnH) / 2, btnW, btnH);
        _backBtnRect = (_navStack.Count > 0)
            ? new Rectangle(S(10), (_headerH - S(30)) / 2, S(26), S(30))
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
            if (!this.Visible) {
                this.Show();
            }
        }
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e) {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
        g.Clear(_sheet);

        using (StringFormat center = new StringFormat(StringFormatFlags.NoWrap))
        using (StringFormat left = new StringFormat(StringFormatFlags.NoWrap))
        using (StringFormat right = new StringFormat(StringFormatFlags.NoWrap)) {
            center.Alignment = StringAlignment.Center;
            right.Alignment = StringAlignment.Far;
            center.LineAlignment = left.LineAlignment = right.LineAlignment = StringAlignment.Center;
            left.Trimming = StringTrimming.EllipsisCharacter;

            PaintHeader(g, left, center);
            if (_items.Count > 0) PaintList(g, left, right);
        }

        if (!_dwmRounded) {
            using (Pen bp = new Pen(_line, 1f)) g.DrawRectangle(bp, 0, 0, Width - 1, Height - 1);
        }
    }

    // Başlıq: qovluğun öz rənginə boyanmış sahə
    private void PaintHeader(Graphics g, StringFormat left, StringFormat center) {
        using (SolidBrush fb = new SolidBrush(_field)) g.FillRectangle(fb, 0, 0, Width, _headerH);

        int x = S(14);
        if (!_backBtnRect.IsEmpty) {
            if (_hoverBackBtn) {
                using (GraphicsPath bp = RoundRect(_backBtnRect, S(6)))
                using (SolidBrush bb = new SolidBrush(_ctrl)) g.FillPath(bb, bp);
            }
            DrawChevron(g, _backBtnRect, -1, _ink);
            x = _backBtnRect.Right + S(6);
        }
        Native.DrawAlphaIcon(g, _folderHeroHIcon, x, (_headerH - _heroSize) / 2, _heroSize);

        int tx = x + _heroSize + S(10);
        int tw = Math.Max(S(60), _openBtnRect.Left - tx - S(8));
        using (Font titleFont = UiFont(HeadFont, 16f))
        using (Font subFont = UiFont("Segoe UI", 12f))
        using (SolidBrush ink = new SolidBrush(_ink)) {
            g.DrawString(_folderTitle, titleFont, ink, new RectangleF(tx, S(15), tw, S(24)), left);
            g.DrawString(_subtitleText, subFont, ink, new RectangleF(tx, S(38), tw, S(19)), left);
        }

        Color btn = _hoverOpenBtn ? _accent : _ctrl;
        using (GraphicsPath op = RoundRect(_openBtnRect, S(6)))
        using (SolidBrush ob = new SolidBrush(btn))
        using (Pen open = new Pen(_hoverOpenBtn ? _accent : _line, 1f))
        using (Font of = UiFont("Segoe UI Semibold", 12f))
        using (SolidBrush ot = new SolidBrush(_hoverOpenBtn ? TextOn(_accent) : _ink)) {
            g.FillPath(ob, op);
            g.DrawPath(open, op);
            g.DrawString("A\u00E7", of, ot, _openBtnRect, center);
        }
    }

    private void PaintList(Graphics g, StringFormat left, StringFormat right) {
        GraphicsState st = g.Save();
        g.SetClip(_listAreaRect);
        int rowW = _listAreaRect.Width - ((_maxScroll > 0) ? S(11) : S(2));
        int ico = S(16);

        using (Font rowFont = UiFont("Segoe UI", 13f))
        using (Font metaFont = UiFont("Segoe UI", 11.5f))
        using (SolidBrush ink = new SolidBrush(_ink))
        using (SolidBrush quiet = new SolidBrush(_graphite))
        using (SolidBrush hov = new SolidBrush(_hover)) {
            for (int i = 0; i < _items.Count; i++) {
                int ry = _listAreaRect.Top + i * _rowStep - _scrollOffset;
                if (ry + _rowH < _listAreaRect.Top || ry > _listAreaRect.Bottom) continue;

                EntryItem item = _items[i];
                Rectangle row = new Rectangle(_listAreaRect.Left, ry, rowW, _rowH);
                bool isHov = (i == _hoverRow);
                if (isHov) {
                    using (GraphicsPath rp = RoundRect(row, S(6))) g.FillPath(hov, rp);
                }

                Native.DrawAlphaIcon(g, item.HIcon, row.X + S(8), row.Y + (_rowH - ico) / 2, ico);

                int metaW = item.IsFolder ? S(26) : S(58);
                Rectangle meta = new Rectangle(row.Right - metaW - S(4), row.Y + S(4), metaW, _rowH - S(8));
                if (item.IsFolder) {
                    bool drill = isHov && _hoverRowDrill;
                    if (drill) {
                        using (GraphicsPath dp = RoundRect(meta, S(5)))
                        using (SolidBrush db = new SolidBrush(_accent)) g.FillPath(db, dp);
                    }
                    DrawChevron(g, meta, 1, drill ? TextOn(_accent) : _graphite);
                } else {
                    g.DrawString(item.MetaText, metaFont, quiet, meta, right);
                }

                int nx = row.X + S(8) + ico + S(8);
                g.DrawString(item.Name, rowFont, ink, new RectangleF(nx, row.Y, Math.Max(S(40), meta.Left - nx - S(4)), _rowH), left);
            }
        }

        if (_maxScroll > 0) {
            int trackH = _listAreaRect.Height;
            int thumbH = Math.Max(S(24), (int)((float)trackH * trackH / (trackH + _maxScroll)));
            int ty = _listAreaRect.Top + (int)((float)_scrollOffset / _maxScroll * (trackH - thumbH));
            using (GraphicsPath tp = RoundRect(new Rectangle(_listAreaRect.Right - S(4), ty, S(4), thumbH), S(2)))
            using (SolidBrush tb = new SolidBrush(Mix(_graphite, _sheet, 0.5f))) g.FillPath(tb, tp);
        }
        g.Restore(st);
    }

    private void HitTestAt(Point p, out int rowIdx, out bool onDrill, out bool onOpen, out bool onBack) {
        rowIdx = -1;
        onDrill = false;
        onOpen = _openBtnRect.Contains(p);
        onBack = !_backBtnRect.IsEmpty && _backBtnRect.Contains(p);
        if (onOpen || onBack) return;

        if (_listAreaRect.Contains(p) && _items.Count > 0) {
            int rightMargin = (_maxScroll > 0) ? S(11) : S(2);
            int rowW = _listAreaRect.Width - rightMargin;
            int relY = p.Y - _listAreaRect.Top + _scrollOffset;
            if (relY < 0) return;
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

    public void SyncHoverFromScreen(Point screenPt) {
        if (!this.Visible) return;
        if (this.Bounds.Contains(screenPt)) {
            Point clientPt = new Point(screenPt.X - this.Left, screenPt.Y - this.Top);
            UpdateHoverAt(clientPt);
        } else if (_hoverRow != -1 || _hoverOpenBtn || _hoverBackBtn) {
            _hoverRow = -1;
            _hoverRowDrill = false;
            _hoverOpenBtn = false;
            _hoverBackBtn = false;
            Invalidate();
        }
    }

    private void UpdateHoverAt(Point clientPt) {
        int r; bool drill, open, back;
        HitTestAt(clientPt, out r, out drill, out open, out back);
        if (r != _hoverRow || drill != _hoverRowDrill || open != _hoverOpenBtn || back != _hoverBackBtn) {
            _hoverRow = r;
            _hoverRowDrill = drill;
            _hoverOpenBtn = open;
            _hoverBackBtn = back;
            Cursor = (r >= 0 || open || back) ? Cursors.Hand : Cursors.Default;
            Invalidate();
        }
    }

    protected override void OnMouseMove(MouseEventArgs e) {
        base.OnMouseMove(e);
        UpdateHoverAt(e.Location);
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
            Native.POINT np;
            if (Native.GetCursorPos(out np)) {
                UpdateHoverAt(new Point(np.X - this.Left, np.Y - this.Top));
            }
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
        if (this.Visible || Native.IsWindowVisible(this.Handle)) {
            this.Hide();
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
            if (!_popup.Visible) {
                _shown = false;
                _activeFolder = "";
                _stillMs = 0;
                _triedHere = false;
                return;
            }
            _popup.SyncHoverFromScreen(pt);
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
