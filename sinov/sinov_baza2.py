# -*- coding: utf-8 -*-
"""Bot oynasi uchun boy sun'iy baza: 100 kunlik tarix, kun soatlari bo'yicha taqsimot, rasm/videoli suhbat,
uzun suhbat, botning o'z ro'yxatidan qo'shilgan odamlar. Haqiqiy Telegram'ga tegmaydi.
Ishlatish: python sinov_baza2.py <papka>"""
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import random
import sqlite3
import sys
import time

sys.path.insert(0, _LOYIHA)
from baza import Baza  # noqa: E402

papka = sys.argv[1]
BOT = 1000000001
os.makedirs(papka, exist_ok=True)
yol = os.path.join(papka, "%d.db" % BOT)
for f in (yol, yol + "-wal", yol + "-shm"):
    if os.path.exists(f):
        os.remove(f)
open(os.path.join(papka, "%d.session" % BOT), "ab").close()

random.seed(11)
ISM = ["Aziz", "Dilnoza", "Jasur", "Malika", "Sardor", "Nigora", "Bekzod", "Zarina", "Otabek", "Gulnora",
       "Sherzod", "Madina", "Ulug'bek", "Shahlo", "Farrux", "Kamola", "Иван", "Мария", "Javohir", "Sevara"]
FAM = ["Karimov", "Yusupova", "Toshmatov", "Rahimova", "Aliyev", "Saidova", "Nazarov", "Петров", None, None]
MATN = ["Assalomu alaykum", "Narxi qancha?", "Yetkazib berish bormi?", "Rahmat, oldim", "Kino qachon chiqadi?",
        "Manzil: Andijon sh., Bobur ko'chasi 12", "To'lov qanday qilinadi?", "O'zbekiston bo'ylab yetkazasizmi?",
        "/start", "Ha", "Yo'q", "😀🔥👍", "https://example.com/sahifa?a=1&b=2 shu havolani ko'ring.",
        "Buyurtma holatini bilmoqchi edim", "Yangi seriya chiqdimi?", "Uzun matn: " + "so'z " * 60]
JAVOB = ["Assalomu alaykum! Qanday yordam bera olamiz?", "Narxi 120 000 so'm.", "Ha, O'zbekiston bo'ylab yetkazamiz.",
         "Buyurtmangiz qabul qilindi ✅", "Yangi seriya bugun kechqurun chiqadi.", "Marhamat!", "To'lov: Click yoki Payme orqali."]
YOMON = ["<script>window.XSS=1</script>", "<img src=x onerror=\"window.XSS=2\">", "\"><svg onload=window.XSS=3>"]
SOAT = [2, 1, 1, 1, 1, 2, 4, 7, 10, 12, 13, 13, 14, 14, 13, 13, 14, 16, 18, 20, 22, 20, 12, 6]
KUN = 100

hozir = int(time.time())
lt = time.localtime(hozir)
bugun = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))


def payt(kun_i):
    """kun_i (0 = bugun, manfiy = o'tmish) ichida, soat taqsimotiga ko'ra tasodifiy vaqt (kelajak emas)."""
    for _ in range(20):
        s = random.choices(range(24), SOAT)[0]
        t = bugun + kun_i * 86400 + s * 3600 + random.randrange(3600)
        if t < hozir - 60:
            return t
    return hozir - random.randrange(600, 6000)


b = Baza(yol)
t0 = time.time()
odam, hodisa = [], []            # hodisa: (vaqt, peer, out, matn, tur, info, tugma)
uid = 5000000000


def yangi_odam(ism=None, fam=None, user=None):
    global uid
    uid += 37
    i = len(odam)
    o = {"id": uid, "access_hash": random.getrandbits(62),
         "first_name": ism or (random.choice(ISM) if i % 53 else random.choice(YOMON)),
         "last_name": fam if ism else random.choice(FAM),
         "username": user or (("user_%d" % i) if i % 3 else None), "phone": None,
         "lang": random.choices(["uz", "ru", "en", "tr", None], [50, 25, 8, 2, 15])[0],
         "is_bot": 0, "deleted": int(i % 211 == 7 and not ism), "premium": int(i % 17 == 0), "photo_id": None}
    if o["deleted"]:
        o["first_name"] = o["last_name"] = o["username"] = None
    odam.append(o)
    return o["id"]


def yozishma(peer, kun_i, soni):
    """kun_i dan boshlab soni ta savol-javob."""
    k = kun_i
    for n in range(soni):
        t = payt(k)
        matn = random.choice(YOMON) if random.random() < 0.004 else random.choice(MATN)
        hodisa.append((t, peer, 0, matn, None, None, None))
        hodisa.append((t + random.randint(2, 30), peer, 1, random.choice(JAVOB), None, None,
                       [["Ha", "Yo'q"], ["Menyu"]] if random.random() < 0.05 else None))
        if random.random() < 0.4:            # bot ba'zan ikkita xabar bilan javob beradi
            hodisa.append((t + random.randint(31, 60), peer, 1, random.choice(JAVOB), None, None, None))
        if random.random() < 0.55:
            k += random.choice([0, 0, 1, 1, 2, 5, 9])
            if k > 0:                        # keyingisi kelajakka to'g'ri keladi — suhbat shu yerda tugaydi
                break


# oddiy odamlar: kun sayin ko'payib boradi, haftalik to'lqin bilan
for kun_i in range(-KUN + 1, 1):
    i = kun_i + KUN - 1
    soni = int(2 + 9 * (i / KUN) ** 1.6 + 2.5 * (1 + (i % 7 in (4, 5))) * random.random())
    for _ in range(soni):
        p = yangi_odam()
        yozishma(p, kun_i, max(1, int(random.paretovariate(1.3))) if random.random() < 0.85 else random.randint(8, 30))

# rasm va videoli suhbat (ko'rgich sinovi uchun)
rasm = yangi_odam("Rasmlar", "Sinov", "rasmlar_sinov")
MED = [("photo", {"w": 1280, "h": 960}, "Mahsulot rasmi — old tomoni"), ("photo", {"w": 720, "h": 1280}, None),
       ("video", {"dur": 2, "size": 48000, "mime": "video/mp4", "thumb": 1, "w": 640, "h": 360}, "Qisqa video sharh"),
       ("photo", {"w": 1920, "h": 800}, "Keng rasm"), ("gif", {"dur": 2, "size": 48000, "mime": "video/mp4", "thumb": 1}, None),
       ("photo", {"w": 400, "h": 400}, None), ("round", {"dur": 2, "size": 48000, "mime": "video/mp4", "thumb": 1}, None),
       ("photo", {"w": 1280, "h": 960}, "Oxirgi rasm: <b>qalin emas</b>")]
for n, (tur, info, izoh) in enumerate(MED * 2):
    t = hozir - 86400 * 2 + n * 1700
    hodisa.append((t, rasm, n % 4 == 3, izoh, tur, info, None))
    if n % 3 == 0:
        hodisa.append((t + 20, rasm, 1, "Rahmat, qabul qildik.", None, None, None))

# uzun suhbat (qidiruvdan o'tish sinovi uchun)
uzun = yangi_odam("Uzun", "Suhbat", "uzun_suhbat")
for n in range(450):
    t = hozir - 60 * 86400 + n * 11000 + random.randrange(4000)
    matn = "Uzun suhbat savoli %d" % n
    if n == 60:
        matn = "Zarafshon bo\u02bbyida g'aroyib O'ZBEKISTON manzarasi"
    if n == 200:
        matn = "Bu yerda yagona qidiruvnishon so'zi bor"
    hodisa.append((t, uzun, 0, matn, None, None, None))
    hodisa.append((t + 15, uzun, 1, "Uzun suhbat javobi %d" % n, None, None, None))

b.user_yoz(odam)
b.guruh_yoz([{"id": 4000001, "title": "Sotuv bo'limi", "members": 12}])
hodisa.append((hozir - 5000, -4000001, 0, "Guruhdagi xabar", None, None, None))
hodisa.sort(key=lambda h: h[0])
qator, mid = [], 100
for n, (t, peer, out, matn, tur, info, tugma) in enumerate(hodisa):
    mid += 1 if n % 40 else 2
    qator.append({"id": mid, "peer": peer, "from_id": (odam[0]["id"] if peer < 0 and not out else None), "out": int(out),
                  "date": t, "text": matn, "kind": tur, "info": info, "reply_to": None, "fwd": None,
                  "edited": (t + 60 if n % 97 == 0 else None), "buttons": tugma})
    if len(qator) >= 5000:
        b.xabar_yoz(qator)
        qator = []
b.xabar_yoz(qator)

# botning o'z ro'yxatidan qo'shilgan odamlar (yozishmasi o'qilmagan)
azo = []
for i in range(300):
    k = random.randint(-KUN + 1, 0)
    q = payt(k)
    azo.append({"id": 7000000000 + i * 13, "ism": random.choice(ISM) + " " + (random.choice(FAM) or ""),
                "username": ("azo_%d" % i) if i % 2 else None, "qoshilgan": q,
                "faol": min(hozir - 60, q + random.randint(0, 20) * 86400)})
b.azolar_yoz(azo)
b.meta_yoz(men='{"id": %d, "ism": "Sinov do\'koni boti", "username": "sinov_dokon_bot"}' % BOT,
           yuqori=mid, ish="[]", boshlangan=1)
b.c.commit()
b.yop()
c = sqlite3.connect(yol)
print("tayyor: %.1f s, fayl %.1f MB, odam %d, xabar %d, rasmli suhbat %d, uzun suhbat %d" % (
    time.time() - t0, os.path.getsize(yol) / 1048576, c.execute("select count(*) from dialogs where peer>0").fetchone()[0],
    c.execute("select count(*) from messages").fetchone()[0], rasm, uzun))
