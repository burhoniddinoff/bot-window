# -*- coding: utf-8 -*-
"""Fayllarni kompyuterga yuklab olish (yuklash.py): bo'laklab yuklash, foiz, kutish, uzilish, bekor qilish, nomlar, xavfli turlar,
API va sahifa (ko'rinmas Edge). SOXTA Telegram bilan: tarmoqqa chiqmaydi; fayllar sinov papkasiga tushadi, hech narsa ochilmaydi.
Ishlatish: python yuklash_sinov.py <bo'sh sinov papkasi> [--rasm <papka>] [--qism ichki|sahifa]"""
import asyncio
import datetime
import json
import os
import random
import sys
import time
import types as pytypes

import aiohttp
from aiohttp import web
from telethon import errors, types

import belgi_sinov as S
import fayl_sinov as F
import tahrir_sinov as H
import tugma_sinov as T
import yuklash as Y
from belgi_sinov import P, belgi

B, I, tg, BOT = S.B, S.I, S.tg, S.BOT
QISMLAR = ("ichki", "sahifa")
S.PORT, S.CDP = 9101 + (S.QISM == "sahifa"), 9481
ASOS = "http://127.0.0.1:%d" % S.PORT
KB, MB = 1024, 1024 * 1024
UTC = datetime.timezone.utc
OCHILDI, KORSATILDI = [], []
Y.fayl_och, Y.papkada = OCHILDI.append, KORSATILDI.append         # sinovda dastur ham, papka ham ochilmaydi
MEYOR, Y.YUK_ORA = Y.YUK_ORA, 0.0                                 # bo'laklar orasidagi me'yor alohida sinaladi
_r = random.Random(5)


def hujjat(i, data, nom, mime="application/pdf", qosh=()):
    return types.MessageMediaDocument(document=types.Document(id=i, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), mime_type=mime, size=len(data), dc_id=2,
                                                              attributes=[types.DocumentAttributeFilename(nom)] * bool(nom) + list(qosh)))


class Telegram(H.Telegram):
    """Fayllarni bo'laklab beradi: tezligi, kutish so'rashi va uzilishi buyuriladi."""

    def __init__(self):
        super().__init__()
        self.data, self.kechik, self.yolda, self.kop, self.bolaklar, self.kutsin, self.uzil, self.yomon, self.sekin = {}, 0.004, 0, 0, [], [], 0, None, 0.001
        self.kutish, self.vaqtlar = errors.FloodWaitError, []

    def joyla(self, mid, i, data, nom, **k):
        m = hujjat(mid, data, nom, **k)
        self.data[mid] = data
        return self.qosh(mid, i, "", out=False, media=m)

    def iter_download(self, media, offset=0, limit=None, chunk_size=None, request_size=None, file_size=None):
        assert limit == 1 and chunk_size == request_size == 512 * KB and offset % chunk_size == 0 and file_size == media.document.size
        return self._bolak(media.document.id, offset, chunk_size)

    async def _bolak(self, i, offset, n):
        self.yolda += 1
        self.kop = max(self.kop, self.yolda)
        self.vaqtlar.append(time.monotonic())
        try:
            await asyncio.sleep(self.kechik)
            if self.kutsin:
                raise self.kutish(request=None, capture=self.kutsin.pop(0))
            if self.uzil:
                self.uzil -= 1
                raise ConnectionError("uzildi")
            if self.yomon:
                raise self.yomon
            self.bolaklar.append((i, offset))
            yield self.data[i][offset:offset + n]
        finally:
            self.yolda -= 1

    async def download_media(self, m, file=None, thumb=None, progress_callback=None):
        d = getattr(getattr(m, "media", None), "document", None)
        if d is None or d.id not in self.data:
            return await super().download_media(m, file, thumb)
        data = self.data[d.id]
        for a in range(0, len(data), 128 * KB):
            await asyncio.sleep(self.sekin)
            file.write(data[a:a + 128 * KB])
            if progress_callback:
                progress_callback(min(len(data), a + 128 * KB), len(data))


def yangi(b, s, mid, i, data, nom, tur="file", **k):
    s.joyla(mid, i, data, nom, **k)
    b.baza.xabar_yoz([S.xb(mid, i, None, kind=tur, info={"name": nom, "size": len(data), "mime": k.get("mime", "application/pdf")} if nom else {"size": len(data)})])
    b.baza.c.commit()


async def kutil(shart, s=10.0):
    for _ in range(int(s / 0.01)):
        if shart():
            return True
        await asyncio.sleep(0.01)
    return False


def oqi(yol):
    with open(yol, "rb") as f:
        return f.read()


async def ichki_sinov(b, s):
    papka, hol = b.yuk_papka, lambda i: b._yk[i]["hol"]
    tugadi = lambda *q: kutil(lambda: all(hol(i) in ("tayyor", "xato") for i in q))  # noqa: E731
    katta = _r.randbytes(7 * MB + 12345)
    yangi(b, s, 100001, 1, katta, "Manga 1-bob.pdf")
    foiz = []
    asl = b._bildir
    b._bildir = lambda p: (foiz.append(b._yk[100001]["olindi"]) if 100001 in b._yk else None, asl(p))[1]
    b.yukla(100001)
    ok = await tugadi(100001)
    b._bildir = asl
    i = b._yk[100001]
    belgi("katta fayl uchta bo'lakdan parallel olinadi va baytma-bayt o'sha fayl chiqadi", ok and i["hol"] == "tayyor" and oqi(i["yol"]) == katta and s.kop == 3
          and i["yol"] == os.path.join(papka, "Manga 1-bob.pdf") and sorted(o for _, o in s.bolaklar) == list(range(0, len(katta), 512 * KB)), "%s, %d ta" % (i["hol"], s.kop))
    belgi("foizi oshib boradi va fayl yozilib bo'lguncha vaqtinchalik nomda turadi", foiz == sorted(foiz) and foiz[-1] == len(katta) and not [f for f in os.listdir(papka) if f.endswith(Y.YUK_QOSH)])
    belgi("internetdan kelgani belgilanadi (Windows himoyasi ishlaydi)", oqi(i["yol"] + ":Zone.Identifier") == b"[ZoneTransfer]\r\r\nZoneId=3\r\r\n" or b"ZoneId=3" in oqi(i["yol"] + ":Zone.Identifier"))
    n = len(s.bolaklar)
    b.yukla(100001)
    belgi("ikkinchi marta bosilsa qayta yuklanmaydi", len(s.bolaklar) == n and hol(100001) == "tayyor" and not b._yk_vaz)
    os.remove(i["yol"])
    r = b.yuk_royxat()[0]
    b._yk_bor.clear()
    r2 = b.yuk_royxat()[0]
    x = S.xato_matni(b.yuk_amal, 100001, "och")
    belgi("fayl papkadan o'chirilgan bo'lsa — aytiladi va qayta yuklash mumkin", r["bor"] is not None and r2["bor"] is False and "yo'q" in (x or ""), "%s" % x)
    b.yuk_amal(100001, "qayta")
    await tugadi(100001)
    belgi("qayta yuklash ishlaydi", hol(100001) == "tayyor" and oqi(b._yk[100001]["yol"]) == katta)

    # bir xil nom, zararli va band nomlar
    kich = b"%PDF kichik"
    for k, (mid, nom) in enumerate(((100010, "Manga 1-bob.pdf"), (100011, "..\\..\\Windows\\yomon.pdf"), (100012, "CON.pdf"), (100013, "a" * 300 + ".pdf"), (100014, "nuqta. . .pdf  "))):
        yangi(b, s, mid, 1, kich, nom)
        b.yukla(mid)
    await tugadi(100010, 100011, 100012, 100013, 100014)
    q = [os.path.basename(b._yk[m]["yol"] or "?") for m in range(100010, 100015)]
    belgi("bir xil nomli fayl ustidan yozilmaydi; nomdagi yo'l va taqiqlangan nomlar tozalanadi", q[0] == "Manga 1-bob (2).pdf" and all(os.path.dirname(b._yk[m]["yol"]) == papka for m in range(100010, 100015))
          and q[2] != "CON.pdf" and len(q[3]) < 160 and q[3].endswith(".pdf") and all(hol(m) == "tayyor" for m in range(100010, 100015)), "%s" % [x[:24] for x in q])
    belgi("kichik fayl oddiy yo'l bilan olinadi", oqi(b._yk[100010]["yol"]) == kich)

    # kutish so'ralishi va uzilish
    o = _r.randbytes(4 * MB)
    yangi(b, s, 100020, 2, o, "kutish.zip")
    s.kutsin, s.kop = [1], 0
    t = time.monotonic()
    b.yukla(100020)
    await tugadi(100020)
    belgi("Telegram kutishni so'rasa kutiladi va yuklash davom etadi", hol(100020) == "tayyor" and oqi(b._yk[100020]["yol"]) == o and 1.3 < time.monotonic() - t < 6, "%.1f s" % (time.monotonic() - t))
    # me'yor: birga yuklanayotgan fayllarga umumiy; chegaraga urilsa sekinlashadi, keyin o'zi tiklanadi
    Y.YUK_ORA = b._yk_ora = 0.06
    for mid in (100024, 100025):
        yangi(b, s, mid, 2, o, "me'yor %d.zip" % mid)
    s.vaqtlar = []
    b.yukla(100024)
    b.yukla(100025)
    await tugadi(100024, 100025)
    v = s.vaqtlar[-1] - s.vaqtlar[0]
    belgi("bo'laklar me'yor bilan so'raladi va bu me'yor birga yuklanayotgan fayllarga umumiy", MEYOR >= 0.08 and len(s.vaqtlar) == 16 and 0.89 <= v < 2.5 and hol(100024) == hol(100025) == "tayyor", "%d ta, %.2f s" % (len(s.vaqtlar), v))
    s.kutish, s.kutsin = errors.FloodPremiumWaitError, [1]
    yangi(b, s, 100026, 2, o, "tezlik chegarasi.zip")
    b.yukla(100026)
    await tugadi(100026)
    v = [hol(100026), round(b._yk_ora, 3)]
    s.kutish = errors.FloodWaitError
    b._yk_ok -= 20
    yangi(b, s, 100027, 2, o, "tiklanish.zip")
    b.yukla(100027)
    await tugadi(100027)
    belgi("tezlik chegarasiga urilsa (FLOOD_PREMIUM_WAIT ham) fayl to'xtab qolmaydi: sekinlashadi, birozdan keyin o'z tezligiga qaytadi", v == ["tayyor", 0.09] and 0.06 <= b._yk_ora < 0.07 and oqi(b._yk[100026]["yol"]) == o, "%s, keyin %.3f" % (v, b._yk_ora))
    Y.YUK_ORA = b._yk_ora = 0.0
    yangi(b, s, 100021, 2, o, "uzoq kutish.zip")
    s.kutsin = [900]
    b.yukla(100021)
    await tugadi(100021)
    belgi("juda uzoq kutish so'ralsa xato ko'rsatiladi va yarim fayl qolmaydi", hol(100021) == "xato" and "15 daqiqa" in b._yk[100021]["xato"] and not [f for f in os.listdir(papka) if f.endswith(Y.YUK_QOSH)], b._yk[100021]["xato"])
    s.kutsin = []
    b.yuk_amal(100021, "qayta")
    await tugadi(100021)
    belgi("«Qayta urinish» — shu faylni yangidan yuklaydi", hol(100021) == "tayyor")
    yangi(b, s, 100022, 2, o, "uzilish.zip")
    s.uzil = 2
    b.yukla(100022)
    await tugadi(100022)
    belgi("aloqa qisqa uzilsa yuklash o'zi davom etadi", hol(100022) == "tayyor" and oqi(b._yk[100022]["yol"]) == o)
    yangi(b, s, 100023, 2, o, "oddiy yol.zip")
    s.yomon = errors.RPCError(request=None, message="LIMIT_INVALID", code=400)
    b.yukla(100023)
    await tugadi(100023)
    s.yomon = None
    belgi("bo'laklab bo'lmasa oddiy usulda olinadi", hol(100023) == "tayyor" and oqi(b._yk[100023]["yol"]) == o)

    # navbat, bekor qilish
    s.kechik = 0.05
    for k in range(4):
        yangi(b, s, 100030 + k, 3, o, "navbat %d.zip" % k)
        b.yukla(100030 + k)
    await asyncio.sleep(0.12)
    ho = [hol(100030 + k) for k in range(4)]
    b.yuk_amal(100030, "bekor")
    b.yuk_amal(100032, "bekor")
    await asyncio.sleep(0.05)
    ho2 = [b._yk.get(100030 + k, {}).get("hol") for k in range(4)]
    s.kechik = 0.001
    await tugadi(100031, 100033)
    f = os.listdir(papka)
    belgi("bir vaqtda ikkitasi yuklanadi, qolgani navbatda; bekor qilingani o'rniga keyingisi boshlanadi", ho == ["yuklanmoqda", "yuklanmoqda", "navbat", "navbat"] and ho2 == [None, "yuklanmoqda", None, "yuklanmoqda"]
          and "navbat 0.zip" not in f and "navbat 0.zip" + Y.YUK_QOSH not in f and "navbat 2.zip" not in f and "navbat 1.zip" in f and "navbat 3.zip" in f, "%s %s" % (ho, ho2))

    # oldin ochib ko'rilgan fayl, rasm, nomsiz media
    yangi(b, s, 100040, 4, o, "kordim.pdf")
    y = await b.fayl(100040)
    n = len(s.bolaklar)
    b.yukla(100040)
    await tugadi(100040)
    belgi("ilovada ochib ko'rilgan fayl qayta yuklanmaydi — nusxasi olinadi", oqi(b._yk[100040]["yol"]) == o == oqi(y[0]) and len(s.bolaklar) == n and b._fayl_hol == {})
    s.qosh(100041, 4, "", out=False, media=types.MessageMediaPhoto(photo=types.Photo(id=1, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, sizes=[types.PhotoSize("y", 1280, 960, 4000)])))
    b.baza.xabar_yoz([S.xb(100041, 4, None, kind="photo", info={"w": 1280, "h": 960}), S.xb(100042, 4, "matn")])
    b.baza.c.commit()
    b.yukla(100041)
    await tugadi(100041)
    belgi("rasm ham yuklanadi: nomi turi, sanasi va raqami bilan", hol(100041) == "tayyor" and os.path.basename(b._yk[100041]["yol"]).startswith("rasm ") and b._yk[100041]["yol"].endswith("100041.jpg") and oqi(b._yk[100041]["yol"]) == H.RASM, os.path.basename(b._yk[100041]["yol"] or ""))
    x = [S.xato_matni(b.yukla, 100042), S.xato_matni(b.yukla, 999999), S.xato_matni(b.yuk_amal, 999999, "och"), S.xato_matni(b.yuk_amal, 100041, "portla")]
    yangi(b, s, 100043, 4, o, "ketgan.pdf")
    del s.xabar[100043]
    b.yukla(100043)
    await tugadi(100043)
    belgi("faylsiz xabar va noto'g'ri buyruq rad etiladi, o'chirilgan xabar sababi aytiladi", all(x) and hol(100043) == "xato" and "o'chirilgan" in b._yk[100043]["xato"], "%s" % x)
    # tarix faylidan ochilgan yoki tarmoq yo'q payt: bot ulanmagan, lekin fayl shu kompyuterda bor
    b._yk.pop(100040)
    os.remove(os.path.join(papka, "kordim.pdf"))
    asl, b.client, b.holat = b.client, None, "token"
    b.yukla(100040)
    await tugadi(100040)
    y2, x2 = await b.fayl(100040), S.xato_matni(b.yukla, 100043)
    k = b.kesh_idlar()
    b.client, b.holat = asl, "tayyor"
    belgi("bot ulanmagan bo'lsa ham shu kompyuterda bori ochiladi va saqlanadi, yo'g'i — «ulanmagan»", hol(100040) == "tayyor" and oqi(b._yk[100040]["yol"]) == o and y2[0] == y[0] and k.get(100040, 0) & 2 and 100043 not in k and "ulan" in (x2 or ""), "%s %s" % (x2, k))

    # ochish: xavfli turlar ochilmaydi
    OCHILDI.clear()
    KORSATILDI.clear()
    yangi(b, s, 100050, 5, b"MZ", "o'yin.pdf.EXE", mime="application/octet-stream")
    b.yukla(100050)
    await tugadi(100050)
    x = S.xato_matni(b.yuk_amal, 100050, "och")
    b.yuk_amal(100050, "papka")
    b.yuk_amal(100010, "och")
    r = {i["id"]: i for i in b.yuk_royxat()}
    belgi("dastur bo'lib ishga tushadigan fayl ochilmaydi, faqat papkada ko'rsatiladi; oddiysi ochiladi", "dastur" in (x or "") and KORSATILDI == [b._yk[100050]["yol"]] and OCHILDI == [b._yk[100010]["yol"]]
          and r[100050]["xavfli"] and not r[100010]["xavfli"], "%s" % x)

    # diskda joy
    asl = Y.shutil.disk_usage
    Y.shutil.disk_usage = lambda p: pytypes.SimpleNamespace(free=200 * MB)
    yangi(b, s, 100060, 5, o, "sigmaydi.zip")
    b.yukla(100060)
    await tugadi(100060)
    Y.shutil.disk_usage = asl
    belgi("diskda joy yetmasa boshlanmaydi va sababi aytiladi", hol(100060) == "xato" and "joy yetmaydi" in b._yk[100060]["xato"], b._yk[100060]["xato"])

    # ilova yopilishi va qayta ochilishi
    s.kechik = 0.3
    yangi(b, s, 100070, 5, o, "yarim.zip")
    b.yukla(100070)
    await asyncio.sleep(0.4)
    yarim = [f for f in os.listdir(papka) if f.endswith(Y.YUK_QOSH)]
    vaz = b._yuk_toxta()
    for v in vaz:
        v.cancel()
    await asyncio.gather(*vaz, return_exceptions=True)
    h1 = hol(100070)
    s.kechik = 0.001
    b.yuk_amal(100060, "olib")
    b2 = tg.Bot(S.PAPKA, BOT, (1, "x"))
    b2.yuk_papka = papka
    b2._baza_och()
    r = {i["id"]: i for i in b2.yuk_royxat()}
    belgi("ilova yopilsa yarim fayl o'chadi; keyingi ochilishda ro'yxat joyida, to'xtagani belgilanadi", len(yarim) == 1 and h1 == "navbat" and not [f for f in os.listdir(papka) if f.endswith(Y.YUK_QOSH)]
          and r[100070]["hol"] == "xato" and "yopilgani" in r[100070]["xato"] and r[100001]["hol"] == "tayyor" and r[100001]["bor"] and 100060 not in r, "%s %s" % (h1, r[100070]))
    b2.oq.close()
    b2.baza.yop()
    b.yuk_amal(0, "tozala")
    belgi("«Ro'yxatni tozalash» fayllarga tegmaydi", [i["hol"] for i in b.yuk_royxat()] == ["navbat"] and os.path.isfile(os.path.join(papka, "Manga 1-bob.pdf")))
    b._yuk_yurit()
    await tugadi(100070)
    belgi("navbatda turgani aloqa qaytganda o'zi boshlanadi", hol(100070) == "tayyor")
    b.holat = "xato"
    x = S.xato_matni(b.yukla, 100001)
    b.holat = "tayyor"
    belgi("ulanmagan paytda yuklab bo'lmasligi aytiladi", bool(x), "%s" % x)


async def api_sinovi(b, s):
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async def J(yol, body=None):
            async with (h.get(ASOS + yol) if body is None else h.post(ASOS + yol, json=body)) as r:
                t = await r.read()
                return r.status, (json.loads(t) if t[:1] == b"{" else t)
        o = _r.randbytes(3 * MB)
        yangi(b, s, 100100, 6, o, "api.pdf")
        s.kechik = 0.03
        s1, d1 = await J("/api/yukla", {"bot": BOT, "id": 100100})
        s2, d2 = await J("/api/kut?bot=%d&rev=0" % BOT)
        await kutil(lambda: b._yk[100100]["hol"] == "tayyor")
        s3, d3 = await J("/api/kut?bot=%d&rev=0" % BOT)
        belgi("API: yuklash boshlanadi, holati oynaga boradi", (s1, s2, s3) == (200, 200, 200) and d1["yuk"][0]["id"] == 100100 and d2["yuk"][0]["hol"] in ("navbat", "yuklanmoqda") and d3["yuk"][0]["hol"] == "tayyor"
              and d3["yuk"][0]["bot"] == BOT and d3["yuk"][0]["bor"], "%s" % d3["yuk"][0])
        KORSATILDI.clear()
        await J("/api/yukla", {"bot": BOT, "id": 100100, "amal": "papka"})
        s4, _ = await J("/api/yukla", {"bot": BOT, "amal": "joy"})
        kod = [(await J("/api/yukla", y))[0] for y in ({"bot": BOT}, {"bot": BOT, "id": "x"}, {"bot": BOT, "id": 5}, {"bot": BOT, "id": 5, "amal": "och"}, {"bot": 5, "id": 5})]
        belgi("API: papkada ko'rsatish; noto'g'ri so'rovlar rad etiladi", KORSATILDI == [b._yk[100100]["yol"], b.yuk_papka] and s4 == 200 and all(k in (400, 404) for k in kod), "%s" % kod)
        o = _r.randbytes(12 * MB)
        yangi(b, s, 100101, 6, o, "korish.pdf")
        s.kechik = 0.1
        t = asyncio.ensure_future(J("/api/fayl?bot=%d&id=100101" % BOT))
        r = []
        for _ in range(30):
            await asyncio.sleep(0.03)
            r.append((await J("/api/fayl_hol?bot=%d&id=100101" % BOT))[1])
        st, ich = await t
        k = [x["olindi"] for x in r if x["olindi"] is not None]
        belgi("API: ochib ko'rilayotgan faylning foizi ham beriladi", st == 200 and ich == o and len(k) > 3 and k == sorted(k) and max(k) > 0 and next(x for x in r if x["olindi"])["hajm"] == len(o), "%s" % k[-3:])
        s.kechik = 0.001
        async with aiohttp.ClientSession() as h2:
            async with h2.post(ASOS + "/api/yukla", json={"bot": BOT, "id": 100100}) as q:
                belgi("API: belgisiz (boshqa saytdan bo'lishi mumkin) so'rov rad etiladi", q.status == 403)


YORDAM = """
  window.fk = nom => $h('.fayl').find(e => e.querySelector('.faylm b').textContent === nom);
  window.fh = e => e && [[...e.classList].filter(c => ['ketadi', 'bor', 'xato'].includes(c)).join(), e.querySelector('.faylh').textContent, e.querySelector('.fayli').title, [...e.querySelectorAll('.fayla button')].map(b => b.textContent)];
  window.xt = () => { const e = $q('.xabarcha'); return e && [[...e.querySelectorAll('b, small')].map(x => x.textContent), [...e.querySelectorAll('.xbt button')].map(x => x.textContent)]; };
  window.och = async nom => { qat(nom).click(); await kutil(() => $q('#sbosh') && $q('#sbosh').textContent.includes(nom) && $h('.xq').length); await kut(60); };
"""


def rasm_media(i, w=1280, b=960):
    return types.MessageMediaPhoto(photo=types.Photo(id=i, access_hash=1, file_reference=b"r", date=datetime.datetime.now(UTC), dc_id=2, sizes=[types.PhotoSize("y", w, b, 4000)]))


async def sahifa_sinovi(b, s, w, il, b2):
    bosh = 100200                                                        # Dilnoza bilan suhbat: PDF, dastur, katta video, rasm
    pdf, exe = _r.randbytes(6 * MB), b"MZ" * 400
    yangi(b, s, bosh, 1, pdf, "Shartnoma va narxlar 2026.pdf")
    yangi(b, s, bosh + 1, 1, exe, "dastur.exe", mime="application/octet-stream")
    s.qosh(bosh + 2, 1, "", out=False, media=rasm_media(7))
    b.baza.xabar_yoz([S.xb(bosh + 2, 1, None, kind="photo", info={"w": 1280, "h": 960, "thumb": 1})])
    b.baza.c.commit()
    s.kechik = 0.6
    belgi("sahifa ochildi", await w.bor())
    await w.js("await och('Dilnoza')")
    v = await w.js("return [fh(fk('Shartnoma va narxlar 2026.pdf')), fh(fk('dastur.exe')), $q('#yukt').hidden, $h('#botbosh .ikon').filter(e => !e.hidden).length]")
    belgi("fayl kartasi: nomi, hajmi, yuklab olish belgisi; tepadagi tugma hali yo'q", v == [["", "6,0 MB · yuklab olish", "Yuklab olish", []], ["", "800 B · yuklab olish", "Yuklab olish", []], True, 2], "%s" % v)
    await w.rasm("1_fayl")
    # yuklanayotganda
    v = await w.js("""const k = fk('Shartnoma va narxlar 2026.pdf'); k.click(); await kutil(() => k.classList.contains('ketadi') && /%/.test(k.textContent)); const a = fh(k);
      await kutil(() => { const n = parseInt(k.querySelector('.faylh').textContent); return n > 20 && n < 90; }); const y = k.querySelector('.hly'), t = $q('#yukt'); return [a, fh(k)[1], !!y, +y.getAttribute('stroke-dashoffset') < +y.getAttribute('stroke-dasharray'),
        t.hidden, t.classList.contains('ketadi'), t.title, getComputedStyle(k.querySelector('.hl')).animationName, $h('.fayl').includes(k)]""")
    await w.rasm("2_ketmoqda")
    belgi("bosilsa yuklanadi: foizi, qancha tushgani, tezligi va halqasi ko'rinadi; tepadagi tugma paydo bo'ladi", isinstance(v, list) and v[0][0] == "ketadi" and v[0][2] == "Yuklashni bekor qilish" and " / 6,0 MB" in v[1] and v[1].endswith("/s") and v[2:4] == [True, True]
          and v[4:6] == [False, True] and v[6].startswith("Yuklanmoqda: 1 ta fayl, ") and v[7] == "aylan" and v[8], "%s" % v)
    v = await w.js("""const k = fk('Shartnoma va narxlar 2026.pdf'); await kutil(() => k.classList.contains('bor'), 9000); await kutil(() => xt()); const t = $q('#yukt'); return [fh(k), xt(), t.classList.contains('ketadi'), t.classList.contains('yangi'), t.title]""")
    joy = "Yuklanmalar › Bot oynasi"
    belgi("tugagach: «yuklangan», «Ochish» va «Papkada ko'rsatish»; xabarnomada papkasi yoziladi", v == [["bor", "6,0 MB · yuklangan", "Ochish", ["Ochish", "Papkada ko'rsatish"]], [["Shartnoma va narxlar 2026.pdf", "Yuklandi: " + joy], ["Ochish", "Papkada ko'rsatish"]], False, True, "Yuklanmalar (Ctrl+J)"], "%s" % v)
    await w.rasm("3_yuklandi")
    OCHILDI.clear(), KORSATILDI.clear()
    v = await w.js("""const k = fk('Shartnoma va narxlar 2026.pdf'); $h('.xbt button')[0].click(); await kut(250); const a = !!$q('.xabarcha'); k.querySelectorAll('.fayla button')[1].click(); await kut(200); k.click(); await kut(250); return a""")
    yol = b._yk[bosh]["yol"]
    belgi("«Ochish» faylni ochadi, «Papkada ko'rsatish» papkasini; kartaning o'zi bosilsa ham ochiladi", v is False and OCHILDI == [yol, yol] and KORSATILDI == [yol] and oqi(yol) == pdf, "%s %s" % (len(OCHILDI), len(KORSATILDI)))
    v = await w.js("""const k = fk('dastur.exe'); k.click(); await kutil(() => k.classList.contains('bor')); await kutil(() => xt()); const x = xt(); k.click(); await kut(250); return [fh(k), x]""")
    belgi("dastur fayli ochilmaydi, faqat papkada ko'rsatiladi", v == [["bor", "800 B · yuklangan", "Papkada ko'rsatish", ["Papkada ko'rsatish"]], [["dastur.exe", "Yuklandi: " + joy], ["Papkada ko'rsatish"]]] and len(OCHILDI) == 2 and KORSATILDI[-1] == b._yk[bosh + 1]["yol"], "%s" % v)

    # oynacha
    zip_ = _r.randbytes(9 * MB)
    yangi(b, s, bosh + 3, 2, zip_, "Rasmlar to'plami.zip", mime="application/zip")
    b._bildir({P[2]})
    b2.yuk_papka = b.yuk_papka
    yangi(b2, s, 700, 3, _r.randbytes(5 * MB), "Boshqa botdagi hujjat.docx", mime="application/msword")
    v = await w.js("""await och('Jasur'); const k = await kutil(() => fk("Rasmlar to'plami.zip")); k.click(); await fetch('/api/yukla', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-Bot-Oyna': '1'}, body: JSON.stringify({bot: 1000000002, id: 700})});
      $q('#yukt').click(); await kutil(() => $h('.yukel').length === 4 && $h('.yukel .yukc i').length === 2 && $h('.yukel .yukh').slice(0, 2).every(e => /%/.test(e.textContent)));
      return [$h('.yukel').map(e => e.querySelector('b').textContent), $h('.yukel .yukh').map(e => e.textContent), $q('.yukp footer b').textContent, document.activeElement.id, $q('#yukt').getAttribute('aria-expanded')]""")
    await w.rasm("4_oynacha")
    belgi("tugma «Yuklanmalar» oynachasini ochadi: yuklanayotganlari tepada, hamma botlarniki, papkaning to'liq yo'li", isinstance(v, list) and sorted(v[0][:2]) == ["Boshqa botdagi hujjat.docx", "Rasmlar to'plami.zip"] and v[0][2:] == ["dastur.exe", "Shartnoma va narxlar 2026.pdf"]
          and all("%" in x and " MB" in x for x in v[1][:2]) and any("@ikkinchi_bot" in x for x in v[1][:2]) and v[1][3] == "6,0 MB · " + joy + " · @sinov_bot" and v[2] == b.yuk_papka and v[3] == "yukp" and v[4] == "true", "%s" % v)
    a = await w.js("return $h('.yukel .yukh').slice(0, 2).map(e => parseInt(e.textContent))")
    await asyncio.sleep(1.2)
    v = await w.js("return $h('.yukel .yukh').slice(0, 2).map(e => parseInt(e.textContent) || 100)")
    belgi("boshqa botning fayli ham joyida yangilanib boradi", all(y > x for x, y in zip(a, v)), "%s -> %s" % (a, v))
    v = await w.js("""const k = $h('.yukel').find(e => e.textContent.includes("Rasmlar to'plami")); k.querySelector('[title="Bekor qilish"]').click(); await kutil(() => $h('.yukel').length === 3); await kut(200); return [fh(fk("Rasmlar to'plami.zip"))[0], !!$q('.xabarcha')]""")
    belgi("oynachadan bekor qilinsa yo'qoladi, kartasi avvalgi holiga qaytadi", v == ["", False] and bosh + 3 not in b._yk and not [f for f in os.listdir(b.yuk_papka) if f.startswith("Rasmlar")], "%s" % v)
    v = await w.js("""await kutil(() => !$h('.yukc').length, 9000); const e = $h('.yukel').find(x => x.textContent.includes('dastur.exe')); e.querySelector('[title*="olib tashlash"]').click(); await kutil(() => $h('.yukel').length === 2); const a = $h('.yukel b').map(x => x.textContent), x = !!$q('.xabarcha');
      tug(document.activeElement, 'Escape'); await kut(50); const y = !$q('#yukp'); $q('#yukt').click(); await kut(50); const f = !!$q('#yukp'); $q('#suhbat').dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); await kut(50); return [a, x, y, f, !$q('#yukp')]""")
    belgi("ro'yxatdan olib tashlansa fayl qoladi; oynacha ochiqligida alohida xabarnoma chiqmaydi; Esc va tashqarisi bosilsa yopiladi", v == [["Boshqa botdagi hujjat.docx", "Shartnoma va narxlar 2026.pdf"], False, True, True, True] and os.path.isfile(os.path.join(b.yuk_papka, "dastur.exe")), "%s" % v)

    # xato va qayta urinish
    s.yomon = errors.RPCError(request=None, message="FILE_ID_INVALID", code=400)
    asl, s.download_media = s.download_media, lambda *a, **k: _yiqil()
    v = await w.js("""const k = fk("Rasmlar to'plami.zip"); k.click(); await kutil(() => k.classList.contains('xato'), 9000); await kutil(() => xt()); return [fh(k), $q('.xabarcha').textContent, xt()[1]]""")
    await w.rasm("5_xato")
    s.yomon, s.download_media, s.kechik = None, asl, 0.002
    belgi("yuklanmasa sababi kartaning o'zida va xabarnomada; «Qayta urinish» bor", isinstance(v, list) and v[0][0] == "xato" and v[0][2] == "Qayta urinish" and len(v[0][1]) > 8 and "yuklanmadi" in v[1] and v[2] == ["Qayta urinish"], "%s" % v)
    v = await w.js("""$q('.xbt button').click(); const k = fk("Rasmlar to'plami.zip"); await kutil(() => k.classList.contains('bor'), 9000); return fh(k)""")
    belgi("«Qayta urinish» bosilsa yuklanib bo'ladi", isinstance(v, list) and v[0] == "bor" and oqi(b._yk[bosh + 3]["yol"]) == zip_, "%s" % v)
    os.remove(b._yk[bosh + 3]["yol"])
    b._yk_bor.clear()
    b._bildir(())
    v = await w.js("""const k = fk("Rasmlar to'plami.zip"); await kutil(() => !k.classList.contains('bor'), 6000); return fh(k)""")
    belgi("papkadan o'chirilgan fayl yana «yuklab olish» bo'lib turadi", v == ["", "9,0 MB · yuklab olish", "Yuklab olish", []], "%s" % v)

    # «Rasm va fayllar» ustuni, menyu, ko'rgich
    v = await w.js("""await och('Dilnoza'); $q('#mediat').click(); await kutil(() => $h('.mtab button').length); $h('.mtab button').find(e => e.textContent.startsWith('Fayl')).click(); await kutil(() => $h('.mf').length === 2); const e = $h('.mf').find(x => x.textContent.includes('Shartnoma'));
      return [e.classList.contains('bor'), e.querySelector('.faylh').textContent, [...e.querySelectorAll('.fayla button')].map(x => x.textContent)]""")
    await w.rasm("6_ustun")
    belgi("«Rasm va fayllar» ustunida ham shu holat", isinstance(v, list) and v[0] is True and v[1].startswith("6,0 MB · Dilnoza Saidova · ") and v[2] == ["Ochish", "Papkada ko'rsatish"], "%s" % v)
    v = await w.js("""$q('#mediat').click(); const r = $q('.rasmq'); ong(r.closest('.pufak')); await kut(40); $h('.xabarcha').forEach(e => e.remove()); band('Rasmni saqlash').click(); await kutil(() => xt() && /Yuklandi/.test(xt()[0][1])); const a = xt(); ong(r.closest('.pufak')); await kut(40); band('Rasmni saqlash').click(); await kut(150); return [a, xt()]""")
    nom = os.path.basename(b._yk[bosh + 2]["yol"])
    belgi("rasm menyudan saqlansa ham papkasi aytiladi; ikkinchi marta — «allaqachon yuklangan»", v == [[[nom, "Yuklandi: " + joy], ["Ochish", "Papkada ko'rsatish"]], [[nom, "Allaqachon yuklangan: " + joy], ["Ochish", "Papkada ko'rsatish"]]], "%s" % v)

    # ko'rgich: kelguncha foizi
    vid = _r.randbytes(4 * MB)
    yangi(b, s, bosh + 5, 4, vid, "video.mp4", tur="video", mime="video/mp4", qosh=[types.DocumentAttributeVideo(duration=60, w=1280, h=720, supports_streaming=True)])
    b.baza.c.execute("UPDATE messages SET info=? WHERE id=?", (json.dumps({"w": 1280, "h": 720, "dur": 60, "size": len(vid), "name": "video.mp4"}), bosh + 5))
    b.baza.c.commit()
    s.kechik = 0.5
    v = await w.js("""await och('Sardor'); $q('.ijro').click(); const e = await kutil(() => $q('.olinish') && !$q('.olinish').hidden && /%/.test($q('.olinish').textContent) && $q('.olinish'), 8000); const a = e && e.textContent; const y = $q('.korgich .yukt'); return [a, y.title, y.tagName]""")
    await w.rasm("7_korgich")
    belgi("katta video ochilayotganda qanchasi kelgani ko'rinadi", isinstance(v, list) and " / 4,0 MB" in (v[0] or "") and v[1] == "Kompyuterga yuklab olish (Ctrl+S)" and v[2] == "BUTTON", "%s" % v)
    s.kechik = 0.002
    v = await w.js("tug(document.body, 'Escape'); await kut(80); return [!$q('.korgich'), !$q('.olinish')]")
    belgi("ko'rgich yopilsa sanash ham to'xtaydi", v == [True, True], "%s" % v)

    # bot ulanmagan: shu kompyuterda bori ko'rinadi, yo'g'i bosilmaydi
    b.holat, b.xato = "token", "sinov"
    b._bildir(())
    v = await w.js("""await kutil(() => $q('#skan .ogoh, #skan .skan')); await och('Dilnoza'); const p = fk('Shartnoma va narxlar 2026.pdf'); await och('Jasur'); const z = fk("Rasmlar to'plami.zip"); return [p.classList.contains('bor'), z.querySelector('.fayli').disabled, z.querySelector('.fayli').title, z.querySelector('.faylh').textContent]""")
    belgi("bot ulanmaganda: yuklangani ochiladi, yo'g'i bosilmaydi", v == [True, True, "Bot ulanmagan", "9,0 MB"], "%s" % v)
    b.holat, b.xato = "tayyor", None
    b._bildir(())


async def _yiqil():
    raise errors.RPCError(request=None, message="FILE_ID_INVALID", code=400)


async def main():
    os.makedirs(S.PAPKA)
    b, s0 = H.yangi_bot()
    s = Telegram()
    b.client = s
    b.yuk_papka = os.path.join(S.PAPKA, "Yuklanmalar", "Bot oynasi")
    if S.QISM == "ichki":
        await ichki_sinov(b, s)
    il = I.Ilova(S.PAPKA, True)
    il.yuk_papka = b.yuk_papka
    il.botlar = {BOT: b}
    il.hostlar = {"127.0.0.1:%d" % S.PORT, "localhost:%d" % S.PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", S.PORT).start()
    if S.QISM == "ichki":
        await api_sinovi(b, s)
    elif S.EDGE:
        b2 = tg.Bot(S.PAPKA, BOT + 1, (1, "x"))
        b2._baza_och()
        S.tarix(b2.baza)
        b2.men, b2.client, b2.holat = {"id": BOT + 1, "ism": "Ikkinchi bot", "username": "ikkinchi_bot"}, s, "tayyor"
        il.botlar[BOT + 1] = b2
        w = T.Sahifa()
        await w.och()
        await w.cdp("Page.addScriptToEvaluateOnNewDocument", source=YORDAM)
        try:
            await sahifa_sinovi(b, s, w, il, b2)
            v = await w.js("return {xato: window.__xato, obyekt: document.body.innerText.includes('[object ')}")
            belgi("skript va CSP xatosi yo'q", v == {"xato": [], "obyekt": False} and not w.buyruq_xato, "%s %s" % (v, w.buyruq_xato))
        finally:
            await w.yop()
        b2._bildir(())
        await b2.toxta()
    b._bildir(())
    await r.cleanup()
    await b.toxta()
    print("NATIJA: %d/%d" % (sum(S.OK), len(S.OK)))


if __name__ == "__main__":
    if S.QISM:
        asyncio.run(main())
    else:
        sys.exit(S.hammasi(__file__, QISMLAR))
