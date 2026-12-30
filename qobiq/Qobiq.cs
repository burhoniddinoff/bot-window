// Bot oynasi — ilova oynasi (qobiq). C# 5 (.NET Framework 4.8, Windows'dagi csc.exe bilan yig'iladi).
// O'z oynasi (WebView2), soat yonidagi belgi (tray), fon rejimi, bildirishnomalar; ichki qismni
// (tizim\pythonw.exe kod\ilova.py) o'zi ishga tushiradi va o'zi to'xtatadi. Yig'ish: python yig.py --exe
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Pipes;
using System.Net.Http;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Bot oynasi")]
[assembly: AssemblyProduct("Bot oynasi")]
[assembly: AssemblyDescription("Botga yozganlar ro'yxati va yozishmalar")]
[assembly: AssemblyVersion("%VERSIYA%.0")]
[assembly: AssemblyFileVersion("%VERSIYA%.0")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8", FrameworkDisplayName = ".NET Framework 4.8")]

static class Win
{
    [DllImport("dwmapi.dll")] public static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] public static extern bool AllowSetForegroundWindow(int pid);
    [DllImport("shell32.dll")] public static extern void SHChangeNotify(int hodisa, uint turi, IntPtr a, IntPtr b);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd, int cmd);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr CreateJobObject(IntPtr attr, string name);
    [DllImport("kernel32.dll", SetLastError = true)] public static extern bool SetInformationJobObject(IntPtr job, int cls, IntPtr info, uint len);
    [DllImport("kernel32.dll", SetLastError = true)] public static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    [StructLayout(LayoutKind.Sequential)]
    public struct JOBOBJECT_BASIC_LIMIT_INFORMATION
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct IO_COUNTERS { public ulong a, b, c, d, e, f; }
    [StructLayout(LayoutKind.Sequential)]
    public struct JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    {
        public JOBOBJECT_BASIC_LIMIT_INFORMATION BasicLimitInformation;
        public IO_COUNTERS IoInfo;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }
}

static class Jurnal
{
    static readonly object qulf = new object();
    public static string Yol;

    public static void Yoz(string s)
    {
        try
        {
            lock (qulf)
            {
                if (Yol == null) return;
                var f = new FileInfo(Yol);
                if (f.Exists && f.Length > 512 * 1024)
                {
                    try { File.Delete(Yol + ".1"); File.Move(Yol, Yol + ".1"); } catch (Exception) { }
                }
                File.AppendAllText(Yol, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + s + "\r\n", Encoding.UTF8);
            }
        }
        catch (Exception) { }
    }
}

// Ilova oynasining sozlamalari: <ma'lumot papkasi>\sozlama.json
class Sozlama
{
    static readonly JavaScriptSerializer js = new JavaScriptSerializer();
    readonly string yol;
    Dictionary<string, object> d = new Dictionary<string, object>();

    public Sozlama(string yol)
    {
        this.yol = yol;
        try
        {
            if (File.Exists(yol))
            {
                var x = js.Deserialize<Dictionary<string, object>>(File.ReadAllText(yol, Encoding.UTF8));
                if (x != null) d = x;
            }
        }
        catch (Exception) { d = new Dictionary<string, object>(); }
    }

    public bool Bool(string k, bool asl) { object v; return d.TryGetValue(k, out v) && v is bool ? (bool)v : asl; }

    public int Int(string k, int asl)
    {
        object v;
        if (d.TryGetValue(k, out v) && v != null) { try { return Convert.ToInt32(v); } catch (Exception) { } }
        return asl;
    }

    public double Kasr(string k, double asl)
    {
        object v;
        if (d.TryGetValue(k, out v) && v != null) { try { return Convert.ToDouble(v); } catch (Exception) { } }
        return asl;
    }

    public string Matn(string k, string asl) { object v; return d.TryGetValue(k, out v) && v is string ? (string)v : asl; }

    public void Qoy(string k, object v) { d[k] = v; }

    public Dictionary<string, object> Lugat(string k)
    {
        object v;
        if (d.TryGetValue(k, out v))
        {
            var x = v as Dictionary<string, object>;
            if (x != null) return x;
        }
        var y = new Dictionary<string, object>();
        d[k] = y;
        return y;
    }

    public void Saqla()
    {
        try
        {
            string tmp = yol + ".tmp";
            File.WriteAllText(tmp, js.Serialize(d), new UTF8Encoding(false));
            if (File.Exists(yol)) File.Replace(tmp, yol, null); else File.Move(tmp, yol);
        }
        catch (Exception e) { Jurnal.Yoz("sozlama saqlanmadi: " + e.Message); }
    }
}

// Ichki qism (Python): ishga tushirish, tayyor bo'lishini kutish, to'xtatish.
class Dvigatel
{
    public int Port;
    public string Kalit = "";
    public HttpClient Http;
    public bool Tayyor;
    public bool Toxtatilmoqda;
    public string Xato = "";
    public event Action<int> Tugadi;

    readonly string ildiz, data;
    readonly int boshPort;
    readonly bool sinov;
    readonly object chQulf = new object();
    readonly StringBuilder chiqish = new StringBuilder();
    Process p;
    IntPtr job = IntPtr.Zero;

    public Dvigatel(string ildiz, string data, int boshPort, bool sinov)
    {
        this.ildiz = ildiz; this.data = data; this.boshPort = boshPort; this.sinov = sinov;
    }

    static string TopPython(string ildiz)
    {
        string a = Path.Combine(ildiz, "tizim", "pythonw.exe");
        if (File.Exists(a)) return a;
        string e = Environment.GetEnvironmentVariable("BOTOYNA_PYTHON");
        if (!string.IsNullOrEmpty(e) && File.Exists(e)) return e;
        foreach (string d in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(';'))
        {
            try
            {
                string t = d.Trim();
                if (t != "" && File.Exists(Path.Combine(t, "pythonw.exe"))) return Path.Combine(t, "pythonw.exe");
            }
            catch (Exception) { }
        }
        return null;
    }

    static string TopKod(string ildiz)
    {
        string a = Path.Combine(ildiz, "kod", "ilova.py");
        if (File.Exists(a)) return a;
        string ota = Path.GetDirectoryName(ildiz.TrimEnd('\\', '/'));
        if (ota != null && File.Exists(Path.Combine(ota, "ilova.py"))) return Path.Combine(ota, "ilova.py");
        return null;
    }

    int PortOqi()
    {
        int port = 0;
        try
        {
            string f = Path.Combine(data, "port.txt");
            if (File.Exists(f)) int.TryParse(File.ReadAllText(f).Trim(), out port);
        }
        catch (Exception) { }
        return port;
    }

    void Qator(object o, DataReceivedEventArgs e)
    {
        if (e.Data == null) return;
        lock (chQulf)
        {
            chiqish.AppendLine(e.Data);
            if (chiqish.Length > 6000) chiqish.Remove(0, chiqish.Length - 4000);
        }
    }

    string Chiqish() { lock (chQulf) { return chiqish.ToString().Trim(); } }

    public async Task<bool> Och()
    {
        Tayyor = false; Toxtatilmoqda = false; Xato = "";
        string py = TopPython(ildiz), kod = TopKod(ildiz);
        if (py == null) { Xato = "Python topilmadi: ilova papkasida tizim\\pythonw.exe yo'q."; return false; }
        if (kod == null) { Xato = "Ilova kodi topilmadi: ilova papkasida kod\\ilova.py yo'q."; return false; }
        for (int urinish = 0; urinish < 3; urinish++)
        {
            int natija = await BirOch(py, kod);
            if (natija == -1) return true;
            if (natija != 6)
            {
                if (Xato == "")
                {
                    string ch = Chiqish();
                    Xato = "Ichki qism ishga tushmadi (kod " + natija + ")." + (ch != "" ? "\n\n" + ch : "");
                }
                return false;
            }
            Jurnal.Yoz("boshqa nusxa ishlab turibdi — to'xtatib, qayta urinamiz");
            await EskiniToxtat();
        }
        Xato = "Bot oynasining boshqa nusxasi ishlab turibdi. Uni yoping va qayta urinib ko'ring.";
        return false;
    }

    // -1 — tayyor; aks holda jarayonning chiqish kodi (6 — boshqa nusxa ishlayapti), -2 — vaqt tugadi
    async Task<int> BirOch(string py, string kod)
    {
        var rb = new byte[32];
        using (var r = RandomNumberGenerator.Create()) r.GetBytes(rb);
        Kalit = Convert.ToBase64String(rb).TrimEnd('=').Replace('+', '-').Replace('/', '_');
        lock (chQulf) { chiqish.Length = 0; }

        var si = new ProcessStartInfo(py, "-X utf8 -B \"" + kod + "\" --oynasiz --qol --port " + boshPort
            + " --data \"" + data.TrimEnd('\\', '/') + "\" --ota " + Process.GetCurrentProcess().Id);
        si.UseShellExecute = false;
        si.CreateNoWindow = true;
        si.WorkingDirectory = Path.GetDirectoryName(kod);
        si.RedirectStandardOutput = true;
        si.RedirectStandardError = true;
        si.StandardOutputEncoding = Encoding.UTF8;
        si.StandardErrorEncoding = Encoding.UTF8;
        si.EnvironmentVariables["BOTOYNA_KALIT"] = Kalit;
        si.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        if (sinov) si.EnvironmentVariables["BOTOYNA_SINOV"] = "1";
        else if (si.EnvironmentVariables.ContainsKey("BOTOYNA_SINOV")) si.EnvironmentVariables.Remove("BOTOYNA_SINOV");

        var q = new Process();
        q.StartInfo = si;
        q.EnableRaisingEvents = true;
        q.OutputDataReceived += Qator;
        q.ErrorDataReceived += Qator;
        q.Exited += delegate
        {
            int k = -1;
            try { k = q.ExitCode; } catch (Exception) { }
            if (q == p && Tayyor && !Toxtatilmoqda)
            {
                Tayyor = false;
                var t = Tugadi;
                if (t != null) t(k);
            }
        };
        try { q.Start(); }
        catch (Exception e) { Xato = "Ichki qismni ishga tushirib bo'lmadi: " + e.Message; return -3; }
        p = q;
        q.BeginOutputReadLine();
        q.BeginErrorReadLine();
        IshgaQosh(q);

        DateTime t0 = DateTime.UtcNow;
        while ((DateTime.UtcNow - t0).TotalSeconds < 45)
        {
            if (q.HasExited) return q.ExitCode;
            int port = PortOqi();
            if (port > 0)
            {
                var h = new HttpClient(new HttpClientHandler { UseProxy = false, UseCookies = false });
                h.BaseAddress = new Uri("http://127.0.0.1:" + port);
                h.Timeout = TimeSpan.FromSeconds(45);
                h.DefaultRequestHeaders.Add("X-Bot-Oyna", "1");
                h.DefaultRequestHeaders.Add("X-Bot-Kalit", Kalit);
                bool ok = false;
                try
                {
                    using (var cts = new CancellationTokenSource(3000))
                    {
                        var r = await h.GetAsync("/api/holat", cts.Token);
                        if (r.IsSuccessStatusCode)
                        {
                            string t = await r.Content.ReadAsStringAsync();
                            ok = t.Contains("\"qobiq\":true");      // aynan biz ochgan nusxa (kalit bilan)
                        }
                    }
                }
                catch (Exception) { }
                if (ok) { Http = h; Port = port; Tayyor = true; return -1; }
                h.Dispose();
            }
            await Task.Delay(150);
        }
        Xato = "Ichki qism 45 soniyada ishga tushmadi.";
        Oldir();
        return -2;
    }

    // Eski usulda (yorliq / .bat orqali) ochilgan nusxa ishlab turgan bo'lsa, uni to'xtatamiz.
    async Task EskiniToxtat()
    {
        int port = PortOqi();
        if (port > 0)
        {
            try
            {
                using (var h = new HttpClient(new HttpClientHandler { UseProxy = false }))
                {
                    h.Timeout = TimeSpan.FromSeconds(5);
                    var q = new HttpRequestMessage(HttpMethod.Post, "http://127.0.0.1:" + port + "/api/toxta");
                    q.Headers.Add("X-Bot-Oyna", "1");
                    q.Content = new StringContent("{}", Encoding.UTF8, "application/json");
                    await h.SendAsync(q);
                }
            }
            catch (Exception) { }
        }
        await Task.Delay(1500);
    }

    void IshgaQosh(Process q)
    {
        // «job»: ilova oynasi qanday yopilmasin, ichki qism ham birga tugaydi (yetim jarayon qolmaydi)
        try
        {
            if (job == IntPtr.Zero)
            {
                job = Win.CreateJobObject(IntPtr.Zero, null);
                var info = new Win.JOBOBJECT_EXTENDED_LIMIT_INFORMATION();
                info.BasicLimitInformation.LimitFlags = 0x2000;      // KILL_ON_JOB_CLOSE
                int n = Marshal.SizeOf(typeof(Win.JOBOBJECT_EXTENDED_LIMIT_INFORMATION));
                IntPtr m = Marshal.AllocHGlobal(n);
                try
                {
                    Marshal.StructureToPtr(info, m, false);
                    if (!Win.SetInformationJobObject(job, 9, m, (uint)n)) Jurnal.Yoz("job sozlanmadi: " + Marshal.GetLastWin32Error());
                }
                finally { Marshal.FreeHGlobal(m); }
            }
            if (!Win.AssignProcessToJobObject(job, q.Handle)) Jurnal.Yoz("job: jarayon qo'shilmadi: " + Marshal.GetLastWin32Error());
        }
        catch (Exception e) { Jurnal.Yoz("job xatosi: " + e.Message); }
    }

    public async Task Toxtat()
    {
        Toxtatilmoqda = true; Tayyor = false;
        Process q = p;
        if (q == null) return;
        try
        {
            if (!q.HasExited && Http != null)
            {
                using (var cts = new CancellationTokenSource(4000))
                {
                    await Http.PostAsync("/api/toxta", new StringContent("{}", Encoding.UTF8, "application/json"), cts.Token);
                }
            }
        }
        catch (Exception) { }
        for (int i = 0; i < 120; i++)
        {
            bool tugadi = true;
            try { tugadi = q.HasExited; } catch (Exception) { }
            if (tugadi) break;
            await Task.Delay(100);
        }
        Oldir();
    }

    public void Oldir()
    {
        try { if (p != null && !p.HasExited) p.Kill(); } catch (Exception) { }
    }
}

// Tarix fayli (.bottarix) Windows'da shu ilovaga bog'lanadi: fayl bosilganda (Telegram'da, papkada) Bot oynasi ochiladi.
// Faqat shu foydalanuvchi uchun (HKCU). Har ishga tushishda qaraladi: ilova papkasi ko'chirilgan bo'lsa yo'li o'zi to'g'rilanadi.
static class FaylTuri
{
    static bool Yoz(string yol, string nom, string qiymat)
    {
        using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\" + yol))
        {
            if (k.GetValue(nom) as string == qiymat) return false;
            k.SetValue(nom, qiymat);
            return true;
        }
    }

    public static void Bogla(string keng, string tur, string qoshimcha)
    {
        try
        {
            string exe = Application.ExecutablePath;
            // kengaytmaning o'zi eng oxirida yoziladi: yarim yo'lda uzilsa ham Windows yo'q ilovani ko'rsatib qolmaydi
            bool ozgardi = Yoz(tur, "", "Bot oynasi tarix fayli");
            ozgardi |= Yoz(tur + @"\DefaultIcon", "", exe + ",0");
            ozgardi |= Yoz(tur + @"\shell\open\command", "", "\"" + exe + "\" " + qoshimcha + "\"%1\"");
            ozgardi |= Yoz(keng + @"\OpenWithProgids", tur, "");
            ozgardi |= Yoz(keng, "", tur);
            if (!ozgardi) return;
            Win.SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);        // SHCNE_ASSOCCHANGED: Explorer darrov bilsin
            Jurnal.Yoz("tarix fayli (" + keng + ") shu ilovaga bog'landi");
        }
        catch (Exception e) { Jurnal.Yoz("tarix fayli bog'lanmadi: " + e.Message); }
    }
}

class Oyna : Form
{
    static readonly JavaScriptSerializer js = new JavaScriptSerializer();
    // o'ng tugma menyusida faqat shular qoladi (brauzerga xos «orqaga», «chop etish» va h.k. olib tashlanadi)
    static readonly string[] MENYU = { "cut", "copy", "paste", "pasteAndMatchStyle", "selectAll", "undo", "redo", "emoji",
        "copyLinkLocation", "copyImage", "saveImageAs", "copyImageLocation", "saveMediaAs", "copyVideoFrame", "loop", "showAllControls" };

    readonly string ildiz, data, versiya;
    readonly bool dev, sinov;
    readonly int cdp;
    readonly Rectangle? joy;
    readonly Sozlama soz;
    readonly Dvigatel dv;
    readonly NotifyIcon tray;
    readonly Label yozuv;
    readonly Button qaytaTugma;
    readonly System.Windows.Forms.Timer yashirT;

    WebView2 veb;
    CoreWebView2Environment muhit;
    bool korsatish, chiqyapti, chiqSoralyapti, vebOchilmoqda, qorongi, yuklovchi;
    bool sahifaTayyor;      // sahifa yuklanib, «salom» deb bo'lgan: ungacha yuborilgan xabar yo'qolib ketadi
    bool band;              // oynada yuborilmagan ovozli xabar, tayyorlangan dumaloq video yoki saqlanmagan tahrir bor: jimgina yo'qotib bo'lmaydi
    Color fon;
    string asos = "";
    long bildBot, bildPeer, ochBot, ochPeer;
    string ochTarix;        // Windows'da bosilgan tarix fayli: sahifa tayyor bo'lgach unga beriladi
    string bildBolim = "", ochBolim = "";       // bildirishnoma qaysi bo'limga tegishli (javobsiz, kuzatuv): bosilganda o'sha bo'lim ochiladi
    DateTime oxirgiBild = DateTime.MinValue, qaytaVaqt = DateTime.MinValue;
    int kutganBild, qaytaSoni;

    public Oyna(string ildiz, string data, string versiya, bool fonda, bool dev, bool sinov, int cdp, int port, Rectangle? joy)
    {
        this.ildiz = ildiz; this.data = data; this.versiya = versiya; this.dev = dev; this.sinov = sinov; this.cdp = cdp; this.joy = joy;
        if (sinov) avtoNom = "BotOynasi_sinov";
        soz = new Sozlama(Path.Combine(data, "sozlama.json"));
        korsatish = !fonda;
        qorongi = soz.Bool("mavzu_qorongi", true);
        fon = RangOqi(soz.Matn("mavzu_fon", ""), Color.FromArgb(0x15, 0x1a, 0x1f));

        Text = "Bot oynasi";
        Icon katta = BelgiOl(SystemInformation.IconSize), kichik = BelgiOl(SystemInformation.SmallIconSize);
        if (katta != null) Icon = katta;
        BackColor = fon;
        MinimumSize = new Size(720, 480);
        StartPosition = FormStartPosition.Manual;
        JoyTikla();

        yozuv = new Label();
        yozuv.Dock = DockStyle.Fill;
        yozuv.TextAlign = ContentAlignment.MiddleCenter;
        yozuv.Font = new Font("Segoe UI", 11f);
        yozuv.Text = "Bot oynasi ishga tushmoqda\u2026";
        qaytaTugma = new Button();
        qaytaTugma.Text = "Qayta urinish";
        qaytaTugma.Font = new Font("Segoe UI", 10f);
        qaytaTugma.AutoSize = true;
        qaytaTugma.Visible = false;
        qaytaTugma.Dock = DockStyle.Bottom;
        qaytaTugma.Height = 44;
        qaytaTugma.FlatStyle = FlatStyle.System;
        qaytaTugma.Click += delegate { QaytaOch(0); };
        Controls.Add(yozuv);
        Controls.Add(qaytaTugma);
        RangQoy();

        var m = new ContextMenuStrip();
        var och = m.Items.Add("Ochish");
        och.Font = new Font(och.Font, FontStyle.Bold);
        och.Click += delegate { Korsat(); };
        m.Items.Add(new ToolStripSeparator());
        m.Items.Add("Chiqish").Click += delegate { ChiqSora(); };
        tray = new NotifyIcon();
        tray.Icon = kichik ?? katta ?? SystemIcons.Application;
        tray.Text = "Bot oynasi";
        tray.ContextMenuStrip = m;
        tray.MouseClick += delegate(object o, MouseEventArgs e) { if (e.Button == MouseButtons.Left) Korsat(); };
        tray.BalloonTipClicked += delegate { BildirBosildi(); };
        tray.Visible = true;

        yashirT = new System.Windows.Forms.Timer();
        yashirT.Interval = sinov ? 3000 : 90000;
        // oynada yuborilmagan ovozli xabar, dumaloq video yoki saqlanmagan tahrir tursa, u yo'qolmasin: veb-oyna yopilmaydi
        yashirT.Tick += delegate { if (Visible || !band) yashirT.Stop(); if (!Visible && !band) VebYop(); };

        dv = new Dvigatel(ildiz, data, port, sinov);
        dv.Tugadi += delegate(int kod)
        {
            try { BeginInvoke((Action)delegate { DvigatelTugadi(kod); }); } catch (Exception) { }
        };
    }

    Icon BelgiOl(Size olcham)
    {
        try
        {
            string f = Path.Combine(ildiz, "kod", "belgi.ico");
            if (File.Exists(f)) return new Icon(f, olcham);
            return Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        }
        catch (Exception) { return null; }
    }

    static Color RangOqi(string s, Color asl)
    {
        try
        {
            if (s != null && s.Length == 7 && s[0] == '#')
                return Color.FromArgb(Convert.ToInt32(s.Substring(1, 2), 16), Convert.ToInt32(s.Substring(3, 2), 16), Convert.ToInt32(s.Substring(5, 2), 16));
        }
        catch (Exception) { }
        return asl;
    }

    void RangQoy()
    {
        BackColor = fon;
        yozuv.BackColor = fon;
        yozuv.ForeColor = qorongi ? Color.FromArgb(0x9d, 0xa8, 0xb4) : Color.FromArgb(0x58, 0x62, 0x6d);
        if (veb != null) veb.DefaultBackgroundColor = fon;
        if (!IsHandleCreated) return;
        try
        {
            int q = qorongi ? 1 : 0;
            Win.DwmSetWindowAttribute(Handle, 20, ref q, 4);                    // qorong'i sarlavha
            int rang = fon.R | (fon.G << 8) | (fon.B << 16);
            Win.DwmSetWindowAttribute(Handle, 35, ref rang, 4);                 // sarlavha rangi (Windows 11)
        }
        catch (Exception) { }
    }

    protected override void OnHandleCreated(EventArgs e) { base.OnHandleCreated(e); RangQoy(); }

    // avtomatik sinovda oyna foydalanuvchining ishiga xalaqit bermasin: fokusni olmaydi
    protected override bool ShowWithoutActivation { get { return sinov; } }

    protected override void SetVisibleCore(bool value)
    {
        // «--fon» bilan ochilganda oyna ko'rsatilmaydi (faqat soat yonidagi belgi)
        if (!korsatish)
        {
            value = false;
            if (!IsHandleCreated) CreateHandle();
        }
        base.SetVisibleCore(value);
    }

    // WinForms asosiy oyna yashirilganini ichidagi veb-oynaga aytmaydi: aytilmasa sahifa soat yonida ham o'zini ko'rinib turibdi deb
    // o'ylaydi (masalan, ovoz yozish to'xtamaydi). Yashirishda veb-oyna asosiy oynadan OLDIN yashiriladi, ko'rsatishda KEYIN chiqadi.
    protected override void OnVisibleChanged(EventArgs e)
    {
        base.OnVisibleChanged(e);
        if (Visible) VebKorinishi(true);
    }

    void VebKorinishi(bool ha)
    {
        try { if (veb != null) veb.Visible = ha; } catch (Exception e) { Jurnal.Yoz("veb-oyna ko'rinishi: " + e.Message); }
    }

    protected override void OnActivated(EventArgs e)
    {
        base.OnActivated(e);
        try { if (veb != null) veb.Focus(); } catch (Exception) { }
    }

    // ------------------------------------------------------------ oyna joyi
    void JoyTikla()
    {
        if (joy.HasValue) { Bounds = joy.Value; return; }
        Rectangle ish = Screen.PrimaryScreen.WorkingArea;
        int w = Math.Max(MinimumSize.Width, Math.Min(soz.Int("oyna_w", 1280), ish.Width));
        int h = Math.Max(MinimumSize.Height, Math.Min(soz.Int("oyna_h", 840), ish.Height));
        int x = soz.Int("oyna_x", int.MinValue), y = soz.Int("oyna_y", int.MinValue);
        var r = new Rectangle(x == int.MinValue ? 0 : x, y == int.MinValue ? 0 : y, w, h);
        bool ichida = false;
        if (x != int.MinValue && y != int.MinValue)
        {
            foreach (Screen s in Screen.AllScreens)
            {
                Rectangle k = Rectangle.Intersect(s.WorkingArea, r);
                if (k.Width >= 240 && k.Height >= 120) ichida = true;
            }
        }
        if (!ichida) r = new Rectangle(ish.Left + (ish.Width - w) / 2, ish.Top + (ish.Height - h) / 2, w, h);
        Bounds = r;
        if (soz.Bool("oyna_max", false)) WindowState = FormWindowState.Maximized;
    }

    void JoySaqla()
    {
        if (joy.HasValue || !IsHandleCreated) return;
        if (WindowState != FormWindowState.Minimized) soz.Qoy("oyna_max", WindowState == FormWindowState.Maximized);
        Rectangle r = WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
        if (r.Width >= MinimumSize.Width && r.Height >= MinimumSize.Height)
        {
            soz.Qoy("oyna_x", r.X); soz.Qoy("oyna_y", r.Y); soz.Qoy("oyna_w", r.Width); soz.Qoy("oyna_h", r.Height);
        }
    }

    // ------------------------------------------------------------ ishga tushish, ichki qism
    public async void Boshla()
    {
        if (korsatish) { Show(); if (!sinov) Activate(); }
        await DvOch();
    }

    async Task DvOch()
    {
        bool ok = await dv.Och();
        if (chiqyapti) return;
        if (!ok) { XatoKorsat(dv.Xato); return; }
        asos = "http://127.0.0.1:" + dv.Port + "/";
        Jurnal.Yoz("ichki qism tayyor: port " + dv.Port);
        yozuv.Text = "Bot oynasi ishga tushmoqda\u2026";
        qaytaTugma.Visible = false;
        if (Visible) await VebOch();
        if (!aylanmoqda) BildirishAylan();
    }

    void XatoKorsat(string matn)
    {
        Jurnal.Yoz("xato: " + matn);
        VebYop();
        yozuv.Text = matn + "\n\nTafsilot: " + Path.Combine(data, "jurnal.log");
        qaytaTugma.Visible = true;
        if (!Visible) { korsatish = true; Show(); }
    }

    async void QaytaOch(int kutish)
    {
        qaytaTugma.Visible = false;
        yozuv.Text = "Ichki qism qayta ishga tushirilmoqda\u2026";
        if (kutish > 0) await Task.Delay(kutish);
        if (chiqyapti) return;
        await DvOch();
    }

    void DvigatelTugadi(int kod)
    {
        if (chiqyapti) return;
        Jurnal.Yoz("ichki qism kutilmaganda to'xtadi (kod " + kod + ")");
        VebYop();
        if ((DateTime.UtcNow - qaytaVaqt).TotalMinutes > 10) qaytaSoni = 0;
        qaytaVaqt = DateTime.UtcNow;
        if (++qaytaSoni > 3) { XatoKorsat("Ichki qism qayta-qayta to'xtab qolyapti."); return; }
        QaytaOch(1500);
    }

    // ------------------------------------------------------------ veb-oyna
    async Task VebOch()
    {
        if (veb != null || vebOchilmoqda || !dv.Tayyor || chiqyapti) return;
        vebOchilmoqda = true;
        WebView2 w = null;
        try
        {
            if (muhit == null)
            {
                string wv = Path.Combine(ildiz, "tizim", "webview2");
                if (!yuklovchi && Directory.Exists(wv))
                {
                    try { CoreWebView2Environment.SetLoaderDllFolderPath(wv); } catch (Exception) { }
                }
                yuklovchi = true;
                // masofadan boshqarish porti, soxta mikrofon va kamera faqat avtomatik sinovda (--sinov --cdp N) ishlatiladi
                var o = new CoreWebView2EnvironmentOptions(sinov && cdp > 0 ? "--use-fake-device-for-media-stream --remote-debugging-port=" + cdp : null);
                muhit = await CoreWebView2Environment.CreateAsync(null, Path.Combine(data, "oyna"), o);
            }
            w = new WebView2();
            w.Dock = DockStyle.Fill;
            w.DefaultBackgroundColor = fon;
            Controls.Add(w);
            await w.EnsureCoreWebView2Async(muhit);
            if (chiqyapti || !dv.Tayyor) { Controls.Remove(w); w.Dispose(); return; }

            CoreWebView2 c = w.CoreWebView2;
            CoreWebView2Settings s = c.Settings;
            s.AreDevToolsEnabled = dev;
            s.AreBrowserAcceleratorKeysEnabled = dev;
            s.IsStatusBarEnabled = false;
            s.IsPasswordAutosaveEnabled = false;
            s.IsGeneralAutofillEnabled = false;
            s.IsSwipeNavigationEnabled = false;
            try { s.IsReputationCheckingRequired = false; } catch (Exception) { }

            c.CookieManager.DeleteAllCookies();
            CoreWebView2Cookie ck = c.CookieManager.CreateCookie("bo", dv.Kalit, "127.0.0.1", "/");
            ck.IsHttpOnly = true;
            ck.SameSite = CoreWebView2CookieSameSiteKind.Strict;
            c.CookieManager.AddOrUpdateCookie(ck);

            string a = asos;
            c.NavigationStarting += delegate(object o, CoreWebView2NavigationStartingEventArgs e)
            {
                if (e.Uri != null && e.Uri.StartsWith(a, StringComparison.Ordinal)) { sahifaTayyor = false; return; }
                e.Cancel = true;
                TashqiOch(e.Uri);
            };
            c.NewWindowRequested += delegate(object o, CoreWebView2NewWindowRequestedEventArgs e)
            {
                e.Handled = true;
                TashqiOch(e.Uri);
            };
            c.DocumentTitleChanged += delegate
            {
                string t = c.DocumentTitle ?? "";
                Text = t == "" || t.StartsWith("127.0.0.1") ? "Bot oynasi" : (t.Length > 120 ? t.Substring(0, 120) : t);
            };
            c.PermissionRequested += delegate(object o, CoreWebView2PermissionRequestedEventArgs e)
            {
                // faqat mikrofon va kamera, faqat o'z sahifamizga (ovozli xabar va dumaloq video yozish uchun); boshqa hamma so'rov rad etiladi
                bool ovoz = (e.PermissionKind == CoreWebView2PermissionKind.Microphone || e.PermissionKind == CoreWebView2PermissionKind.Camera) && e.Uri != null
                    && (e.Uri.TrimEnd('/') + "/").StartsWith(a, StringComparison.Ordinal);
                e.State = ovoz ? CoreWebView2PermissionState.Allow : CoreWebView2PermissionState.Deny;
                try { e.SavesInProfile = false; } catch (Exception) { }
            };
            c.WebMessageReceived += delegate(object o, CoreWebView2WebMessageReceivedEventArgs e)
            {
                try
                {
                    if (e.Source != null && e.Source.StartsWith(a, StringComparison.Ordinal)) Xabar(e.WebMessageAsJson);
                }
                catch (Exception x) { Jurnal.Yoz("oyna xabari xatosi: " + x.Message); }
            };
            c.ContextMenuRequested += delegate(object o, CoreWebView2ContextMenuRequestedEventArgs e)
            {
                IList<CoreWebView2ContextMenuItem> el = e.MenuItems;
                for (int i = el.Count - 1; i >= 0; i--)
                {
                    if (el[i].Kind != CoreWebView2ContextMenuItemKind.Separator && Array.IndexOf(MENYU, el[i].Name) < 0) el.RemoveAt(i);
                }
                for (int i = el.Count - 1; i >= 0; i--)        // ortiqcha ajratgichlar
                {
                    if (el[i].Kind == CoreWebView2ContextMenuItemKind.Separator
                        && (i == 0 || i == el.Count - 1 || el[i - 1].Kind == CoreWebView2ContextMenuItemKind.Separator)) el.RemoveAt(i);
                }
                if (el.Count == 0) e.Handled = true;
            };
            c.ProcessFailed += delegate(object o, CoreWebView2ProcessFailedEventArgs e)
            {
                Jurnal.Yoz("veb-oyna jarayoni to'xtadi: " + e.ProcessFailedKind);
                if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.BrowserProcessExited)
                {
                    try { BeginInvoke((Action)delegate { VebYop(); muhit = null; if (Visible) Korsat(); }); } catch (Exception) { }
                }
                else if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited
                         || e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessUnresponsive)
                {
                    try { c.Reload(); } catch (Exception) { }
                }
            };
            double zoom = soz.Kasr("zoom", 1.0);
            if (zoom >= 0.5 && zoom <= 3.0 && Math.Abs(zoom - 1.0) > 0.001) w.ZoomFactor = zoom;
            w.ZoomFactorChanged += delegate { try { soz.Qoy("zoom", Math.Round(w.ZoomFactor, 2)); } catch (Exception) { } };

            veb = w;
            w.BringToFront();
            c.Navigate(a);
            if (!sinov) w.Focus();
        }
        catch (Exception e)
        {
            Jurnal.Yoz("veb-oyna ochilmadi: " + e);
            try { if (w != null) { Controls.Remove(w); w.Dispose(); } } catch (Exception) { }
            veb = null;
            yozuv.Text = "Oyna ochilmadi: " + e.Message
                + "\n\nBu kompyuterda «Microsoft Edge WebView2 Runtime» o'rnatilganini tekshiring\n(Windows 11 da doim bor; Windows 10 uchun Microsoft saytidan bepul o'rnatiladi).";
            qaytaTugma.Visible = true;
        }
        finally { vebOchilmoqda = false; }
    }

    void VebYop()
    {
        WebView2 w = veb;
        veb = null;
        sahifaTayyor = band = false;
        if (w == null) return;
        try { Controls.Remove(w); w.Dispose(); } catch (Exception e) { Jurnal.Yoz("veb-oyna yopilmadi: " + e.Message); }
    }

    static void TashqiOch(string manzil)
    {
        // faqat veb-havola va Telegram havolasi tashqarida (asosiy brauzer / Telegram'da) ochiladi
        try
        {
            Uri u;
            if (manzil == null || manzil.Length > 2000 || !Uri.TryCreate(manzil, UriKind.Absolute, out u)) return;
            if (u.Scheme != "http" && u.Scheme != "https" && u.Scheme != "tg") return;
            var si = new ProcessStartInfo(u.AbsoluteUri);
            si.UseShellExecute = true;
            Process.Start(si);
        }
        catch (Exception e) { Jurnal.Yoz("havola ochilmadi: " + e.Message); }
    }

    // ------------------------------------------------------------ oyna bilan gaplashish
    static string Mat(Dictionary<string, object> d, string k)
    {
        object v;
        return d.TryGetValue(k, out v) && v != null ? Convert.ToString(v) : "";
    }

    static long Son(Dictionary<string, object> d, string k)
    {
        object v;
        if (d.TryGetValue(k, out v) && v != null) { try { return Convert.ToInt64(v); } catch (Exception) { } }
        return 0;
    }

    static bool Ha(Dictionary<string, object> d, string k)
    {
        object v;
        return d.TryGetValue(k, out v) && v is bool && (bool)v;
    }

    void Xabar(string j)
    {
        var d = js.Deserialize<Dictionary<string, object>>(j);
        if (d == null) return;
        switch (Mat(d, "tur"))
        {
            case "band":                // oynada yo'qolib qolmasligi kerak bo'lgan narsa bor (yuborilmagan ovoz yoki dumaloq video, saqlanmagan tahrir)
                band = Ha(d, "qiymat");
                break;
            case "salom":
                sahifaTayyor = true;
                band = false;
                SozlamaYubor();
                SuhbatOch();
                TarixOch();
                break;
            case "sinov_bos":           // faqat avtomatik sinovda: oxirgi bildirishnoma bosilgandek
                if (sinov) BildirBosildi();
                break;
            case "mavzu":
                qorongi = Ha(d, "qorongi");
                fon = RangOqi(Mat(d, "fon"), fon);
                soz.Qoy("mavzu_qorongi", qorongi);
                soz.Qoy("mavzu_fon", string.Format("#{0:x2}{1:x2}{2:x2}", fon.R, fon.G, fon.B));
                RangQoy();
                break;
            case "sozla":
                string k = Mat(d, "kalit");
                if (k == "fonda") soz.Qoy("fonda", Ha(d, "qiymat"));
                else if (k == "avto") AvtoQoy(Ha(d, "qiymat"));
                else if (k == "bildir")
                {
                    string bot = Mat(d, "bot"), rejim = Mat(d, "qiymat");
                    long son;
                    if (long.TryParse(bot, out son) && son > 0 && (rejim == "yoq" || rejim == "yangi" || rejim == "hamma"))
                        soz.Lugat("bildir")[son.ToString()] = rejim;
                }
                soz.Saqla();
                SozlamaYubor();
                break;
            case "qoy":                 // o'ng tugma menyusidagi «Qo'yish»: Ctrl+V ning o'zi bosiladi (matn, rasm va Explorer'dan nusxa olingan fayl)
                Qoyish();
                break;
            case "papka":
                try
                {
                    if (Mat(d, "nima") == "jurnal" && File.Exists(Path.Combine(data, "jurnal.log")))
                        Process.Start("explorer.exe", "/select,\"" + Path.Combine(data, "jurnal.log") + "\"");
                    else Process.Start("explorer.exe", "\"" + data + "\"");
                }
                catch (Exception e) { Jurnal.Yoz("papka ochilmadi: " + e.Message); }
                break;
            case "yop":                 // Ctrl+W: «X» bosilgandek (fonda qoladi yoki chiqadi)
                BeginInvoke((Action)delegate { foydX = true; try { Close(); } finally { foydX = false; } });
                break;
            case "kichrayt":            // Ctrl+M
                WindowState = FormWindowState.Minimized;
                break;
            case "zoom":                // Ctrl + / - / 0
                Zoom(Son(d, "q"));
                break;
            case "chiqish":
                Chiq();
                break;
        }
    }

    void Qoyish()
    {
        if (veb == null || veb.CoreWebView2 == null) return;
        const string t = "\"modifiers\":2,\"key\":\"v\",\"code\":\"KeyV\",\"windowsVirtualKeyCode\":86}";
        try
        {
            veb.CoreWebView2.CallDevToolsProtocolMethodAsync("Input.dispatchKeyEvent", "{\"type\":\"rawKeyDown\",\"commands\":[\"paste\"]," + t);
            veb.CoreWebView2.CallDevToolsProtocolMethodAsync("Input.dispatchKeyEvent", "{\"type\":\"keyUp\"," + t);
        }
        catch (Exception e) { Jurnal.Yoz("nusxa olingani qo'yilmadi: " + e.Message); }
    }

    static readonly double[] ZOOMLAR = { 0.5, 0.67, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0 };

    void Zoom(long q)
    {
        if (veb == null) return;
        double hozir = veb.ZoomFactor, z = q == 0 ? 1.0 : hozir;
        if (q > 0) { foreach (double x in ZOOMLAR) if (x > hozir + 0.01) { z = x; break; } }
        else if (q < 0) { foreach (double x in ZOOMLAR) if (x < hozir - 0.01) z = x; }
        veb.ZoomFactor = z;
    }

    void Yubor(Dictionary<string, object> x)
    {
        try { if (veb != null && veb.CoreWebView2 != null) veb.CoreWebView2.PostWebMessageAsJson(js.Serialize(x)); }
        catch (Exception e) { Jurnal.Yoz("oynaga xabar ketmadi: " + e.Message); }
    }

    void SozlamaYubor()
    {
        var x = new Dictionary<string, object>();
        x["tur"] = "sozlama";
        x["versiya"] = versiya;
        x["fonda"] = soz.Bool("fonda", true);
        x["avto"] = AvtoBormi();
        x["bildir"] = soz.Lugat("bildir");
        Yubor(x);
    }

    void BildirBosildi()
    {
        ochBot = bildBot; ochPeer = bildPeer; ochBolim = bildBolim;
        Korsat();
        SuhbatOch();
    }

    void SuhbatOch()
    {
        // bildirishnoma bosilgan: o'sha suhbatni ochamiz (oyna hali yuklanmagan bo'lsa «salom» kelganda)
        if (ochBot == 0 || veb == null || !sahifaTayyor) return;
        var x = new Dictionary<string, object>();
        x["tur"] = "och"; x["bot"] = ochBot; x["peer"] = ochPeer; x["bolim"] = ochBolim;
        ochBot = 0;
        Yubor(x);
    }

    public void TarixFayl(string yol)
    {
        ochTarix = yol;
        Korsat();
        TarixOch();
    }

    void TarixOch()
    {
        // tarix fayli bosilgan: ichida nima borligini sahifa ko'rsatadi (oyna hali yuklanmagan bo'lsa «salom» kelganda)
        if (ochTarix == null || veb == null || !sahifaTayyor) return;
        var x = new Dictionary<string, object>();
        x["tur"] = "tarix"; x["yol"] = ochTarix;
        ochTarix = null;
        Yubor(x);
    }

    // ------------------------------------------------------------ Windows bilan birga ochilish
    const string RUN = @"Software\Microsoft\Windows\CurrentVersion\Run";
    static string avtoNom = "BotOynasi";        // avtomatik sinovda boshqa nom: foydalanuvchining haqiqiy sozlamasiga tegmaydi

    static bool AvtoBormi()
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(RUN))
            {
                string v = k == null ? null : k.GetValue(avtoNom) as string;
                return v != null && v.IndexOf(Application.ExecutablePath, StringComparison.OrdinalIgnoreCase) >= 0;
            }
        }
        catch (Exception) { return false; }
    }

    static void AvtoQoy(bool ha)
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(RUN))
            {
                if (ha) k.SetValue(avtoNom, "\"" + Application.ExecutablePath + "\" --fon");
                else k.DeleteValue(avtoNom, false);
            }
            Jurnal.Yoz("Windows bilan birga ochilish: " + (ha ? "yoqildi" : "o'chirildi"));
        }
        catch (Exception e) { Jurnal.Yoz("avtostart o'zgarmadi: " + e.Message); }
    }

    // ------------------------------------------------------------ bildirishnomalar
    bool aylanmoqda;

    async void BildirishAylan()
    {
        aylanmoqda = true;
        long keyin = -1;
        while (!chiqyapti)
        {
            if (!dv.Tayyor) { await Task.Delay(1000); continue; }
            bool xato = false;
            try
            {
                string t = await dv.Http.GetStringAsync("/api/yangi?keyin=" + keyin);
                var d = js.Deserialize<Dictionary<string, object>>(t);
                long n = Son(d, "n");
                object hl;
                if (keyin >= 0 && d.TryGetValue("hodisalar", out hl) && hl is IEnumerable)
                {
                    foreach (object h in (IEnumerable)hl)
                    {
                        var hd = h as Dictionary<string, object>;
                        if (hd != null) Bildir(hd);
                    }
                }
                keyin = n;
            }
            catch (Exception) { xato = true; }
            if (xato) await Task.Delay(3000);
        }
    }

    static string TurNomi(string tur)
    {
        switch (tur)
        {
            case "photo": return "Rasm";
            case "video": return "Video";
            case "round": return "Video xabar";
            case "voice": return "Ovozli xabar";
            case "audio": return "Audio";
            case "file": return "Fayl";
            case "sticker": return "Stiker";
            case "gif": return "GIF";
            case "contact": return "Kontakt";
            case "geo": return "Joylashuv";
            default: return "Xabar";
        }
    }

    static string Qisqa(string s, int n) { return s.Length > n ? s.Substring(0, n - 1) + "\u2026" : s; }

    void Bildir(Dictionary<string, object> h)
    {
        long bot = Son(h, "bot"), peer = Son(h, "peer");
        bool birinchi = Ha(h, "birinchi");
        // majbur — ichki qism o'zi so'ragan bildirishnoma (kuzatuv so'zi uchradi yoki bot javob bermayapti):
        // uni yoqish-o'chirish botning o'z sozlamasida, shuning uchun bu yerdagi rejim «o'chiq» bo'lsa ham chiqadi
        bool majbur = Ha(h, "majbur");
        string bolim = majbur ? Mat(h, "bolim") : "";
        string rejim = "yoq";               // har bot uchun: yoq | yangi (faqat yangi odam) | hamma
        object v;
        if (soz.Lugat("bildir").TryGetValue(bot.ToString(), out v) && v is string) rejim = (string)v;
        if (!majbur && rejim != "hamma" && !(rejim == "yangi" && birinchi)) return;
        if (Visible && WindowState != FormWindowState.Minimized && Form.ActiveForm == this) return;   // oyna oldinda — shart emas
        // ketma-ket bosib ketmasin («bot javob bermayapti» kam chiqadi va yo'qolmasligi kerak — u kutmaydi)
        if (bolim != "javobsiz" && (DateTime.UtcNow - oxirgiBild).TotalSeconds < 8) { kutganBild++; return; }
        string matn = Mat(h, "matn").Trim();
        if (matn == "") matn = TurNomi(Mat(h, "tur"));
        string bosh = majbur ? Mat(h, "sarlavha").Trim() : "";
        if (bosh == "") bosh = Mat(h, "ism") + (birinchi ? " \u2014 yangi odam" : "");
        string sarlavha = bosh + (kutganBild > 0 ? "  (+" + kutganBild + ")" : "");
        kutganBild = 0;
        oxirgiBild = DateTime.UtcNow;
        bildBot = bot; bildPeer = peer; bildBolim = bolim;
        try { tray.ShowBalloonTip(6000, Qisqa(sarlavha, 60), Qisqa(matn, 200), ToolTipIcon.None); }
        catch (Exception e) { Jurnal.Yoz("bildirishnoma chiqmadi: " + e.Message); return; }
        Jurnal.Yoz("bildirishnoma ko'rsatildi");
    }

    // ------------------------------------------------------------ ko'rsatish, yashirish, chiqish
    public async void Korsat()
    {
        if (chiqyapti) return;
        korsatish = true;
        yashirT.Stop();
        if (!Visible) Show();
        if (WindowState == FormWindowState.Minimized) Win.ShowWindow(Handle, 9);    // SW_RESTORE
        if (!sinov) { Activate(); Win.SetForegroundWindow(Handle); }
        if (veb == null && dv.Tayyor) await VebOch();
    }

    bool foydX;     // oynani foydalanuvchi yopyapti: «X», Alt+F4 yoki vazifalar paneli

    protected override void WndProc(ref Message m)
    {
        // CloseReason ga ishonib bo'lmaydi: «X» bekor qilingach (fonga tushgach) u UserClosing bo'lib qoladi va keyingi
        // tashqi «yop» so'rovi (vazifa dispetcheri, taskkill, yangilash) ham «X» deb hisoblanadi
        if (m.Msg == 0x0112 && (m.WParam.ToInt64() & 0xFFF0) == 0xF060)      // WM_SYSCOMMAND, SC_CLOSE
        {
            foydX = true;
            try { base.WndProc(ref m); } finally { foydX = false; }
            return;
        }
        base.WndProc(ref m);
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (!chiqyapti && foydX)
        {
            e.Cancel = true;
            if (!soz.Bool("fonda", true)) { ChiqSora(); return; }
            // fonda qolamiz: yangi xabarlar yozib boriladi; veb-oyna xotirani bo'shatish uchun birozdan keyin yopiladi
            JoySaqla();
            soz.Saqla();
            VebKorinishi(false);
            Hide();
            yashirT.Stop();
            yashirT.Start();
            Jurnal.Yoz("oyna yopildi — fonda ishlayapti");
            if (!soz.Bool("fon_aytildi", false))
            {
                soz.Qoy("fon_aytildi", true);
                soz.Saqla();
                try
                {
                    tray.ShowBalloonTip(8000, "Bot oynasi fonda ishlayapti",
                        "Yangi xabarlar yozib boriladi. Ochish yoki butunlay yopish \u2014 soat yonidagi belgi orqali.", ToolTipIcon.None);
                }
                catch (Exception) { }
            }
            return;
        }
        if (!chiqyapti) Chiq();         // Windows o'chyapti yoki boshqa sabab
        base.OnFormClosing(e);
    }

    // Foydalanuvchi ilovadan chiqyapti: fayl yuborilayotgan yoki yuklab olinayotgan bo'lsa avval so'raladi — jimgina uzilib qolmasin
    async void ChiqSora()
    {
        if (chiqyapti || chiqSoralyapti) return;
        chiqSoralyapti = true;
        long n = 0, y = 0;
        try
        {
            using (var cts = new CancellationTokenSource(2000))
            {
                var r = await dv.Http.GetAsync("/api/holat", cts.Token);
                var d = js.Deserialize<Dictionary<string, object>>(await r.Content.ReadAsStringAsync());
                n = Son(d, "yuk"); y = Son(d, "olish");
            }
        }
        catch (Exception) { }           // ichki qism javob bermasa so'raladigan narsa ham yo'q
        try
        {
            if ((n > 0 || y > 0 || band) && !chiqyapti)
            {
                if (sinov) { Jurnal.Yoz("chiqishdan oldin so'raldi: " + (n > 0 ? n.ToString() : band ? "band" : "olish " + y)); return; }
                string s = n > 0 ? "Hozir fayl yuborilyapti: ilovadan chiqsangiz, yuborilmay qoladi."
                    : band ? "Yuborilmagan ovozli xabar, dumaloq video yoki saqlanmagan tahrir bor: ilovadan chiqsangiz, yo'qoladi."
                    : "Hozir fayl yuklab olinyapti: ilovadan chiqsangiz, yuklanmay qoladi.";
                if ((n > 0 || !band) && soz.Bool("fonda", true)) s += "\nOynani \u00abX\u00bb bilan yopsangiz, " + (n > 0 ? "yuborish" : "yuklash") + " fonda davom etadi.";
                if (MessageBox.Show(s + "\n\nBaribir chiqilsinmi?", "Bot oynasi", MessageBoxButtons.YesNo, MessageBoxIcon.Warning,
                                    MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
            }
        }
        finally { chiqSoralyapti = false; }
        Chiq();
    }

    public async void Chiq()
    {
        if (chiqyapti) return;
        chiqyapti = true;
        try { JoySaqla(); soz.Saqla(); } catch (Exception) { }
        try { tray.Visible = false; Hide(); VebYop(); } catch (Exception) { }
        try { await dv.Toxtat(); } catch (Exception) { }
        Jurnal.Yoz("chiqish");
        try { tray.Dispose(); } catch (Exception) { }
        Application.ExitThread();
    }
}

static class Dastur
{
    static string Xesh(string s)
    {
        using (var m = SHA1.Create())
        {
            byte[] b = m.ComputeHash(Encoding.UTF8.GetBytes(s));
            return BitConverter.ToString(b, 0, 8).Replace("-", "");
        }
    }

    // Ilova ochiq turganda yana bir fayl bosilsa, ikkinchi nusxa faylning yo'lini shu quvur orqali birinchisiga beradi va yopiladi
    static void Quvur(string nom, Oyna oyna)
    {
        bool aytildi = false;
        while (true)
        {
            try
            {
                using (var s = new NamedPipeServerStream(nom, PipeDirection.In, 1))
                {
                    s.WaitForConnection();
                    string yol;
                    using (var r = new StreamReader(s, Encoding.UTF8)) yol = r.ReadToEnd();
                    if (yol != "") oyna.BeginInvoke((Action)delegate { oyna.TarixFayl(yol); });
                }
            }
            catch (Exception e)
            {
                if (!aytildi) Jurnal.Yoz("fayl qabul qilish: " + e.Message);
                aytildi = true;
                Thread.Sleep(3000);
            }
        }
    }

    static bool FaylBer(string nom, string yol)
    {
        try
        {
            using (var c = new NamedPipeClientStream(".", nom, PipeDirection.Out))
            {
                c.Connect(5000);        // birinchi nusxa hozirgina ochilayotgan bo'lsa, tayyor bo'lishini kutadi
                byte[] b = Encoding.UTF8.GetBytes(yol);
                c.Write(b, 0, b.Length);
            }
            return true;
        }
        catch (Exception e) { Jurnal.Yoz("fayl ishlab turgan oynaga berilmadi: " + e.Message); return false; }
    }

    [STAThread]
    static int Main(string[] args)
    {
        string data = null, fayl = null;
        bool fonda = false, dev = false, sinov = false, tur = false;
        int cdp = 0, port = 8930;
        Rectangle? joy = null;
        for (int i = 0; i < args.Length; i++)
        {
            string a = args[i], keyingi = i + 1 < args.Length ? args[i + 1] : null;
            if (a == "--fon") fonda = true;
            else if (a == "--dev") dev = true;                      // ishlab chiquvchi vositalari (F12)
            else if (a == "--sinov") sinov = true;                  // avtomatik sinov uchun
            else if (a == "--tur") tur = true;                      // sinovda ham fayl turi bog'lansin (boshqa nom bilan)
            else if (a == "--data" && keyingi != null) { data = keyingi; i++; }
            else if (a == "--port" && keyingi != null) { int.TryParse(keyingi, out port); i++; }
            else if (a == "--cdp" && keyingi != null) { int.TryParse(keyingi, out cdp); i++; }
            else if (a == "--joy" && keyingi != null)
            {
                string[] q = keyingi.Split(',');
                int x, y, w, h;
                if (q.Length == 4 && int.TryParse(q[0], out x) && int.TryParse(q[1], out y) && int.TryParse(q[2], out w) && int.TryParse(q[3], out h))
                    joy = new Rectangle(x, y, w, h);
                i++;
            }
            else if (a != "" && !a.StartsWith("--"))                // bosilgan yoki yorliqqa tashlangan fayl
            {
                try { fayl = Path.GetFullPath(a); } catch (Exception) { }
            }
        }
        bool odatiy = data == null && !dev && !sinov;
        if (port < 1024 || port > 65000) port = 8930;
        if (string.IsNullOrEmpty(data)) data = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "BotOyna");
        data = Path.GetFullPath(data);
        Directory.CreateDirectory(data);
        Jurnal.Yol = Path.Combine(data, "qobiq.log");

        // bitta ma'lumot papkasiga bitta oyna: ikkinchi marta ochilsa, birinchisi oldinga chiqadi
        string nom = "BotOynasi_" + Xesh(data.ToLowerInvariant());
        bool yangi;
        var mx = new Mutex(true, "Local\\" + nom, out yangi);
        if (!yangi)
        {
            // oldinga chiqish huquqini ishlab turgan nusxaga beramiz: aks holda Windows uning oynasini orqada qoldirishi mumkin
            try { Win.AllowSetForegroundWindow(-1); } catch (Exception) { }
            if (fayl != null && FaylBer(nom + "_fayl", fayl)) return 0;
            try { EventWaitHandle.OpenExisting("Local\\" + nom + "_korsat").Set(); } catch (Exception) { }
            return 0;
        }
        var korsat = new EventWaitHandle(false, EventResetMode.AutoReset, "Local\\" + nom + "_korsat");

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException += delegate(object o, ThreadExceptionEventArgs e) { Jurnal.Yoz("xato: " + e.Exception); };
        AppDomain.CurrentDomain.UnhandledException += delegate(object o, UnhandledExceptionEventArgs e) { Jurnal.Yoz("og'ir xato: " + e.ExceptionObject); };

        Version v = Assembly.GetExecutingAssembly().GetName().Version;
        string versiya = v.Major + "." + v.Minor + "." + v.Build;
        string ildiz = AppDomain.CurrentDomain.BaseDirectory;
        Jurnal.Yoz("ishga tushdi: " + versiya + (fonda ? " (fonda)" : "") + (dev ? " (dev)" : ""));

        var oyna = new Oyna(ildiz, data, versiya, fonda, dev, sinov, cdp, port, joy);
        IntPtr dastak = oyna.Handle;        // oyna yashirin bo'lsa ham dastagi kerak (boshqa oqimdan chaqirish uchun)
        var t = new Thread((ThreadStart)delegate
        {
            while (true)
            {
                korsat.WaitOne();
                try { oyna.BeginInvoke((Action)oyna.Korsat); } catch (Exception) { }
            }
        });
        t.IsBackground = true;
        t.Start();
        var q2 = new Thread((ThreadStart)delegate { Quvur(nom + "_fayl", oyna); });
        q2.IsBackground = true;
        q2.Start();

        oyna.Boshla();
        if (fayl != null) oyna.TarixFayl(fayl);
        // sinovda boshqa nom: foydalanuvchining haqiqiy sozlamasiga tegmaydi; boshqa ma'lumot papkasi bilan ochilgan nusxa ham bog'lamaydi
        string sq = "--sinov --data \"" + data + "\" ";
        if (odatiy) ThreadPool.QueueUserWorkItem(delegate { FaylTuri.Bogla(".bottarix", "BotOynasi.Tarix", ""); });
        else if (sinov && tur) ThreadPool.QueueUserWorkItem(delegate { FaylTuri.Bogla(".bottarixsinov", "BotOynasi.TarixSinov", sq); });
        Application.Run();
        GC.KeepAlive(mx);
        GC.KeepAlive(dastak);
        return 0;
    }
}
