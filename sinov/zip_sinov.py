# -*- coding: utf-8 -*-
"""«Bot oynasi.zip» (boshqa kompyuterga olib boriladigan nusxa) sinovi: arxiv tarkibi, ochib ishga tushirish.
Ishlatish: python zip_sinov.py <bo'sh sinov papkasi> [tayyor.zip]
Ikkinchi argument berilsa zip yig'ilmaydi — aynan o'sha fayl sinaladi (masalan Releases'dan olingan nusxa)."""
import json
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import subprocess
import sys
import time
import zipfile

BU = os.path.dirname(os.path.abspath(__file__))
ILDIZ = os.path.abspath(sys.argv[1])
LOYIHA = _LOYIHA
OK = []


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


TAYYOR = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else ""      # tayyor zip: masalan Releases'dan olingan nusxa
shutil.rmtree(ILDIZ, ignore_errors=True)
os.makedirs(ILDIZ)
z = os.path.join(ILDIZ, "Bot oynasi.zip")
if TAYYOR:
    shutil.copyfile(TAYYOR, z)
    belgi("tayyor zip olindi", os.path.getsize(z) > 1e6, os.path.basename(TAYYOR))
else:
    r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(LOYIHA, "yig.py"), "--zip", ILDIZ], capture_output=True)
    chiq = r.stdout.decode("utf-8", "replace")
    belgi("yig.py --zip ishladi", r.returncode == 0 and "zip:" in chiq, chiq.strip().splitlines()[-2] if chiq.strip() else r.stderr.decode("utf-8", "replace")[-300:])
with zipfile.ZipFile(z) as f:
    nomlar = [n.replace("\\", "/") for n in f.namelist()]
    belgi("arxivda maxfiy va ortiqcha fayl yo'q", not [n for n in nomlar if n.endswith(("api.txt", ".log", ".session", ".db")) or "__pycache__" in n
                                                         or "sync-conflict" in n], "%d fayl, %.1f MB" % (len(nomlar), os.path.getsize(z) / 1e6))
    kerak = ["Bot oynasi/Bot oynasi.exe", "Bot oynasi/Bot oynasi.exe.config", "Bot oynasi/kod/ilova.py", "Bot oynasi/kod/tg.py",
             "Bot oynasi/kod/baza.py", "Bot oynasi/kod/azolar.py", "Bot oynasi/kod/oyna.js", "Bot oynasi/kod/oyna.css",
             "Bot oynasi/kod/oyna.html", "Bot oynasi/kod/belgi.ico", "Bot oynasi/tizim/pythonw.exe", "Bot oynasi/O'QING.txt"]
    yoq = [k for k in kerak if k not in nomlar]
    belgi("arxivda kerakli fayllar bor", not yoq, "yo'q: %s" % yoq if yoq else "")
    belgi("arxiv butun (CRC)", f.testzip() is None)
    f.extractall(os.path.join(ILDIZ, "ochilgan"))
exe = os.path.join(ILDIZ, "ochilgan", "Bot oynasi", "Bot oynasi.exe")

# qobiq_sinov.py dagi yordamchilar (CDP va h.k.), lekin ochilgan nusxa bilan
manba = open(os.path.join(BU, "qobiq_sinov.py"), encoding="utf-8").read().split(
    "# ---------------------------------------------------------------- tayyorlash")[0]
data = os.path.join(ILDIZ, "malumot")
sys.argv = ["x", data]
g = {"__name__": "yordamchi", "__file__": os.path.join(BU, "qobiq_sinov.py")}
exec(compile(manba, "qobiq_sinov_bosh", "exec"), g)
g["EXE"] = exe
g["PORT"], g["CDP"] = 8963, 9335
VERSIYA = g["re"].search(r'^VERSIYA = "(.+?)"', open(os.path.join(os.path.dirname(exe), "kod", "ilova.py"), encoding="utf-8").read(), g["re"].M)[1]


def yop(q):
    g["js"]("chrome.webview.postMessage({tur: 'chiqish'})")
    try:
        return q.wait(20)
    except Exception:
        q.kill()
        return None


# 1) yangi kompyuterdagidek: ma'lumot papkasi bo'sh, api.txt yo'q
os.makedirs(data)
with open(os.path.join(data, "sozlama.json"), "w", encoding="utf-8") as f:
    json.dump({"fon_aytildi": True}, f)
q = g["och"]()
manzil = g["kut"](g["sahifa_tayyor"], 40)
time.sleep(1.5)
matn = g["js"]("document.body.innerText.slice(0, 600)")
belgi("ochilgan nusxa ishga tushadi (api.txt siz): tushunarli ko'rsatma chiqadi", isinstance(manzil, str) and isinstance(matn, str)
      and "api" in matn.lower(), "%r" % (matn[:260] if isinstance(matn, str) else matn))
belgi("yopiladi", yop(q) == 0)

# 2) sun'iy baza va api.txt (to'qilgan kalit, sinov_baza.py yozadi) ma'lumot papkasiga qo'yilgach
subprocess.run([sys.executable, "-X", "utf8", os.path.join(BU, "sinov_baza.py"), data, "30", "300"], capture_output=True)
q = g["och"]()
manzil = g["kut"](g["sahifa_tayyor"], 40)
time.sleep(1.5)
h = g["js"]("fetch('/api/holat', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json())")
h = h if isinstance(h, dict) else {}
belgi("api.txt ma'lumot papkasidan o'qiladi, bot ro'yxatda", h.get("versiya") == VERSIYA and h.get("api") is True
      and [b.get("id") for b in h.get("botlar", [])] == [1000000001], "%s" % {k: h.get(k) for k in ("versiya", "api", "qobiq")})
st = g["js"]("fetch('/api/stat?bot=1000000001&kun=7', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.json()).then(d => d.kishi)")
belgi("ochilgan nusxada statistika va qidiruv ishlaydi", isinstance(st, int) and st > 0
      and g["js"]("fetch('/api/qidir?bot=1000000001&q=salom', {headers: {'X-Bot-Oyna': '1'}}).then(r => r.status)") == 200, "kishi %s" % st)
dv = g["dvigatel"](q.pid)
yol = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-Process -Id %d).Path" % (dv or 0)], capture_output=True, text=True).stdout.strip()
belgi("ichki qism ochilgan nusxaning o'z Python'ida ishlaydi", yol.lower().startswith(os.path.join(ILDIZ, "ochilgan").lower()), yol[-60:])
belgi("yopiladi", yop(q) == 0)
print("NATIJA: %d/%d" % (sum(OK), len(OK)))
shutil.rmtree(os.path.join(ILDIZ, "ochilgan"), ignore_errors=True)
shutil.rmtree(data, ignore_errors=True)
os.remove(z)
print("tozalandi:", os.listdir(ILDIZ))
