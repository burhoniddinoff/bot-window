# -*- coding: utf-8 -*-
"""Bot oynasi: a'zolar ro'yxatini import qilishni sun'iy bazada sinaydi (tarmoqqa chiqmaydi).
Ishlatish: python azolar_sinov.py <bo'sh sinov papkasi>"""
import json
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import shutil
import subprocess
import sys
import time

sys.path.insert(0, _LOYIHA)
import baza as B  # noqa: E402

PAPKA = sys.argv[1]
BOT = 1000000001
OK = []
T = int(time.time()) - 86400 * 30        # bir oy oldin


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


def odam(uid, ism, un=None, hash_=1):
    return {"id": uid, "access_hash": hash_ and uid * 7, "first_name": ism, "last_name": None, "username": un,
            "phone": None, "lang": None, "is_bot": 0, "deleted": 0, "premium": 0, "photo_id": None}


def xabar(i, peer, out, date, matn="salom"):
    return {"id": i, "peer": peer, "from_id": None, "out": out, "date": date, "text": matn, "kind": None,
            "info": None, "reply_to": None, "fwd": None, "edited": None, "buttons": None}


def dlg(c, peer):
    r = c.execute("SELECT last_id,last_date,first_date,n,n_in FROM dialogs WHERE peer=?", (peer,)).fetchone()
    return tuple(r) if r else None


shutil.rmtree(PAPKA, ignore_errors=True)
os.makedirs(PAPKA)
yol = os.path.join(PAPKA, "%d.db" % BOT)
b = B.Baza(yol)
b.meta_yoz(men=json.dumps({"id": BOT, "ism": "Sinov bot", "username": "sinov_azolar_bot"}), boshlangan=1, yuqori=1000, ish="[]")
b.user_yoz([odam(11, "Ali Valiyev", "ali_v"), odam(12, "Bahor"), odam(13, "Karim")])
b.xabar_yoz([xabar(100, 11, 0, T + 1000), xabar(101, 11, 1, T + 1100), xabar(102, 12, 0, T + 2000),
             xabar(103, 13, 0, T + 3000), xabar(104, 13, 1, T + 3100), xabar(105, 13, 0, T + 3200)])
b.c.commit()
oldin = {p: dlg(b.c, p) for p in (11, 12, 13)}

royxat = [
    {"id": 11, "ism": "Boshqa ism", "username": "boshqa", "qoshilgan": T - 5000, "faol": T + 9000},   # bor: ertaroq qo'shilgan, keyinroq faol
    {"id": 12, "ism": "Bahor B", "username": None, "qoshilgan": T + 2500, "faol": T + 1500},          # bor: sanalar ichkarida — o'zgarmasin
    {"id": 21, "ism": "  Yangi   Odam \n", "username": "@yangi_odam", "qoshilgan": T + 100, "faol": T + 7000},
    {"id": 22, "ism": "=HYPERLINK(\"x\")", "username": "yo q!", "qoshilgan": T + 200, "faol": None},  # yomon username, faol yo'q
    {"id": 23, "ism": "", "username": "", "qoshilgan": None, "faol": None},                            # hech narsasi yo'q
    {"id": 0, "ism": "nol"}, {"id": -5, "ism": "manfiy"}, {"id": "abc"}, {},
]
yangi, qabul, tashlandi = b.azolar_yoz(royxat)
b.c.commit()
belgi("hisob: 3 yangi, 5 qabul, 4 tashlandi", (yangi, qabul, tashlandi) == (3, 5, 4), "%s" % ((yangi, qabul, tashlandi),))
belgi("bor odam: xabar hisobi o'zgarmadi", all(dlg(b.c, p)[3:] == oldin[p][3:] and dlg(b.c, p)[0] == oldin[p][0] for p in (11, 12, 13)))
belgi("bor odam 11: birinchi = ertaroq, oxirgi = keyinroq", dlg(b.c, 11)[1:3] == (T + 9000, T - 5000), "%s" % (dlg(b.c, 11),))
belgi("bor odam 12: sanalar o'zgarmadi", dlg(b.c, 12) == oldin[12], "%s" % (dlg(b.c, 12),))
u11 = tuple(b.c.execute("SELECT first_name, username, access_hash FROM users WHERE id=11").fetchone())
belgi("bor odam: Telegram'dagi ismi saqlandi", u11 == ("Ali Valiyev", "ali_v", 77), "%s" % (u11,))
belgi("yangi 21: suhbat qatori", dlg(b.c, 21) == (0, T + 7000, T + 100, 0, 0), "%s" % (dlg(b.c, 21),))
u21 = tuple(b.c.execute("SELECT first_name, username, access_hash, q FROM users WHERE id=21").fetchone())
belgi("yangi 21: ism tozalandi, @ olib tashlandi", u21[:3] == ("Yangi Odam", "yangi_odam", None) and "yangi odam" in u21[3] and "@yangi_odam" in u21[3], "%s" % (u21,))
u22 = tuple(b.c.execute("SELECT first_name, username FROM users WHERE id=22").fetchone())
belgi("yangi 22: yomon username tashlandi, faol = qo'shilgan", u22 == ('=HYPERLINK("x")', None) and dlg(b.c, 22)[1:3] == (T + 200, T + 200), "%s %s" % (u22, dlg(b.c, 22)))
belgi("yangi 23: sanasiz ham qo'shildi", dlg(b.c, 23) == (0, None, None, 0, 0), "%s" % (dlg(b.c, 23),))

oq = B.och(yol)
st = B.statistika(oq)
belgi("statistika: 6 kishi, 6 xabar", st["kishi"] == 6 and st["xabar"] == 6 and st["kirgan"] == 4, "%s" % st)
s = B.suhbatlar(oq, "", "oxirgi", 0, 80)
tartib = [r["peer"] for r in s["qatorlar"]]
belgi("ro'yxat: oxirgi faollik bo'yicha", tartib[:4] == [11, 21, 13, 12] and s["jami"] == 6, "%s" % tartib)
r21 = next(r for r in s["qatorlar"] if r["peer"] == 21)
belgi("ro'yxat qatori: xabarsiz odamda matn yo'q, n = 0", r21["n"] == 0 and r21["text"] is None and r21["kind"] is None and r21["first_name"] == "Yangi Odam")
belgi("qidiruv: ism va username bo'yicha topiladi", [r["peer"] for r in B.suhbatlar(oq, "yangi od")["qatorlar"]] == [21]
      and [r["peer"] for r in B.suhbatlar(oq, "@yangi_odam")["qatorlar"]] == [21] and [r["peer"] for r in B.suhbatlar(oq, "22")["qatorlar"]] == [22])
belgi("tartib «ko'p yozganlar»: xabarsizlar oxirida", [r["peer"] for r in B.suhbatlar(oq, "", "kop")["qatorlar"]][:3] == [13, 11, 12])
csvm = B.royxat_csv(oq)
belgi("CSV: 6 kishi, formula himoyasi", csvm.count("\r\n") == 7 and "'=HYPERLINK" in csvm and ";Yangi Odam;" in csvm, "%d qator" % csvm.count("\r\n"))
belgi("suhbat(): xabarsiz odam ham ochiladi", (B.suhbat(oq, 21) or {}).get("n") == 0 and B.xabarlar(oq, 21)["xabarlar"] == [])

# xabarsiz odamga keyin (eski) xabar o'qilsa
b.xabar_yoz([xabar(50, 21, 0, T + 150, "eski xabar")])
b.c.commit()
belgi("xabar o'qilgach: n=1, oxirgi faollik saqlandi, birinchi = qo'shilgan", dlg(b.c, 21) == (50, T + 7000, T + 100, 1, 1), "%s" % (dlg(b.c, 21),))
b.xabar_yoz([xabar(40, 21, 1, T - 900, "undan ham eski")])
b.xabar_yoz([xabar(900, 21, 0, T + 8000, "yangi xabar")])
b.c.commit()
belgi("yana xabarlar: birinchi/oxirgi sanalar va oxirgi id to'g'ri", dlg(b.c, 21) == (900, T + 8000, T - 900, 3, 2), "%s" % (dlg(b.c, 21),))
b.xabar_yoz([xabar(60, 23, 0, T + 400, "sanasiz odamga xabar")])
b.c.commit()
belgi("sanasiz odamga xabar: sanalar xabardan", dlg(b.c, 23) == (60, T + 400, T + 400, 1, 1), "%s" % (dlg(b.c, 23),))

# Telegram ma'lumoti kelsa ustun turadi; qayta import uni buzmaydi
b.user_yoz([odam(21, "Telegramdagi Ism", "tg_username")])
b.c.commit()
y2, q2, t2 = b.azolar_yoz(royxat)
b.c.commit()
u21 = tuple(b.c.execute("SELECT first_name, username, access_hash FROM users WHERE id=21").fetchone())
belgi("qayta import: yangi 0, Telegram ismi saqlandi, hisob buzilmadi", (y2, q2) == (0, 5) and u21 == ("Telegramdagi Ism", "tg_username", 147)
      and dlg(b.c, 21) == (900, T + 8000, T - 900, 3, 2) and B.statistika(oq)["kishi"] == 6, "%s %s" % (u21, dlg(b.c, 21)))
b.yop()
oq.close()

# buyruq satri: JSON qatorlar (stdin) va CSV fayl
PY = sys.executable
AZ = os.path.join(_LOYIHA, "azolar.py")
jl = "\n".join(json.dumps(x) for x in [{"id": 31, "name": "JSON Odam", "username": "json_odam", "joined": T + 10, "seen": T + 20},
                                       {"ID": 32, "First_Name": "Katta", "last_name": "Harf", "created_at": (T + 30) * 1000}, "buzuq"])
r = subprocess.run([PY, "-X", "utf8", AZ, "@Sinov_Azolar_Bot", "-", "--data", PAPKA], input=jl.encode("utf-8"), capture_output=True)
chiq = r.stdout.decode("utf-8", "replace").strip()
c = B.och(yol)
belgi("CLI JSON (stdin, @username bilan): 2 yangi, 1 tashlandi", r.returncode == 0 and "yangi qo'shildi: 2" in chiq and "tashlab ketildi: 1" in chiq
      and dlg(c, 31) == (0, T + 20, T + 10, 0, 0) and dlg(c, 32) == (0, T + 30, T + 30, 0, 0)
      and tuple(c.execute("SELECT first_name FROM users WHERE id=32").fetchone()) == ("Katta Harf",), chiq + " | " + r.stderr.decode("utf-8", "replace")[:200])
csvf = os.path.join(PAPKA, "royxat.csv")
sana = time.strftime("%d.%m.%Y %H:%M", time.localtime(T + 600))
iso = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(T + 1200))
with open(csvf, "w", encoding="utf-8-sig", newline="") as f:
    f.write("user_id;full_name;username;reg_date;last_seen\r\n41;CSV Odam;csv_odam;%s;%s\r\n42;\"Nuqta; vergulli\";;;\r\n" % (sana, iso))
r = subprocess.run([PY, "-X", "utf8", AZ, str(BOT), csvf, "--data", PAPKA], capture_output=True)
chiq = r.stdout.decode("utf-8", "replace").strip()
kut = (0, (T + 1200), (T + 600) // 60 * 60, 0, 0)
belgi("CLI CSV (nuqtali vergul, matnli sanalar): 2 yangi", r.returncode == 0 and "yangi qo'shildi: 2" in chiq and dlg(c, 41) == kut
      and tuple(c.execute("SELECT first_name FROM users WHERE id=42").fetchone()) == ("Nuqta; vergulli",), "%s | %s kutilgan %s" % (chiq, dlg(c, 41), kut))
r = subprocess.run([PY, "-X", "utf8", AZ, "999", csvf, "--data", PAPKA], capture_output=True)
belgi("CLI: noma'lum bot — xato kodi 2", r.returncode == 2, r.stderr.decode("utf-8", "replace").strip()[:120])
belgi("meta: import vaqti yozildi", c.execute("SELECT v FROM meta WHERE k='azolar_soni'").fetchone()[0] == "2")
c.close()
print("NATIJA: %d/%d" % (sum(OK), len(OK)))
