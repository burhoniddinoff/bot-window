# -*- coding: utf-8 -*-
"""Tarix fayli (tarix.py): botning yozishmasini bitta faylga saqlash va boshqa kompyuterda ochish — saqlash, tekshirish, qo'shish,
o'qilmagan oraliqlarni birlashtirish, ochilgandan keyin faqat yangi hodisalarni olish, buzilgan fayllar, API va sahifa.
SOXTA Telegram bilan: tarmoqqa chiqmaydi.
Ishlatish: python tarix_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism fayl|davom|sahifa]"""
import asyncio
import base64
import datetime
import json
import os
import random
import shutil
import sys
import time
import zipfile

import aiohttp
from aiohttp import web
from telethon import types

import belgi_sinov as S
import fayl_sinov as F  # noqa: F401  (sahifa yordamchilari)
import tahrir_sinov as H
import tarix as TX
import tugma_sinov as T
import yuklash as Y
from belgi_sinov import P, belgi

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("fayl", "davom", "sahifa")
_N = QISMLAR.index(S.QISM) if S.QISM in QISMLAR else 0
S.PORT, S.CDP = 9111 + _N, 9491 + _N
ASOS = "http://127.0.0.1:%d" % S.PORT
KORSATILDI = []
Y.papkada = KORSATILDI.append
UTC = datetime.timezone.utc
JADVALLAR = {"messages": "id", "users": "id", "groups": "id", "dialogs": "peer"}


def joy(nom):
    p = os.path.join(S.PAPKA, nom)
    os.makedirs(p, exist_ok=True)
    return p


def bot(papka, bid=BOT, username="sinov_bot"):
    b = tg.Bot(papka, bid, (1, "x"))
    b._baza_och()
    if username:
        b.men = {"id": bid, "ism": "Sinov boti", "username": username}
        b.baza.meta_yoz(men=json.dumps(b.men))
    return b


def yop(b):
    b.oq.close()
    b.baza.yop()


def boy(b):
    """Hamma turdagi ma'lumoti bor bot: xabarlar, guruh, tahrir, o'chirilgan, bezak, tugma, uzatilgan, belgi, jild, izoh, tayyor javob."""
    oxiri = S.tarix(b.baza)
    b.baza.oqil_asos_qoy(oxiri)
    q = [S.xb(oxiri + 1, 1, "Bezakli 😀 matn", ent=[["b", 0, 8], ["h", 9, 2, "https://example.com"]], buttons=[["Tugma"]]),
         S.xb(oxiri + 2, 2, None, kind="photo", info={"w": 100, "h": 80}), S.xb(oxiri + 3, 3, "Uzatilgan", fwd={"nom": "Kanal"}, edited=S.HOZIR - 5),
         S.xb(oxiri + 4, 4, "o'chadigan"), S.xb(oxiri + 5, 5, "javob", reply_to=oxiri + 1), S.xb(oxiri + 6, 6, "qator\nva \"qo'shtirnoq\" \\ belgi")]
    b.baza.xabar_yoz(q)
    b.baza.ochirilgan([oxiri + 4])
    b.baza.guruh_yoz([{"id": 77, "title": "Sinov guruhi", "members": 12, "updated": 5}])
    b.baza.xabar_yoz([dict(S.xb(oxiri + 7, 1, "guruhdagi xabar"), peer=-77)])
    b.baza.user_yoz([S.odam(1, photo_id=555)])
    b.baza.c.execute("UPDATE users SET bio='Do''kon egasi', toliq='{\"tugilgan\":[5,6,1990]}', toliq_t=100, toxtatgan=? WHERE id=?", (S.HOZIR, P[1]))
    b.baza.belgila([P[2]], "qada")
    b.baza.belgila([P[3]], "arxiv")
    b.baza.izoh_yoz(P[4], "Qarzi bor")
    j = b.baza.jild_yoz("Mijozlar")
    b.baza.jild_azo(j, [P[1], P[2]], True)
    b.baza.c.commit()
    b.yuqori, b.ish, b.chegara, b.pauza, b.pts = oxiri + 7, [[80000, 90000]], 85000, False, 4000
    b.langar = [[4000, oxiri + 7], [10, 5]]
    b.baza.meta_yoz(boshlangan=1, yuqori=b.yuqori, ish=json.dumps(b.ish), chegara=b.chegara, pauza=0, pts=b.pts, langar=json.dumps(b.langar))
    b.baza.c.commit()
    return oxiri


def nusxa(b, tashla=()):
    r = {}
    for j, k in JADVALLAR.items():
        u = [x[1] for x in b.baza.c.execute("PRAGMA table_info(%s)" % j) if x[1] not in tashla]
        r[j] = [tuple(x) for x in b.baza.c.execute("SELECT %s FROM %s ORDER BY %s" % (",".join(u), j, k))]
    return r


def saqla(b, yol, **k):
    return TX.saqla(yol, [(b.id, b.db_yol, b.men, b.papka)], "2.9.0", **k)


async def fayl_sinovi():
    a = bot(joy("a"))
    oxiri = boy(a)
    os.makedirs(os.path.join(a.papka, "rasm", str(BOT)))
    os.makedirs(os.path.join(a.papka, "fayl", str(BOT)))
    for p, n, d in (("rasm", "%d_555.jpg" % P[1], b"\xff\xd8rasm"), ("rasm", "begona.txt", b"x"), ("fayl", "%d.jpg" % (oxiri + 2), b"\xff\xd8katta"), ("fayl", "%d.jpg.qism" % oxiri, b"yarim")):
        with open(os.path.join(a.papka, p, str(BOT), n), "wb") as f:
            f.write(d)
    with open(os.path.join(a.papka, "%d.session" % BOT), "wb") as f:
        f.write(b"MAXFIY KALIT")
    for j in ("users", "groups"):                   # vaqtlari ochilgan payt bilan tasodifan teng chiqmasin
        a.baza.c.execute("UPDATE %s SET updated=1700000000+abs(id)%%1000" % j)
    a.baza.c.commit()
    hol = {}
    yol = os.path.join(S.PAPKA, "t.bottarix")
    hajm = saqla(a, yol, hol=hol)
    with zipfile.ZipFile(yol) as z:
        nomlar, hammasi = z.namelist(), b"".join(z.read(n) for n in z.namelist())
    k = TX.korish(yol)
    belgi("fayl saqlanadi: ichida nima borligi ko'rinadi, kirish sessiyasi va vaqtinchalik fayl yo'q", hajm == os.path.getsize(yol) and hol["foiz"] == 99 and b"MAXFIY" not in hammasi and not [n for n in nomlar if "session" in n or "begona" in n or "qism" in n or "/fayl/" in n]
          and k["botlar"][0]["xabar"] == a.baza.c.execute("SELECT COUNT(*) FROM messages").fetchone()[0] and k["botlar"][0]["username"] == "sinov_bot" and k["botlar"][0]["rasm"] == 1 and os.listdir(S.PAPKA).count("t.bottarix") == 1
          and not [f for f in os.listdir(S.PAPKA) if f.endswith("yozilmoqda")], "%d bayt" % hajm)
    belgi("fayl nomi tushunarli", TX.fayl_nomi([(BOT, "", a.men, "")]).startswith("sinov_bot tarixi ") and TX.fayl_nomi([(1, "", None, ""), (2, "", None, "")]).startswith("2 ta bot tarixi "))

    # bo'sh kompyuterda ochish
    TX.tekshir(yol, {BOT}, {})
    b = bot(joy("b"), username=None)
    h = await TX.och(b, yol, {})
    na, nb = nusxa(a, ("q",)), nusxa(b, ("q",))
    farq = [j for j in na if na[j] != nb[j]]
    belgi("bo'sh kompyuterda ochilgan tarix asl bazaning o'zi (xabar, odam, guruh, suhbat — hamma ustuni)", farq == [] and h["xabar"] == len(na["messages"]) and h["odam"] == len(na["users"]), "%s %s" % (farq, h))
    if farq:
        for x, y in zip(na[farq[0]], nb[farq[0]]):
            if x != y:
                print("   ", x, "\n   ", y)
                break
    ra, rb = [[(x["peer"], x["oq"], x["qadalgan"], x["arxiv"], x["izoh"], len(x["jildlar"])) for x in B.suhbatlar(q.oq, tur=t, limit=100)["qatorlar"]] for q in (a, b) for t in ("hammasi",)]
    belgi("belgilar, jildlar, izohlar, o'qilmaganlar soni bir xil ko'rinadi", ra == rb and B.sanoq(a.oq)["arxiv"] == B.sanoq(b.oq)["arxiv"] == 1 and [x["nom"] for x in B.sanoq(b.oq)["jildlar"]] == ["Mijozlar"])
    belgi("qidiruv ham ishlaydi", B.qidir(b.oq, "zarafshon")["jami"] == 3 == B.qidir(a.oq, "zarafshon")["jami"] and B.suhbatlar(b.oq, q="dilnoza")["jami"] == 1)
    belgi("o'qilgan joy, chegara va oxirgi hodisa ham ko'chadi", (b.yuqori, b.ish, b.chegara, b.pts, b.langar) == (a.yuqori, a.ish, a.chegara, a.pts, a.langar) and b.men["username"] == "sinov_bot"
          and b.baza.meta("langar") == json.dumps(a.langar) and b.baza.meta("boshlangan") == "1", "%s" % ((b.yuqori, b.ish, b.chegara, b.pts, b.langar),))
    belgi("profil rasmi ko'chadi (sessiya — yo'q)", os.listdir(os.path.join(b.papka, "rasm", str(BOT))) == ["%d_555.jpg" % P[1]] and h["rasm"] == 1 and not [f for f in os.listdir(b.papka) if f.endswith(".session")])
    yf = os.path.join(S.PAPKA, "f.bottarix")
    saqla(a, yf, rasm=False, fayl=True)
    h = await TX.och(b, yf, {})
    nc = nusxa(b, ("q",))
    for t in nc:
        for x, y in zip(nb[t], nc[t]):
            if x != y:
                print("   ", t, x, "\n   ", y)
                break
    belgi("ikkinchi marta ochilsa hech narsa takrorlanmaydi; ochilgan fayllar tanlansa ular ham ko'chadi", (h["xabar"], h["odam"], h["yangilandi"], h["fayl"]) == (0, 0, 0, 1) and nusxa(b, ("q",)) == nb
          and os.listdir(os.path.join(b.papka, "fayl", str(BOT))) == ["%d.jpg" % (oxiri + 2)], "%s" % h)

    # ikki tomonda ham o'zgargan
    b.baza.xabar_yoz([S.xb(oxiri + 20, 7, "faqat B da")])
    b.baza.izoh_yoz(P[4], "B dagi izoh")
    b.baza.belgila([P[8]], "qada")
    b.baza.oqildi([P[5]])
    b.baza.xabar_yoz([dict(S.xb(oxiri + 3, 3, "B da eskirog'i"), edited=S.HOZIR - 50)])
    b.baza.c.commit()
    a.baza.xabar_yoz([S.xb(oxiri + 30, 8, "faqat A da"), dict(S.xb(oxiri + 1, 1, "A da tahrirlangan"), edited=S.HOZIR)])
    a.baza.ochirilgan([oxiri + 5])
    a.baza.c.commit()
    saqla(a, yol)
    h = await TX.och(b, yol, {})
    x = {r[0]: (r[1], r[2]) for r in b.oq.execute("SELECT id, text, deleted FROM messages WHERE id>?", (oxiri,))}
    belgi("ikki tomondagi xabarlar qo'shiladi: yangiroq tahriri qoladi, o'chirilgani belgilanadi, o'ziniki yo'qolmaydi", x[oxiri + 20] == ("faqat B da", 0) and x[oxiri + 30] == ("faqat A da", 0)
          and x[oxiri + 1][0] == "A da tahrirlangan" and x[oxiri + 3][0] == "Uzatilgan" and x[oxiri + 5][1] == 1 and h["xabar"] == 1, "%s" % h)
    s4 = B.suhbat(b.oq, P[4])
    belgi("ilovadagi izoh va belgilar ustidan yozilmaydi", s4["izoh"].startswith("B dagi izoh") and B.suhbat(b.oq, P[8])["qadalgan"] and B.suhbat(b.oq, P[2])["qadalgan"] and B.suhbat(b.oq, P[5])["oq"] == 0)
    belgi("tahrirlangan matn qidiruvda ham yangilanadi", B.qidir(b.oq, "tahrirlangan")["jami"] == 1 and B.qidir(b.oq, "bezakli")["jami"] == 0)
    n = {r[0]: r[1] for r in b.oq.execute("SELECT peer, n FROM dialogs")}
    n2 = {r[0]: r[1] for r in b.oq.execute("SELECT peer, COUNT(*) FROM messages WHERE kind IS NOT 'service' GROUP BY peer")}
    belgi("suhbatlardagi xabar soni qayta sanalganda ham bir xil", {k: v for k, v in n.items() if v} == n2)

    # oraliqlar: tasodifiy to'plamlarda to'g'riligi
    r, yomon = random.Random(3), 0
    for _ in range(3000):
        def tasodif():
            t = r.randint(0, 40)
            bor = {i for i in range(1, t + 1) if r.random() < 0.6}
            ish, k = [], None
            for i in range(t, 0, -1):
                if i in bor:
                    k = None
                elif k is None:
                    k = [i, i]
                    ish.append(k)
                else:
                    k[0] = i
            return t, bor, ish
        (t1, b1, i1), (t2, b2, i2) = tasodif(), tasodif()
        ish, tepa = TX.oraliq_qosh(i1, t1, i2, t2)
        yoq = {i for x, y in ish for i in range(x, y + 1)}
        yomon += not (tepa == max(t1, t2) and yoq == set(range(1, tepa + 1)) - (b1 | b2) and ish == sorted(ish, reverse=True))
    belgi("o'qilmagan oraliqlar to'g'ri birlashadi (3000 ta tasodifiy hol)", yomon == 0, "%d ta xato" % yomon)

    # buzilgan va begona fayllar
    with open(yol, "rb") as f:
        asl = f.read()

    def buz(nom, data=None, tuzat=None):
        y = os.path.join(S.PAPKA, nom)
        if data is not None:
            with open(y, "wb") as f:
                f.write(data)
        else:
            with zipfile.ZipFile(yol) as z, zipfile.ZipFile(y, "w", zipfile.ZIP_DEFLATED) as z2:
                for i in z.namelist():
                    d = tuzat(i, z.read(i))
                    if d is not None:
                        z2.writestr(i, d)
        try:
            k = TX.korish(y)
            TX.tekshir(y, {x["id"] for x in k["botlar"]}, {})
        except B.Xato as e:
            return str(e)
        return None
    T = lambda f: lambda i, d: json.dumps(f(json.loads(d))).encode() if i == "tarif.json" else d  # noqa: E731
    X = lambda f: lambda i, d: f(d) if i.endswith("xabarlar.jsonl") else d  # noqa: E731
    bz = bytearray(asl)
    for k in range(len(bz) // 3, len(bz) // 3 + 40):
        bz[k] ^= 0x5A
    j = [buz("x1", b"oddiy matn"), buz("x2", asl[:len(asl) // 2]), buz("x3", bytes(bz)), buz("x4", tuzat=T(lambda d: dict(d, tur="boshqa"))), buz("x5", tuzat=T(lambda d: dict(d, versiya=9))),
         buz("x6", tuzat=T(lambda d: dict(d, botlar=[dict(d["botlar"][0], id="../x")]))), buz("x7", tuzat=X(lambda d: d + b"[1,2,3]\n")), buz("x8", tuzat=X(lambda d: d[:-5])),
         buz("x9", tuzat=X(lambda d: d.replace(b"[", b"{", 1))), buz("x10", tuzat=lambda i, d: None if i.endswith("holat.json") else d), buz("x11", tuzat=T(lambda d: dict(d, botlar=[]))),
         buz("x12", tuzat=X(lambda d: b"[" * 200000 + b"\n" + d)), buz("x13", tuzat=lambda i, d: b"{}" if i == "tarif.json" else d), buz("x14", tuzat=X(lambda d: d.replace(b"[9", b"[-9", 1))),
         buz("x16", tuzat=X(lambda d: d.replace(b'"Assalomu', b'"\\ud83dAssalomu', 1)))]
    belgi("begona, chala, buzilgan va yangiroq versiyadagi fayllar rad etiladi — sababi tushunarli", all(j) and "yangiroq" in j[4] and "to'liq ko'chirilmagan" in j[1], "%s" % [x[:30] if x else x for x in j])
    y = os.path.join(S.PAPKA, "x15")
    with zipfile.ZipFile(yol) as z, zipfile.ZipFile(y, "w") as z2:
        for i in z.namelist():
            z2.writestr(i, z.read(i))
        z2.writestr("%d/rasm/..\\..\\yomon.jpg" % BOT, b"x")
        z2.writestr("%d/rasm/../../../yomon2.jpg" % BOT, b"x")
        z2.writestr("%d/fayl/9.exe.lnk" % BOT, b"x")
    c = bot(joy("c"), username=None)
    await TX.och(c, y, {})
    hammasi = [f for _, _, fs in os.walk(S.PAPKA) for f in fs]
    belgi("fayl ichidagi zararli yo'llar chiqarilmaydi", not [f for f in hammasi if "yomon" in f or f.endswith(".lnk")])

    # bekor qilish
    hol = {"bekor": True}
    try:
        saqla(a, os.path.join(S.PAPKA, "bekor.bottarix"), hol=hol)
        x = "saqlandi"
    except TX.Bekor:
        x = "bekor"
    belgi("saqlash bekor qilinsa chala fayl qolmaydi", x == "bekor" and not [f for f in os.listdir(S.PAPKA) if f.startswith("bekor")])
    asl = TX.shutil.disk_usage
    TX.shutil.disk_usage = lambda p: type("D", (), {"free": 100 << 20})()
    x = S.xato_matni(TX.joy_tekshir, S.PAPKA, 5 << 20)
    TX.shutil.disk_usage = asl
    belgi("diskda joy yetmasa oldindan aytiladi", "joy yetmaydi" in (x or ""), "%s" % x)

    # tezligi
    d = bot(joy("d"), 1000000002, "katta_bot")
    d.baza.user_yoz([dict(S.odam(1), id=7000000000 + i, username=None) for i in range(4000)])
    for k in range(0, 60000, 5000):
        d.baza.xabar_yoz([dict(S.xb(200000 + i, 1, "Narxi qancha turadi, %d-raqamli buyurtma tayyor bo'ldimi?" % i), peer=7000000000 + i % 4000, from_id=7000000000 + i % 4000) for i in range(k, k + 5000)])
        d.baza.c.commit()
    t = time.monotonic()
    hajm = saqla(d, yol)
    t1 = time.monotonic() - t
    e = bot(joy("e"), 1000000002, None)
    uzun, stop = [0.0, 0.0], [False]                 # [soat bo'yicha, protsessor vaqti bo'yicha]: disk band bo'lsa faqat birinchisi uzayadi

    async def kuzat():
        o, p = time.monotonic(), time.thread_time()
        while not stop[0]:
            await asyncio.sleep(0.01)
            uzun[0], o = max(uzun[0], time.monotonic() - o), time.monotonic()
            uzun[1], p = max(uzun[1], time.thread_time() - p), time.thread_time()
    v = asyncio.ensure_future(kuzat())
    t = time.monotonic()
    await asyncio.to_thread(TX.tekshir, yol, {1000000002}, {})
    await TX.och(e, yol, {})
    t2 = time.monotonic() - t
    stop[0] = True
    await v
    belgi("60 000 xabarli bot tez saqlanadi va ochiladi, bu payt ilova qotmaydi", t1 < 20 and t2 < 40 and uzun[0] < 1.5 and uzun[1] < 0.3 and e.baza.c.yol == e.db_yol and e.oq.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 60000,
          "saqlash %.1f s (%.1f MB), ochish %.1f s, eng uzun to'xtash %.2f s, protsessorda %.2f s" % (t1, hajm / 1048576, t2, uzun[0], uzun[1]))
    for q in (a, b, c, d, e):
        yop(q)


# ================================================================ boshqa kompyuterda davom ettirish (hodisalar jurnalli soxta server bilan)
async def davom_sinovi():
    import farq_sinov as Q

    async def ula(b, s):
        b.client = s
        await Q.yurgiz(b)

    async def tugat(b):
        return await kutil(lambda: b.skan()["hol"] in ("tugadi", "chegara") and not b.skan()["qoldi"], 25)

    async def kutil(f, sek):
        t = time.monotonic()
        while time.monotonic() - t < sek:
            if f():
                return True
            await asyncio.sleep(0.02)
        return False

    async def yopil(b):
        await Q.toxtat(b)
    tg.CHUQURLIK, tg.YANA = 20000, 100000                    # soxta_sinov.py kichraytirgan edi
    s = Q.Server(4)
    s.yoz(3000)
    a = bot(joy("da"))
    a.belgi_yoq = True
    await ula(a, s)
    ok1 = await tugat(a)
    n1 = a.oq.execute("SELECT COUNT(*) FROM messages WHERE deleted=0").fetchone()[0]
    yol = os.path.join(S.PAPKA, "davom.bottarix")
    saqla(a, yol)
    belgi("birinchi kompyuterda hamma xabar o'qildi", ok1 and n1 == len(s.x), "%d ta" % n1)
    # fayl olib ketilayotganda botda hayot davom etadi: yangi, tahrir, o'chirish
    s.yoz(700)
    for i in (5, 100, 1500):
        s.ochir(i)
    qolgan = [i for i in sorted(s.x) if i < 2500][:3]
    for i in qolgan:
        s.tahrir(i, "keyin tahrirlandi")
    b = bot(joy("db"), username=None)
    await TX.och(b, yol, {})
    s.farqlar, s.olish = [], []
    await ula(b, s)
    ok = await tugat(b)
    await kutil(lambda: not b._voqea, 10)
    bor = {r[0]: r[1] for r in b.oq.execute("SELECT id, text FROM messages WHERE deleted=0")}
    belgi("ikkinchi kompyuterda tarix fayldan ochiladi, Telegram'dan faqat keyingi hodisalar olinadi", ok and set(bor) == set(s.x) and len(s.farqlar) < 40, "%d xabar, %d ta so'rov (hammasi %d hodisa)" % (len(bor), len(s.farqlar), s.pts))
    belgi("fayl saqlangandan keyingi tahrir va o'chirishlar ham ko'rinadi", all(bor.get(i) == "keyin tahrirlandi" for i in qolgan) and not {5, 100, 1500} & set(bor) and bor == {i: v[0] for i, v in s.x.items()}, "%s" % qolgan)
    await yopil(b)

    # ulangan botga boshqa kompyuterdagi tarixni qo'shish: bu yerda eskisi o'qilmagan edi
    c = bot(joy("dc"))
    asl = tg.CHUQURLIK
    tg.CHUQURLIK = 300
    await ula(c, s)
    await kutil(lambda: c.skan()["hol"] == "chegara", 10)
    tg.CHUQURLIK = asl
    e1 = c.skan()["eski"]
    s.farqlar, s.olish = [], []
    h = await TX.och(c, yol, {})
    await kutil(lambda: not c.skan()["qoldi"] and not c._voqea, 15)
    bor = {r[0]: r[1] for r in c.oq.execute("SELECT id, text FROM messages WHERE deleted=0")}
    sk = c.skan()
    belgi("ishlab turgan botga ham qo'shiladi: eski qismi fayldan, o'qilmagan joy qolmaydi", e1 > 2000 and h["xabar"] > 2000 and sk["eski"] < 60 and len(set(s.x) - set(bor)) <= sk["eski"] + sk["qoldi"], "%s, %d ta so'rov" % (sk, len(s.farqlar) + len(s.olish)))
    await yopil(c)
    await yopil(a)


# ================================================================ API
async def api_sinovi():
    papka = joy("api")
    il = I.Ilova(papka, True)
    il.yuk_papka = os.path.join(S.PAPKA, "Yuklanmalar", "Bot oynasi")
    a = bot(papka)
    a.yuk_papka = il.yuk_papka
    boy(a)
    a.client, a.holat = H.Telegram(), "tayyor"
    il.botlar = {BOT: a}
    il.hostlar = {"127.0.0.1:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None, data=None):
            async with (h.post(ASOS + yol, data=data) if data is not None else h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as q:
                t = await q.read()
                return q.status, (json.loads(t) if t[:1] == b"{" else t)

        async def tugasin():
            for _ in range(500):
                d = (await J("/api/tarix?hol=1"))[1]["ish"]
                if d is None or d["hol"] != "ketyapti":
                    return d
                await asyncio.sleep(0.02)
        s1, d1 = await J("/api/tarix")
        s2, d2 = await J("/api/tarix", {"amal": "saqla", "botlar": [BOT]})
        s3, _ = await J("/api/tarix", {"amal": "saqla", "botlar": [BOT]})
        t = await tugasin()
        await J("/api/tarix", {"amal": "papka"})
        belgi("API: saqlash fonda ketadi, fayl «Yuklanmalar» ga tushadi va papkada ko'rsatiladi", s1 == s2 == 200 and s3 == 400 and d1["botlar"][0]["xabar"] > 100 and t["hol"] == "tayyor" and os.path.dirname(t["yol"]) == il.yuk_papka
              and os.path.getsize(t["yol"]) == t["hajm"] and KORSATILDI == [t["yol"]], "%s" % t)
        with open(t["yol"], "rb") as f:
            data = f.read()
        s1, d1 = await J("/api/tarix_yukla?hajm=%d" % len(data), data=data)
        belgi("API: tanlangan fayl qabul qilinadi va ichi ko'rsatiladi, hali hech narsa qo'shilmaydi", s1 == 200 and d1["botlar"][0]["id"] == BOT and d1["botlar"][0]["bor"] == d1["botlar"][0]["xabar"] and len(os.listdir(il._vaqtincha())) == 1, "%s" % d1)
        s2, _ = await J("/api/tarix", {"amal": "och", "kalit": d1["kalit"], "botlar": [BOT]})
        t = await tugasin()
        belgi("API: ochish tugagach natijasi beriladi, vaqtinchalik fayl o'chadi", s2 == 200 and t["hol"] == "tayyor" and t["natija"][0]["xabar"] == 0 and os.listdir(il._vaqtincha()) == [] and il.tarix_fayl == {}, "%s" % t)
        kod = [(await J("/api/tarix", y))[0] for y in ({"amal": "saqla"}, {"amal": "saqla", "botlar": []}, {"amal": "saqla", "botlar": ["x"]}, {"amal": "och", "kalit": "yoq", "botlar": [BOT]}, {"amal": "yoq"})]
        kod += [(await J("/api/tarix_yukla?hajm=5", data=b"abcde"))[0], (await J("/api/tarix_yukla?hajm=9", data=b"abcde"))[0], (await J("/api/tarix_yukla?hajm=0", data=b"x"))[0]]
        belgi("API: noto'g'ri so'rov va begona fayl rad etiladi, qoldiq fayl qolmaydi", kod == [400] * len(kod) and os.listdir(il._vaqtincha()) == [], "%s" % kod)

        # Windows'da bosilgan fayl: ilova oynasi uning yo'lini beradi
        jy = joy("bosilgan")
        asl = os.path.join(jy, "Sinov «boti» tarixi (1).BOTTARIX")
        with open(asl, "wb") as f:
            f.write(data)
        oldin = (os.path.getsize(asl), os.stat(asl).st_mtime_ns)
        s1, d1 = await J("/api/tarix", {"amal": "yol", "yol": asl})
        n1 = len(os.listdir(il._vaqtincha()))
        s2, _ = await J("/api/tarix", {"amal": "och", "kalit": d1["kalit"], "botlar": [BOT]})
        t = await tugasin()
        belgi("API: bosilgan faylning yo'li berilsa nusxasi ochiladi, aslining o'ziga tegilmaydi", s1 == s2 == 200 and d1["botlar"][0]["id"] == BOT and d1["hajm"] == len(data) and n1 == 1 and t["hol"] == "tayyor"
              and t["natija"][0]["xabar"] == 0 and os.listdir(il._vaqtincha()) == [] and (os.path.getsize(asl), os.stat(asl).st_mtime_ns) == oldin and il.tarix_foiz is None, "%s" % t)
        for nom, ich in (("rasm.jpg", b"x"), ("bosh.bottarix", b""), ("chala.bottarix", data[:len(data) // 2])):
            with open(os.path.join(jy, nom), "wb") as f:
                f.write(ich)
        os.makedirs(os.path.join(jy, "papka.bottarix"), exist_ok=True)
        x = [await J("/api/tarix", {"amal": "yol", "yol": os.path.join(jy, n)}) for n in ("rasm.jpg", "yoq.bottarix", "bosh.bottarix", "chala.bottarix", "papka.bottarix")] + [await J("/api/tarix", {"amal": "yol"})]
        belgi("API: bosilgan fayl boshqa turda, yo'q, bo'sh, chala yoki papka bo'lsa sababi aytiladi, qoldiq fayl qolmaydi", [s for s, _ in x] == [400] * 6
              and all(k in d["xato"] for k, (_, d) in zip(("«rasm.jpg» tarix fayli emas", "«yoq.bottarix» topilmadi", "Fayl bo'sh", "to'liq ko'chirilmagan", "«papka.bottarix»", "tarix fayli emas"), x)) and os.listdir(il._vaqtincha()) == []
              and il.tarix_foiz is None, "%s" % [d.get("xato") for _, d in x])

        # yangi kompyuter: bot yo'q, tokeni ham yo'q
        papka2 = joy("api2")
        il2 = I.Ilova(papka2, True)
        il2.yuk_papka = il.yuk_papka
        il2.hostlar = il.hostlar
        await r.cleanup()
        r = web.AppRunner(I.ilova_qur(il2), access_log=None)
        await r.setup()
        await web.TCPSite(r, "127.0.0.1", S.PORT).start()
        _, d1 = await J("/api/tarix_yukla?hajm=%d" % len(data), data=data)
        await J("/api/tarix", {"amal": "och", "kalit": d1["kalit"], "botlar": [BOT]})
        t = await tugasin()
        _, h1 = await J("/api/holat")
        s3, d3 = await J("/api/suhbatlar?bot=%d" % BOT)
        belgi("yangi kompyuterda token kiritilmasdan ham yozishmalar ochiladi, bot «token kerak» holatida turadi", d1["botlar"][0]["bor"] is None and t["natija"][0]["yangi"] and t["natija"][0]["token"] and h1["botlar"][0]["holat"] == "token"
              and h1["botlar"][0]["men"]["username"] == "sinov_bot" and "token" in h1["botlar"][0]["xato"] and d3["jami"] == len(P) and s3 == 200, "%s" % h1["botlar"])
        await il2.yop()
        il3 = I.Ilova(papka2, True)
        il3.boshla()
        b3 = il3.botlar.get(BOT)
        belgi("ilova qayta ochilsa ham u ro'yxatda qoladi", b3 is not None and b3.holat == "token")
        os.makedirs(il3._vaqtincha(), exist_ok=True)
        open(os.path.join(il3._vaqtincha(), "qolgan.bottarix"), "w").close()
        await b3.chiq(False)
        await il3.yop()
        il4 = I.Ilova(papka2, True)
        il4.boshla()
        belgi("botni olib tashlab, ma'lumoti qoldirilsa — o'zi qaytib paydo bo'lmaydi; vaqtinchalik fayllar tozalanadi", il4.botlar == {} and os.path.exists(os.path.join(papka2, "%d.db" % BOT)) and not os.path.exists(il4._vaqtincha()))
        await il4.yop()
    await r.cleanup()
    await a.toxta()


YORDAM = """
  window.txo = () => { const p = $q('.txp'); return p && {s: p.querySelector('h3').textContent, t: [...p.querySelectorAll('.oynat button')].map(b => b.textContent), b: [...p.querySelectorAll('.txq1')].map(e => [e.querySelector('.txi b').textContent, ...[...e.querySelectorAll('.txi span')].map(x => x.textContent)])}; };
  window.txt = nom => $h('.txp button').find(b => b.textContent === nom);
  window.txk = () => { const k = $q('.txk'); return k && k.innerText.replace(/\\s*\\n\\s*/g, ' | '); };
  window.xm = () => { const e = $q('.xabarcha'); return e && e.innerText.replace(/\\s*\\n\\s*/g, ' | '); };
  window.tashla = f => { const d = new DataTransfer(); d.items.add(f); for (const n of ['dragenter', 'dragover', 'drop']) document.body.dispatchEvent(new DragEvent(n, {dataTransfer: d, bubbles: true, cancelable: true})); };
  window.kir = t => { const e = $q('#token'); e.value = t; $h('.kartochka .tugma.asosiy')[0].click(); };
"""


async def ilova(papka, port, botlar):
    il = I.Ilova(papka, True)
    il.api = (1, "x")
    il.yuk_papka = os.path.join(papka, "Yuklanmalar", "Bot oynasi")
    il.botlar = {b.id: b for b in botlar}
    for b in botlar:
        b.yuk_papka = il.yuk_papka
    il.hostlar = {"127.0.0.1:%d" % port}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", port).start()
    return il, r


async def sahifa_sinovi():
    a, a2 = bot(joy("pa")), bot(joy("pa"), BOT + 1, "ikkinchi_bot")
    a2.men["ism"] = "Ikkinchi bot"
    a2.baza.meta_yoz(men=json.dumps(a2.men))
    boy(a)
    S.tarix(a2.baza)
    a.ish = [[1, 14640]]
    for x in (a, a2):
        x.client, x.holat = H.Telegram(), "tayyor"
    il, r = await ilova(joy("pa"), S.PORT, [a, a2])
    p2 = S.PORT + 6
    il2, r2 = await ilova(joy("pb"), p2, [])
    w = T.Sahifa()
    await w.och()
    await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=YORDAM)
    try:
        n1, n2 = [x.oq.execute("SELECT COUNT(*) FROM messages").fetchone()[0] for x in (a, a2)]
        belgi("sahifa ochildi", await w.bor())
        # --- saqlash oynachasi
        v = await w.js("""$q('[title="Botlar va sozlamalar"]').click(); await kut(50); const m = bandlar()[0]; band('Tarixni faylga saqlash…').click(); await kutil(() => $h('.txq1').length === 2); await kut(30); return [m, txo(), $q('.txp').innerText.includes('Yuklanmalar › Bot oynasi'), document.activeElement.textContent]""")
        await w.rasm("1_saqlash")
        belgi("«⋯» menyusidan saqlash oynachasi: hamma bot belgilangan, xabar va odamlar soni, sanalari", isinstance(v, list) and "Tarix faylini ochish…" in v[0] and v[1]["s"] == "Tarixni faylga saqlash" and v[1]["t"] == ["Bekor qilish", "Saqlash"] and [x[0] for x in v[1]["b"]] == ["Sinov boti", "Ikkinchi bot"]
              and v[1]["b"][0][1] == "@sinov_bot · %d xabar · 16 kishi" % n1 and "14 640" in v[1]["b"][0][3].replace("\u00a0", " ") and len(v[1]["b"][1]) == 3 and v[2:] == [True, "Saqlash"], "%s" % v)
        v = await w.js("""const c = $h('.txq1 input'); c.forEach(x => x.click()); await kut(20); const a = txt('Saqlash').disabled, m = $q('.txp').innerText.includes('Kamida bitta'); c[0].click(); await kut(20); return [a, m, txt('Saqlash').disabled, c.map(x => x.checked)]""")
        belgi("bot belgilanmagan bo'lsa saqlash bosilmaydi", v == [True, True, False, [True, False]], "%s" % v)
        asl = TX.saqla

        def sekin(yol, botlar, versiya, rasm=True, fayl=False, hol=None):
            hol.update(foiz=37, matn="@sinov_bot: xabarlar yozilyapti")
            for _ in range(40):
                time.sleep(0.05)
                if hol.get("bekor"):
                    raise TX.Bekor()
            return asl(yol, botlar, versiya, rasm, fayl, hol)
        TX.saqla = sekin
        v = await w.js("""txt('Saqlash').click(); await kutil(() => txk() && txk().includes('37%')); const a = [txk(), txo().t, getComputedStyle($q('.txh .hl')).animationName]; return a""")
        await w.rasm("2_jarayon")
        belgi("saqlanayotganda foizi va hozir nima qilinayotgani ko'rinadi", v == ["37% | Faylga saqlanyapti | @sinov_bot: xabarlar yozilyapti", ["Bekor qilish", "Yopish"], "aylan"], "%s" % v)
        v = await w.js("txt('Bekor qilish').click(); await kutil(() => !$q('.txp')); return xm()")
        belgi("bekor qilinsa oynacha yopiladi, chala fayl qolmaydi", v == "Saqlash bekor qilindi." and not [f for f in os.listdir(il.yuk_papka) if "tarix" in f.lower()], "%s %s" % (v, os.listdir(il.yuk_papka)))
        v = await w.js("""tug(document.body, 'F1'); return 0""")
        v = await w.js("""$h('.parda').forEach(p => p._yop && p._yop()); $q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Tarixni faylga saqlash…').click(); await kutil(() => txt('Saqlash') && !txt('Saqlash').disabled); txt('Saqlash').click(); await kutil(() => txk() && txk().includes('37%')); txt('Yopish').click(); await kut(50);
          const a = !!$q('.txp'); await kutil(() => xm() && xm().includes('tayyor'), 9000); return [a, xm(), $h('.xbt button').map(b => b.textContent)]""")
        fayllar = os.listdir(il.yuk_papka)
        belgi("oynacha yopilsa ham saqlash davom etadi, tugagani xabarnomada aytiladi", isinstance(v, list) and v[0] is False and "Tarix fayli tayyor: Yuklanmalar › Bot oynasi" in v[1] and v[2] == ["Papkada ko'rsatish"] and len(fayllar) == 1 and fayllar[0].endswith(".bottarix"), "%s %s" % (v, fayllar))
        TX.saqla = asl
        KORSATILDI.clear()
        await w.js("$q('.xbt button').click(); await kut(200)")
        v = await w.js("""$q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Tarixni faylga saqlash…').click(); await kutil(() => txt('Saqlash') && !txt('Saqlash').disabled); txt('Saqlash').click(); await kutil(() => txo().s === 'Tarix fayli tayyor', 9000); const a = [txo().t, txk()]; txt("Papkada ko'rsatish").click(); await kut(200); return a""")
        await w.rasm("3_tayyor")
        yol = os.path.join(il.yuk_papka, sorted(os.listdir(il.yuk_papka), key=lambda f: os.path.getmtime(os.path.join(il.yuk_papka, f)))[-1])
        belgi("tugagach: fayl nomi, hajmi, papkasi va boshqa kompyuterda nima qilish kerakligi", isinstance(v, list) and v[0] == ["Yopish", "Papkada ko'rsatish"] and os.path.basename(yol) in v[1] and "Yuklanmalar › Bot oynasi" in v[1] and KORSATILDI[-1] == yol and len(KORSATILDI) == 2, "%s" % v)
        v = await w.js("""txt('Yopish').click(); $q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Sozlamalar').click(); await kutil(() => $q('#txs')); return $q('#txs').closest('.sbolim').innerText.replace(/\\s*\\n\\s*/g, ' | ')""")
        belgi("sozlamalarda ham bor: oxirgi saqlangan vaqti ko'rinadi", isinstance(v, str) and v.startswith("Yozishmalar tarixi | ") and "Oxirgi marta saqlangan: " in v, "%s" % v)

        # --- boshqa kompyuter: ilova hali bo'sh
        await w.cdp("Page.navigate", url="http://127.0.0.1:%d/" % p2)
        v = await w.js("await kutil(() => $q('.kirt button')); $q('.kirt button').click(); await kutil(() => $q('.txj')); return [txo().s, document.activeElement.className]")
        await w.rasm("4_ochish")
        belgi("bo'sh ilovaning kirish oynasida «Tarix faylini ochish…» bor", v == ["Tarix faylini ochish", "txj"], "%s" % v)
        v = await w.js("tashla(new File(['x'], 'rasm.jpg')); await kutil(() => txk()); const a = txk(); txt('Qaytadan').click(); tashla(new File(['buzilgan'], 'x.bottarix')); await kutil(() => txk() && txk().includes('tarix fayli emas')); const b = txk(); txt('Qaytadan').click(); return [a, b, !!$q('.txj')]")
        belgi("begona va buzilgan fayl rad etiladi, qaytadan tanlasa bo'ladi", isinstance(v, list) and "«rasm.jpg» tarix fayli emas" in v[0] and "tarix fayli emas yoki" in v[1] and v[2], "%s" % v)
        with open(yol, "rb") as f:
            await w.js("window.__f = Uint8Array.from(atob('%s'), c => c.charCodeAt(0)); return 1" % base64.b64encode(f.read()).decode())
        v = await w.js("$h('.parda').forEach(p => p._yop()); tashla(new File([__f], %s)); await kutil(() => $h('.txq1').length === 2, 8000); return [txo(), $q('.txp p').textContent]" % json.dumps(os.path.basename(yol)))
        await w.rasm("5_ichi")
        belgi("fayl oynaga tashlansa ichidagi botlar ko'rinadi", isinstance(v, list) and v[0]["t"] == ["Bekor qilish", "Yozishmalarni qo'shish"] and v[0]["b"][0][:2] == ["Sinov boti", "@sinov_bot · %d xabar · 16 kishi" % n1] and "yangi bot bo'lib qo'shiladi" in v[0]["b"][0][3] and " da saqlangan" in v[1], "%s" % v)
        v = await w.js("""txt("Yozishmalarni qo'shish").click(); await kutil(() => txo() && txo().s === 'Tarix ochildi', 15000); await kutil(() => $h('#royxat .qator').length); return [txk(), txo().b, [...$h('.txp .txq1 button')].map(b => b.textContent), $h('#royxat .qator').length]""")
        await w.rasm("6_ochildi")
        belgi("tarix qo'shiladi: nechta xabar va odam, orqada ro'yxat ham paydo bo'ladi", isinstance(v, list) and v[0].startswith("%d ta xabar qo'shildi" % (n1 + n2)) and [x[1] for x in v[1]] == ["@sinov_bot · +%d xabar · +16 kishi" % n1, "@ikkinchi_bot · +%d xabar · +16 kishi" % n2] and [x[0] for x in v[1]] == ["Sinov boti", "Ikkinchi bot"] and v[2] == ["Token kiritish"] * 2 and v[3] == 16, "%s" % v)
        v = await w.js("""$h('.txp .oynat button').pop().click(); await kut(100); const e = $q('#skan .ogoh'); qat('Dilnoza').click(); await kutil(() => $h('.xq').length > 3); return [e.innerText.replace(/\\s*\\n\\s*/g, ' | '), $q('#botbosh').textContent.includes('@sinov_bot'), $h('.xq').length, !$q('#matn') || $q('#matn').disabled]""")
        await w.rasm("7_tokensiz")
        belgi("tokensiz ham yozishmalar o'qiladi, tepada nima qilish kerakligi yoziladi", isinstance(v, list) and v[0].startswith("Tarix ochilgan. Yangi xabarlarni olish va yozish uchun bot tokenini kiriting.") and v[1] and v[2] > 3 and v[3], "%s" % v)
        v = await w.js("$q('#skan .ogoh button').click(); await kut(50); const a = [$q('.kartochka h1').textContent, !!$q('.kirt')]; kir('123456789:AAE' + 'x'.repeat(32)); await kut(50); return [...a, $q('.xatoq').textContent]")
        await w.rasm("8_token")
        belgi("token so'ralganda qaysi botniki ekani aytiladi, boshqasiniki rad etiladi", v == ["@sinov_bot", False, "Bu boshqa botning tokeni. @sinov_bot tokeni %d: bilan boshlanadi." % BOT], "%s" % v)
        # --- o'sha faylni yana ochish: takrorlanmaydi
        v = await w.js("""$h('.kartochka .tugma').find(b => b.textContent === 'Bekor qilish').click(); await kutil(() => $q('#botbosh')); $q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Tarix faylini ochish…').click(); await kutil(() => $q('.txj')); tashla(new File([__f], 'nusxa.bottarix')); await kutil(() => $h('.txq1').length === 2, 8000);
          const a = txo().b[0][3]; txt("Yozishmalarni qo'shish").click(); await kutil(() => txo() && txo().s === 'Tarix ochildi', 15000); return [a, txk()]""")
        belgi("o'sha fayl yana ochilsa hech narsa takrorlanmaydi", isinstance(v, list) and v[0] == "Bu kompyuterda %d ta xabari bor: faqat yo'qlari qo'shiladi" % n1 and v[1].startswith("Yangi xabar yo'q ekan") and [x.oq.execute("SELECT COUNT(*) FROM messages").fetchone()[0] for x in il2.botlar.values()] == [n1, n2], "%s" % v)
        v = await w.js("return {xato: window.__xato, obyekt: document.body.innerText.includes('[object ')}")
        belgi("skript va CSP xatosi yo'q, vaqtinchalik fayl qolmagan", v == {"xato": [], "obyekt": False} and not w.buyruq_xato and os.listdir(il2._vaqtincha()) == [], "%s %s" % (v, w.buyruq_xato))

        # --- ilova oynasi (exe) ichida: tarix faylining o'zi bosilgan, Windows uni ilovaga bergan
        await w.cdp("Page.addScriptToEvaluateOnNewDocument", source="window.chrome = window.chrome || {}; window.__xab = []; window.chrome.webview = {postMessage: m => window.__xab.push(m), addEventListener: (n, f) => { window.__qobiq = d => f({data: d}); }};")
        await w.bor()
        bosilgan = os.path.join(joy("bosilgan"), "2 ta bot tarixi.bottarix")
        shutil.copyfile(yol, bosilgan)
        BOS = "__qobiq({tur: 'tarix', yol: %s});" % json.dumps(bosilgan)
        v = await w.js("""await kutil(() => __xab.some(x => x.tur === 'salom')); $q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Sozlamalar').click(); await kutil(() => $q('#sozq')); %s await kutil(() => $h('.txq1').length === 2, 8000);
          const o = $q('.txp'), r = o.querySelector('.oyna').getBoundingClientRect(), a = [txo(), $q('.txp p').textContent, o.contains(document.elementFromPoint(r.left + 40, r.top + 20)), document.activeElement.textContent]; return a""" % BOS)
        await w.rasm("9_bosilgan")
        belgi("fayl bosilsa tanlash oynasisiz ichidagi botlar ko'rinadi, ochiq turgan oynaning ustida", isinstance(v, list) and v[0]["s"] == "Tarix faylini ochish" and [x[0] for x in v[0]["b"]] == ["Sinov boti", "Ikkinchi bot"] and v[0]["b"][0][3].startswith("Bu kompyuterda %d ta" % n1)
              and v[1].startswith("2 ta bot tarixi.bottarix · ") and v[2:] == [True, "Yozishmalarni qo'shish"], "%s" % v)
        v = await w.js("txt('Bekor qilish').click(); await kut(200); return [!$q('.txp'), !!$q('#sozq'), $q('#sozq').inert]")
        belgi("yopilsa ostidagi oyna joyida qoladi, vaqtinchalik nusxa o'chadi", v == [True, True, False] and os.listdir(il._vaqtincha()) == [] and os.path.exists(bosilgan), "%s %s" % (v, os.listdir(il._vaqtincha())))
        asl_n = TX.nusxa

        def sekin_n(manba, yol, foiz):
            for n in (20, 45, 45, 45):
                foiz(n)
                time.sleep(0.45)
            return asl_n(manba, yol, foiz)
        TX.nusxa = sekin_n
        v = await w.js("$q('#sozq')._yop(); " + BOS + " await kutil(() => txk() && txk().includes('45%'), 4000); const a = [txk(), txo().t]; await kutil(() => $h('.txq1').length === 2, 8000); a.push(txo().b.length); txt('Bekor qilish').click(); return a")
        TX.nusxa = asl_n
        belgi("katta fayl (masalan fleshkadan) o'qilayotganda foizi yurib turadi", v == ["45% | Fayl ko'rib chiqilyapti | 2 ta bot tarixi.bottarix", ["Yopish"], 2], "%s" % v)
        os.replace(bosilgan, bosilgan + "x")
        v = [await w.js(BOS + " await kutil(() => txk() && txk().includes('topilmadi')); return [txk(), txo().t]")]
        os.replace(bosilgan + "x", bosilgan)
        v += [await w.js("txt('Qaytadan').click(); await kutil(() => $h('.txq1').length === 2, 8000); txt(\"Yozishmalarni qo'shish\").click(); await kutil(() => txo() && txo().s === 'Tarix ochildi', 15000); const a = [txk()]; $h('.txp .oynat button').pop().click(); await kut(50); return [...a, !$q('.txp')]")]
        belgi("fayl topilmasa aytiladi, «Qaytadan» o'sha faylni yana ochadi va yozishmalar qo'shiladi", isinstance(v[0], list) and "«2 ta bot tarixi.bottarix» topilmadi" in v[0][0] and v[0][1] == ["Yopish", "Qaytadan"] and isinstance(v[1], list)
              and v[1][0].startswith("Yangi xabar yo'q ekan") and v[1][1] is True and os.path.exists(bosilgan) and os.listdir(il._vaqtincha()) == [], "%s" % v)
        TX.saqla = sekin
        v = await w.js("""$q('[title="Botlar va sozlamalar"]').click(); await kut(50); band('Tarixni faylga saqlash…').click(); await kutil(() => txt('Saqlash') && !txt('Saqlash').disabled); txt('Saqlash').click(); await kutil(() => txk() && txk().includes('37%%')); %s await kut(300); const a = [xm(), txk()]; txt('Bekor qilish').click(); await kutil(() => !$q('.txp')); return a""" % BOS)
        TX.saqla = asl
        belgi("boshqa tarix fayli bilan ishlanayotgan bo'lsa u to'xtamaydi, keyinroq ochish kerakligi aytiladi", isinstance(v, list) and v[0] == "Hozir boshqa tarix fayli bilan ishlanyapti. U tugagach, «2 ta bot tarixi.bottarix» ni yana oching." and "37%" in v[1], "%s" % v)
        v = await w.js("return {xato: window.__xato, obyekt: document.body.innerText.includes('[object ')}")
        belgi("ilova oynasida ham skript va CSP xatosi yo'q", v == {"xato": [], "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
    finally:
        await w.yop()
    for x, y in ((il, r), (il2, r2)):
        for b in x.botlar.values():
            b._bildir(())
        await y.cleanup()
        for b in x.botlar.values():
            await b.toxta()


async def main():
    os.makedirs(S.PAPKA, exist_ok=True)
    if S.QISM == "fayl":
        await fayl_sinovi()
        await api_sinovi()
    elif S.QISM == "davom":
        await davom_sinovi()
    elif S.EDGE:
        await sahifa_sinovi()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
