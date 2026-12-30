# -*- coding: utf-8 -*-
"""O'qilmagan sanog'i, qadash, arxiv, ovozsiz, jildlar, izoh, tanlash, qoralama, javob berish, suhbat ichida qidirish,
sanaga o'tish, matn bezagi — baza, ichki qism, API va sahifa (ko'rinmas Edge) darajasida.
SOXTA Telegram va sun'iy ma'lumot bilan ishlaydi: tarmoqqa chiqmaydi, almashish buferiga tegmaydi.
Ishlatish: python belgi_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|royxat|suhbat|yozish]"""
import asyncio
import base64
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
import types as pytypes

_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
sys.path.insert(0, _LOYIHA)
import aiohttp  # noqa: E402
from aiohttp import web  # noqa: E402
from telethon import errors, types  # noqa: E402

import baza as B  # noqa: E402
import ilova as I  # noqa: E402
import tg  # noqa: E402

PAPKA = os.path.abspath(sys.argv[1])
RASM = sys.argv[sys.argv.index("--rasm") + 1] if "--rasm" in sys.argv else None
QISMLAR = ("ichki", "royxat", "suhbat", "yozish")              # har biri mustaqil: o'z papkasi, porti va brauzeri bor
QISM = sys.argv[sys.argv.index("--qism") + 1] if "--qism" in sys.argv else None
_N = QISMLAR.index(QISM) if QISM in QISMLAR else 0             # fayl_sinov.py ham shu modulni ishlatadi
BOT, PORT, CDP = 1000000001, 8971 + _N, 9347 + _N
EDGE = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                         r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)
HOZIR = int(time.time())
OK = []


def belgi(nom, shart, izoh=""):
    OK.append(bool(shart))
    print("%s  %s %s" % ("OK  " if shart else "XATO", nom, izoh), flush=True)


def xato_matni(f, *a, **k):
    try:
        f(*a, **k)
    except B.Xato as e:
        return str(e)
    return None


ISMLAR = ["Aziz Karimov", "Dilnoza Saidova", "Jasur Aliyev", "Malika Rahimova", "Sardor Nazarov", "Nigora Yusupova",
          "Bekzod Toshmatov", "Zarina Olimova", "Otabek Sobirov", "Gulnora Qodirova", "Sherzod Umarov", "Madina Ergasheva",
          "<img src=x onerror=window.XSS=1>", "Farrux Ismoilov", "Kamola Tursunova", "Ulug'bek Xolmatov"]
P0 = 5000000000
P = [P0 + i for i in range(len(ISMLAR))]


def odam(i, **k):
    f, _, l = ISMLAR[i].partition(" ")
    return dict({"id": P[i], "access_hash": 77 + i, "first_name": f if i != 12 else ISMLAR[i], "last_name": (l or None) if i != 12 else None,
                 "username": "odam_%d" % i if i % 3 else None, "phone": None, "lang": "uz", "is_bot": 0, "deleted": 0, "premium": 0,
                 "photo_id": None}, **k)


def xb(mid, i, matn, out=0, **k):
    return dict({"id": mid, "peer": P[i], "from_id": None, "out": out, "date": HOZIR - (100000 - mid) * 60, "text": matn, "kind": None,
                 "info": None, "reply_to": None, "fwd": None, "edited": None, "buttons": None, "ent": None}, **k)


def tarix(b):
    """Eski yozishma: har odamga 6 tadan, birinchisiga 90 ta xabar."""
    b.user_yoz([odam(i) for i in range(len(P))])
    q, mid = [], 90000
    for n in range(6):
        for i in range(len(P)):
            mid += 1
            q.append(xb(mid, i, ["Assalomu alaykum", "Narxi qancha?", "Buyurtma bermoqchi edim", "Rahmat!"][(n + i) % 4] if n % 2 == 0
                        else "Vaalaykum assalom, yordam beramiz", out=n % 2))
    for n in range(84):
        mid += 1
        q.append(xb(mid, 0, "zarafshon haqida savol" if n in (10, 40, 70) else "eski savol %d" % n, out=n % 2))
    b.xabar_yoz(q)
    b.c.commit()
    return mid


class Soxta:
    """Soxta Telegram ulanishi: yuborilgan xabarlarni yodda saqlaydi."""

    def __init__(self):
        self.yuborildi, self.keyingi, self.blok = [], 200000, set()

    def is_connected(self):
        return True

    async def disconnect(self):
        pass

    async def send_message(self, ip, matn, parse_mode=None, formatting_entities=None, reply_to=None):
        if ip.user_id in self.blok:
            raise errors.UserIsBlockedError(request=None)
        self.keyingi += 1
        self.yuborildi.append((ip.user_id, matn, reply_to))
        self.bezak = formatting_entities
        return types.Message(id=self.keyingi, peer_id=types.PeerUser(ip.user_id), out=True, message=matn, entities=formatting_entities,
                             date=datetime.datetime.now(datetime.timezone.utc),
                             reply_to=types.MessageReplyHeader(reply_to_msg_id=reply_to) if reply_to else None)

    async def __call__(self, req):
        raise ConnectionError("soxta ulanish: %s" % type(req).__name__)


def kelgan(mid, i, matn, **k):
    """Telegram'dan jonli kelgan xabar hodisasi."""
    m = types.Message(id=mid, peer_id=types.PeerUser(P[i]), out=False, message=matn, date=datetime.datetime.now(datetime.timezone.utc), **k)
    f, _, l = ISMLAR[i].partition(" ")
    u = types.User(id=P[i], access_hash=77 + i, first_name=f if i != 12 else ISMLAR[i], last_name=(l or None) if i != 12 else None,
                   username="odam_%d" % i if i % 3 else None)
    return pytypes.SimpleNamespace(message=m, _entities={u.id: u})


# ================================================================ 1. baza
def baza_sinovi():
    yol = os.path.join(PAPKA, "eski.db")
    b = B.Baza(yol)
    oxiri = tarix(b)
    # 2.0 versiyadagi baza ko'rinishiga keltiramiz: yangi ustun va jadvallarsiz
    for j, u in B._USTUN.items():
        for nom, _ in u:
            b.c.execute("ALTER TABLE %s DROP COLUMN %s" % (j, nom))
    b.c.execute("DROP TABLE jild")
    b.c.execute("DROP TABLE jild_azo")
    b.c.execute("DELETE FROM meta WHERE k='oqil_asos'")
    b.c.commit()
    b.yop()
    b = B.Baza(yol)
    c = B.och(yol)
    r = B.suhbatlar(c)
    belgi("2.0 dagi baza o'zi yangilanadi, eski yozishma «o'qilgan» bo'lib turadi",
          b.meta_int("oqil_asos") == oxiri and r["jami"] == len(P) and not any(x["oq"] or x["belgi"] for x in r["qatorlar"])
          and r["sanoq"] == {"oqilmagan": 0, "arxiv": 0, "arxiv_oq": 0, "javobsiz": 0, "kuzatuv": 0, "kuzatuv_jami": 0, "kuzat_bor": False, "jildlar": []}
          and not c.execute("SELECT 1 FROM dialogs WHERE last_in IS NULL").fetchone(), "%s" % r["sanoq"])
    b.xabar_yoz([xb(oxiri + 1, 3, "yangi savol"), xb(oxiri + 2, 3, "bot javobi", out=1), xb(oxiri + 3, 3, "yana savol"),
                 xb(oxiri + 4, 3, "xabar qadaldi", kind="service"), xb(oxiri + 5, 5, "savolim bor")])
    b.c.commit()
    oq = lambda i: B.suhbat(c, P[i])["oq"]  # noqa: E731
    belgi("faqat odam yozgan yangi xabarlar sanaladi (bot javobi va xizmat xabari — yo'q)", (oq(3), oq(5), oq(0)) == (2, 1, 0)
          and B.sanoq(c)["oqilmagan"] == 2, "%s" % ((oq(3), oq(5), oq(0)),))
    b.xabar_yoz([xb(50, 7, "juda eski xabar")])
    b.c.commit()
    belgi("keyinroq o'qilgan ESKI xabar sanoqqa qo'shilmaydi", oq(7) == 0)
    b.oqildi([P[3]], oxiri + 1)
    b.c.commit()
    a1 = oq(3)
    b.oqildi([P[3]], 10)            # orqaga qaytmaydi
    b.c.commit()
    a2 = oq(3)
    b.oqildi([P[3]])
    b.c.commit()
    belgi("ko'rilgan joygacha belgilanadi, orqaga qaytmaydi, oxirigacha — 0", (a1, a2, oq(3)) == (1, 1, 0), "%s" % ((a1, a2, oq(3)),))
    b.belgila([P[1]], "oqilmadi")
    b.c.commit()
    r = B.suhbatlar(c, tur="oqilmagan")
    belgi("«O'qilmagan» bo'limi: yangi xabarli va qo'lda belgilangan suhbatlar", {x["peer"] for x in r["qatorlar"]} == {P[1], P[5]} and r["jami"] == 2)
    k = b.oqildi(None)
    b.c.commit()
    belgi("hammasini o'qilgan qilish", k == {P[1], P[5]} and B.sanoq(c)["oqilmagan"] == 0)
    b.belgila([P[2]], "qada")
    time.sleep(0.01)
    b.belgila([P[9], P[8]], "qada")
    b.c.commit()
    ust = {t: [x["peer"] for x in B.suhbatlar(c, tartib=t)["qatorlar"][:4]] for t in ("oxirgi", "yangi", "eski", "kop")}
    belgi("qadalganlar har qanday tartibda tepada, oxirgi qadalgani birinchi", all(v[:3] == [P[9], P[8], P[2]] for v in ust.values()),
          "%s" % {k: [x - P0 for x in v] for k, v in ust.items()})
    b.belgila([P[8]], "yech")
    b.belgila([P[9], P[10]], "arxiv")
    b.c.commit()
    asosiy, arx = [x["peer"] for x in B.suhbatlar(c)["qatorlar"]], B.suhbatlar(c, tur="arxiv")
    belgi("arxivlangan suhbat asosiy ro'yxatdan chiqadi (qadog'i ham yechiladi), arxivda ko'rinadi, qidiruvda topiladi",
          P[9] not in asosiy and P[10] not in asosiy and asosiy[0] == P[2] and {x["peer"] for x in arx["qatorlar"]} == {P[9], P[10]}
          and not any(x["qadalgan"] for x in arx["qatorlar"]) and arx["sanoq"]["arxiv"] == 2 and B.suhbatlar(c, q="qodirova")["jami"] == 1)
    b.belgila([P[10]], "ovozsiz", 1)
    b.xabar_yoz([xb(oxiri + 10, 9, "javob yozing"), xb(oxiri + 11, 10, "reklama")])
    b.c.commit()
    s = B.sanoq(c)
    belgi("arxivdagi suhbatga yangi xabar kelsa asosiy ro'yxatga qaytadi, ovozsiz bo'lsa arxivda qoladi",
          B.suhbat(c, P[9])["arxiv"] == 0 and B.suhbat(c, P[10])["arxiv"] == 1 and s["arxiv"] == 1 and s["arxiv_oq"] == 1 and s["oqilmagan"] == 1, "%s" % s)
    b.belgila([P[4]], "ovozsiz", int(time.time()) + 3600)
    b.belgila([P[6]], "ovozsiz", int(time.time()) - 5)
    b.c.commit()
    belgi("ovozsiz: doimiy, muddatli va muddati o'tgan", [B.suhbat(c, P[i])["jim"] for i in (10, 4, 6, 0)] == [1, 1, 0, 0])
    j1, j2 = b.jild_yoz("  Mijozlar  "), b.jild_yoz("Reklama")
    b.jild_azo(j1, [P[1], P[2], P[9], 999], True)
    b.jild_azo(j2, [P[9]], True)
    b.c.commit()
    r = B.suhbatlar(c, tur="jild:%d" % j1)
    belgi("jild: suhbat qo'shish, bo'lim, sonlar (ro'yxatda yo'q odam qo'shilmaydi)", r["jami"] == 3 and r["qatorlar"][0]["peer"] == P[2]
          and [(x["nom"], x["n"], x["oq"]) for x in r["sanoq"]["jildlar"]] == [("Mijozlar", 3, 1), ("Reklama", 1, 1)]
          and B.suhbat(c, P[9])["jildlar"] == [j1, j2] and next(x for x in r["qatorlar"] if x["peer"] == P[9])["jildlar"] == [j1, j2])
    x1, x2, x3 = xato_matni(b.jild_yoz, "mijozlar"), xato_matni(b.jild_yoz, "   "), xato_matni(b.jild_azo, 777, [P[1]], True)
    b.jild_yoz("Doimiy mijozlar", j1)
    b.jild_azo(j1, [P[1]], False)
    b.jild_ochir(j2)
    b.c.commit()
    s = B.sanoq(c)
    belgi("jild: bir xil va bo'sh nom rad etiladi, nomi o'zgaradi, o'chirilganda suhbatlar qoladi",
          "bor" in (x1 or "") and x2 and x3 and [(x["nom"], x["n"]) for x in s["jildlar"]] == [("Doimiy mijozlar", 2)]
          and not c.execute("SELECT 1 FROM jild_azo WHERE jild=?", (j2,)).fetchone() and B.suhbat(c, P[9]) is not None, "%s / %s / %s" % (x1, x2, x3))
    for n in range(30):
        x = xato_matni(b.jild_yoz, "jild %d" % n)
        if x:
            break
    b.c.rollback()
    belgi("jildlar soni cheklangan", x and str(B.JILD_MAKS) in x and n == B.JILD_MAKS - 1, "%s" % x)
    b.izoh_yoz(P[11], " qarzi bor, 100%_aniq ")
    b.c.commit()
    belgi("izoh saqlanadi, qidiruvda va CSV da bor", B.suhbat(c, P[11])["izoh"] == "qarzi bor, 100%_aniq"
          and [x["peer"] for x in B.suhbatlar(c, q="qarzi bor")["qatorlar"]] == [P[11]] and B.suhbatlar(c, q="100%_")["jami"] == 1
          and "qarzi bor" in B.royxat_csv(c) and "Doimiy mijozlar" in B.royxat_csv(c) and "Izoh" in B.royxat_csv(c).splitlines()[0])
    q0, q1 = B.qidir(c, "zarafshon"), B.qidir(c, "zarafshon", peer=P[0])
    belgi("suhbat ichida qidirish: faqat shu suhbat, eng yangisi birinchi", q1["jami"] == 3 == q0["jami"] and B.qidir(c, "zarafshon", peer=P[1])["jami"] == 0
          and [x["id"] for x in q1["qatorlar"]] == sorted((x["id"] for x in q1["qatorlar"]), reverse=True)
          and [x["id"] for x in B.qidir(c, "zarafshon", 1, 1, peer=P[0])["qatorlar"]] == [q1["qatorlar"][1]["id"]])
    h = c.execute("SELECT id, date FROM messages WHERE peer=? ORDER BY id", (P[0],)).fetchall()
    belgi("sanaga o'tish: shu vaqtdan keyingi birinchi xabar, undan keyin bo'lmasa — oxirgisi",
          B.sana_xabari(c, P[0], h[20]["date"]) == h[20]["id"] and B.sana_xabari(c, P[0], h[20]["date"] + 1) == h[21]["id"]
          and B.sana_xabari(c, P[0], HOZIR + 10 ** 7) == h[-1]["id"] and B.sana_xabari(c, 12345, 0) is None)
    c.close()
    b.yop()
    # yangi bot: hali hech narsa o'qilmagan
    yol2 = os.path.join(PAPKA, "yangi.db")
    b = B.Baza(yol2)
    c = B.och(yol2)
    b.user_yoz([odam(0)])
    b.xabar_yoz([xb(100, 0, "birinchi")])
    b.c.commit()
    a1 = B.suhbat(c, P[0])["oq"]
    b.oqil_asos_qoy(120)
    b.xabar_yoz([xb(60, 0, "eski tarix"), xb(121, 0, "ulangandan keyin")])
    b.oqil_asos_qoy(500)            # ikkinchi marta o'zgarmaydi
    b.c.commit()
    belgi("yangi qo'shilgan bot: ulanguncha bo'lgan tarix o'qilgan, keyingisi — yo'q", a1 == 0 and B.suhbat(c, P[0])["oq"] == 1
          and b.meta_int("oqil_asos") == 120)
    c.close()
    b.yop()


# ================================================================ 2. ichki qism (soxta ulanish bilan)
async def ichki_sinov(b, s, xabarlar):
    b.xabarchi = xabarlar.append
    oxiri = b.baza.max_id()
    await b._h_yangi(kelgan(oxiri + 1, 2, "salom"))
    b.belgi("ovozsiz", [P[4]], 1)
    await b._h_yangi(kelgan(oxiri + 2, 4, "ovozsiz odamdan"))
    belgi("jonli xabar: bildirishnoma keladi, ovozsiz suhbatdan — yo'q, lekin ikkalasi ham sanaladi",
          [x["peer"] for x in xabarlar] == [P[2]] and B.suhbat(b.oq, P[4])["oq"] == 1 and B.suhbat(b.oq, P[2])["oq"] == 1)
    r0 = b.rev
    b.belgi("oqildi", [P[2]])
    r1 = b.rev
    b.belgi("oqildi", [P[2]])
    belgi("o'zgarish oynaga bildiriladi, o'zgarish bo'lmasa — ortiqcha yangilanish yo'q", r1 == r0 + 1 and b.rev == r1 and await b.kut(r0) == [P[2]])
    x1, x2 = xato_matni(b.belgi, "ochir", [P[2]]), xato_matni(b.belgi, "qada", [])
    belgi("noma'lum buyruq va bo'sh ro'yxat rad etiladi", bool(x1 and x2), "%s" % x1)
    E = types
    m = E.Message(id=1, peer_id=E.PeerUser(P[0]), message="x" * 60, date=None, entities=[
        E.MessageEntityBold(0, 5), E.MessageEntityTextUrl(6, 4, "https://example.com/a"), E.MessageEntitySpoiler(12, 3), E.MessageEntityPre(20, 8, "py"),
        E.MessageEntityMention(30, 6), E.MessageEntityUrl(40, 5), E.MessageEntityHashtag(50, 3), E.MessageEntityCustomEmoji(55, 2, 1)])
    belgi("matn bezagi o'qiladi (keraksizlari tashlanadi)", tg._bezak(m) == [["b", 0, 5], ["h", 6, 4, "https://example.com/a"], ["y", 12, 3],
          ["p", 20, 8], ["m", 30, 6], ["l", 40, 5]] and tg._bezak(E.Message(id=2, peer_id=E.PeerUser(1), message="oddiy")) is None)
    t = datetime.datetime.now(datetime.timezone.utc)
    await b._h_toxtatdi(E.UpdateBotStopped(user_id=P[6], date=t, stopped=True, qts=1))
    a1 = B.suhbat(b.oq, P[6])["toxtatgan"]
    await b._h_yangi(kelgan(oxiri + 3, 6, "/start"))
    belgi("«botni to'xtatdi» hodisasi yoziladi, yana yozsa belgi olinadi", bool(a1) and B.suhbat(b.oq, P[6])["toxtatgan"] is None)
    await b._h_yangi(kelgan(oxiri + 4, 7, "savolim bor edi"))
    mid = await b.yubor(P[7], "Javob matni", oxiri + 4)
    x = B.xabarlar(b.oq, P[7])["xabarlar"][-1]
    belgi("javob berish: qaysi xabarga ekani Telegram'ga uzatiladi va saqlanadi, suhbat o'qilgan bo'ladi",
          s.yuborildi[-1] == (P[7], "Javob matni", oxiri + 4) and x["id"] == mid and x["reply_to"] == oxiri + 4
          and x["javob"]["text"] == "savolim bor edi" and B.suhbat(b.oq, P[7])["oq"] == 0)
    s.blok.add(P[8])
    try:
        await b.yubor(P[8], "salom")
        xt = None
    except B.Xato as e:
        xt = str(e)
    a1 = B.suhbat(b.oq, P[8])["toxtatgan"]
    s.blok.clear()
    await b.yubor(P[8], "salom")
    belgi("bloklagan odamga yuborilsa belgi qo'yiladi, xabar yetib borsa olinadi", bool(xt and a1) and B.suhbat(b.oq, P[8])["toxtatgan"] is None, "%s" % xt)
    b.xabarchi = None


# ================================================================ 3. API
async def api_sinovi():
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            u = "http://127.0.0.1:%d%s" % (PORT, yol)
            async with (h.get(u) if body is None else h.post(u, json=body)) as r:
                t = await r.text()
                return r.status, (json.loads(t) if t[:1] == "{" else t)

        s1, d1 = await J("/api/belgi", {"bot": BOT, "amal": "qada", "peers": [P[3]]})
        s2, d2 = await J("/api/suhbatlar?bot=%d" % BOT)
        belgi("API: qadash", s1 == 200 and d1 == {"ozgardi": [P[3]]} and d2["qatorlar"][0]["peer"] == P[3] and d2["qatorlar"][0]["qadalgan"])
        await J("/api/belgi", {"bot": BOT, "amal": "yech", "peers": [P[3]]})
        yomon = [{"bot": BOT, "amal": "qada", "peers": "abc"}, {"bot": BOT, "amal": "qada", "peers": ["x"]}, {"bot": BOT, "amal": "yoq", "peers": [1]},
                 {"bot": BOT, "amal": "ovozsiz", "peers": [P[1]], "qiymat": "abc"}, {"bot": BOT, "amal": "qada"}]
        kod = [(await J("/api/belgi", y))[0] for y in yomon]
        kod += [(await J("/api/jild", y))[0] for y in ({"bot": BOT, "amal": "azo", "id": 5}, {"bot": BOT, "amal": "yoz", "nom": ""}, {"bot": BOT})]
        belgi("API: noto'g'ri so'rovlar 400 qaytaradi", kod == [400] * len(kod), "%s" % kod)
        s1, d1 = await J("/api/sana?bot=%d&peer=%d&vaqt=0" % (BOT, P[0]))
        s2, d2 = await J("/api/qidir?bot=%d&peer=%d&q=zarafshon" % (BOT, P[0]))
        s3, d3 = await J("/api/jild", {"bot": BOT, "amal": "yoz", "nom": "Sinov", "peers": [P[1]]})
        s4, d4 = await J("/api/suhbatlar?bot=%d&tur=jild:%d" % (BOT, d3["id"]))
        await J("/api/jild", {"bot": BOT, "amal": "ochir", "id": d3["id"]})
        belgi("API: sana, suhbat ichida qidirish, jild", s1 == 200 and d1["id"] and d2["jami"] == 3 and d4["jami"] == 1 and d4["qatorlar"][0]["peer"] == P[1])
    async with aiohttp.ClientSession() as h:
        async with h.post("http://127.0.0.1:%d/api/belgi" % PORT, json={"bot": BOT, "amal": "qada", "peers": [P[1]]}) as r:
            belgi("API: belgisiz (boshqa saytdan bo'lishi mumkin) so'rov rad etiladi", r.status == 403)


# ================================================================ 4. sahifa (ko'rinmas Edge)
class Sahifa:
    manzil = "about:blank"
    qosh = ()                                                    # brauzerga qo'shimcha kalitlar

    def __init__(self):
        self.n, self.xato, self.buyruq_xato = 0, [], []

    async def och(self):
        profil = os.path.join(PAPKA, "edge")
        self.p = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
                                   "--remote-debugging-port=%d" % CDP, "--user-data-dir=" + profil, "--window-size=1280,860", *self.qosh, self.manzil],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.h = aiohttp.ClientSession()
        for _ in range(100):
            try:
                async with self.h.get("http://127.0.0.1:%d/json" % CDP) as r:
                    t = [x for x in await r.json() if x["type"] == "page"]
                if t:
                    break
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.15)
        self.ws = await self.h.ws_connect(t[0]["webSocketDebuggerUrl"], max_msg_size=0)
        self.kut = {}
        self.oq = asyncio.ensure_future(self._tingla())
        await self.cdp("Page.enable")
        await self.cdp("Runtime.enable")
        await self.cdp("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False)
        await self.cdp("Emulation.setFocusEmulationEnabled", enabled=True)
        await self.cdp("Page.addScriptToEvaluateOnNewDocument", source="""
          window.__xato = [];
          window.addEventListener('error', e => window.__xato.push(String(e.message)));
          window.addEventListener('unhandledrejection', e => window.__xato.push(String(e.reason)));
          document.addEventListener('securitypolicyviolation', e => window.__xato.push('CSP ' + e.violatedDirective));
          Object.defineProperty(navigator.clipboard, 'writeText', {value: async t => { window.__nusxa = t; }});
          Object.defineProperty(navigator.clipboard, 'write', {value: async t => { window.__nusxaTur = t[0].types.join(); }});
          window.kut = ms => new Promise(r => setTimeout(r, ms));
          window.kutil = async (f, ms) => { const t = Date.now(); while (Date.now() - t < (ms || 4000)) { let v; try { v = f(); } catch (e) { v = null; } if (v) return v; await kut(40); } return null; };
          window.$q = s => document.querySelector(s); window.$h = s => [...document.querySelectorAll(s)];
          window.qat = nom => $h('#royxat .qator').find(q => q.querySelector('.qism').textContent.startsWith(nom));
          window.ong = (el, x) => { const r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: x === 'klav' ? 0 : 2, clientX: r.left + 40, clientY: r.top + 12})); };
          window.band = nom => $h('.km button').find(b => b.querySelector('.kmt').textContent === nom);
          window.bandlar = () => $h('.km').map(m => [...m.children].filter(b => b.tagName === 'BUTTON').map(b => b.querySelector('.kmt').textContent));
          window.yoz = (el, t) => { el.focus(); el.value = t; el.dispatchEvent(new Event('input', {bubbles: true})); };
          window.tug = (el, k, o) => el.dispatchEvent(new KeyboardEvent('keydown', Object.assign({key: k, code: k, bubbles: true, cancelable: true}, o || {})));
        """)

    async def _tingla(self):
        async for m in self.ws:
            d = json.loads(m.data)
            if d.get("id") in self.kut:
                self.kut.pop(d["id"]).set_result(d)

    async def cdp(self, metod, **k):
        self.n += 1
        f = self.kut[self.n] = asyncio.get_running_loop().create_future()
        await self.ws.send_json({"id": self.n, "method": metod, "params": k})
        return (await asyncio.wait_for(f, 40)).get("result", {})

    async def js(self, kod):
        r = await self.cdp("Runtime.evaluate", expression="(async () => {%s})()" % kod, awaitPromise=True, returnByValue=True, userGesture=True)
        if "exceptionDetails" in r:                 # natijasi ishlatilmasa ham yo'qolmasin: oxirgi tekshiruv shu ro'yxat bo'shligini so'raydi
            x = r["exceptionDetails"].get("exception", {}).get("description", "xato")[:300]
            self.buyruq_xato.append("%s <- %s" % (x.split("\n")[0], kod.strip()[:120]))
            return {"__xato": x}
        return r.get("result", {}).get("value")

    async def bor(self):
        await self.cdp("Page.navigate", url="http://127.0.0.1:%d/" % PORT)
        for _ in range(100):
            if await self.js("return document.readyState === 'complete' && document.querySelectorAll('#royxat .qator').length > 0"):
                return True
            await asyncio.sleep(0.1)
        return False

    async def rasm(self, nom):
        if RASM:
            os.makedirs(RASM, exist_ok=True)
            asl = await self.js("return document.documentElement.dataset.mavzu || ''")
            for m in ("qorongi", "yorug"):
                await self.js("document.documentElement.dataset.mavzu = '%s'; await kut(60)" % m)
                r = await self.cdp("Page.captureScreenshot", format="png")
                with open(os.path.join(RASM, "%s_%s.png" % (nom, m)), "wb") as f:
                    f.write(base64.b64decode(r["data"]))
            await self.js("if (%r) document.documentElement.dataset.mavzu = %r; else delete document.documentElement.dataset.mavzu" % (asl, asl))

    async def yop(self):
        self.oq.cancel()
        await self.ws.close()
        await self.h.close()
        subprocess.run(["taskkill", "/PID", str(self.p.pid), "/T", "/F"], capture_output=True)


async def yangilar(b):
    """Uch suhbatda o'qilmagan xabar: Dilnoza 3 ta, Nigora 1 ta, Sardor (ovozsiz) 1 ta."""
    mid = b.baza.max_id()
    for n, i in enumerate((1, 1, 1, 5, 4)):
        await b._h_yangi(kelgan(mid + 1 + n, i, "yangi xabar %d" % n))


async def q_royxat(w, b, s):
    belgi("sahifa ochildi", await w.bor())
    v = await w.js("return {n: $h('.qator .soni').length, nol: $h('.qator .soni').filter(e => e.textContent.trim() === '0').length, sar: document.title, qat: $h('#royxat .qator').length}")
    belgi("o'qilmagan xabar bo'lmasa «0» ham, belgi ham yo'q", v == {"n": 0, "nol": 0, "sar": "Bot oynasi — @sinov_bot", "qat": len(P)}, "%s" % v)
    await yangilar(b)
    v = await w.js("""await kutil(() => document.title.includes('(3)'));
      return {soni: $h('.qator .soni').map(e => e.closest('.qator').querySelector('.qism').textContent + '=' + e.textContent + (e.classList.contains('jim') ? '~' : '')),
        bolim: $h('#bolim button').map(e => e.textContent), sar: document.title}""")
    belgi("yangi xabar kelsa sanog'i chiqadi (ovozsiz — kulrang), bo'limda va sarlavhada ham",
          isinstance(v, dict) and sorted(v.get("soni", [])) == ["Dilnoza Saidova=3", "Nigora Yusupova=1", "Sardor Nazarov=1~"]
          and v["bolim"][:2] == ["Hammasi", "O'qilmagan3"] and v["sar"] == "Bot oynasi (3) — @sinov_bot", "%s" % v)
    await w.rasm("1_royxat")

    # --- menyu
    v = await w.js("""ong(qat('Jasur')); await kut(60);
      const a = {b: bandlar(), fokus: document.activeElement.className};
      band('Ovozsiz qilish').click(); await kut(60); a.ich = bandlar()[1];
      const r = $h('.km').map(m => { const q = m.getBoundingClientRect(); return q.left >= 0 && q.top >= 0 && q.right <= innerWidth && q.bottom <= innerHeight; });
      a.ichida = r; return a;""")
    belgi("o'ng tugma menyusi: kerakli bandlar bor, ekranga sig'adi", isinstance(v, dict) and v.get("b") == [[
        "O'qilmagan deb belgilash", "Qadash", "Arxivlash", "Ovozsiz qilish", "Jildga qo'shish", "Tanlash", "Profili", "Izoh yozish…", "@odam_2 dan nusxa olish", "ID raqamidan nusxa olish"]]
        and v.get("ich") == ["1 soatga", "8 soatga", "1 kunga", "1 haftaga", "Doimiy"] and v.get("ichida") == [True, True], "%s" % v)
    await w.rasm("2_menyu")
    v = await w.js("""tug($h('.km')[1].querySelector('button'), 'Escape'); await kut(30); const a = $h('.km').length;
      tug(document.activeElement, 'Escape'); await kut(30); return [a, $h('.km').length, $h('.kmq').length]""")
    belgi("menyu: Esc avval ichki menyuni, keyin o'zini yopadi", v == [1, 0, 0], "%s" % v)
    v = await w.js("""const eski = $h('#royxat .qator')[0].querySelector('.qism').textContent;
      ong(qat('Jasur')); await kut(40); band('Qadash').click();
      await kutil(() => $h('#royxat .qator')[0].querySelector('.qism').textContent.startsWith('Jasur'));
      const q = $h('#royxat .qator')[0]; const a = [eski.startsWith('Jasur'), q.querySelector('.qism').textContent, !!q.querySelector('.qikon[title="Qadalgan"]')];
      ong(q); await kut(40); a.push(!!band('Qadashni bekor qilish')); $q('.kmq').click(); await kut(30); a.push($h('.km').length); return a""")
    belgi("qadash: suhbat tepaga chiqadi, to'g'nag'ich belgisi, menyuda «bekor qilish»", v == [False, "Jasur Aliyev", True, True, 0], "%s" % v)
    v = await w.js("""ong(qat('Zarina')); await kut(40); band('Arxivlash').click(); await kutil(() => !qat('Zarina'));
      const bl = () => $h('#bolim button').map(e => e.textContent);
      const a = [!!qat('Zarina'), bl().join('|')];
      $h('#bolim button').find(b => b.textContent.startsWith('Arxiv')).click(); await kutil(() => $h('#royxat .qator').length === 1);
      a.push($h('#royxat .qism').map(e => e.textContent).join());
      ong(qat('Zarina')); await kut(40); band('Arxivdan chiqarish').click(); await kutil(() => $q('.royxatbosh'));
      a.push($q('.royxatbosh').textContent);
      $h('#bolim button')[0].click(); await kutil(() => qat('Zarina')); a.push(!!qat('Zarina'), bl().join('|')); return a""")
    belgi("arxiv: chiqadi, «Arxiv» bo'limida turadi, qaytadi", v == [False, "Hammasi|O'qilmagan3|Arxiv1|", "Zarina Olimova", "Arxiv bo'sh.", True, "Hammasi|O'qilmagan3|"], "%s" % v)
    v = await w.js("""ong(qat('Otabek')); await kut(40); band("Jildga qo'shish").click(); await kut(40); band('Yangi jild…').click();
      await kutil(() => $q('.maydon input')); yoz($q('.maydon input'), 'Mijozlar'); tug($q('.maydon input'), 'Enter');
      await kutil(() => $h('#bolim button').some(b => b.textContent === 'Mijozlar'));
      ong(qat('Nigora')); await kut(40); band("Jildga qo'shish").click(); await kut(40); band('Mijozlar').click();
      await kutil(() => $h('#bolim button').some(b => b.textContent === 'Mijozlar1'));
      $h('#bolim button').find(b => b.textContent.startsWith('Mijozlar')).click(); await kutil(() => $h('#royxat .qator').length === 2);
      const a = [$h('#royxat .qism').map(e => e.textContent).sort().join()];
      ong(qat('Nigora')); await kut(40); band("Jildga qo'shish").click(); await kut(40); a.push(band('Mijozlar').getAttribute('aria-checked')); tug(document.activeElement, 'Escape'); $q('.kmq').click();
      ong($h('#bolim button').find(b => b.textContent.startsWith('Mijozlar'))); await kut(40); a.push(bandlar()[0].join('|')); return a""")
    belgi("jild: menyudan yaratiladi, qo'shiladi, bo'lim bo'lib ochiladi", v == ["Nigora Yusupova,Otabek Sobirov", "true",
          "Hammasini o'qilgan qilish|Jild nomini o'zgartirish…|Jildni o'chirish|Yangi jild…|Kuzatuv so'zlari…"], "%s" % v)
    await w.rasm("3_jild")
    v = await w.js("""band("Jildni o'chirish").click(); await kutil(() => $q('.parda')); const t = $q('.parda h3').textContent;
      $h('.parda .tugma').find(b => b.classList.contains('xavfli')).click(); await kutil(() => $h('#bolim button').length === 3);
      await kutil(() => $h('#royxat .qator').length > 5); return [t, $h('#bolim button').map(b => b.textContent).join('|'), $h('#bolim .joriy').map(b => b.textContent).join(), $h('#royxat .qator').length]""")
    belgi("ochiq turgan jild o'chirilsa «Hammasi» ga qaytadi", v == ["«Mijozlar» jildini o'chirish", "Hammasi|O'qilmagan3|", "Hammasi", len(P)], "%s" % v)
    v = await w.js("""const bos = (n) => qat(n).dispatchEvent(new MouseEvent('click', {bubbles: true, ctrlKey: true}));
      bos('Sherzod'); bos('Madina'); qat('Farrux').click(); await kut(40);
      const a = [$q('#tanlovq b').textContent, $h('.qator.belgilangan').length, $h('.avab').length, !!$q('#sbosh')]; return a""")
    await w.rasm("4_tanlash")
    v2 = await w.js("""$q('#tanlovq .tugma').click(); await kut(40); const a = [bandlar()[0].join('|')]; band('Ovozsiz qilish').click(); await kut(40); band('Doimiy').click();
      await kutil(() => ['Sherzod', 'Madina', 'Farrux'].every(n => qat(n).querySelector('[title=Ovozsiz]'))); a.push($q('#tanlovq').hidden, $h('.belgilangan').length);
      qat('Sherzod').dispatchEvent(new MouseEvent('click', {bubbles: true, ctrlKey: true})); tug(document.body, 'Escape'); await kut(30); a.push($q('#tanlovq').hidden); return a""")
    belgi("bir nechta suhbat tanlash (Ctrl+bosish) va birdaniga ovozsiz qilish, Esc — bekor", v == ["3 ta tanlandi", 3, 3, False] and v2 == [
        "O'qilmagan deb belgilash|Qadash|Arxivlash|Ovozsiz qilish|Jildga qo'shish|Tanlovni bekor qilish", True, 0, True], "%s %s" % (v, v2))
    belgi("tanlangan uchala suhbat bazada ham ovozsiz", [B.suhbat(b.oq, P[i])["jim"] for i in (10, 11, 13)] == [1, 1, 1])
    v = await w.js("""const q = qat('Kamola'); q.focus(); ong(q, 'klav'); await kut(40); const a = [document.activeElement.textContent];
      tug(document.activeElement, 'ArrowDown'); a.push(document.activeElement.textContent); tug(document.activeElement, 'End'); a.push(document.activeElement.textContent);
      tug(document.activeElement, 'ArrowDown'); tug(document.activeElement, 'ArrowDown'); tug(document.activeElement, 'ArrowDown'); tug(document.activeElement, 'ArrowDown');
      tug(document.activeElement, 'ArrowRight'); a.push(document.activeElement.textContent); tug(document.activeElement, 'ArrowLeft'); a.push(document.activeElement.textContent, $h('.km').length);
      tug(document.activeElement, 'Escape'); await kut(20); a.push(document.activeElement === qat('Kamola'));
      tug(qat('Kamola'), 'ArrowDown'); a.push(document.activeElement !== qat('Kamola') && document.activeElement.classList.contains('qator')); return a""")
    belgi("menyu va ro'yxat klaviatura bilan boshqariladi", v == ["O'qilmagan deb belgilash", "Qadash", "ID raqamidan nusxa olish", "1 soatga", "Ovozsiz qilish", 1, True, True], "%s" % v)
    v = await w.js("""ong(qat('Kamola')); await kut(30); band('ID raqamidan nusxa olish').click(); await kut(30); const a = [window.__nusxa];
      ong(qat("Ulug'bek")); await kut(30); a.push(!!bandlar()[0].find(t => t.startsWith('@'))); band('Izoh yozish…').click(); await kutil(() => $q('.maydon textarea'));
      yoz($q('.maydon textarea'), 'Doimiy mijoz, <b>chegirma</b> bor'); $h('.parda .tugma.asosiy')[0].click(); await kut(400);
      yoz($q('#q'), 'chegirma'); await kutil(() => $h('#royxat .qator').length === 1); a.push($h('#royxat .qism').map(e => e.textContent).join(), $q('#bolim').hidden);
      yoz($q('#q'), ''); await kutil(() => $h('#royxat .qator').length > 5); return a""")
    belgi("ID nusxasi, izoh yozish va izoh bo'yicha topish", v == [str(P[14]), False, "Ulug'bek Xolmatov", True], "%s" % v)


async def q_suhbat(w, b, s):
    await yangilar(b)
    belgi("sahifa ochildi", await w.bor())
    # --- suhbat: o'qilmagan chizig'i, o'qildi, jonli xabar
    v = await w.js("""qat('Dilnoza').click(); await kutil(() => $q('.oqaj')); const c = $q('.oqaj').closest('.xq');
      const a = [c.querySelector('.matn').textContent, $h('.oqaj').length]; await kutil(() => document.title.includes('(2)')); await kutil(() => !qat('Dilnoza').querySelector('.soni'));
      a.push(document.title, !!qat('Dilnoza').querySelector('.soni')); return a""")
    belgi("suhbat ochilsa «O'qilmagan xabarlar» chizig'i chiqadi va sanoq yo'qoladi", v == ["yangi xabar 0", 1, "Bot oynasi (2) — @sinov_bot", False]
          and B.suhbat(b.oq, P[1])["oq"] == 0, "%s" % v)
    await w.rasm("5_suhbat")
    mid = b.baza.max_id()
    await b._h_yangi(kelgan(mid + 1, 1, "ochiq suhbatga kelgan"))
    v = await w.js("""await kutil(() => $h('.matn').some(e => e.textContent === 'ochiq suhbatga kelgan')); await kut(500); return [document.title, !!qat('Dilnoza').querySelector('.soni')]""")
    belgi("oyna oldinda, suhbat ochiq: yangi xabar darrov o'qilgan bo'ladi", v == ["Bot oynasi (2) — @sinov_bot", False] and B.suhbat(b.oq, P[1])["oq"] == 0, "%s" % v)
    await w.js("document.hasFocus = () => false")
    await b._h_yangi(kelgan(mid + 2, 1, "boshqa oynada ekanda"))
    v = await w.js("""await kutil(() => document.title.includes('(3)')); await kut(1300); const a = [document.title, qat('Dilnoza').querySelector('.soni').textContent, $q('.oqaj').closest('.xq').querySelector('.matn').textContent];
      delete document.hasFocus; window.dispatchEvent(new Event('focus')); await kutil(() => document.title.includes('(2)')); await kutil(() => !qat('Dilnoza').querySelector('.soni')); a.push(document.title); return a""")
    belgi("boshqa oynada turilganda kelgani o'qilmagan bo'lib turadi, qaytilganda o'qiladi",
          v == ["Bot oynasi (3) — @sinov_bot", "1", "boshqa oynada ekanda", "Bot oynasi (2) — @sinov_bot"], "%s" % v)
    # uzun suhbat: 70 ta o'qilmagan xabar (bir yuklashdan ko'p)
    b.baza.xabar_yoz([dict(xb(mid + 10 + n, 0, "uzun %d" % n), date=HOZIR) for n in range(70)])
    b.baza.c.commit()
    b._bildir([P[0]])
    v = await w.js("""await kutil(() => { const q = qat('Aziz').querySelector('.soni'); return q && q.textContent === '70'; }); qat('Aziz').click(); await kutil(() => $q('.oqaj')); await kut(500);
      const box = $q('#xabarlar'), c = $q('.oqaj').closest('.xq'), r = c.getBoundingClientRect(), br = box.getBoundingClientRect();
      const a = {bir: c.querySelector('.matn').textContent, tepada: r.top - br.top < 90 && r.top >= br.top - 1, tugma: !$q('#pastga').hidden, qoldi: Number(($q('#pastga .soni') || {}).textContent)};
      window.__q1 = a.qoldi; return a""")
    await w.rasm("6_uzun")
    v2 = await w.js("""const box = $q('#xabarlar'); box.scrollTop += 700; await kut(500); const q2 = Number(($q('#pastga .soni') || {}).textContent);
      box.scrollTop = box.scrollHeight; await kut(700); return [q2 < window.__q1 && q2 > 0, $q('#pastga').hidden, !!qat('Aziz').querySelector('.soni')]""")
    belgi("ko'p o'qilmagan xabar: birinchisidan ochiladi, surilgan sari kamayadi, oxirida yo'qoladi", isinstance(v, dict) and v.get("bir") == "uzun 0"
          and v.get("tepada") and v.get("tugma") and 40 < (v.get("qoldi") or 0) < 70 and v2 == [True, True, False] and B.suhbat(b.oq, P[0])["oq"] == 0, "%s %s" % (v, v2))
    v = await w.js("""ong(qat('Aziz')); await kut(30); band("O'qilmagan deb belgilash").click(); await kutil(() => qat('Aziz').querySelector('.soni.nuqta')); await kut(300);
      const a = [!!qat('Aziz').querySelector('.soni.nuqta'), qat('Aziz').querySelector('.soni').textContent, document.title]; qat('Aziz').click(); await kutil(() => !qat('Aziz').querySelector('.soni')); a.push(document.title); return a""")
    belgi("qo'lda «o'qilmagan» qilish: sonsiz nuqta, qayta ochilganda olinadi", v == [True, "", "Bot oynasi (3) — @sinov_bot", "Bot oynasi (2) — @sinov_bot"], "%s" % v)

    # --- «O'qilmagan» bo'limi
    v = await w.js("""$h('#bolim button')[1].click(); await kutil(() => $h('#royxat .qator').length === 2); const a = [$h('#royxat .qism').map(e => e.textContent).sort().join()];
      qat('Nigora').click(); await kutil(() => document.title.includes('(1)')); await kut(200); a.push(!!qat('Nigora'));
      qat('Sardor').click(); await kutil(() => !document.title.includes('(')); await kut(1300); a.push(!!qat('Nigora'), !!qat('Sardor'), document.title); return a""")
    belgi("«O'qilmagan» bo'limi: ochilgan suhbat boshqasiga o'tguncha joyida turadi", v == ["Nigora Yusupova,Sardor Nazarov", True, False, True, "Bot oynasi — @sinov_bot"], "%s" % v)
    mid = b.baza.max_id()
    for n, i in enumerate((2, 3, 6)):
        await b._h_yangi(kelgan(mid + 1 + n, i, "navbat"))
    v = await w.js("""await kutil(() => document.title.includes('(3)')); await kutil(() => $q('.royxatust button')); $q('.royxatust button').click(); await kutil(() => $q('.parda')); const a = [$q('.parda p').textContent.includes('3 ta')];
      $h('.parda .tugma.asosiy')[0].click(); await kutil(() => !document.title.includes('(')); await kut(200); a.push(document.title, $h('.qator .soni').length); $h('#bolim button')[0].click(); await kutil(() => $h('#royxat .qator').length > 5); return a""")
    belgi("«Hammasini o'qilgan qilish»", v == [True, "Bot oynasi — @sinov_bot", 0] and B.sanoq(b.oq)["oqilmagan"] == 0, "%s" % v)


async def q_yozish(w, b, s):
    b.belgi("qada", [P[2]])
    belgi("sahifa ochildi", await w.bor())
    # --- qoralama, javob, nusxa
    v = await w.js("""qat('Malika').click(); await kutil(() => $q('#matn') && $h('.pufak').length); yoz($q('#matn'), 'yozib qo\\'ygan edim'); qat('Bekzod').click(); await kutil(() => $q('.sbnom b').textContent.startsWith('Bekzod') && $q('#matn'));
      const a = [$q('#matn').value, qat('Malika').querySelector('.q2').textContent]; await kut(500); a.push(JSON.parse(localStorage.getItem('qoralama:%d'))['%d'].t); return a""" % (BOT, P[3]))
    await w.bor()
    v2 = await w.js("""await kutil(() => qat('Malika')); const a = [qat('Malika').querySelector('.kim').textContent]; qat('Malika').click(); await kutil(() => $q('#matn')); a.push($q('#matn').value, !!qat('Malika').querySelector('.qorl')); return a""")
    belgi("qoralama: suhbat almashganda va qayta ochilganda saqlanadi, ro'yxatda ko'rinadi", v == ["", "Qoralama:yozib qo'ygan edim", "yozib qo'ygan edim"]
          and v2 == ["Qoralama:", "yozib qo'ygan edim", False], "%s %s" % (v, v2))
    n0 = len(s.yuborildi)
    v = await w.js("""const kir = () => $h('.pufak.kir'); await kutil(() => kir().length); ong(kir()[0]); await kut(40); const a = [bandlar()[0].join('|')]; band('Javob berish').click(); await kut(40);
      a.push(!$q('#javobq').hidden, $q('#javobq .javob span').textContent, document.activeElement.id); return a""")
    await w.rasm("7_javob")
    v2 = await w.js("""const kir = () => $h('.pufak.kir'); const t0 = $q('#javobq .javob span').textContent; tug($q('#matn'), 'Escape'); await kut(30); const a = [$q('#javobq').hidden, $q('#matn').value]; ong(kir()[0]); await kut(30); band('Javob berish').click(); await kut(30);
      tug($q('#matn'), 'Enter'); await kutil(() => $q('#matn').value === '' && $h('.pufak.chiq .javob').length); a.push($q('#javobq').hidden, $h('.pufak.chiq .javob span').map(e => e.textContent).pop() === t0, localStorage.getItem('qoralama:%d'));
      await kut(500); a[4] = localStorage.getItem('qoralama:%d'); return a""" % (BOT, BOT))
    belgi("xabarga javob berish: qaysi xabarga ekani ko'rinadi, Esc bekor qiladi, yuborilgach tozalanadi",
          v == ["Javob berish|Uzatish…|Nusxa olish|Tayyor javob qilib saqlash|Tanlash", True, isinstance(v, list) and v[2], "matn"] and v2 == [True, "yozib qo'ygan edim", True, True, None]
          and len(s.yuborildi) == n0 + 1 and s.yuborildi[-1][0] == P[3] and s.yuborildi[-1][1] == "yozib qo'ygan edim" and s.yuborildi[-1][2], "%s %s %s" % (v, v2, s.yuborildi[-1]))
    v = await w.js("""ong($h('.pufak.kir')[0]); await kut(30); band('Nusxa olish').click(); await kut(30); const a = [window.__nusxa === $h('.pufak.kir')[0].querySelector('.matn').textContent, $q('.xabarcha').textContent];
      const m = $h('.pufak.kir')[0].querySelector('.matn').firstChild, r = document.createRange(); r.setStart(m, 0); r.setEnd(m, 5); getSelection().removeAllRanges(); getSelection().addRange(r);
      ong($h('.pufak.kir')[0]); await kut(30); band('Tanlangan qismidan nusxa olish').click(); await kut(30); a.push(window.__nusxa.length === 5); getSelection().removeAllRanges(); return a""")
    belgi("xabardan va uning tanlangan qismidan nusxa olish", v == [True, "Nusxa olindi", True], "%s" % v)

    # --- bezak, xavfsizlik
    t = "Qalin va qiya https://a.uz/x. Bu yerga bosing yomon havola @sinov_odam t.me/kanal sir kod"
    j = lambda q: (t.index(q), len(q))  # noqa: E731
    ent = [["b", *j("Qalin va qiya")], ["i", *j("qiya")], ["h", *j("Bu yerga"), "https://example.com/?a=1&b=2"], ["h", *j("yomon havola"), "javascript:window.XSS=9"],
           ["m", *j("@sinov_odam")], ["l", *j("t.me/kanal")], ["y", *j("sir")], ["c", *j("kod")]]
    mid = b.baza.max_id()
    b.baza.xabar_yoz([dict(xb(mid + 1, 3, t, ent=ent), date=HOZIR), dict(xb(mid + 2, 3, "<img src=x onerror=window.XSS=5> 😀 qalin", ent=[["b", 35, 5], ["x"], [None, 1, 2], ["b", 30, 9999]]), date=HOZIR)])
    b.baza.c.commit()
    b._bildir([P[3]])
    v = await w.js("""await kutil(() => $h('.matn a').length >= 4); const m = $h('.matn').find(e => e.textContent.startsWith('Qalin')); const s = m.querySelector('.spoyler');
      const a = {matn: m.textContent, b: m.querySelector('b').textContent, i: m.querySelector('b i').textContent, href: [...m.querySelectorAll('a')].map(x => x.getAttribute('href')), izoh: [...m.querySelectorAll('a')].map(x => x.title),
        kod: m.querySelector('code').textContent, sir: getComputedStyle(s).color}; s.click(); a.sir2 = s.classList.contains('ochiq');
      const y = $h('.matn').find(e => e.textContent.startsWith('<img')); a.y = y.textContent; a.img = !!y.querySelector('img'); return a""")
    belgi("matn bezagi: qalin/qiya/kod/yashirin, havolalar; xavfli havola oddiy matn bo'lib qoladi", isinstance(v, dict) and v.get("matn") == t and v.get("b") == "Qalin va qiya"
          and v.get("i") == "qiya" and v.get("href") == ["https://a.uz/x", "https://example.com/?a=1&b=2", "https://t.me/sinov_odam", "https://t.me/kanal"]
          and (v.get("izoh") or [0, 0])[1] == "https://example.com/?a=1&b=2" and v.get("kod") == "kod" and v.get("sir") == "rgba(0, 0, 0, 0)" and v.get("sir2") is True
          and v.get("y") == "<img src=x onerror=window.XSS=5> 😀 qalin" and v.get("img") is False, "%s" % v)

    # --- suhbat ichida qidirish, sana, sarlavha menyusi
    v = await w.js("""qat('Aziz').click(); await kutil(() => $q('.sbnom b').textContent.startsWith('Aziz') && $h('.pufak').length); tug(document.body, 'f', {code: 'KeyF', ctrlKey: true}); await kut(40);
      const a = [document.activeElement === $q('#izla input')]; yoz($q('#izla input'), 'zarafshon'); await kutil(() => $q('.izlas').textContent.includes('/')); a.push($q('.izlas').textContent.trim());
      await kutil(() => $q('.xq.topilgan')); const id1 = $q('.xq.topilgan .ost span[title]').title; tug($q('#izla input'), 'Enter'); await kut(500); a.push($q('.izlas').textContent.trim()); const t = $h('.xq.topilgan'); a.push(t[t.length - 1].querySelector('.ost span[title]').title !== id1 || t.length > 1); return a""")
    await w.rasm("8_izlash")
    v2 = await w.js("""tug($q('#izla input'), 'Enter'); await kut(300); const a = [$q('.izlas').textContent.trim(), $h('#izla .ikon')[0].disabled]; tug($q('#izla input'), 'Enter', {shiftKey: true}); await kut(200); a.push($q('.izlas').textContent.trim());
      yoz($q('#izla input'), 'bunaqasiyoq'); await kutil(() => $q('.izlas').textContent === 'topilmadi'); a.push($q('.izlas').textContent); tug($q('#izla input'), 'Escape'); await kut(40); a.push(!$q('#izla')); return a""")
    belgi("suhbat ichida qidirish: Ctrl+F, sanoq, Enter / Shift+Enter, topilmadi, Esc", v == [True, "1 / 3", "2 / 3", True] and v2 == ["3 / 3", True, "2 / 3", "topilmadi", True], "%s %s" % (v, v2))
    d = time.strftime("%Y-%m-%d", time.localtime(B.och(b.db_yol).execute("SELECT date FROM messages WHERE peer=? ORDER BY id LIMIT 1 OFFSET 12", (P[0],)).fetchone()[0]))
    v = await w.js("""$q('#sbosh .ikon:last-child').click(); await kut(40); const a = [bandlar()[0][1], bandlar()[0].includes('Tanlash')]; band("Sanaga o'tish…").click(); await kut(60); a.push(!!$q('.tv'));
      for (let i = 0; i < 24 && !$q('.tvt [data-k="%s"]'); i++) { $h('.tvh .ikon')[0].click(); await kut(15); } $q('.tvt [data-k="%s"]').click(); await kutil(() => $q('.xq.topilgan')); await kut(200); a.push(!!$q('.xq.topilgan'), !$q('.tv'));
      // suhbatdagi sana belgisidan ham ochiladi, Esc yopadi
      $q('.kunaj button').click(); await kut(60); a.push(!!$q('.tv')); tug(document.activeElement, 'Escape'); await kut(60); a.push(!$q('.tv')); return a""" % (d, d))
    belgi("sanaga o'tish (sarlavhadagi menyudan va sana belgisidan)", v == ["Sanaga o'tish…", False, True, True, True, True, True], "%s" % v)
    v = await w.js("""tug(document.body, 'k', {code: 'KeyK', ctrlKey: true}); await kut(30); const a = [document.activeElement.id]; $q('#tartib').click(); await kut(40); band("Ko'p yozganlar").click(); await kutil(() => $q('.nechta')); a.push(/^\\d+ ta$/.test($q('.nechta').textContent));
      a.push($h('#royxat .qism')[0].textContent); $q('#tartib').click(); await kut(40); band('Oxirgi yozganlar').click(); await kutil(() => !$q('.nechta')); a.push(!$q('.nechta')); return a""")
    belgi("Ctrl+K — umumiy qidiruv; «Ko'p yozganlar» tartibida xabarlar soni ko'rinadi", v == ["q", True, "Jasur Aliyev", True], "%s" % v)

    # --- sozlash: qorong'i mavzu, tor oyna
    await w.js("document.documentElement.dataset.mavzu = 'qorongi'; ong(qat('Jasur')); await kut(40); band(\"Jildga qo'shish\").click(); await kut(80)")
    await w.rasm("9_qorongi")
    await w.js("$q('.kmq').click()")
    await w.cdp("Emulation.setDeviceMetricsOverride", width=620, height=760, deviceScaleFactor=1, mobile=False)
    v = await w.js("""await kut(200); const q = $q('.orqaga'); q.click(); await kut(50); const r = $h('#royxat .qator')[2]; const b = r.getBoundingClientRect();
      r.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2, clientX: 600, clientY: 740})); await kut(40); const m = $q('.km').getBoundingClientRect(); const a = [m.right <= innerWidth && m.bottom <= innerHeight && m.left >= 0];
      $q('.kmq').click(); a.push(document.documentElement.scrollWidth <= innerWidth); return a""")
    belgi("tor oynada ham menyu ekrandan chiqib ketmaydi", v == [True, True], "%s" % v)


async def sahifa_sinovi(b, s, qism):
    w = Sahifa()
    await w.och()
    try:
        b.belgi("ovozsiz", [P[4]], 1)
        await qism(w, b, s)
        v = await w.js("return {xato: window.__xato, xss: window.XSS === undefined, obyekt: document.body.innerText.includes('[object ')}")
        belgi("skript va CSP xatosi yo'q, begona matn kod bo'lib ishlamagan", v == {"xato": [], "xss": True, "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
    finally:
        await w.yop()


async def main():
    os.makedirs(PAPKA)
    if QISM == "ichki":
        baza_sinovi()
    b = tg.Bot(PAPKA, BOT, (1, "x"))
    b._baza_och()
    tarix(b.baza)
    b.men = {"id": BOT, "ism": "Sinov boti", "username": "sinov_bot"}
    b.baza.oqil_asos_qoy(b.baza.max_id())
    b.baza.meta_yoz(yuqori=b.baza.max_id(), boshlangan=1)
    b.baza.c.commit()
    b.yuqori = b.baza.max_id()
    s = Soxta()
    b.client, b.holat = s, "tayyor"
    if QISM == "ichki":
        await ichki_sinov(b, s, [])
    il = I.Ilova(PAPKA, True)
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % PORT, "localhost:%d" % PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", PORT).start()
    if QISM == "ichki":
        await api_sinovi()
    elif EDGE:
        await sahifa_sinovi(b, s, {"royxat": q_royxat, "suhbat": q_suhbat, "yozish": q_yozish}[QISM])
    else:
        print("OGOH: Edge topilmadi — sahifa sinovi o'tkazib yuborildi")
    await r.cleanup()
    b.oq.close()
    b.baza.yop()
    print("NATIJA: %d/%d" % (sum(OK), len(OK)))


def hammasi(fayl=__file__, qismlar=QISMLAR):
    """Qismlarni bir vaqtda ishga tushiradi, natijasini tartib bilan chiqaradi."""
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    t0, jar = time.time(), []
    for q in qismlar:
        f = open(os.path.join(PAPKA, q + ".txt"), "w+", encoding="utf-8")
        buyruq = [sys.executable, "-X", "utf8", "-B", os.path.abspath(fayl), os.path.join(PAPKA, q), "--qism", q]
        jar.append((q, f, subprocess.Popen(buyruq + (["--rasm", RASM] if RASM else []), stdout=f, stderr=subprocess.STDOUT)))
    ok = n = 0
    for q, f, p in jar:
        try:
            p.wait(150)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        f.seek(0)
        t = f.read()
        f.close()
        print("--- %s\n%s" % (q, t.rstrip()))
        r = [x for x in t.splitlines() if x.startswith("NATIJA: ")]
        a, b = map(int, r[-1][8:].split("/")) if r else (0, 1)          # yiqilgan qism — kamida bitta xato
        ok, n = ok + a, n + b
    print("JAMI: %d/%d (%.0f s)" % (ok, n, time.time() - t0))
    return 0 if ok == n else 1


if __name__ == "__main__":
    if QISM:
        asyncio.run(main())
    else:
        sys.exit(hammasi())
