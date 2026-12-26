# -*- coding: utf-8 -*-
"""Bot oynasi uchun sun'iy (soxta) baza: ko'p odam, ko'p xabar, g'alati matnlar.
Haqiqiy Telegram'ga tegmaydi. Ishlatish: python sinov_baza.py <papka> [odam] [xabar]"""
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import random
import sqlite3
import sys
import time

sys.path.insert(0, _LOYIHA)
from baza import Baza  # noqa: E402

papka = sys.argv[1]
N_ODAM = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
N_XABAR = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
BOT = 1000000001
os.makedirs(papka, exist_ok=True)
yol = os.path.join(papka, "%d.db" % BOT)
for f in (yol, yol + "-wal", yol + "-shm"):
    if os.path.exists(f):
        os.remove(f)
# bo'sh sessiya fayli: ilova botni ro'yxatda ko'rsatadi, lekin kira olmaydi («token» holati)
open(os.path.join(papka, "%d.session" % BOT), "ab").close()
# to'qilgan kalit: ilova ishga tushadi, lekin sessiya bo'sh, Telegram'ga ulanilmaydi
if not os.path.exists(os.path.join(papka, "api.txt")):
    with open(os.path.join(papka, "api.txt"), "w") as f:
        f.write("api_id: 1234567\napi_hash: " + "0123456789abcdef" * 2 + "\n")

random.seed(7)
ISM = ["Aziz", "Dilnoza", "Jasur", "Malika", "Sardor", "Nigora", "Bekzod", "Zarina", "Otabek", "Gulnora",
       "Sherzod", "Madina", "Ulug'bek", "Shahlo", "Farrux", "Kamola", "Иван", "Мария", "علي", "张伟"]
FAM = ["Karimov", "Yusupova", "Toshmatov", "Rahimova", "Aliyev", "Saidova", "Nazarov", "Петров", None, None]
MATN = ["/start", "Assalomu alaykum", "Narxi qancha?", "Rahmat!", "Qachon yetkazasiz?", "Ha", "Yo'q",
        "Manzil: Andijon sh., Bobur ko'chasi 12", "https://example.com/sahifa?a=1&b=2 shu havolani ko'ring.",
        "Uzun matn " + "so'z " * 120, "😀🔥👍", "Buyurtma №1532 qabul qilindi\nYetkazish: ertaga"]
YOMON = ["<script>window.XSS=1</script>", "<img src=x onerror=\"window.XSS=2\">", "\"><svg onload=window.XSS=3>",
         "javascript:window.XSS=4", "=HYPERLINK(\"http://x\")", "'; DROP TABLE users;--", "\u202egnp.exe", "A" * 400]
TUR = [None] * 14 + ["photo", "voice", "file", "sticker", "contact", "geo", "video"]

b = Baza(yol)
t0 = time.time()
hozir = int(time.time())
odam = []
for i in range(N_ODAM):
    uid = 5000000000 + i * 37
    ism = random.choice(ISM) if i % 53 else random.choice(YOMON)
    fam = random.choice(FAM) if i % 61 else random.choice(YOMON)
    odam.append({"id": uid, "access_hash": random.getrandbits(62), "first_name": ism, "last_name": fam,
                 "username": ("user_%d" % i) if i % 3 else None, "phone": None, "lang": random.choice(["uz", "ru", "en", None]),
                 "is_bot": int(i % 997 == 5), "deleted": int(i % 431 == 7), "premium": int(i % 17 == 0), "photo_id": None})
    if odam[-1]["deleted"]:
        odam[-1]["first_name"] = odam[-1]["last_name"] = odam[-1]["username"] = None
b.user_yoz(odam)
b.guruh_yoz([{"id": 4000001, "title": "Sotuv bo'limi", "members": 12}, {"id": 4000002, "title": "<b>Guruh</b> & do'stlar", "members": 5}])
# bitta odamga juda ko'p xabar (uzun suhbatni sinash uchun)
ogir = odam[3]["id"]
qator = []
mid = 0
sana = hozir - N_XABAR * 40
for n in range(N_XABAR):
    mid += 1 if n % 50 else 3            # o'chirilgan xabarlar o'rni
    sana += random.randint(1, 80)
    r = random.random()
    if r < 0.03:
        peer = ogir
    elif r < 0.035:
        peer = -4000001 - (n % 2)
    else:
        # ko'pchilik kam yozadi, ozchilik ko'p
        peer = odam[min(int(random.paretovariate(1.1) * 40) % N_ODAM, N_ODAM - 1)]["id"] if r < 0.7 else odam[random.randrange(N_ODAM)]["id"]
    out = int(random.random() < 0.55)
    tur = random.choice(TUR)
    info = None
    if tur == "photo":
        info = {"w": 1280, "h": 960}
    elif tur == "voice":
        info = {"dur": 14, "size": 34000, "mime": "audio/ogg"}
    elif tur == "file":
        info = {"name": random.choice(["hisobot.xlsx", "<b>shartnoma</b>.pdf"]), "size": 482133, "mime": "application/pdf"}
    elif tur == "sticker":
        info = {"emoji": "😎"}
    elif tur == "contact":
        info = {"phone": "+99890%07d" % random.randrange(10 ** 7), "name": "Men", "uid": peer}
    elif tur == "geo":
        info = {"lat": 40.7821, "lon": 72.3442}
    elif tur == "video":
        info = {"dur": 73, "size": 9400000, "mime": "video/mp4", "thumb": 1}
    matn = random.choice(YOMON) if n % 211 == 0 else (random.choice(MATN) if tur in (None, "photo") else None)
    qator.append({"id": mid, "peer": peer, "from_id": (odam[n % 7]["id"] if peer < 0 and not out else None),
                  "out": out, "date": sana, "text": matn, "kind": tur, "info": info,
                  "reply_to": (mid - 2 if n % 23 == 0 and mid > 5 else None),
                  "fwd": ({"n": "Kanal <i>nomi</i>"} if n % 301 == 0 else None),
                  "edited": (sana + 60 if n % 97 == 0 else None),
                  "buttons": ([["Ha", "Yo'q"], ["<b>Menyu</b>"]] if out and n % 41 == 0 else None)})
    if tur == "contact" and not out and peer > 0:
        b.telefon_yoz(peer, info["phone"])
    if len(qator) >= 5000:
        b.xabar_yoz(qator)
        qator = []
b.xabar_yoz(qator)
b.ochirilgan(range(100, 140))
b.meta_yoz(men='{"id": %d, "ism": "Sinov do\'koni boti", "username": "sinov_dokon_bot"}' % BOT,
           yuqori=mid, ish="[]", boshlangan=1)
b.c.commit()
b.yop()
c = sqlite3.connect(yol)
print("tayyor: %.1f s, fayl %.1f MB, suhbat %d, xabar %d, eng ko'p xabarli suhbat %d ta" % (
    time.time() - t0, os.path.getsize(yol) / 1048576, c.execute("select count(*) from dialogs").fetchone()[0],
    c.execute("select count(*) from messages").fetchone()[0], c.execute("select max(n) from dialogs").fetchone()[0]))
