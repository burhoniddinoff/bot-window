# -*- coding: utf-8 -*-
"""«Bot oynasi» ilova papkasini yig'adi (natija: yonidagi «Bot oynasi» papkasi).

  python -X utf8 yig.py            kodni «Bot oynasi\\kod» ga yangilaydi (tez; ilova ochiq bo'lsa ham bo'ladi)
  python -X utf8 yig.py --exe      + «Bot oynasi.exe» ni qaytadan yasaydi (ilova yopiq bo'lishi kerak)
  python -X utf8 yig.py --toliq    + ichidagi Python'ni (tizim\\) ham qaytadan yig'adi (ilova yopiq bo'lishi kerak)
  python -X utf8 yig.py --zip      + ish stoliga «Bot oynasi.zip» — boshqa kompyuterga olib borish uchun
                                     (api.txt kirmaydi: u kompyuterda ma'lumot papkasiga alohida qo'yiladi)

--toliq faqat Python va kerakli paketlar (Telethon, aiohttp, cryptg) o'rnatilgan kompyuterda yuradi: ularni
o'rnatilgan joyidan ko'chiradi, internetdan hech narsa yuklamaydi. Tayyor papkaning ichida o'z Python'i bor,
shuning uchun boshqa kompyuterda Python kerak emas (faqat Windows 10/11 va «WebView2 Runtime»; Windows 11 da u doim bor).
"""
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

BU = os.path.dirname(os.path.abspath(__file__))
ILOVA = os.path.join(BU, "Bot oynasi")
KOD = os.path.join(ILOVA, "kod")
TIZIM = os.path.join(ILOVA, "tizim")
QOBIQ = os.path.join(BU, "qobiq")
WV2 = os.path.join(QOBIQ, "webview2")

V = f"{sys.version_info.major}{sys.version_info.minor}"
ASL = sys.base_prefix
KOD_FAYLLAR = ["ilova.py", "tg.py", "farq.py", "yuklash.py", "profil.py", "tarix.py", "baza.py", "eksport.py", "azolar.py", "oyna.html", "oyna.css", "oyna.js", "belgi.ico"]
PAKETLAR = ["telethon", "pyaes", "rsa", "pyasn1", "aiohttp", "multidict", "yarl", "frozenlist", "aiosignal",
            "attr", "attrs", "propcache", "aiohappyeyeballs", "idna", "cryptg"]
LIB_TASHLA = {"site-packages", "test", "tests", "idlelib", "turtledemo", "ensurepip", "venv", "pydoc_data",
              "__phello__", "__pycache__", "tkinter"}
DLL_TASHLA = re.compile(r"_test|_ctypes_test|xxlimited|_tkinter|tcl\d|tk\d", re.I)
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"


def versiya():
    with open(os.path.join(BU, "ilova.py"), encoding="utf-8") as f:
        m = re.search(r'^VERSIYA = "(\d+\.\d+\.\d+)"', f.read(), re.M)
    if not m:
        raise SystemExit("ilova.py da VERSIYA topilmadi")
    return m.group(1)


def bir_xil(a, b):
    try:
        with open(a, "rb") as f, open(b, "rb") as g:
            return f.read() == g.read()
    except OSError:
        return False


def kod_yangila():
    os.makedirs(KOD, exist_ok=True)
    yangi = []
    for n in KOD_FAYLLAR:
        if not bir_xil(os.path.join(BU, n), os.path.join(KOD, n)):
            shutil.copyfile(os.path.join(BU, n), os.path.join(KOD, n))
            yangi.append(n)
    # api_id / api_hash: fayldan faylga ko'chadi (ekranga chiqmaydi). Ma'lumot papkasidagi api.txt bundan ustun.
    if not os.path.exists(os.path.join(KOD, "api.txt")):
        if os.path.isfile(os.path.join(BU, "api.txt")):
            shutil.copyfile(os.path.join(BU, "api.txt"), os.path.join(KOD, "api.txt"))
            yangi.append("api.txt")
    for n in ("O'QING.txt",):
        if os.path.isfile(os.path.join(QOBIQ, n)) and not bir_xil(os.path.join(QOBIQ, n), os.path.join(ILOVA, n)):
            shutil.copyfile(os.path.join(QOBIQ, n), os.path.join(ILOVA, n))
            yangi.append(n)
    return yangi


def pyc(src, dst, nom):
    py_compile.compile(src, cfile=dst, dfile=nom, doraise=True, optimize=0,
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)


def tizim_yig():
    """O'rnatilgan Python'dan ixcham, manbasiz (.pyc) nusxa."""
    if os.path.normcase(os.path.abspath(ASL)) == os.path.normcase(TIZIM) or not os.path.isdir(os.path.join(ASL, "Lib", "site-packages")):
        raise SystemExit("--toliq kompyuterga o'rnatilgan Python bilan yuradi (ilova ichidagisi bilan emas).")
    if os.path.isdir(TIZIM):
        try:
            shutil.rmtree(TIZIM)
        except OSError as e:
            raise SystemExit("tizim\\ papkasini yangilab bo'lmadi — avval «Bot oynasi» ni butunlay yoping "
                             "(soat yonidagi belgi → Chiqish).\n%s" % e)
    os.makedirs(os.path.join(TIZIM, "DLLs"))
    for f in ("python.exe", "pythonw.exe", "python3.dll", f"python{V}.dll", "vcruntime140.dll", "vcruntime140_1.dll", "LICENSE.txt"):
        shutil.copy2(os.path.join(ASL, f), TIZIM)
    for f in os.listdir(os.path.join(ASL, "DLLs")):
        if not (DLL_TASHLA.match(f) or f.endswith((".ico", ".cat"))):
            shutil.copy2(os.path.join(ASL, "DLLs", f), os.path.join(TIZIM, "DLLs"))
    tmp = os.path.join(tempfile.mkdtemp(prefix="bo_"), "x.pyc")
    lib, n, xato = os.path.join(ASL, "Lib"), 0, 0
    with zipfile.ZipFile(os.path.join(TIZIM, f"python{V}.zip"), "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for root, dirs, files in os.walk(lib):
            dirs[:] = sorted(d for d in dirs if d not in LIB_TASHLA)
            for f in sorted(files):
                if f.endswith(".py"):
                    rel = os.path.relpath(os.path.join(root, f), lib).replace("\\", "/")
                    try:
                        pyc(os.path.join(root, f), tmp, rel)
                    except py_compile.PyCompileError:
                        xato += 1
                        continue
                    z.write(tmp, rel + "c")
                    n += 1
    shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)
    print(f"  standart kutubxona: {n} modul" + (f" ({xato} tasi kompilyatsiya bo'lmadi)" if xato else ""))
    sp, jami = os.path.join(TIZIM, "Lib", "site-packages"), 0
    for p in PAKETLAR:
        src = os.path.join(ASL, "Lib", "site-packages", p)
        if not os.path.isdir(src):
            raise SystemExit(f"paket topilmadi: {p} (pip install bilan o'rnatilgan bo'lishi kerak)")
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "tests", "test")]
            d = os.path.join(sp, p, os.path.relpath(root, src))
            os.makedirs(d, exist_ok=True)
            for f in files:
                s = os.path.join(root, f)
                if f.endswith(".py"):
                    pyc(s, os.path.join(d, f + "c"), f"{p}/{os.path.relpath(s, src)}".replace("\\", "/"))
                    jami += 1
                elif not f.endswith((".pyi", ".pyc", ".pyx", ".pxd", ".c", ".h")):
                    shutil.copy2(s, d)
    print(f"  paketlar: {len(PAKETLAR)} ta, {jami} modul")
    with open(os.path.join(TIZIM, f"python{V}._pth"), "w", encoding="ascii") as f:
        f.write(f"python{V}.zip\nDLLs\nLib\\site-packages\n..\\kod\n")      # alohida muhit: tizimdagi boshqa Python aralashmaydi


LITSENZIYA = ["telethon", "pyaes", "rsa", "pyasn1", "aiohttp", "multidict", "yarl", "frozenlist", "aiosignal",
              "attrs", "propcache", "aiohappyeyeballs", "idna", "cryptg"]


def litsenziya_yig():
    """Ilovaning va ichidagi begona kutubxonalarning litsenziyalari: tayyor papka bilan birga tarqatiladi."""
    d, sp = os.path.join(ILOVA, "litsenziyalar"), os.path.join(ASL, "Lib", "site-packages")
    if not os.path.isdir(sp):       # ilova ichidagi Python bilan ishlayapti: avvalgi yig'ishdagi nusxasi qoladi
        return
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    shutil.copyfile(os.path.join(BU, "LICENSE"), os.path.join(d, "Bot oynasi (MIT).txt"))
    shutil.copyfile(os.path.join(ASL, "LICENSE.txt"), os.path.join(d, "Python.txt"))
    for p in LITSENZIYA:
        info = [x for x in os.listdir(sp) if re.fullmatch(re.escape(p) + r"-[0-9][^-]*\.dist-info", x, re.I)]
        n = 0
        for x in info:
            for root, _, files in os.walk(os.path.join(sp, x)):
                for f in sorted(files):
                    if re.match(r"(?i)(licen[sc]e|notice|copying)", f):
                        n += 1
                        nom = p + ("" if n == 1 else " (%d)" % n) + ".txt"
                        shutil.copyfile(os.path.join(root, f), os.path.join(d, nom))
        if not n:
            raise SystemExit("litsenziya fayli topilmadi: " + p)
    print("  litsenziyalar: %d ta fayl" % len(os.listdir(d)))


def exe():
    v = versiya()
    tmp = tempfile.mkdtemp(prefix="bo_")
    src, man = os.path.join(tmp, "Qobiq.cs"), os.path.join(tmp, "app.manifest")
    for a, b in ((os.path.join(QOBIQ, "Qobiq.cs"), src), (os.path.join(QOBIQ, "app.manifest"), man)):
        with open(a, encoding="utf-8") as f:
            t = f.read().replace("%VERSIYA%", v)
        with open(b, "w", encoding="utf-8-sig") as f:
            f.write(t)
    chiq = os.path.join(ILOVA, "Bot oynasi.exe")
    r = subprocess.run([CSC, "/nologo", "/target:winexe", "/platform:x64", "/optimize+", "/debug-", "/langversion:5", "/utf8output",
                        "/warn:4", "/nowarn:1701,1702",
                        "/win32icon:" + os.path.join(BU, "belgi.ico"), "/win32manifest:" + man,
                        "/r:System.dll", "/r:System.Core.dll", "/r:System.Drawing.dll", "/r:System.Windows.Forms.dll",
                        "/r:System.Net.Http.dll", "/r:System.Web.Extensions.dll",
                        "/r:" + os.path.join(WV2, "Microsoft.Web.WebView2.Core.dll"),
                        "/r:" + os.path.join(WV2, "Microsoft.Web.WebView2.WinForms.dll"),
                        "/out:" + chiq, src], capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    chiqish = (r.stdout + r.stderr).decode("utf-8", "replace").strip()
    if r.returncode != 0:
        raise SystemExit("Bot oynasi.exe yasalmadi (ilova ochiq bo'lsa avval yoping):\n" + chiqish[-6000:])
    if chiqish:
        print("  " + chiqish.replace("\n", "\n  ")[-3000:])
    shutil.copyfile(os.path.join(QOBIQ, "exe.config"), chiq + ".config")
    d = os.path.join(TIZIM, "webview2")
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(WV2):
        if not bir_xil(os.path.join(WV2, f), os.path.join(d, f)):
            shutil.copyfile(os.path.join(WV2, f), os.path.join(d, f))
    print(f"  Bot oynasi.exe — versiya {v}, {os.path.getsize(chiq) // 1024} KB")


def sinov():
    """Ilova ichidagi Python bilan hamma kerakli kutubxona ochilishini va qidiruv (FTS5) borligini tekshiradi."""
    kod = ("import sys, sqlite3, ssl, asyncio, ctypes, telethon, aiohttp, aiohttp.web, cryptg, baza, tg, ilova\n"
           "c = sqlite3.connect(':memory:'); c.execute(\"CREATE VIRTUAL TABLE t USING fts5(a, content='', contentless_delete=1)\")\n"
           "print('python', sys.version.split()[0], '| sqlite', sqlite3.sqlite_version, '(FTS5 bor) | telethon', telethon.__version__,\n"
           "      '| aiohttp', aiohttp.__version__, '| ilova', ilova.VERSIYA)\n"
           "print('alohida muhit:', sys.flags.isolated == 1, '| yo\\'llar:', len(sys.path), '| kod:', ilova.JOY)")
    r = subprocess.run([os.path.join(TIZIM, "python.exe"), "-X", "utf8", "-B", "-c", kod], capture_output=True, cwd=tempfile.gettempdir(),
                       env={k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")})
    print("  " + (r.stdout.decode("utf-8", "replace").strip().replace("\n", "\n  ") or "(chiqish yo'q)"))
    if r.returncode != 0:
        raise SystemExit("muhit sinovi o'tmadi:\n" + r.stderr.decode("utf-8", "replace")[-2500:])


def ish_stoli():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Desktop")


def zip_qil(papka=None, nom="Bot oynasi.zip"):
    dst, n = os.path.join(papka or ish_stoli(), nom), 0
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for root, dirs, files in os.walk(ILOVA):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for f in files:
                if f == "api.txt" or f.endswith(".log") or ".sync-conflict-" in f or f.startswith("~"):
                    continue
                p = os.path.join(root, f)
                z.write(p, os.path.join("Bot oynasi", os.path.relpath(p, ILOVA)))
                n += 1
    print(f"zip: {dst} — {n} fayl, {os.path.getsize(dst) / 1e6:.1f} MB (api.txt ichida yo'q)")
    return dst


def main():
    a = sys.argv[1:]
    toliq = "--toliq" in a or not os.path.isdir(TIZIM)
    yangi = kod_yangila()
    print("kod yangilandi:", ", ".join(yangi) or "o'zgarish yo'q")
    if toliq:
        print("Python muhiti yig'ilmoqda...")
        tizim_yig()
    if toliq or not os.path.isdir(os.path.join(ILOVA, "litsenziyalar")):
        litsenziya_yig()
    if toliq or "--exe" in a or not os.path.exists(os.path.join(ILOVA, "Bot oynasi.exe")):
        exe()
    sinov()
    if "--zip" in a:
        keyingi = a[a.index("--zip") + 1] if a.index("--zip") + 1 < len(a) else ""
        zip_qil(keyingi if keyingi and not keyingi.startswith("--") else None)
    hajm = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(ILOVA) for f in fs)
    soni = sum(len(fs) for _, _, fs in os.walk(ILOVA))
    print(f"tayyor: {ILOVA} — {soni} fayl, {hajm / 1e6:.0f} MB, versiya {versiya()}")


if __name__ == "__main__":
    main()
