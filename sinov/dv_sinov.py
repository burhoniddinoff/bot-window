# -*- coding: utf-8 -*-
"""Bot oynasi dvigateli: ilova oynasi rejimi (kalit, ota jarayon), bildirishnoma manbai, qidiruv, statistika,
xabar atrofini yuklash, qayta ishga tushish poygasi. Sun'iy bazada, Telegram'ga chiqmaydi.
Ishlatish: python dv_sinov.py <bo'sh sinov papkasi> [python.exe] [ilova.py]"""
import atexit
import json
import os
import re
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

PAPKA = os.path.abspath(sys.argv[1])
PY = sys.argv[2] if len(sys.argv) > 2 else sys.executable
ILOVA = sys.argv[3] if len(sys.argv) > 3 else os.path.join(_LOYIHA, "ilova.py")
VERSIYA = re.search(r'^VERSIYA = "(.+?)"', open(ILOVA, encoding="utf-8").read(), re.M)[1]      # manba kodidagi versiya
JOY = os.path.dirname(ILOVA)
sys.path.insert(0, JOY)
import baza as B  # noqa: E402

BU = os.path.dirname(os.path.abspath(__file__))
KALIT = "sinovKalit_0123456789abcdefABCDEF-_xyz"
BOT = 1000000001
PORT = 8951
OK = []


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


def sorov(yol, kalit=None, cookie=None, body=None, belgi_h=True, port=PORT, vaqt=40):
    h = {}
    if belgi_h:
        h["X-Bot-Oyna"] = "1"
    if kalit:
        h["X-Bot-Kalit"] = kalit
    if cookie:
        h["Cookie"] = "bo=" + cookie
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    r = urllib.request.Request("http://127.0.0.1:%d%s" % (port, yol), data=data, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=vaqt) as f:
            t = f.read()
            return f.status, t
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def J(yol, **kw):
    s, t = sorov(yol, kalit=KALIT, **kw)
    return s, (json.loads(t) if t[:1] in (b"{", b"[") else t)


def och(ota=None, muhit=None, port=PORT):
    env = dict(os.environ, BOTOYNA_KALIT=KALIT, BOTOYNA_SINOV="1")
    env.update(muhit or {})
    a = [PY, "-X", "utf8", "-B", ILOVA, "--oynasiz", "--qol", "--port", str(port), "--data", PAPKA]
    if ota:
        a += ["--ota", str(ota)]
    p = subprocess.Popen(a, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    atexit.register(lambda: p.poll() is None and p.kill())          # sinov yiqilsa ham portni band qilib qolib ketmaydi
    return p


def kut_port(port=PORT, s=20):
    t = time.time()
    while time.time() - t < s:
        try:
            if sorov("/api/holat", kalit=KALIT, port=port, vaqt=2)[0] == 200:
                return round(time.time() - t, 1)
        except Exception:
            pass
        time.sleep(0.2)
    return None


# ---------------------------------------------------------------- sun'iy baza
shutil.rmtree(PAPKA, ignore_errors=True)
r = subprocess.run([PY, "-X", "utf8", os.path.join(BU, "sinov_baza.py"), PAPKA, "60", "900"], capture_output=True)
print(r.stdout.decode("utf-8", "replace").strip().splitlines()[-1])
yol = os.path.join(PAPKA, "%d.db" % BOT)

# qidiruv jadvali: yozishda to'lgan; eski bazani ko'chirish; tahrir
c = sqlite3.connect(yol)
jami_matn = c.execute("SELECT COUNT(*) FROM messages WHERE text IS NOT NULL AND text<>''").fetchone()[0]
xq = c.execute("SELECT COUNT(*) FROM xq").fetchone()[0]
belgi("qidiruv jadvali yozish paytida to'ladi", xq == jami_matn and xq > 0, "%d = %d" % (xq, jami_matn))
c.execute("DROP TABLE xq")
c.execute("DELETE FROM meta WHERE k='xq'")
c.commit()
c.close()
b = B.Baza(yol)
xq2 = b.c.execute("SELECT COUNT(*) FROM xq").fetchone()[0]
belgi("eski baza ochilganda qidiruv jadvali o'zi quriladi", b.fts == 2 and xq2 == jami_matn, "daraja %s, %d" % (b.fts, xq2))
namuna = dict(b.c.execute("SELECT * FROM messages WHERE peer>0 AND out=0 AND text IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone())
yangi = dict(namuna, id=namuna["id"] + 100000, text="Zarafshon bo\u02bbyida g'aroyib O'ZBEKISTON manzarasi", info=None, buttons=None, fwd=None)
b.xabar_yoz([yangi])
b.c.commit()
oq = B.och(yol)
t1 = B.qidir(oq, "zarafshon")
belgi("yangi xabar topiladi, parcha belgilangan", t1["jami"] == 1 and t1["qatorlar"][0]["parcha"][1] == "Zarafshon"
      and t1["qatorlar"][0]["peer"] == namuna["peer"], "%s" % (t1["qatorlar"][0]["parcha"] if t1["qatorlar"] else t1))
belgi("apostrofsiz, kichik harf va so'z boshi bilan topiladi",
      all(B.qidir(oq, q)["jami"] == 1 for q in ("ozbekiston", "O'zbekiston", "o\u2018zbek", "garoyib", "boyida", "g`aroy zaraf")),
      "%s" % [B.qidir(oq, q)["jami"] for q in ("ozbekiston", "O'zbekiston", "o\u2018zbek", "garoyib", "boyida", "g`aroy zaraf")])
p = B.qidir(oq, "ozbekiston")["qatorlar"][0]["parcha"]
belgi("apostrofli so'z parchada butun belgilanadi", p[1] == "O'ZBEKISTON", "%r" % (p,))
belgi("so'z o'rtasidan topilmaydi, bo'sh va belgili so'rov xato bermaydi",
      B.qidir(oq, "bekiston")["jami"] == 0 and B.qidir(oq, "")["jami"] == 0 and B.qidir(oq, '"* AND ( NOT')["jami"] >= 0
      and B.qidir(oq, "'")["jami"] == 0)
b.xabar_yoz([dict(yangi, text="Tahrirlangan matn: Samarqand", edited=int(time.time()))])
b.c.commit()
belgi("tahrirdan keyin: yangisi topiladi, eskisi topilmaydi",
      B.qidir(oq, "samarqand")["jami"] == 1 and B.qidir(oq, "zarafshon")["jami"] == 0)
b.xabar_yoz([dict(yangi, text=None, kind="photo", edited=int(time.time()) + 1)])
b.c.commit()
belgi("matn olib tashlansa qidiruvdan chiqadi", B.qidir(oq, "samarqand")["jami"] == 0)

# xabar atrofi / keyingi
peer = namuna["peer"]
uzun = [dict(namuna, id=3000000 + i, peer=peer, text="uzun suhbat %d" % i, date=namuna["date"] + i,
             info=None, buttons=None, fwd=None) for i in range(900)]
b.xabar_yoz(uzun)
b.c.commit()
a1 = B.xabarlar(oq, peer, atrof=3000000 + 100)
ids = [x["id"] for x in a1["xabarlar"]]
belgi("atrof (uzun suhbat): 20 ta oldingi + o'zi + keyingilari, «uzilgan»", a1["uzilgan"] and len(ids) == 80
      and ids[20] == 3000100 and ids == sorted(ids) and a1["yana"], "%d ta, %d..%d" % (len(ids), ids[0], ids[-1]))
a2 = B.xabarlar(oq, peer, keyin=ids[-1])
belgi("keyin: navbatdagi 60 ta", len(a2["xabarlar"]) == 60 and a2["xabarlar"][0]["id"] == ids[-1] + 1 and a2["uzilgan"])
a3 = B.xabarlar(oq, peer, keyin=3000000 + 880)
belgi("keyin (oxiri): qolgani, «uzilgan» emas", len(a3["xabarlar"]) == 19 and not a3["uzilgan"])
a4 = B.xabarlar(oq, peer, atrof=3000000 + 700)
belgi("atrof (oxiriga yaqin): oxirigacha, «uzilgan» emas", not a4["uzilgan"] and a4["xabarlar"][-1]["id"] == 3000899,
      "%d ta" % len(a4["xabarlar"]))
belgi("oddiy yuklash o'zgarmagan", len(B.xabarlar(oq, peer)["xabarlar"]) == 60 and B.xabarlar(oq, peer)["uzilgan"] is False)

# statistika
st = B.stat_toliq(oq, 0)
kishi = oq.execute("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date IS NOT NULL").fetchone()[0]
kir = oq.execute("SELECT COUNT(*) FROM messages WHERE out=0 AND kind IS NOT 'service' AND date IS NOT NULL").fetchone()[0]
chiq = oq.execute("SELECT COUNT(*) FROM messages WHERE out=1 AND kind IS NOT 'service' AND date IS NOT NULL").fetchone()[0]
belgi("statistika: kunma-kun yig'indilar jami bilan teng",
      sum(k[1] for k in st["kunlar"]) == kishi and sum(k[2] for k in st["kunlar"]) == kir
      and sum(k[3] for k in st["kunlar"]) == chiq and sum(st["soat"]) == kir,
      "yangi %d=%d, kirgan %d=%d, javob %d=%d" % (sum(k[1] for k in st["kunlar"]), kishi,
                                                 sum(k[2] for k in st["kunlar"]), kir, sum(k[3] for k in st["kunlar"]), chiq))
kun = [k[0] for k in st["kunlar"]]
belgi("statistika: kunlar uzluksiz va bugun bilan tugaydi", kun == sorted(set(kun)) and kun[-1] == time.strftime("%Y-%m-%d")
      and len(kun) == (time.mktime(time.strptime(kun[-1], "%Y-%m-%d")) - time.mktime(time.strptime(kun[0], "%Y-%m-%d"))) // 86400 + 1
      or len(kun) > 0 and abs(len(kun) - ((time.mktime(time.strptime(kun[-1], "%Y-%m-%d")) - time.mktime(time.strptime(kun[0], "%Y-%m-%d"))) / 86400 + 1)) < 1.1,
      "%d kun: %s .. %s" % (len(kun), kun[0], kun[-1]))
top = [t["n_in"] for t in st["top"]]
belgi("statistika: eng ko'p yozganlar kamayish tartibida, faollik sonlari mantiqiy", top == sorted(top, reverse=True) and len(top) <= 10
      and st["faol_bugun"] <= st["faol_hafta"] <= st["faol_oy"] <= st["kishi"] and st["bugun_yangi"] <= st["hafta_yangi"] <= st["oy_yangi"],
      "top %s; faol %s/%s/%s" % (top[:3], st["faol_bugun"], st["faol_hafta"], st["faol_oy"]))

# statistika: davr bo'yicha (7 kun) va oldingi davr bilan teng solishtirish
hozir = int(time.time())
lt = time.localtime(hozir)
bugun = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
dan7, old7, kes7 = bugun - 6 * 86400, bugun - 13 * 86400, hozir - 7 * 86400


def xb(mid, p, out, t):
    return dict(namuna, id=mid, peer=p, out=out, date=t, text="davr sinovi", kind=None, info=None, buttons=None, fwd=None,
                edited=None, reply_to=None)


def q1(sql, *p):
    return oq.execute(sql, p).fetchone()[0] or 0


DP = 8800000000
b.user_yoz([{"id": DP + i, "access_hash": 1, "first_name": "Davr%d" % i, "last_name": None, "username": None, "phone": None,
             "lang": "tr", "is_bot": 0, "deleted": 0, "premium": 0, "photo_id": None} for i in range(5)])
b.xabar_yoz([
    xb(5000001, DP + 0, 0, hozir - 40 * 86400),       # 40 kun oldin
    xb(5000002, DP + 1, 0, kes7 - 600),                # oldingi 7 kunlik davr, «shu payt»dan oldin
    xb(5000003, DP + 1, 1, kes7 - 590),
    xb(5000004, DP + 2, 0, kes7 + 600),                # oldingi davrning oxirgi kuni, lekin «shu payt»dan keyin
    xb(5000005, DP + 3, 0, hozir - 2 * 86400),         # joriy davr
    xb(5000006, DP + 3, 0, hozir - 2 * 86400 + 5),
    xb(5000007, DP + 3, 1, hozir - 2 * 86400 + 9),
    xb(5000008, DP + 4, 0, hozir - 30),                # hozirgina
])
b.c.commit()
KIR = "SELECT COUNT(*) FROM messages WHERE out=0 AND kind IS NOT 'service' AND "
YOZ = "SELECT COUNT(DISTINCT peer) FROM messages WHERE out=0 AND peer>0 AND kind IS NOT 'service' AND "
s7 = B.stat_toliq(oq, 7)
dv = s7["davr"]
kk = lambda t: time.strftime("%Y-%m-%d", time.localtime(t))  # noqa: E731
belgi("statistika (7 kun): davr chegaralari", dv["kun"] == 7 and dv["dan"] == dan7 and dv["kun_dan"] == kk(dan7)
      and dv["oldin_kun"] == kk(old7), "%s" % {k: dv[k] for k in ("kun_dan", "oldin_kun")})
ich = [k for k in s7["kunlar"] if k[0] >= dv["kun_dan"]]
kir7 = q1(KIR + "date>=?", dan7)
belgi("statistika (7 kun): kunlik qatorlar, soatlar va «yozgan odamlar» faqat davr bo'yicha",
      len(ich) == 7 and sum(k[2] for k in ich) == kir7 == sum(s7["soat"]) and dv["yozgan"] == q1(YOZ + "date>=?", dan7)
      and kir7 < q1(KIR + "date IS NOT NULL"), "kirgan %d (jami %d), yozgan %d" % (kir7, q1(KIR + "date IS NOT NULL"), dv["yozgan"]))
belgi("statistika (7 kun): eng ko'p yozganlar davr ichidagi xabarlar soni bilan",
      s7["top"] and all(t["n_in"] == q1(KIR + "peer=? AND date>=?", t["peer"], dan7) for t in s7["top"])
      and DP + 0 not in [t["peer"] for t in s7["top"]])
old = dv["oldin"]
kun_old = [k for k in s7["kunlar"] if dv["oldin_kun"] <= k[0] < dv["kun_dan"]]
chegara_ichida = kes7 + 600 < dan7           # yarim tunga 10 daqiqa qolganda bu shart bajarilmaydi
belgi("statistika (7 kun): oldingi davr «xuddi shu paytgacha» olinadi",
      old["kirgan"] == q1(KIR + "date>=? AND date<=?", old7, kes7) and old["yozgan"] == q1(YOZ + "date>=? AND date<=?", old7, kes7)
      and old["yangi"] == q1("SELECT COUNT(*) FROM dialogs WHERE peer>0 AND first_date>=? AND first_date<=?", old7, kes7)
      and (not chegara_ichida or (old == {"yangi": 1, "yozgan": 1, "kirgan": 1, "chiqqan": 1}
                                  and sum(k[2] for k in kun_old) == 2 and sum(k[1] for k in kun_old) == 2)),
      "%s; to'liq kunlar bo'yicha kirgan %d, yangi %d" % (old, sum(k[2] for k in kun_old), sum(k[1] for k in kun_old)))
s0 = B.stat_toliq(oq, 0)
belgi("statistika (hammasi): oldingi davr yo'q, sonlar jami bilan teng, til faqat davrdagi yangi odamlar bo'yicha",
      s0["davr"]["oldin"] is None and s0["davr"]["kun_dan"] is None and sum(s0["soat"]) == q1(KIR + "date IS NOT NULL")
      and s0["davr"]["yozgan"] == q1(YOZ + "date IS NOT NULL") and dict(s0["til"]).get("tr") == 5 and dict(s7["til"]).get("tr") == (2 if chegara_ichida else 3),   # yarim tunga 10 daqiqa qolganda uchinchi odam ham davrga kiradi
      "til 7 kun %s, hammasi %s" % (dict(s7["til"]).get("tr"), dict(s0["til"]).get("tr")))
oq.close()
b.yop()

# ---------------------------------------------------------------- HTTP: kalit
ota = subprocess.Popen([PY, "-c", "import time; time.sleep(600)"])
atexit.register(lambda: ota.poll() is None and ota.kill())
p1 = och(ota.pid)
t = kut_port()
belgi("dvigatel ishga tushdi", t is not None and open(os.path.join(PAPKA, "port.txt")).read() == str(PORT), "%s s" % t)
s, body = sorov("/")
belgi("kalitsiz bosh sahifa: 403 va tushuntirish", s == 403 and "alohida ilova" in body.decode("utf-8"))
belgi("kalitsiz API va fayllar: 403", sorov("/api/holat")[0] == 403 and sorov("/oyna.js")[0] == 403
      and sorov("/api/csv?bot=%d" % BOT)[0] == 403 and sorov("/api/toxta", body={})[0] == 403)
belgi("noto'g'ri kalit: 403", sorov("/api/holat", kalit=KALIT[:-1] + "X")[0] == 403 and sorov("/", cookie="x")[0] == 403
      and sorov("/api/holat", kalit=KALIT + "a")[0] == 403)
s, d = J("/api/holat")
belgi("kalit (sarlavha) bilan: holat, versiya, qobiq belgisi", s == 200 and d.get("versiya") == VERSIYA and d.get("qobiq") is True
      and [x["id"] for x in d["botlar"]] == [BOT], "%s" % {k: d.get(k) for k in ("versiya", "qobiq", "api", "botlar")})
v = [sorov("/api/biriktir?bot=%d&hajm=2" % BOT, cookie=k, body={}, belgi_h=b) for k, b in ((None, True), (KALIT, False), (KALIT, True))]
belgi("fayl berish yo'li ham kalit va belgi bilan himoyalangan", [x[0] for x in v] == [403, 403, 400] and "ulanmagan" in v[2][1].decode() and d.get("yuk") == 0, "%s" % [x[0] for x in v])
s1, t1 = sorov("/", cookie=KALIT, belgi_h=False)
s2, t2 = sorov("/oyna.js", cookie=KALIT, belgi_h=False)
belgi("kalit (cookie) bilan: sahifa va skript ochiladi", s1 == 200 and b"<div id=\"ilova\">" in t1 and s2 == 200 and len(t2) > 20000)

# ---------------------------------------------------------------- HTTP: qidiruv, statistika, atrof
s, d = J("/api/qidir?bot=%d&q=uzun%%20suhbat%%20899" % BOT)
belgi("API qidiruv", s == 200 and d["jami"] == 1 and d["qatorlar"][0]["id"] == 3000899 and d["qatorlar"][0]["peer"] == peer,
      "%s" % (d["qatorlar"][0]["parcha"] if d.get("qatorlar") else d))
s, d = J("/api/qidir?bot=%d&q=suhbat&limit=25&offset=25" % BOT)
belgi("API qidiruv: sahifalash, eng yangisi birinchi", s == 200 and d["jami"] == 900 and len(d["qatorlar"]) == 25
      and d["qatorlar"][0]["id"] == 3000899 - 25, "%s" % (d.get("jami"),))
s, d = J("/api/stat?bot=%d" % BOT)
belgi("API statistika", s == 200 and d["kishi"] == st["kishi"] + 5 and len(d["soat"]) == 24 and d["kunlar"] and d["davr"]["kun"] == 30,
      "%s / %s" % (d.get("kishi"), st["kishi"]))
dk = {k: J("/api/stat?bot=%d&kun=%s" % (BOT, k))[1] for k in ("7", "0", "-5", "999999")}
belgi("API statistika: davr parametri (7, 0, manfiy → 0, juda katta → cheklangan), har davr alohida keshlanadi",
      [dk[k]["davr"]["kun"] for k in ("7", "0", "-5", "999999")] == [7, 0, 0, 3660] and dk["7"]["davr"]["oldin"] is not None
      and dk["0"]["davr"]["oldin"] is None and sum(dk["7"]["soat"]) <= sum(dk["0"]["soat"])
      and J("/api/stat?bot=%d&kun=7" % BOT)[1]["hozir"] == dk["7"]["hozir"],
      "%s" % [dk[k]["davr"]["kun"] for k in ("7", "0", "-5", "999999")])
belgi("API statistika: noto'g'ri davr 400 qaytaradi", J("/api/stat?bot=%d&kun=abc" % BOT)[0] == 400)
s, d = J("/api/xabarlar?bot=%d&peer=%d&atrof=%d" % (BOT, peer, 3000100))
belgi("API xabar atrofi", s == 200 and d["uzilgan"] is True and len(d["xabarlar"]) == 80 and d["suhbat"]["peer"] == peer)

# ---------------------------------------------------------------- HTTP: bildirishnoma manbai
s, d = J("/api/yangi?keyin=-1")
belgi("bildirishnoma: boshlang'ich holat", s == 200 and d == {"n": 0, "hodisalar": []}, "%s" % (d,))
J("/api/sinov_hodisa", body={"bot": BOT, "peer": 77, "ism": "Sinov Odam", "matn": "salom", "birinchi": True})
s, d = J("/api/yangi?keyin=0")
h0 = (d.get("hodisalar") or [{}])[0]
belgi("bildirishnoma: hodisa keladi", d.get("n") == 1 and h0.get("ism") == "Sinov Odam" and h0.get("birinchi") is True
      and h0.get("peer") == 77 and h0.get("bot") == BOT, "%s" % (h0,))
natija = {}


def uzoq():
    t0 = time.time()
    natija["d"] = J("/api/yangi?keyin=1")[1]
    natija["t"] = time.time() - t0


th = threading.Thread(target=uzoq)
th.start()
time.sleep(1.2)
J("/api/sinov_hodisa", body={"bot": BOT, "peer": 78, "ism": "Ikkinchi", "matn": "x" * 500})
th.join(10)
h1 = (natija.get("d", {}).get("hodisalar") or [{}])[0]
belgi("bildirishnoma: kutib turgan so'rov darrov uyg'onadi", 1.0 < natija.get("t", 99) < 2.5 and h1.get("peer") == 78
      and len(h1.get("matn", "")) == 160, "%.2f s" % natija.get("t", 99))
belgi("bildirishnoma: kelajakdagi raqam bilan so'ralsa — qayta boshlash", J("/api/yangi?keyin=999")[1] == {"n": 2, "hodisalar": []})

# ---------------------------------------------------------------- ota jarayon tugasa — to'xtash
ota.kill()
try:
    kod = p1.wait(12)
except subprocess.TimeoutExpired:
    kod = None
belgi("ilova oynasi (ota jarayon) tugasa dvigatel o'zi to'xtaydi", kod == 0, "chiqish kodi %s" % kod)

# ---------------------------------------------------------------- qayta ishga tushish poygasi
p2 = och()
kut_port()
t0 = time.time()
J("/api/toxta", body={})
p3 = och()                              # eskisi hali chiqmagan bo'lishi mumkin
t = kut_port(s=25)
belgi("to'xtatib darrov ochilsa ham ko'tariladi", t is not None and p3.poll() is None, "%.1f s" % (time.time() - t0))
p4 = och(ota=os.getpid(), port=PORT)    # boshqasi ishlab turganda ilova rejimida: 6 kodi bilan chiqadi
try:
    kod4 = p4.wait(15)
except subprocess.TimeoutExpired:
    kod4 = None
    p4.kill()
belgi("ishlab turgan nusxa ustiga ilova rejimida ochilsa: 6 kodi", kod4 == 6, "kod %s" % kod4)
J("/api/toxta", body={})
for p in (p2, p3):
    try:
        p.wait(12)
    except subprocess.TimeoutExpired:
        p.kill()
bad = subprocess.run([PY, "-X", "utf8", "-B", ILOVA, "--oynasiz", "--data", PAPKA, "--port", str(PORT)],
                     env=dict(os.environ, BOTOYNA_KALIT="qisqa"), capture_output=True, timeout=30)
belgi("noto'g'ri (qisqa) kalit bilan ishga tushmaydi", bad.returncode == 7, "kod %s" % bad.returncode)
print("NATIJA: %d/%d" % (sum(OK), len(OK)))
