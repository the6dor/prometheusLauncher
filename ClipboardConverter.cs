using System;
using System.Diagnostics;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Threading;

using System.Windows.Forms;

namespace Prometheus.Launcher
{
    /// <summary>
    /// While Prometheus Studio is open: when a model is copied in a current Roblox Studio, its newer file format
    /// can't be pasted in the 2021 Studio. The copy is sent to the site, which converts it like a place upload,
    /// and the converted model is put back on the clipboard (with any text that was on it).
    /// Copies made in Prometheus Studio itself are never sent.
    /// </summary>
    internal sealed class ClipboardConverter : NativeWindow, IDisposable
    {
        private const int WM_CLIPBOARDUPDATE = 0x031D;
        private const uint CF_UNICODETEXT = 13;
        private static readonly IntPtr HWND_MESSAGE = new IntPtr(-3);
        private static readonly uint StudioFormat = RegisterClipboardFormat("application/x-roblox-studio");

        private readonly string studioExe;
        private readonly HttpClient http = Installer.NewClient(Installer.BaseUrl);
        private bool busy, changedWhileBusy;

        /// <summary>Converts copies until Studio closes. Runs a message loop on the calling thread.</summary>
        public static void RunUntilExit(Process studio, string studioExe)
        {
            SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
            using (var converter = new ClipboardConverter(studioExe))
            using (var timer = new System.Windows.Forms.Timer { Interval = 2000 })
            {
                timer.Tick += (_, __) => { if (studio.HasExited) Application.ExitThread(); };
                timer.Start();
                DiscordPresence.Log("clipboard converter on while Studio " + studio.Id + " runs");
                Application.Run();
            }
        }

        private ClipboardConverter(string studioExe)
        {
            this.studioExe = studioExe;
            CreateHandle(new CreateParams { Parent = HWND_MESSAGE });
            AddClipboardFormatListener(Handle);
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_CLIPBOARDUPDATE)
            {
                if (busy) changedWhileBusy = true; // handled when the current conversion is done
                else Convert();
            }
            base.WndProc(ref m);
        }

        private async void Convert()
        {
            busy = true;
            try
            {
                if (CopiedByUsOrPrometheusStudio()) return;
                if (!TryRead(out var model, out var text) || model == null) return;
                // Read first: Roblox Studio only fills in its data when it is read, which itself counts as a clipboard change.
                var sequence = GetClipboardSequenceNumber();

                byte[] converted;
                using (var cancel = new CancellationTokenSource(TimeSpan.FromSeconds(20)))
                using (var reply = await http.PostAsync(Installer.BaseUrl + "/client/convert-clipboard", new ByteArrayContent(model), cancel.Token))
                {
                    if (!reply.IsSuccessStatusCode) { DiscordPresence.Log("clipboard: site said " + (int)reply.StatusCode); return; }
                    converted = await reply.Content.ReadAsByteArrayAsync();
                }
                // Nothing to change (or the user copied something else meanwhile): leave the clipboard alone.
                if (converted.Length == 0 || Same(converted, model)) return;
                if (GetClipboardSequenceNumber() != sequence) { DiscordPresence.Log("clipboard: changed while converting, skipped"); return; }
                Write(converted, text);
                DiscordPresence.Log("clipboard: converted a copied model (" + model.Length + " -> " + converted.Length + " bytes)");
            }
            catch (Exception e) { DiscordPresence.Log("clipboard: " + e.Message); }
            finally
            {
                busy = false;
                if (changedWhileBusy) { changedWhileBusy = false; Convert(); }
            }
        }

        private bool CopiedByUsOrPrometheusStudio()
        {
            var owner = GetClipboardOwner();
            if (owner == IntPtr.Zero) return false;
            GetWindowThreadProcessId(owner, out var pid);
            if (pid == Process.GetCurrentProcess().Id) return true;
            try
            {
                using (var process = Process.GetProcessById((int)pid))
                    return string.Equals(process.MainModule.FileName, studioExe, StringComparison.OrdinalIgnoreCase);
            }
            catch { return false; } // can't tell: the site leaves 2021 copies unchanged anyway
        }

        private bool TryRead(out byte[] model, out string text)
        {
            model = null; text = null;
            if (!IsClipboardFormatAvailable(StudioFormat) || !Open()) return false;
            try
            {
                var data = GetClipboardData(StudioFormat);
                if (data != IntPtr.Zero) model = Copy(data);
                var textData = GetClipboardData(CF_UNICODETEXT);
                if (textData != IntPtr.Zero)
                {
                    var p = GlobalLock(textData);
                    if (p != IntPtr.Zero) { text = Marshal.PtrToStringUni(p); GlobalUnlock(textData); }
                }
                return true;
            }
            finally { CloseClipboard(); }
        }

        private void Write(byte[] model, string text)
        {
            if (!Open()) return;
            try
            {
                EmptyClipboard();
                SetClipboardData(StudioFormat, ToGlobal(model));
                if (text != null) SetClipboardData(CF_UNICODETEXT, ToGlobal(System.Text.Encoding.Unicode.GetBytes(text + "\0")));
            }
            finally { CloseClipboard(); }
        }

        /// <summary>Another program may hold the clipboard for a moment; try a few times.</summary>
        private bool Open()
        {
            for (var i = 0; i < 10; i++)
            {
                if (OpenClipboard(Handle)) return true;
                Thread.Sleep(20);
            }
            return false;
        }

        private static byte[] Copy(IntPtr handle)
        {
            var size = (int)GlobalSize(handle).ToUInt64();
            var p = GlobalLock(handle);
            if (p == IntPtr.Zero) return null;
            try { var bytes = new byte[size]; Marshal.Copy(p, bytes, 0, size); return bytes; }
            finally { GlobalUnlock(handle); }
        }

        /// <summary>The clipboard takes ownership of the memory once SetClipboardData succeeds.</summary>
        private static IntPtr ToGlobal(byte[] bytes)
        {
            var handle = GlobalAlloc(0x0002 /* GMEM_MOVEABLE */, new UIntPtr((uint)bytes.Length));
            var p = GlobalLock(handle);
            Marshal.Copy(bytes, 0, p, bytes.Length);
            GlobalUnlock(handle);
            return handle;
        }

        private static bool Same(byte[] a, byte[] b)
        {
            if (a.Length != b.Length) return false;
            for (var i = 0; i < a.Length; i++) if (a[i] != b[i]) return false;
            return true;
        }

        public void Dispose()
        {
            RemoveClipboardFormatListener(Handle);
            DestroyHandle();
            http.Dispose();
        }

        [DllImport("user32.dll")] private static extern bool AddClipboardFormatListener(IntPtr hwnd);
        [DllImport("user32.dll")] private static extern bool RemoveClipboardFormatListener(IntPtr hwnd);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern uint RegisterClipboardFormat(string name);
        [DllImport("user32.dll")] private static extern bool IsClipboardFormatAvailable(uint format);
        [DllImport("user32.dll")] private static extern bool OpenClipboard(IntPtr owner);
        [DllImport("user32.dll")] private static extern bool CloseClipboard();
        [DllImport("user32.dll")] private static extern bool EmptyClipboard();
        [DllImport("user32.dll")] private static extern IntPtr GetClipboardData(uint format);
        [DllImport("user32.dll")] private static extern IntPtr SetClipboardData(uint format, IntPtr data);
        [DllImport("user32.dll")] private static extern IntPtr GetClipboardOwner();
        [DllImport("user32.dll")] private static extern uint GetClipboardSequenceNumber();
        [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
        [DllImport("kernel32.dll")] private static extern IntPtr GlobalAlloc(uint flags, UIntPtr bytes);
        [DllImport("kernel32.dll")] private static extern IntPtr GlobalLock(IntPtr handle);
        [DllImport("kernel32.dll")] private static extern bool GlobalUnlock(IntPtr handle);
        [DllImport("kernel32.dll")] private static extern UIntPtr GlobalSize(IntPtr handle);
    }
}
