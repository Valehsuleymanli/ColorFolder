"""
Windows 11 Modern Sağ Klik Alt-Menyusu (Cascading Flyout Context Menu).
IExplorerCommand + IEnumExplorerCommand + Sparse AppxManifest istifadə edərək
"Qovluq Rəngini Dəyiş >" üzərinə gəldikdə birbaşa rəng seçimləri və ən altda
"Tətbiqi Aç..." düyməsi çıxan yan qutucuq (flyout submenu) yaradır.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import subprocess
import sys
import winreg
from typing import List, Tuple

from icon_generator import render_app_logo, save_app_ico, save_folder_ico

PACKAGE_NAME = "QovluqRengi.ModernMenu"
COM_CLSID = "7A9C3E21-4B6D-4F8A-9E2C-1D5F8B3A6C40"
PEEK_COM_CLSID = "8B4E5F32-5C7E-4A9B-8F3D-2E6A9C4B7D51"
CREATE_NO_WINDOW = 0x08000000

# Sağ klik alt-menyusunda göstəriləcək sürətli rənglər
QUICK_MENU_COLORS: List[Tuple[str, str, str]] = [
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

APPX_REPO_KEY = (
    r"Software\Classes\Local Settings\Software\Microsoft\Windows"
    r"\CurrentVersion\AppModel\Repository\Packages"
)
DEVMODE_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock"

CSHARP_HOST_SOURCE = r"""
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

[ComImport, Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IShellItem {
    [PreserveSig] int BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
    [PreserveSig] int GetParent(out IShellItem ppsi);
    [PreserveSig] int GetDisplayName(uint sigdnName, [MarshalAs(UnmanagedType.LPWStr)] out string ppszName);
    [PreserveSig] int GetAttributes(uint sfgaoMask, out uint psfgaoAttribs);
    [PreserveSig] int Compare(IShellItem psi, uint hint, out int piOrder);
}

[ComImport, Guid("b63ea76d-1f85-456f-a19c-48159efa858b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IShellItemArray {
    [PreserveSig] int BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppvOut);
    [PreserveSig] int GetPropertyStore(int flags, ref Guid riid, out IntPtr ppv);
    [PreserveSig] int GetPropertyDescriptionList(IntPtr keyType, ref Guid riid, out IntPtr ppv);
    [PreserveSig] int GetAttributes(int AttribFlags, uint sfgaoMask, out uint psfgaoAttribs);
    [PreserveSig] int GetCount(out uint pdwNumItems);
    [PreserveSig] int GetItemAt(uint dwIndex, out IShellItem ppsi);
    [PreserveSig] int EnumItems(out IntPtr ppenumShellItems);
}

[ComImport, Guid("a88826f8-186f-4987-aade-ea0cef8fbfe8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IEnumExplorerCommand {
    [PreserveSig] int Next(uint celt, IntPtr pUICommand, IntPtr pceltFetched);
    [PreserveSig] int Skip(uint celt);
    [PreserveSig] int Reset();
    [PreserveSig] int Clone(out IEnumExplorerCommand ppenum);
}

[ComImport, Guid("a08ce4d0-fa25-44ab-b57c-c7b1c323e0b9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IExplorerCommand {
    [PreserveSig] int GetTitle(IShellItemArray psiItemArray, [MarshalAs(UnmanagedType.LPWStr)] out string ppszName);
    [PreserveSig] int GetIcon(IShellItemArray psiItemArray, [MarshalAs(UnmanagedType.LPWStr)] out string ppszIcon);
    [PreserveSig] int GetToolTip(IShellItemArray psiItemArray, [MarshalAs(UnmanagedType.LPWStr)] out string ppszInfotip);
    [PreserveSig] int GetCanonicalName(out Guid pguidCommandName);
    [PreserveSig] int GetState(IShellItemArray psiItemArray, [MarshalAs(UnmanagedType.Bool)] bool fOkToBeSlow, out uint pCmdState);
    [PreserveSig] int Invoke(IShellItemArray psiItemArray, IntPtr pbc);
    [PreserveSig] int GetFlags(out uint pFlags);
    [PreserveSig] int EnumSubCommands(out IEnumExplorerCommand pEnum);
}

[ComImport, Guid("FC4801A3-2BA9-11CF-A229-00AA003D7352"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IObjectWithSite {
    [PreserveSig] int SetSite([MarshalAs(UnmanagedType.IUnknown)] object pUnkSite);
    [PreserveSig] int GetSite(ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppvSite);
}

[ComImport, Guid("6D5140C1-7436-11CE-8034-00AA006009FA"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IServiceProvider {
    [PreserveSig] int QueryService(ref Guid guidService, ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppvObject);
}

[ComImport, Guid("cde725b0-ccc9-4519-917e-325d72fab4ce"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IFolderView {
    [PreserveSig] int GetCurrentViewMode(out uint pViewMode);
    [PreserveSig] int SetCurrentViewMode(uint ViewMode);
    [PreserveSig] int GetFolder(ref Guid riid, [MarshalAs(UnmanagedType.IUnknown)] out object ppv);
}

[ComImport, Guid("00000001-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IClassFactory {
    [PreserveSig] int CreateInstance([MarshalAs(UnmanagedType.IUnknown)] object pUnkOuter, ref Guid riid, out IntPtr ppvObject);
    [PreserveSig] int LockServer([MarshalAs(UnmanagedType.Bool)] bool fLock);
}

public static class FolderHelper {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct SHFOLDERCUSTOMSETTINGS {
        public uint dwSize;
        public uint dwMask;
        public IntPtr pvid;
        public string pszWebViewTemplate;
        public uint cchWebViewTemplate;
        public string pszWebViewTemplateVersion;
        public string pszInfoTip;
        public uint cchInfoTip;
        public IntPtr pclsid;
        public uint dwFlags;
        public string pszIconFile;
        public uint cchIconFile;
        public int iIconIndex;
        public string pszLogo;
        public uint cchLogo;
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    private static extern int SHGetSetFolderCustomSettings(ref SHFOLDERCUSTOMSETTINGS pfcs, string pszPath, uint dwReadWrite);

    [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
    private static extern void SHChangeNotify(int wEventId, uint uFlags, string dwItem1, IntPtr dwItem2);

    [DllImport("shell32.dll")]
    private static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    private static extern uint GetFileAttributesW(string lpFileName);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    private static extern bool SetFileAttributesW(string lpFileName, uint dwFileAttributes);

    [DllImport("shlwapi.dll", CharSet = CharSet.Unicode)]
    private static extern bool PathMakeSystemFolderW(string pszPath);

    private const uint INVALID_ATTR = 0xFFFFFFFF;
    private const uint ATTR_READONLY = 0x01;
    private const uint ATTR_HIDDEN = 0x02;
    private const uint ATTR_SYSTEM = 0x04;
    private const uint ATTR_NORMAL = 0x80;

    public static List<string> ExtractPaths(IShellItemArray arr, object site) {
        List<string> paths = new List<string>();
        try {
            if (arr != null) {
                uint count = 0;
                if (arr.GetCount(out count) == 0) {
                    for (uint i = 0; i < count; i++) {
                        IShellItem item;
                        if (arr.GetItemAt(i, out item) == 0 && item != null) {
                            string p;
                            if (item.GetDisplayName(0x80058000, out p) == 0 && !string.IsNullOrEmpty(p))
                                paths.Add(p);
                        }
                    }
                }
            }
            if (paths.Count == 0 && site != null) {
                IServiceProvider sp = site as IServiceProvider;
                if (sp != null) {
                    Guid sidView = new Guid("cde725b0-ccc9-4519-917e-325d72fab4ce");
                    Guid iidView = new Guid("cde725b0-ccc9-4519-917e-325d72fab4ce");
                    object viewObj;
                    if (sp.QueryService(ref sidView, ref iidView, out viewObj) != 0 || viewObj == null) {
                        Guid sidBrowser = new Guid("000214E2-0000-0000-C000-000000000046");
                        sp.QueryService(ref sidBrowser, ref iidView, out viewObj);
                    }
                    IFolderView fv = viewObj as IFolderView;
                    if (fv != null) {
                        Guid iidItem = new Guid("43826d1e-e718-42ee-bc55-a1e261c37bfe");
                        object folderObj;
                        if (fv.GetFolder(ref iidItem, out folderObj) == 0 && folderObj != null) {
                            IShellItem si = folderObj as IShellItem;
                            string bp;
                            if (si != null && si.GetDisplayName(0x80058000, out bp) == 0 && !string.IsNullOrEmpty(bp))
                                paths.Add(bp);
                        }
                    }
                }
            }
        } catch { }
        return paths;
    }

    private static bool IsDriveRoot(string path) {
        string full = Path.GetFullPath(path);
        string root = Path.GetPathRoot(full);
        return string.Equals(full.TrimEnd('\\'), (root ?? "").TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);
    }

    private static void ClearOldIcons(string folder, string keepFileName) {
        try {
            foreach (string f in Directory.GetFiles(folder, ".qovluq_rengi_*.ico")) {
                if (!string.IsNullOrEmpty(keepFileName) &&
                    string.Equals(Path.GetFileName(f), keepFileName, StringComparison.OrdinalIgnoreCase))
                    continue;
                try {
                    SetFileAttributesW(f, ATTR_NORMAL);
                    File.Delete(f);
                } catch { }
            }
        } catch { }
    }

    private static void UnlockIni(string iniPath) {
        if (File.Exists(iniPath)) {
            uint a = GetFileAttributesW(iniPath);
            if (a != INVALID_ATTR && (a & (ATTR_READONLY | ATTR_HIDDEN | ATTR_SYSTEM)) != 0)
                SetFileAttributesW(iniPath, ATTR_NORMAL);
        }
    }

    private static void EnsureUnicodeIni(string iniPath) {
        UnlockIni(iniPath);
        try {
            if (!File.Exists(iniPath)) {
                File.WriteAllBytes(iniPath, new byte[] { 0xFF, 0xFE });
            } else {
                byte[] raw = File.ReadAllBytes(iniPath);
                if (raw.Length < 2 || !((raw[0] == 0xFF && raw[1] == 0xFE) || (raw[0] == 0xFE && raw[1] == 0xFF))) {
                    string txt = Encoding.Default.GetString(raw);
                    File.WriteAllText(iniPath, txt, Encoding.Unicode);
                }
            }
        } catch { }
    }

    private static void FallbackWriteDesktopIni(string iniPath, string icoName) {
        List<string> existing = new List<string>();
        if (File.Exists(iniPath)) {
            UnlockIni(iniPath);
            try { existing.AddRange(File.ReadAllLines(iniPath)); } catch { }
        }
        string iconLine = "IconResource=" + icoName + ",0";
        List<string> outLines = new List<string>();
        bool inShell = false, foundSection = false, wroteIcon = false;
        foreach (string line in existing) {
            string st = line.Trim();
            if (st.StartsWith("[") && st.EndsWith("]")) {
                if (inShell && !wroteIcon) { outLines.Add(iconLine); wroteIcon = true; }
                inShell = string.Equals(st, "[.ShellClassInfo]", StringComparison.OrdinalIgnoreCase);
                if (inShell) foundSection = true;
                outLines.Add(line);
                continue;
            }
            if (inShell) {
                string low = st.ToLowerInvariant();
                if (low.StartsWith("iconresource=") || low.StartsWith("iconfile=") || low.StartsWith("iconindex=")) {
                    if (!wroteIcon) { outLines.Add(iconLine); wroteIcon = true; }
                    continue;
                }
            }
            outLines.Add(line);
        }
        if (foundSection && !wroteIcon) outLines.Add(iconLine);
        else if (!foundSection) {
            if (outLines.Count > 0 && outLines[outLines.Count - 1].Trim().Length > 0) outLines.Add("");
            outLines.Add("[.ShellClassInfo]");
            outLines.Add(iconLine);
        }
        File.WriteAllText(iniPath, string.Join("\r\n", outLines.ToArray()) + "\r\n", Encoding.Unicode);
    }

    private static void CleanOrRemoveDesktopIni(string iniPath) {
        if (!File.Exists(iniPath)) return;
        try {
            UnlockIni(iniPath);
            string[] lines = File.ReadAllLines(iniPath);
            List<string> kept = new List<string>();
            int meaningful = 0;
            foreach (string ln in lines) {
                string st = ln.Trim();
                string low = st.ToLowerInvariant();
                if (low.StartsWith("iconresource=") || low.StartsWith("iconfile=") ||
                    low.StartsWith("iconindex=") || low.StartsWith("infotip="))
                    continue;
                if (st.Length > 0 && !(st.StartsWith("[") && st.EndsWith("]")) && !st.StartsWith(";"))
                    meaningful++;
                kept.Add(ln);
            }
            if (meaningful == 0) {
                File.Delete(iniPath);
            } else {
                File.WriteAllText(iniPath, string.Join("\r\n", kept.ToArray()) + "\r\n", Encoding.Unicode);
                SetFileAttributesW(iniPath, ATTR_HIDDEN | ATTR_SYSTEM);
            }
        } catch { }
    }

    private static void NotifyFolder(string folder) {
        SHChangeNotify(0x00002000, 0x1005, folder, IntPtr.Zero); // SHCNE_UPDATEITEM | SHCNF_PATHW | SHCNF_FLUSH
        string parent = Path.GetDirectoryName(folder);
        if (!string.IsNullOrEmpty(parent) && Directory.Exists(parent))
            SHChangeNotify(0x00001000, 0x3005, parent, IntPtr.Zero); // SHCNE_UPDATEDIR | SHCNF_FLUSHNOWAIT
    }

    private static string DetectFolderStyle(string folder) {
        try {
            foreach (string f in Directory.GetFiles(folder, ".qovluq_rengi_*.ico")) {
                string name = Path.GetFileNameWithoutExtension(f);
                if (name.StartsWith(".qovluq_rengi_")) {
                    string body = name.Substring(".qovluq_rengi_".Length);
                    string[] parts = body.Split('_');
                    if (parts.Length >= 2) {
                        string st = parts[1].ToLowerInvariant();
                        if (st == "win11" || st == "glossy" || st == "glass" || st == "xp" || st == "flat")
                            return st;
                    }
                }
            }
        } catch { }
        try {
            string stPath = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "style.txt");
            if (File.Exists(stPath)) {
                string st = File.ReadAllText(stPath, Encoding.UTF8).Trim().ToLowerInvariant();
                if (st == "win11" || st == "glossy" || st == "glass" || st == "xp" || st == "flat")
                    return st;
            }
        } catch { }
        return "win11";
    }

    public static void ApplyInstantColor(List<string> folders, string hexCode, string srcIconPath) {
        if (!File.Exists(srcIconPath)) return;
        byte[] rnd = new byte[2];
        using (RNGCryptoServiceProvider rng = new RNGCryptoServiceProvider()) { rng.GetBytes(rnd); }
        string nonce = BitConverter.ToString(rnd).Replace("-", "").ToLowerInvariant();
        string cleanHex = hexCode.TrimStart('#').ToLowerInvariant();
        string iconsDir = Path.GetDirectoryName(srcIconPath) ?? "";

        foreach (string raw in folders) {
            try {
                string folder = Path.GetFullPath(raw);
                if (!Directory.Exists(folder) || IsDriveRoot(folder)) continue;

                // Qovluğun mövcud üslubunu (və ya tətbiqdə seçilmiş son üslubu) qoru!
                string effectiveStyle = DetectFolderStyle(folder);
                string styledSrc = Path.Combine(iconsDir, "color_" + effectiveStyle + "_" + cleanHex + ".ico");
                string actualSrc = File.Exists(styledSrc) ? styledSrc : srcIconPath;

                string iniPath = Path.Combine(folder, "desktop.ini");
                EnsureUnicodeIni(iniPath);

                // 1. Əvvəlcə yeni ikonu yaz (köhnəsini HƏLƏ silmə!)
                string icoName = ".qovluq_rengi_" + cleanHex + "_" + effectiveStyle + "_none_" + nonce + ".ico";
                string destIco = Path.Combine(folder, icoName);
                File.Copy(actualSrc, destIco, true);
                SetFileAttributesW(destIco, ATTR_HIDDEN | ATTR_SYSTEM);

                // 2. Rəsmi SHGetSetFolderCustomSettings API-si ilə '.\<fayl>' formatında yenilə:
                //    həm qovluq adı dəyişəndə rəng qalır, həm də Windows 11 keşini dərhal yeniləyir!
                string icoRel = @".\" + icoName;
                SHFOLDERCUSTOMSETTINGS fcs = new SHFOLDERCUSTOMSETTINGS();
                fcs.dwSize = (uint)Marshal.SizeOf(typeof(SHFOLDERCUSTOMSETTINGS));
                fcs.dwMask = 0x00000010; // FCSM_ICONFILE
                fcs.pszIconFile = icoRel;
                fcs.cchIconFile = 0;
                fcs.iIconIndex = 0;
                int hr = SHGetSetFolderCustomSettings(ref fcs, folder, 0x00000002); // FCS_FORCEWRITE
                if (hr != 0) FallbackWriteDesktopIni(iniPath, icoRel);

                // 3. Atributları bərkit
                if (File.Exists(iniPath))
                    SetFileAttributesW(iniPath, ATTR_HIDDEN | ATTR_SYSTEM);
                uint dirAttr = GetFileAttributesW(folder);
                if (dirAttr != INVALID_ATTR && (dirAttr & ATTR_READONLY) == 0)
                    SetFileAttributesW(folder, dirAttr | ATTR_READONLY);

                // 4. Köhnə .ico fayllarını sonda təmizlə
                ClearOldIcons(folder, icoName);

                // 5. Yalnız bu qovluq üçün yenilənmə siqnalı göndər (ekran ağarmır!)
                NotifyFolder(folder);
            } catch { }
        }
    }

    public static void ResetInstantColor(List<string> folders) {
        foreach (string raw in folders) {
            try {
                string folder = Path.GetFullPath(raw);
                if (!Directory.Exists(folder) || IsDriveRoot(folder)) continue;

                string iniPath = Path.Combine(folder, "desktop.ini");
                UnlockIni(iniPath);

                SHFOLDERCUSTOMSETTINGS fcs = new SHFOLDERCUSTOMSETTINGS();
                fcs.dwSize = (uint)Marshal.SizeOf(typeof(SHFOLDERCUSTOMSETTINGS));
                fcs.dwMask = 0x00000010 | 0x00000004;
                fcs.pszIconFile = null;
                fcs.cchIconFile = 0;
                fcs.iIconIndex = 0;
                fcs.pszInfoTip = null;
                fcs.cchInfoTip = 0;
                SHGetSetFolderCustomSettings(ref fcs, folder, 0x00000002);

                CleanOrRemoveDesktopIni(iniPath);
                ClearOldIcons(folder, null);

                if (!File.Exists(iniPath)) {
                    uint dirAttr = GetFileAttributesW(folder);
                    if (dirAttr != INVALID_ATTR && (dirAttr & ATTR_READONLY) != 0)
                        SetFileAttributesW(folder, dirAttr & ~ATTR_READONLY);
                }
                NotifyFolder(folder);
            } catch { }
        }
        if (folders.Count > 1)
            SHChangeNotify(0x08000000, 0x3000, IntPtr.Zero, IntPtr.Zero);
    }

    public static void LaunchFullApp(List<string> paths) {
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string cfg = Path.Combine(dir, "target.txt");
        if (!File.Exists(cfg)) return;
        string[] lines = File.ReadAllLines(cfg, Encoding.UTF8);
        if (lines.Length == 0 || string.IsNullOrWhiteSpace(lines[0])) return;

        string exe = lines[0].Trim();
        if (!File.Exists(exe)) return;

        StringBuilder args = new StringBuilder();
        if (lines.Length > 1 && !string.IsNullOrWhiteSpace(lines[1])) {
            args.Append('"').Append(lines[1].Trim()).Append('"');
        }
        foreach (string p in paths) {
            if (args.Length > 0) args.Append(' ');
            string clean = p.TrimEnd('\\');
            if (clean.EndsWith(":")) clean += "\\.";
            args.Append('"').Append(clean).Append('"');
        }
        ProcessStartInfo psi = new ProcessStartInfo(exe, args.ToString());
        psi.UseShellExecute = false;
        psi.WorkingDirectory = Path.GetDirectoryName(exe) ?? dir;
        Process.Start(psi);
    }
}

[ComVisible(true)]
public class SubExplorerCommand : IExplorerCommand, IObjectWithSite {
    public enum ActionKind { Color, Separator, Reset, OpenApp }

    private readonly ActionKind _kind;
    private readonly string _title;
    private readonly string _hex;
    private readonly string _iconFile;
    private readonly Guid _guid;
    private object _site;

    public SubExplorerCommand(ActionKind kind, string title, string hex, string iconFile, object parentSite, int index) {
        _kind = kind;
        _title = title;
        _hex = hex;
        _iconFile = iconFile;
        _site = parentSite;
        _guid = new Guid(string.Format("7A9C3E21-4B6D-4F8A-9E2C-1D5F8B3A6{0:X3}", index + 1));
    }

    public int SetSite(object pUnkSite) {
        if (pUnkSite != null) _site = pUnkSite;
        Program.Touch();
        return 0;
    }

    public int GetSite(ref Guid riid, out object ppvSite) {
        ppvSite = _site;
        return _site != null ? 0 : unchecked((int)0x80004005);
    }

    public int GetTitle(IShellItemArray psiItemArray, out string ppszName) {
        Program.Touch();
        if (_kind == ActionKind.Separator) {
            ppszName = null;
            return 1; // S_FALSE
        }
        ppszName = _title;
        return 0;
    }

    public int GetIcon(IShellItemArray psiItemArray, out string ppszIcon) {
        Program.Touch();
        if (_kind == ActionKind.Separator || string.IsNullOrEmpty(_iconFile)) {
            ppszIcon = null;
            return unchecked((int)0x80004001);
        }
        ppszIcon = _iconFile + ",0";
        return 0;
    }

    public int GetToolTip(IShellItemArray psiItemArray, out string ppszInfotip) {
        ppszInfotip = _title;
        return 0;
    }

    public int GetCanonicalName(out Guid pguidCommandName) {
        pguidCommandName = _guid;
        return 0;
    }

    public int GetState(IShellItemArray psiItemArray, bool fOkToBeSlow, out uint pCmdState) {
        pCmdState = 0; // ECS_ENABLED
        return 0;
    }

    public int Invoke(IShellItemArray psiItemArray, IntPtr pbc) {
        Program.Touch();
        if (_kind == ActionKind.Separator) return 0;
        List<string> paths = FolderHelper.ExtractPaths(psiItemArray, _site);
        if (_kind == ActionKind.Color) {
            FolderHelper.ApplyInstantColor(paths, _hex, _iconFile);
        } else if (_kind == ActionKind.Reset) {
            FolderHelper.ResetInstantColor(paths);
        } else if (_kind == ActionKind.OpenApp) {
            FolderHelper.LaunchFullApp(paths);
        }
        Program.ScheduleExit(1500);
        return 0;
    }

    public int GetFlags(out uint pFlags) {
        pFlags = (_kind == ActionKind.Separator) ? 0x008u : 0u; // ECF_ISSEPARATOR = 0x008
        return 0;
    }

    public int EnumSubCommands(out IEnumExplorerCommand pEnum) {
        pEnum = null;
        return unchecked((int)0x80004001);
    }
}

[ComVisible(true)]
public class SubCommandEnumerator : IEnumExplorerCommand {
    private readonly List<IExplorerCommand> _items;
    private int _pos = 0;

    public SubCommandEnumerator(List<IExplorerCommand> items) {
        _items = items;
    }

    public int Next(uint celt, IntPtr pUICommand, IntPtr pceltFetched) {
        Program.Touch();
        if (pUICommand == IntPtr.Zero) return unchecked((int)0x80004003);
        uint fetched = 0;
        while (fetched < celt && _pos < _items.Count) {
            IntPtr unk = Marshal.GetComInterfaceForObject(_items[_pos], typeof(IExplorerCommand));
            Marshal.WriteIntPtr(pUICommand, (int)(fetched * (uint)IntPtr.Size), unk);
            _pos++;
            fetched++;
        }
        for (uint k = fetched; k < celt; k++) {
            Marshal.WriteIntPtr(pUICommand, (int)(k * (uint)IntPtr.Size), IntPtr.Zero);
        }
        if (pceltFetched != IntPtr.Zero) {
            Marshal.WriteInt32(pceltFetched, (int)fetched);
        }
        return (fetched == celt) ? 0 : 1; // S_OK : S_FALSE
    }

    public int Skip(uint celt) {
        _pos = Math.Min(_items.Count, _pos + (int)celt);
        return (_pos < _items.Count) ? 0 : 1;
    }

    public int Reset() {
        _pos = 0;
        return 0;
    }

    public int Clone(out IEnumExplorerCommand ppenum) {
        SubCommandEnumerator copy = new SubCommandEnumerator(_items);
        copy._pos = _pos;
        ppenum = copy;
        return 0;
    }
}

[ComVisible(true), Guid("7A9C3E21-4B6D-4F8A-9E2C-1D5F8B3A6C40")]
public class QovluqExplorerCommand : IExplorerCommand, IObjectWithSite {
    private object _site;
    private static readonly Guid CmdGuid = new Guid("7A9C3E21-4B6D-4F8A-9E2C-1D5F8B3A6C40");

    private static readonly string[,] ColorMenu = new string[,] {
        { "Al Q\u0131rm\u0131z\u0131", "ef4444" },
        { "Nar\u0131nc\u0131", "f97316" },
        { "Q\u0131z\u0131l\u0131 Sar\u0131", "eab308" },
        { "Ya\u015F\u0131l", "22c55e" },
        { "Z\u00FCmr\u00FCd", "10b981" },
        { "S\u0259ma Mavisi", "06b6d4" },
        { "Klassik Mavi", "3b82f6" },
        { "B\u0259n\u00F6v\u015F\u0259yi", "8b5cf6" },
        { "\u00C7\u0259hray\u0131", "ec4899" },
        { "Gec\u0259 Qaras\u0131", "1e293b" }
    };

    public int SetSite(object pUnkSite) {
        _site = pUnkSite;
        Program.Touch();
        return 0;
    }

    public int GetSite(ref Guid riid, out object ppvSite) {
        ppvSite = _site;
        return _site != null ? 0 : unchecked((int)0x80004005);
    }

    public int GetTitle(IShellItemArray psiItemArray, out string ppszName) {
        Program.Touch();
        ppszName = "Qovluq R\u0259ngini D\u0259yi\u015F";
        return 0;
    }

    public int GetIcon(IShellItemArray psiItemArray, out string ppszIcon) {
        Program.Touch();
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        ppszIcon = Path.Combine(dir, "app_icon.ico") + ",0";
        return 0;
    }

    public int GetToolTip(IShellItemArray psiItemArray, out string ppszInfotip) {
        ppszInfotip = "Qovlu\u011Fun r\u0259ngini se\u00E7in v\u0259 ya t\u0259tbiqi a\u00E7\u0131n";
        return 0;
    }

    public int GetCanonicalName(out Guid pguidCommandName) {
        pguidCommandName = CmdGuid;
        return 0;
    }

    public int GetState(IShellItemArray psiItemArray, bool fOkToBeSlow, out uint pCmdState) {
        Program.Touch();
        pCmdState = 0; // ECS_ENABLED
        return 0;
    }

    public int Invoke(IShellItemArray psiItemArray, IntPtr pbc) {
        List<string> paths = FolderHelper.ExtractPaths(psiItemArray, _site);
        FolderHelper.LaunchFullApp(paths);
        Program.ScheduleExit(1500);
        return 0;
    }

    public int GetFlags(out uint pFlags) {
        pFlags = 0x001u; // ECF_HASSUBCOMMANDS
        return 0;
    }

    public int EnumSubCommands(out IEnumExplorerCommand pEnum) {
        Program.Touch();
        string dir = AppDomain.CurrentDomain.BaseDirectory;
        string iconsDir = Path.Combine(dir, "icons");
        List<IExplorerCommand> list = new List<IExplorerCommand>();
        int idx = 0;

        int count = ColorMenu.GetLength(0);
        for (int i = 0; i < count; i++) {
            string title = ColorMenu[i, 0];
            string hex = ColorMenu[i, 1];
            string ico = Path.Combine(iconsDir, "color_" + hex + ".ico");
            list.Add(new SubExplorerCommand(SubExplorerCommand.ActionKind.Color, title, hex, ico, _site, idx++));
        }

        // Ayırıcı xətt
        list.Add(new SubExplorerCommand(SubExplorerCommand.ActionKind.Separator, "", "", "", _site, idx++));

        // Sıfırla (Standart Sarı)
        string defIco = Path.Combine(iconsDir, "default_yellow.ico");
        list.Add(new SubExplorerCommand(
            SubExplorerCommand.ActionKind.Reset,
            "Standart R\u0259ng\u0259 Qaytar",
            "",
            defIco,
            _site,
            idx++
        ));

        // Ən altda: Tətbiqi Aç
        string appIco = Path.Combine(dir, "app_icon.ico");
        list.Add(new SubExplorerCommand(
            SubExplorerCommand.ActionKind.OpenApp,
            "T\u0259tbiqi A\u00E7 (\u00D6z\u0259l R\u0259ng v\u0259 Ni\u015Fan\u2026)",
            "",
            appIco,
            _site,
            idx++
        ));

        pEnum = new SubCommandEnumerator(list);
        return 0;
    }
}

public class PeekItemCommand : IExplorerCommand {
    public enum ItemKind { File, Folder, Separator, Empty, OpenAll }

    private readonly ItemKind _kind;
    private readonly string _title;
    private readonly string _targetPath;
    private readonly Guid _guid;

    public PeekItemCommand(ItemKind kind, string title, string targetPath, int index) {
        _kind = kind;
        _title = title;
        _targetPath = targetPath;
        _guid = new Guid(string.Format("8B4E5F32-5C7E-4A9B-8F3D-{0:X12}", 0x200000 + index));
    }

    public int GetTitle(IShellItemArray psiItemArray, out string ppszName) {
        ppszName = (_kind == ItemKind.Separator) ? null : _title;
        return 0;
    }

    public int GetIcon(IShellItemArray psiItemArray, out string ppszIcon) {
        if (_kind == ItemKind.Folder || _kind == ItemKind.OpenAll) {
            ppszIcon = "shell32.dll,3";
            return 0;
        }
        if (_kind == ItemKind.File) {
            ppszIcon = "shell32.dll,0";
            return 0;
        }
        ppszIcon = null;
        return unchecked((int)0x80004001);
    }

    public int GetToolTip(IShellItemArray psiItemArray, out string ppszInfotip) {
        ppszInfotip = _targetPath;
        return 0;
    }

    public int GetCanonicalName(out Guid pguidCommandName) {
        pguidCommandName = _guid;
        return 0;
    }

    public int GetState(IShellItemArray psiItemArray, bool fOkToBeSlow, out uint pCmdState) {
        pCmdState = (_kind == ItemKind.Empty) ? 1u : 0u; // 1 = ECS_DISABLED, 0 = ECS_ENABLED
        return 0;
    }

    public int Invoke(IShellItemArray psiItemArray, IntPtr pbc) {
        if (_kind == ItemKind.Separator || _kind == ItemKind.Empty || string.IsNullOrEmpty(_targetPath))
            return 0;
        try {
            ProcessStartInfo psi = new ProcessStartInfo(_targetPath);
            psi.UseShellExecute = true;
            Process.Start(psi);
        } catch { }
        Program.ScheduleExit(1200);
        return 0;
    }

    public int GetFlags(out uint pFlags) {
        pFlags = (_kind == ItemKind.Separator) ? 0x008u : 0u; // ECF_ISSEPARATOR
        return 0;
    }

    public int EnumSubCommands(out IEnumExplorerCommand pEnum) {
        pEnum = null;
        return unchecked((int)0x80004001);
    }
}

[ComVisible(true), Guid("8B4E5F32-5C7E-4A9B-8F3D-2E6A9C4B7D51")]
public class FolderPeekRootCommand : IExplorerCommand, IObjectWithSite {
    private static readonly Guid CmdGuid = new Guid("8B4E5F32-5C7E-4A9B-8F3D-2E6A9C4B7D51");
    private object _site;
    private string _currentFolder = "";

    public int SetSite(object pUnkSite) {
        _site = pUnkSite;
        Program.Touch();
        return 0;
    }

    public int GetSite(ref Guid riid, out object ppvSite) {
        ppvSite = _site;
        return 0;
    }

    public int GetTitle(IShellItemArray psiItemArray, out string ppszName) {
        Program.Touch();
        ppszName = "\u0130\u00E7ind\u0259kil\u0259ri A\u00E7";
        return 0;
    }

    public int GetIcon(IShellItemArray psiItemArray, out string ppszIcon) {
        Program.Touch();
        ppszIcon = "shell32.dll,4";
        return 0;
    }

    public int GetToolTip(IShellItemArray psiItemArray, out string ppszInfotip) {
        ppszInfotip = "Qovlu\u011Fun i\u00E7ind\u0259ki fayl v\u0259 qovluqlar\u0131 birba\u015Fa a\u00E7\u0131n";
        return 0;
    }

    public int GetCanonicalName(out Guid pguidCommandName) {
        pguidCommandName = CmdGuid;
        return 0;
    }

    public int GetState(IShellItemArray psiItemArray, bool fOkToBeSlow, out uint pCmdState) {
        Program.Touch();
        List<string> paths = FolderHelper.ExtractPaths(psiItemArray, _site);
        if (paths.Count == 1 && Directory.Exists(paths[0])) {
            _currentFolder = paths[0];
            pCmdState = 0; // ECS_ENABLED
            return 0;
        }
        _currentFolder = "";
        pCmdState = 2; // ECS_HIDDEN
        return 0;
    }

    public int Invoke(IShellItemArray psiItemArray, IntPtr pbc) {
        List<string> paths = FolderHelper.ExtractPaths(psiItemArray, _site);
        string target = (paths.Count > 0) ? paths[0] : _currentFolder;
        if (!string.IsNullOrEmpty(target) && Directory.Exists(target)) {
            try {
                ProcessStartInfo psi = new ProcessStartInfo(target);
                psi.UseShellExecute = true;
                Process.Start(psi);
            } catch { }
        }
        Program.ScheduleExit(1200);
        return 0;
    }

    public int GetFlags(out uint pFlags) {
        pFlags = 0x001u; // ECF_HASSUBCOMMANDS
        return 0;
    }

    public int EnumSubCommands(out IEnumExplorerCommand pEnum) {
        Program.Touch();
        List<IExplorerCommand> list = new List<IExplorerCommand>();
        int idx = 0;
        const int MAX_ITEMS = 25;

        if (!string.IsNullOrEmpty(_currentFolder) && Directory.Exists(_currentFolder)) {
            try {
                DirectoryInfo di = new DirectoryInfo(_currentFolder);
                List<DirectoryInfo> dirs = new List<DirectoryInfo>();
                List<FileInfo> files = new List<FileInfo>();

                foreach (FileSystemInfo fsi in di.GetFileSystemInfos()) {
                    try {
                        FileAttributes attrs = fsi.Attributes;
                        if ((attrs & (FileAttributes.Hidden | FileAttributes.System)) != 0)
                            continue;
                        string low = fsi.Name.ToLowerInvariant();
                        if (low == "desktop.ini" || low.StartsWith(".qovluq_rengi_"))
                            continue;
                        if (fsi is DirectoryInfo) dirs.Add((DirectoryInfo)fsi);
                        else if (fsi is FileInfo) files.Add((FileInfo)fsi);
                    } catch { }
                }

                dirs.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));
                files.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));

                int total = dirs.Count + files.Count;
                int shown = 0;

                foreach (DirectoryInfo sub in dirs) {
                    if (shown >= MAX_ITEMS) break;
                    list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.Folder, sub.Name, sub.FullName, idx++));
                    shown++;
                }
                foreach (FileInfo fi in files) {
                    if (shown >= MAX_ITEMS) break;
                    list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.File, fi.Name, fi.FullName, idx++));
                    shown++;
                }

                if (total == 0) {
                    list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.Empty, "(Bo\u015F qovluq)", "", idx++));
                } else if (total > MAX_ITEMS) {
                    list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.Separator, "", "", idx++));
                    list.Add(new PeekItemCommand(
                        PeekItemCommand.ItemKind.OpenAll,
                        "Qovlu\u011Fu A\u00E7 (+" + (total - MAX_ITEMS) + " daha\u2026)",
                        _currentFolder,
                        idx++
                    ));
                }
            } catch {
                list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.Empty, "(Oxuna bilm\u0259di)", "", idx++));
            }
        } else {
            list.Add(new PeekItemCommand(PeekItemCommand.ItemKind.Empty, "(Bo\u015F qovluq)", "", idx++));
        }

        pEnum = new SubCommandEnumerator(list);
        return 0;
    }
}

public class PeekClassFactory : IClassFactory {
    public int CreateInstance(object pUnkOuter, ref Guid riid, out IntPtr ppvObject) {
        ppvObject = IntPtr.Zero;
        if (pUnkOuter != null) return unchecked((int)0x80040110);
        FolderPeekRootCommand cmd = new FolderPeekRootCommand();
        IntPtr unk = Marshal.GetIUnknownForObject(cmd);
        try { return Marshal.QueryInterface(unk, ref riid, out ppvObject); }
        finally { Marshal.Release(unk); }
    }

    public int LockServer(bool fLock) { return 0; }
}

public class CommandClassFactory : IClassFactory {
    public int CreateInstance(object pUnkOuter, ref Guid riid, out IntPtr ppvObject) {
        ppvObject = IntPtr.Zero;
        if (pUnkOuter != null) return unchecked((int)0x80040110);
        QovluqExplorerCommand cmd = new QovluqExplorerCommand();
        IntPtr unk = Marshal.GetIUnknownForObject(cmd);
        try {
            return Marshal.QueryInterface(unk, ref riid, out ppvObject);
        } finally {
            Marshal.Release(unk);
        }
    }

    public int LockServer(bool fLock) {
        return 0;
    }
}

public static class Program {
    [DllImport("ole32.dll")]
    private static extern int CoRegisterClassObject(
        ref Guid rclsid,
        [MarshalAs(UnmanagedType.IUnknown)] object pUnk,
        uint dwClsContext,
        uint flags,
        out uint lpdwRegister
    );

    [DllImport("ole32.dll")]
    private static extern int CoRevokeClassObject(uint dwRegister);

    private static Timer _timer;

    public static void Touch() {
        if (_timer != null) {
            _timer.Stop();
            _timer.Interval = 20000;
            _timer.Start();
        }
    }

    public static void ScheduleExit(int ms) {
        if (_timer != null) {
            _timer.Stop();
            _timer.Interval = ms;
            _timer.Start();
        }
    }

    private static string NormalizeCliPath(string raw) {
        if (string.IsNullOrWhiteSpace(raw)) return "";
        string s = raw.Trim().Trim('"').Trim();
        if (s.EndsWith("\\.") || s.EndsWith("/.")) s = s.Substring(0, s.Length - 2);
        else if (s.EndsWith(".") && !Directory.Exists(s) && Directory.Exists(s.Substring(0, s.Length - 1)))
            s = s.Substring(0, s.Length - 1);
        return s;
    }

    [STAThread]
    public static void Main(string[] args) {
        // Windows 10 sürətli kaskad menyu CLI rejimi (--apply <hex> <path...> və ya --reset <path...>)
        if (args != null && args.Length >= 2) {
            string mode = args[0];
            if (mode == "--apply" && args.Length >= 3) {
                string slug = args[1].Trim().TrimStart('#').ToLowerInvariant();
                string dir = AppDomain.CurrentDomain.BaseDirectory;
                string ico = Path.Combine(Path.Combine(dir, "icons"), "color_" + slug + ".ico");
                List<string> targets = new List<string>();
                for (int i = 2; i < args.Length; i++) {
                    string p = NormalizeCliPath(args[i]);
                    if (!string.IsNullOrEmpty(p)) targets.Add(p);
                }
                if (targets.Count > 0) FolderHelper.ApplyInstantColor(targets, slug, ico);
                return;
            }
            if (mode == "--reset") {
                List<string> targets = new List<string>();
                for (int i = 1; i < args.Length; i++) {
                    string p = NormalizeCliPath(args[i]);
                    if (!string.IsNullOrEmpty(p)) targets.Add(p);
                }
                if (targets.Count > 0) FolderHelper.ResetInstantColor(targets);
                return;
            }
        }

        // Windows 11 IExplorerCommand COM Server rejimi (Rəng + İçindəkiləri Aç)
        uint cookie = 0;
        uint peekCookie = 0;
        Guid clsid = new Guid("7A9C3E21-4B6D-4F8A-9E2C-1D5F8B3A6C40");
        Guid peekClsid = new Guid("8B4E5F32-5C7E-4A9B-8F3D-2E6A9C4B7D51");
        int hr = CoRegisterClassObject(ref clsid, new CommandClassFactory(), 4, 1, out cookie);
        int hr2 = CoRegisterClassObject(ref peekClsid, new PeekClassFactory(), 4, 1, out peekCookie);
        if (hr < 0 && hr2 < 0) return;

        _timer = new Timer();
        _timer.Interval = 20000;
        _timer.Tick += (s, e) => {
            _timer.Stop();
            Application.ExitThread();
        };
        _timer.Start();
        Application.Run();

        if (cookie != 0) CoRevokeClassObject(cookie);
        if (peekCookie != 0) CoRevokeClassObject(peekCookie);
    }
}
"""

APPX_MANIFEST_XML = f"""<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:uap10="http://schemas.microsoft.com/appx/manifest/uap/windows10/10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:desktop4="http://schemas.microsoft.com/appx/manifest/desktop/windows10/4"
  xmlns:desktop5="http://schemas.microsoft.com/appx/manifest/desktop/windows10/5"
  xmlns:com="http://schemas.microsoft.com/appx/manifest/com/windows10"
  IgnorableNamespaces="uap uap10 rescap desktop desktop4 desktop5 com">

  <Identity Name="{PACKAGE_NAME}"
            Publisher="CN=QovluqRengi"
            Version="2.5.2.0"
            ProcessorArchitecture="x64" />

  <Properties>
    <DisplayName>ColorFolder</DisplayName>
    <PublisherDisplayName>ColorFolder</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>

  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>

  <Resources>
    <Resource Language="en-us" />
  </Resources>

  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
    <rescap:Capability Name="unvirtualizedResources" />
  </Capabilities>

  <Applications>
    <Application Id="QovluqRengiMenuApp"
                 Executable="QovluqMenuHost.exe"
                 EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="ColorFolder"
                          Description="Windows Qovluq Rəngləmə Tətbiqi"
                          BackgroundColor="transparent"
                          Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png"
                          AppListEntry="none" />
      <Extensions>
        <com:Extension Category="windows.comServer">
          <com:ComServer>
            <com:ExeServer Executable="QovluqMenuHost.exe" DisplayName="Qovluq Rengleyici Menu Host">
              <com:Class Id="{COM_CLSID}" DisplayName="Qovluq Rengini Deyis" />
              <com:Class Id="{PEEK_COM_CLSID}" DisplayName="Icindekileri Ac" />
            </com:ExeServer>
          </com:ComServer>
        </com:Extension>
        <desktop4:Extension Category="windows.fileExplorerContextMenus">
          <desktop4:FileExplorerContextMenus>
            <desktop5:ItemType Type="Directory">
              <desktop5:Verb Id="0000QovluqRengiDir" Clsid="{COM_CLSID}" />
              <desktop5:Verb Id="0001QovluqRengiPeek" Clsid="{PEEK_COM_CLSID}" />
            </desktop5:ItemType>
          </desktop4:FileExplorerContextMenus>
        </desktop4:Extension>
      </Extensions>
    </Application>
  </Applications>
</Package>
"""


def is_windows_11() -> bool:
    return sys.platform == "win32" and sys.getwindowsversion().build >= 22000


def get_win11_menu_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "QovluqRengi", "win11_menu")
    os.makedirs(path, exist_ok=True)
    return path


def is_dev_mode_enabled() -> bool:
    """Windows Developer Mode (AllowDevelopmentWithoutDevLicense) aktivliyini yoxlayır."""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, DEVMODE_KEY) as key:
            val, _ = winreg.QueryValueEx(key, "AllowDevelopmentWithoutDevLicense")
            return int(val) == 1
    except (FileNotFoundError, OSError, ValueError):
        return False


def enable_dev_mode_with_uac() -> bool:
    """Dostların kompüterində Developer Mode bağlıdırsa, UAC ilə aktiv edir."""
    cmd = (
        'reg add "HKLM\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\AppModelUnlock" '
        '/v AllowDevelopmentWithoutDevLicense /t REG_DWORD /d 1 /f'
    )
    rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", f"/c {cmd}", None, 0)
    if rc <= 32:
        return False
    import time
    for _ in range(15):
        if is_dev_mode_enabled():
            return True
        time.sleep(0.2)
    return is_dev_mode_enabled()


def is_win11_modern_menu_installed() -> bool:
    """Sürətli reyestr sorğusu ilə (0.1ms) paketin qeydiyyatda olub-olmadığını yoxlayır."""
    if not is_windows_11():
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPX_REPO_KEY) as key:
            idx = 0
            prefix = PACKAGE_NAME.lower() + "_"
            while True:
                try:
                    sub = winreg.EnumKey(key, idx)
                    if sub.lower().startswith(prefix):
                        return True
                    idx += 1
                except OSError:
                    break
    except (FileNotFoundError, OSError):
        pass
    return False


def write_win11_target_config(app_script_path: str) -> None:
    """QovluqMenuHost.exe-nin çağıracağı cari .exe / skript ünvanını yeniləyir."""
    menu_dir = get_win11_menu_dir()
    cfg_path = os.path.join(menu_dir, "target.txt")
    if getattr(sys, "frozen", False):
        lines = [os.path.abspath(sys.executable)]
    elif app_script_path and app_script_path.lower().endswith(".exe"):
        lines = [os.path.abspath(app_script_path)]
    else:
        py_exe = sys.executable
        pyw_exe = os.path.join(os.path.dirname(py_exe), "pythonw.exe")
        runner = pyw_exe if os.path.exists(pyw_exe) else py_exe
        lines = [os.path.abspath(runner), os.path.abspath(app_script_path)]
    new_text = "\n".join(lines) + "\n"
    try:
        if os.path.exists(cfg_path):
            with open(cfg_path, "r", encoding="utf-8") as rf:
                if rf.read() == new_text:
                    return
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(new_text)
    except OSError:
        pass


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


def save_active_menu_style(style: str) -> None:
    """Tətbiqdə seçilmiş üslubu sağ klik menyusu üçün yadda saxlayır."""
    if style not in ("win11", "glossy", "glass", "xp", "flat"):
        return
    try:
        st_path = os.path.join(get_win11_menu_dir(), "style.txt")
        with open(st_path, "w", encoding="utf-8") as f:
            f.write(style)
    except OSError:
        pass


def _ensure_submenu_color_icons(menu_dir: str) -> None:
    """Alt-menyuda hər rəngin qarşısında görünən və bütün 5 üslubda dərhal kopyalanan ikonları hazırlayır."""
    icons_dir = os.path.join(menu_dir, "icons")
    os.makedirs(icons_dir, exist_ok=True)

    for _title, slug, hx in QUICK_MENU_COLORS:
        p = os.path.join(icons_dir, f"color_{slug}.ico")
        if not os.path.exists(p):
            save_folder_ico(p, hex_color=hx, style="win11", badge="none")
        for st in ("win11", "glossy", "glass", "xp", "flat"):
            sp = os.path.join(icons_dir, f"color_{st}_{slug}.ico")
            if not os.path.exists(sp):
                save_folder_ico(sp, hex_color=hx, style=st, badge="none")

    def_ico = os.path.join(icons_dir, "default_yellow.ico")
    if not os.path.exists(def_ico):
        save_folder_ico(def_ico, hex_color="#FACC15", style="win11", badge="none")


def _prepare_package_files(app_script_path: str) -> str:
    """Assets, rəngli alt-menyu ikonları, QovluqMenuHost.exe və AppxManifest.xml hazırlayır."""
    menu_dir = get_win11_menu_dir()
    assets_dir = os.path.join(menu_dir, "Assets")
    os.makedirs(assets_dir, exist_ok=True)

    ico_path = os.path.join(menu_dir, "app_icon.ico")
    if not os.path.exists(ico_path):
        save_app_ico(ico_path)

    for fname, sz in (
        ("Square44x44Logo.png", 44),
        ("StoreLogo.png", 50),
        ("Square150x150Logo.png", 150),
    ):
        fpath = os.path.join(assets_dir, fname)
        if not os.path.exists(fpath):
            render_app_logo(sz).save(fpath)

    _ensure_submenu_color_icons(menu_dir)
    write_win11_target_config(app_script_path)

    cs_path = os.path.join(menu_dir, "QovluqMenuHost.cs")
    exe_path = os.path.join(menu_dir, "QovluqMenuHost.exe")
    hash_path = os.path.join(menu_dir, "host.sha256")

    src_hash = hashlib.sha256(CSHARP_HOST_SOURCE.encode("utf-8")).hexdigest()
    old_hash = ""
    if os.path.exists(hash_path):
        try:
            with open(hash_path, "r", encoding="utf-8") as hf:
                old_hash = hf.read().strip()
        except OSError:
            pass

    if not os.path.exists(exe_path) or old_hash != src_hash:
        subprocess.run(
            ["taskkill", "/F", "/IM", "QovluqMenuHost.exe"],
            capture_output=True,
            creationflags=CREATE_NO_WINDOW,
        )
        with open(cs_path, "w", encoding="utf-8") as f:
            f.write(CSHARP_HOST_SOURCE)

        csc = _find_csc()
        res = subprocess.run(
            [
                csc,
                "/nologo",
                "/optimize+",
                "/target:winexe",
                "/platform:x64",
                "/r:System.Windows.Forms.dll",
                f"/out:{exe_path}",
                cs_path,
            ],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not os.path.exists(exe_path):
            raise RuntimeError(f"Menu Host kompilyasiya xətası:\n{res.stdout}\n{res.stderr}")

        with open(hash_path, "w", encoding="utf-8") as f:
            f.write(src_hash)

    manifest_path = os.path.join(menu_dir, "AppxManifest.xml")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(APPX_MANIFEST_XML)

    return manifest_path


def prepare_submenu_assets_and_helper(app_script_path: str) -> Tuple[str, str]:
    """
    Həm Windows 10, həm də Windows 11 kaskad sağ-klik menyuları üçün rəngli 3D ikonları
    və sürətli QovluqMenuHost.exe köməkçisini hazırlayır.
    """
    menu_dir = get_win11_menu_dir()
    host_exe = ""
    try:
        _prepare_package_files(app_script_path)
        candidate = os.path.join(menu_dir, "QovluqMenuHost.exe")
        if os.path.exists(candidate):
            host_exe = candidate
    except Exception:
        host_exe = ""
    return menu_dir, host_exe


def install_win11_modern_menu(app_script_path: str, allow_uac_prompt: bool = True) -> Tuple[bool, str]:
    """Windows 11 modern sağ klik alt-menyusunu qeydiyyatdan keçirir."""
    if not is_windows_11():
        return False, "Windows 10 aşkarlandı."

    if not is_dev_mode_enabled():
        if not allow_uac_prompt or not enable_dev_mode_with_uac():
            return False, "Windows 11 əsas menyusu üçün Developer Mode icazəsi verilmədi."

    manifest_path = _prepare_package_files(app_script_path)
    ps_cmd = (
        f"Get-AppxPackage -Name '{PACKAGE_NAME}' | Remove-AppxPackage -ErrorAction SilentlyContinue; "
        f"Add-AppxPackage -Register '{manifest_path}'"
    )
    res = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        creationflags=CREATE_NO_WINDOW,
    )
    if res.returncode != 0:
        return False, (res.stderr or res.stdout).strip()
    return True, "Windows 11 əsas sağ klik alt-menyusu aktivləşdirildi!"


def uninstall_win11_modern_menu() -> None:
    """Windows 11 modern sağ klik menyusundan paketi silir."""
    if not is_windows_11():
        return
    subprocess.run(
        ["taskkill", "/F", "/IM", "QovluqMenuHost.exe"],
        capture_output=True,
        creationflags=CREATE_NO_WINDOW,
    )
    ps_cmd = f"Get-AppxPackage -Name '{PACKAGE_NAME}' | Remove-AppxPackage -ErrorAction SilentlyContinue"
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        creationflags=CREATE_NO_WINDOW,
    )
