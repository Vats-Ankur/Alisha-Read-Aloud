// Alisha Read Aloud: COM add-in for desktop Word and classic Outlook.
// Adds "Alisha Read Aloud" to the right-click menu (Word text, Outlook message list) and an
// "Alisha" button to the ribbon. Text goes only to the Alisha app on this PC (127.0.0.1).
//
// Built with the C# compiler that ships with Windows (.NET Framework 4.x, C# 5): no Visual
// Studio and no Office interop assemblies needed. Word and Outlook are used through late binding.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Alisha Read Aloud Office add-in")]
// AssemblyVersion stays fixed: the COM registration names it. The file and product versions
// come from alisha/__init__.py through tools/build_office_desktop.ps1 (build/AddinVersion.cs).
[assembly: AssemblyVersion("0.2.0.0")]
[assembly: AssemblyProduct("Alisha Read Aloud")]
[assembly: AssemblyCompany("Ankur Vats")]
[assembly: AssemblyCopyright("Copyright (C) 2026 Ankur Vats")]

namespace Alisha.OfficeAddin
{
    // Office's add-in interface (from Extensibility.dll), declared here so no extra DLL is needed.
    // It must match the type library exactly: `custom` is a SAFEARRAY of VARIANTs. Without that
    // marshaling hint the .NET runtime corrupts memory on OnConnection and Office crashes.
    // tools/test_office_addin_com.py checks these calls outside Office.
    [ComImport, Guid("B65AD801-ABAF-11D0-BB8B-00A0C90F2744"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
    public interface IDTExtensibility2
    {
        [DispId(1)] void OnConnection([In, MarshalAs(UnmanagedType.IDispatch)] object application, [In] int connectMode,
                                      [In, MarshalAs(UnmanagedType.IDispatch)] object addInInst,
                                      [In, MarshalAs(UnmanagedType.SafeArray, SafeArraySubType = VarEnum.VT_VARIANT)] ref Array custom);
        [DispId(2)] void OnDisconnection([In] int removeMode,
                                         [In, MarshalAs(UnmanagedType.SafeArray, SafeArraySubType = VarEnum.VT_VARIANT)] ref Array custom);
        [DispId(3)] void OnAddInsUpdate([In, MarshalAs(UnmanagedType.SafeArray, SafeArraySubType = VarEnum.VT_VARIANT)] ref Array custom);
        [DispId(4)] void OnStartupComplete([In, MarshalAs(UnmanagedType.SafeArray, SafeArraySubType = VarEnum.VT_VARIANT)] ref Array custom);
        [DispId(5)] void OnBeginShutdown([In, MarshalAs(UnmanagedType.SafeArray, SafeArraySubType = VarEnum.VT_VARIANT)] ref Array custom);
    }

    // Office's ribbon interface (from office.dll).
    [ComImport, Guid("000C0396-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
    public interface IRibbonExtensibility
    {
        [DispId(1)] string GetCustomUI([In, MarshalAs(UnmanagedType.BStr)] string ribbonId);
    }

    [ComVisible(true)]
    [Guid("5B0C4E1A-7D2F-4C8B-9A31-6E2D8F4A1C55")]
    [ProgId("Alisha.OfficeAddin")]
    [ClassInterface(ClassInterfaceType.AutoDispatch)]
    public class Connect : IDTExtensibility2, IRibbonExtensibility
    {
        const string RegistryKey = @"Software\Alisha Read Aloud";
        const int DefaultPort = 47821;
        object app;
        bool isOutlook;

        // --- IDTExtensibility2 -----------------------------------------------------
        public void OnConnection(object application, int connectMode, object addInInst, ref Array custom)
        {
            app = application;
            try { isOutlook = ((string)((dynamic)application).Name).IndexOf("Outlook", StringComparison.OrdinalIgnoreCase) >= 0; }
            catch { isOutlook = false; }
        }
        public void OnDisconnection(int removeMode, ref Array custom) { app = null; }
        public void OnAddInsUpdate(ref Array custom) { }
        public void OnStartupComplete(ref Array custom) { }
        public void OnBeginShutdown(ref Array custom) { }

        // --- Ribbon ------------------------------------------------------------------
        public string GetCustomUI(string ribbonId)
        {
            switch (ribbonId)
            {
                case "Microsoft.Word.Document": return WordUi();
                case "Microsoft.Outlook.Explorer": return OutlookExplorerUi();
                case "Microsoft.Outlook.Mail.Read": return InspectorUi("TabReadMessage");
                case "Microsoft.Outlook.Mail.Compose": return InspectorUi("TabNewMailMessage");
                default: return null;
            }
        }

        const string Ns = "http://schemas.microsoft.com/office/2009/07/customui";

        static string Button(string id, string label, string callback, string size)
        {
            return "<button id=\"" + id + "\" label=\"" + label + "\" getImage=\"GetIcon\" onAction=\"" + callback + "\"" +
                   (size == null ? "" : " size=\"" + size + "\"") + "/>";
        }

        static string Group(string tab, string buttons)
        {
            return "<ribbon><tabs><tab idMso=\"" + tab + "\"><group id=\"AlishaGroup\" label=\"Alisha Read Aloud\">" + buttons +
                   "</group></tab></tabs></ribbon>";
        }

        static string WordUi()
        {
            var menus = new StringBuilder();
            foreach (var menu in new[] { "ContextMenuText", "ContextMenuTextTable", "ContextMenuList",
                                         "ContextMenuHeading", "ContextMenuSpell", "ContextMenuGrammar" })
            {
                menus.Append("<contextMenu idMso=\"" + menu + "\">" +
                             Button("AlishaDictate_" + menu, "Alisha Read Aloud", "OnWordSelection", null) + "</contextMenu>");
            }
            return "<customUI xmlns=\"" + Ns + "\">" +
                   Group("TabHome", Button("AlishaReadSelection", "Read selection", "OnWordSelection", "large") +
                                    Button("AlishaReadDocument", "Read document", "OnWordDocument", "large") +
                                    Button("AlishaStop", "Stop", "OnStop", null)) +
                   "<contextMenus>" + menus + "</contextMenus></customUI>";
        }

        static string OutlookExplorerUi()
        {
            return "<customUI xmlns=\"" + Ns + "\">" +
                   Group("TabMail", Button("AlishaReadEmail", "Read email", "OnOutlookSelection", "large") +
                                    Button("AlishaStop", "Stop", "OnStop", null)) +
                   "<contextMenus><contextMenu idMso=\"ContextMenuMailItem\">" +
                   Button("AlishaDictateMail", "Alisha Read Aloud", "OnOutlookSelection", null) +
                   "</contextMenu></contextMenus></customUI>";
        }

        static string InspectorUi(string tab)
        {
            return "<customUI xmlns=\"" + Ns + "\">" +
                   Group(tab, Button("AlishaReadInspector", "Read aloud", "OnInspector", "large") +
                              Button("AlishaStop", "Stop", "OnStop", null)) + "</customUI>";
        }

        public object GetIcon(object control)
        {
            using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon32.png"))
            using (var image = Image.FromStream(stream))
            {
                return PictureConverter.ToPicture(new Bitmap(image));
            }
        }

        // --- Actions -----------------------------------------------------------------
        public void OnWordSelection(object control)
        {
            Run(delegate
            {
                dynamic word = app;
                string text = (string)word.Selection.Text;
                if (string.IsNullOrWhiteSpace(text) || text.Length < 2)
                    text = (string)word.Selection.Paragraphs[1].Range.Text;   // nothing selected: the paragraph at the cursor
                return CleanWordText(text);
            });
        }

        public void OnWordDocument(object control)
        {
            Run(delegate { dynamic word = app; return CleanWordText((string)word.ActiveDocument.Content.Text); });
        }

        public void OnOutlookSelection(object control)
        {
            Run(delegate
            {
                dynamic outlook = app;
                dynamic selection = null;
                try { selection = ((dynamic)control).Context; } catch { }
                if (selection == null) selection = outlook.ActiveExplorer().Selection;
                var parts = new List<string>();
                int count = (int)selection.Count;
                for (int i = 1; i <= count; i++) parts.Add(MailText(selection[i]));
                return string.Join("\n\n", parts);
            });
        }

        public void OnInspector(object control)
        {
            Run(delegate
            {
                dynamic inspector = ((dynamic)control).Context;
                try
                {
                    string selected = (string)inspector.WordEditor.Application.Selection.Text;
                    if (!string.IsNullOrWhiteSpace(selected) && selected.Trim().Length > 1) return CleanWordText(selected);
                }
                catch { }
                return MailText(inspector.CurrentItem);
            });
        }

        public void OnStop(object control)
        {
            ThreadPool.QueueUserWorkItem(delegate { try { Post("/control", "{\"action\":\"stop\"}"); } catch { } });
        }

        static string MailText(dynamic item)
        {
            string subject = "", body = "";
            try { subject = (string)item.Subject; } catch { }
            try { body = (string)item.Body; } catch { }
            return string.IsNullOrWhiteSpace(subject) ? body : subject + ".\n\n" + body;
        }

        static string CleanWordText(string text)
        {
            if (text == null) return "";
            return text.Replace("\r\a", "\n").Replace("\a", " ").Replace("\v", "\n").Replace("\r", "\n\n");
        }

        // Read the text on Office's thread (COM objects must be used there), then send it in the background.
        void Run(Func<string> getText)
        {
            string text;
            try { text = getText(); }
            catch (Exception ex) { Warn("Could not read the text: " + ex.Message); return; }
            if (string.IsNullOrWhiteSpace(text)) { Warn("There is no text to read."); return; }
            ThreadPool.QueueUserWorkItem(delegate { Send(text, isOutlook ? "outlook" : "word"); });
        }

        // --- Talking to the Alisha app -----------------------------------------------------
        static int Port()
        {
            using (var key = Registry.CurrentUser.OpenSubKey(RegistryKey))
            {
                object value = key == null ? null : key.GetValue("BridgePort");
                return value is int ? (int)value : DefaultPort;
            }
        }

        static int Post(string path, string json)
        {
            var request = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + Port() + path);
            request.Method = "POST";
            request.ContentType = "application/json";
            request.Timeout = 5000;
            request.Proxy = null;
            byte[] data = Encoding.UTF8.GetBytes(json);
            request.ContentLength = data.Length;
            using (var stream = request.GetRequestStream()) stream.Write(data, 0, data.Length);
            try
            {
                using (var response = (HttpWebResponse)request.GetResponse()) return (int)response.StatusCode;
            }
            catch (WebException ex)
            {
                var response = ex.Response as HttpWebResponse;
                if (response != null) return (int)response.StatusCode;
                throw;
            }
        }

        static void Send(string text, string source)
        {
            string json = "{\"text\":" + JsonString(text) + ",\"source\":\"" + source + "\"}";
            bool started = false;
            DateTime giveUp = DateTime.UtcNow.AddSeconds(45);
            while (DateTime.UtcNow < giveUp)
            {
                try
                {
                    int status = Post("/speak", json);
                    if (status == 200) return;
                    if (status != 503) { Warn("Alisha refused the text (HTTP " + status + ")."); return; }
                }
                catch (WebException)
                {
                    if (!started) { started = true; if (!StartAlisha()) { Warn("Alisha is not running. Start Alisha Read Aloud and try again."); return; } }
                }
                Thread.Sleep(700);   // starting up or loading the voice
            }
            Warn("Alisha did not respond in time.");
        }

        static bool StartAlisha()
        {
            using (var key = Registry.CurrentUser.OpenSubKey(RegistryKey))
            {
                string exe = key == null ? null : key.GetValue("LaunchExe") as string;
                string args = key == null ? null : key.GetValue("LaunchArgs") as string;
                if (string.IsNullOrEmpty(exe) || !File.Exists(exe)) return false;
                var info = new ProcessStartInfo(exe, args ?? "") { UseShellExecute = false, CreateNoWindow = true };
                string dir = key.GetValue("LaunchDir") as string;
                if (!string.IsNullOrEmpty(dir)) info.WorkingDirectory = dir;
                Process.Start(info);
                return true;
            }
        }

        static string JsonString(string s)
        {
            var sb = new StringBuilder("\"");
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4"));
                        else sb.Append(c);
                        break;
                }
            }
            return sb.Append('"').ToString();
        }

        static void Warn(string message)
        {
            MessageBox.Show(message, "Alisha Read Aloud", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
    }

    // Turns a Bitmap into the picture type the Office ribbon expects.
    class PictureConverter : AxHost
    {
        PictureConverter() : base(string.Empty) { }
        public static object ToPicture(Image image) { return GetIPictureDispFromPicture(image); }
    }
}
