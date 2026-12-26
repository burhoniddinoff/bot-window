# -*- coding: utf-8 -*-
"""Statistika sahifasining chekka holatlari uchun qo'shimcha sun'iy botlar (haqiqiy Telegram'ga tegmaydi):
  1000000002 — «eski bot»: odamlar 3,5 yil davomida qo'shilgan (botning o'z ro'yxatidan), xabarlar faqat oxirgi 5 kunda
  1000000003 — «yangi bot»: 3 kishi, xabarlar faqat bugun
  1000000004 — «bo'sh bot»: hech narsa yo'q
Ishlatish: python sinov_baza3.py <papka>"""
import os
_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
import random
import sys
import time

sys.path.insert(0, _LOYIHA)
from baza import Baza  # noqa: E402

papka = sys.argv[1]
os.makedirs(papka, exist_ok=True)
random.seed(5)
hozir = int(time.time())
ISM = ["Aziz", "Dilnoza", "Jasur", "Malika", "Sardor", "Nigora", "Bekzod", "Zarina", "Otabek", "Gulnora"]


def och(bot, ism, username):
    yol = os.path.join(papka, "%d.db" % bot)
    for f in (yol, yol + "-wal", yol + "-shm"):
        if os.path.exists(f):
            os.remove(f)
    open(os.path.join(papka, "%d.session" % bot), "ab").close()
    b = Baza(yol)
    b.meta_yoz(men='{"id": %d, "ism": "%s", "username": "%s"}' % (bot, ism, username), yuqori=0, ish="[]", boshlangan=1)
    return b


def odam(uid, i):
    return {"id": uid, "access_hash": random.getrandbits(62), "first_name": random.choice(ISM), "last_name": None,
            "username": "u%d" % i, "phone": None, "lang": random.choice(["uz", "ru", None]), "is_bot": 0, "deleted": 0,
            "premium": 0, "photo_id": None}


def xabar(mid, peer, out, t, matn):
    return {"id": mid, "peer": peer, "from_id": None, "out": out, "date": t, "text": matn, "kind": None, "info": None,
            "reply_to": None, "fwd": None, "edited": None, "buttons": None}


# 1) eski bot
b = och(1000000002, "Eski kino boti", "eski_kino_bot")
azo = []
for i in range(2400):
    kun = int(1300 * (1 - random.random() ** 1.7))          # so'nggi paytda ko'proq
    q = hozir - kun * 86400 - random.randrange(80000)
    azo.append({"id": 6000000000 + i * 7, "ism": random.choice(ISM), "username": ("a%d" % i) if i % 2 else None,
                "qoshilgan": q, "faol": min(hozir - 100, q + random.randrange(0, 40) * 86400)})
b.azolar_yoz(azo)
uu, qq, mid = [], [], 10
for i in range(60):
    uid = 6000000000 + i * 7
    uu.append(odam(uid, i))
    for n in range(random.randint(1, 9)):
        t = hozir - random.randrange(100, 5 * 86400)
        mid += 1
        qq.append(xabar(mid, uid, 0, t, "Kino kodi %d" % random.randrange(1000)))
        mid += 1
        qq.append(xabar(mid, uid, 1, t + 3, "Mana kino"))
qq.sort(key=lambda x: x["date"])
for n, x in enumerate(qq):
    x["id"] = 10 + n
b.user_yoz(uu)
b.xabar_yoz(qq)
b.meta_yoz(yuqori=10 + len(qq))
b.c.commit()
b.yop()

# 2) yangi bot: faqat bugun
b = och(1000000003, "Yangi bot", "yangi_sinov_bot")
lt = time.localtime(hozir)
bugun = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1)))
uu, qq = [], []
for i in range(3):
    uid = 6500000000 + i
    uu.append(odam(uid, i))
    for n in range(2 + i):
        t = bugun + random.randrange(60, max(120, hozir - bugun - 60))
        qq.append(xabar(0, uid, 0, t, "Salom %d" % n))
        qq.append(xabar(0, uid, 1, t + 2, "Va alaykum"))
qq.sort(key=lambda x: x["date"])
for n, x in enumerate(qq):
    x["id"] = 5 + n
b.user_yoz(uu)
b.xabar_yoz(qq)
b.meta_yoz(yuqori=5 + len(qq))
b.c.commit()
b.yop()

# 3) bo'sh bot
b = och(1000000004, "Bo'sh bot", "bosh_sinov_bot")
b.c.commit()
b.yop()
print("tayyor: 3 ta qo'shimcha bot")
