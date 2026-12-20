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

    public static void EnablePerMonitorDpi() {
        try {
            // DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
            if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return;
        } catch { }
        try { SetProcessDPIAware(); } catch { }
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

    public static Bitmap GetSmallShellIcon(string path) {
        try {
            SHFILEINFO sfi = new SHFILEINFO();
            IntPtr res = SHGetFileInfoW(path, 0, ref sfi, (uint)Marshal.SizeOf(typeof(SHFILEINFO)), SHGFI_ICON | SHGFI_SMALLICON);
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

    public static void EnableRoundedCorners(IntPtr hwnd) {
        try {
            int pref = 2; // DWMWCP_ROUND
            DwmSetWindowAttribute(hwnd, 33, ref pref, sizeof(int));
            int dark = 1;
            DwmSetWindowAttribute(hwnd, 20, ref dark, sizeof(int));
        } catch { }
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
    private readonly Panel _headerPanel;
    private readonly Label _titleLbl;
    private readonly Label _countLbl;
    private readonly Label _openBtn;
    private readonly Panel _listHost;
    private readonly List<Bitmap> _rowIcons = new List<Bitmap>();
    private string _currentFolder = "";

    private static readonly Color BgMain = Color.FromArgb(15, 23, 42);
    private static readonly Color BgHeader = Color.FromArgb(20, 30, 54);
    private static readonly Color BgHover = Color.FromArgb(34, 48, 82);
    private static readonly Color BorderCol = Color.FromArgb(56, 72, 110);
    private static readonly Color TextMain = Color.FromArgb(241, 245, 249);
    private static readonly Color TextMuted = Color.FromArgb(148, 163, 192);
    private static readonly Color AccentCol = Color.FromArgb(99, 102, 241);

    public PeekPopupForm() {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        BackColor = BgMain;
        Padding = new Padding(1);
        DoubleBuffered = true;
        Size = new Size(276, 180);

        _headerPanel = new Panel {
            Dock = DockStyle.Top,
            Height = 40,
            BackColor = BgHeader,
            Padding = new Padding(10, 6, 8, 6)
        };

        _openBtn = new Label {
            Text = "A\u00E7 \u2197",
            Dock = DockStyle.Right,
            Width = 46,
            TextAlign = ContentAlignment.MiddleCenter,
            ForeColor = Color.FromArgb(165, 180, 252),
            BackColor = Color.FromArgb(30, 41, 74),
            Font = new Font("Segoe UI Semibold", 8.5f, FontStyle.Bold),
            Cursor = Cursors.Hand
        };
        _openBtn.Click += (s, e) => OpenTarget(_currentFolder);
        _openBtn.MouseEnter += (s, e) => { _openBtn.BackColor = AccentCol; _openBtn.ForeColor = Color.White; };
        _openBtn.MouseLeave += (s, e) => { _openBtn.BackColor = Color.FromArgb(30, 41, 74); _openBtn.ForeColor = Color.FromArgb(165, 180, 252); };

        _titleLbl = new Label {
            Dock = DockStyle.Top,
            Height = 16,
            ForeColor = TextMain,
            Font = new Font("Segoe UI Semibold", 9.2f, FontStyle.Bold),
            AutoEllipsis = true
        };
        _countLbl = new Label {
            Dock = DockStyle.Bottom,
            Height = 13,
            ForeColor = TextMuted,
            Font = new Font("Segoe UI", 7.6f)
        };

        Panel titleWrap = new Panel { Dock = DockStyle.Fill, BackColor = Color.Transparent, Padding = new Padding(0, 0, 6, 0) };
        titleWrap.Controls.Add(_titleLbl);
        titleWrap.Controls.Add(_countLbl);

        _headerPanel.Controls.Add(titleWrap);
        _headerPanel.Controls.Add(_openBtn);

        Panel sep = new Panel { Dock = DockStyle.Top, Height = 1, BackColor = BorderCol };

        _listHost = new Panel {
            Dock = DockStyle.Fill,
            AutoScroll = true,
            BackColor = BgMain,
            Padding = new Padding(4, 4, 4, 4)
        };

        Controls.Add(_listHost);
        Controls.Add(sep);
        Controls.Add(_headerPanel);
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
        Native.EnableRoundedCorners(this.Handle);
    }

    protected override void OnPaint(PaintEventArgs e) {
        base.OnPaint(e);
        using (Pen p = new Pen(BorderCol, 1f)) {
            e.Graphics.DrawRectangle(p, 0, 0, Width - 1, Height - 1);
        }
    }

    private void ClearRows() {
        _listHost.SuspendLayout();
        while (_listHost.Controls.Count > 0) {
            Control c = _listHost.Controls[0];
            _listHost.Controls.RemoveAt(0);
            c.Dispose();
        }
        foreach (Bitmap b in _rowIcons) { try { b.Dispose(); } catch { } }
        _rowIcons.Clear();
        _listHost.ResumeLayout();
    }

    private void OpenTarget(string path) {
        HidePopup();
        if (string.IsNullOrEmpty(path)) return;
        try {
            ProcessStartInfo psi = new ProcessStartInfo(path);
            psi.UseShellExecute = true;
            Process.Start(psi);
        } catch { }
    }

    public void ShowForFolder(string folderPath, Rectangle anchorRect) {
        _currentFolder = folderPath;
        ClearRows();

        string fname = Path.GetFileName(folderPath.TrimEnd('\\'));
        if (string.IsNullOrEmpty(fname)) fname = folderPath;
        _titleLbl.Text = fname;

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

        int total = dirs.Count + files.Count;
        _countLbl.Text = (total == 0) ? "Bo\u015F qovluq" : (total + " element  \u00B7  a\u00E7maq \u00FC\u00E7\u00FCn klikl\u0259yin");

        const int MAX_ROWS = 40;
        int rowHeight = 30;
        int y = 4;

        _listHost.SuspendLayout();
        if (total == 0) {
            Label empty = new Label {
                Text = "Bu qovluq bo\u015Fdur",
                ForeColor = TextMuted,
                Font = new Font("Segoe UI", 8.8f),
                TextAlign = ContentAlignment.MiddleCenter,
                Size = new Size(256, 44),
                Location = new Point(4, 6)
            };
            _listHost.Controls.Add(empty);
            y = 56;
        } else {
            int added = 0;
            List<FileSystemInfo> all = new List<FileSystemInfo>(dirs.Count + files.Count);
            all.AddRange(dirs);
            all.AddRange(files);

            foreach (FileSystemInfo item in all) {
                if (added >= MAX_ROWS) break;
                string full = item.FullName;
                string labelText = item.Name;
                Bitmap ico = Native.GetSmallShellIcon(full);
                if (ico != null) _rowIcons.Add(ico);

                Panel row = new Panel {
                    Location = new Point(4, y),
                    Size = new Size(252, rowHeight),
                    BackColor = BgMain,
                    Cursor = Cursors.Hand
                };
                PictureBox pb = new PictureBox {
                    Location = new Point(7, 7),
                    Size = new Size(16, 16),
                    SizeMode = PictureBoxSizeMode.Zoom,
                    Image = ico,
                    BackColor = Color.Transparent
                };
                Label lbl = new Label {
                    Text = labelText,
                    Location = new Point(29, 0),
                    Size = new Size(218, rowHeight),
                    TextAlign = ContentAlignment.MiddleLeft,
                    ForeColor = (item is DirectoryInfo) ? Color.FromArgb(253, 224, 71) : TextMain,
                    Font = new Font("Segoe UI", 8.8f),
                    AutoEllipsis = true,
                    BackColor = Color.Transparent
                };

                EventHandler enter = (s, e) => { row.BackColor = BgHover; };
                EventHandler leave = (s, e) => { row.BackColor = BgMain; };
                EventHandler click = (s, e) => OpenTarget(full);

                row.MouseEnter += enter; row.MouseLeave += leave; row.Click += click;
                pb.MouseEnter += enter; pb.MouseLeave += leave; pb.Click += click;
                lbl.MouseEnter += enter; lbl.MouseLeave += leave; lbl.Click += click;

                row.Controls.Add(pb);
                row.Controls.Add(lbl);
                _listHost.Controls.Add(row);

                y += rowHeight + 2;
                added++;
            }
        }
        _listHost.ResumeLayout();

        int popupW = 278;
        int contentH = Math.Min(310, Math.Max(66, y + 6));
        int popupH = 42 + contentH;
        Size = new Size(popupW, popupH);

        // Ekran kənarlarından çıxmaması üçün ağıllı mövqeləndirmə
        Screen scr = Screen.FromPoint(new Point(anchorRect.Left + anchorRect.Width / 2, anchorRect.Top + anchorRect.Height / 2));
        Rectangle wa = scr.WorkingArea;
        int px = anchorRect.Right + 8;
        if (px + popupW > wa.Right - 6)
            px = anchorRect.Left - popupW - 8;
        if (px < wa.Left + 6)
            px = Math.Max(wa.Left + 6, Math.Min(wa.Right - popupW - 6, anchorRect.Left));

        int py = anchorRect.Top - 4;
        if (py + popupH > wa.Bottom - 6)
            py = wa.Bottom - popupH - 6;
        if (py < wa.Top + 6)
            py = wa.Top + 6;

        Location = new Point(px, py);
        Native.ShowWindow(this.Handle, Native.SW_SHOWNOACTIVATE);
    }

    public void HidePopup() {
        if (Native.IsWindowVisible(this.Handle)) {
            Native.ShowWindow(this.Handle, Native.SW_HIDE);
            ClearRows();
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
