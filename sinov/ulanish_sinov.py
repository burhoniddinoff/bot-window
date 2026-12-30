# -*- coding: utf-8 -*-
"""Birinchi ulanish muvaffaqiyatsiz bo'lsa ilova o'zi qayta urinishini sinaydi (kompyuter yonganda internet hali yo'q bo'lgan hol).
SOXTA Telegram bilan ishlaydi: tarmoqqa chiqmaydi. Ishlatish: python ulanish_sinov.py <bo'sh sinov papkasi>"""
import asyncio
import json
import os
import shutil
import sys
import time

_LOYIHA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # loyiha papkasi
sys.path.insert(0, _LOYIHA)
import aiohttp  # noqa: E402
from aiohttp import web  # noqa: E402
from telethon import errors, types  # noqa: E402

import soxta_sinov as SS  # noqa: E402  (soxta Telegram; vaqtni ham tezlashtiradi)
import ilova as I  # noqa: E402
import tarix as TX  # noqa: E402
import tg  # noqa: E402

PAPKA = os.path.abspath(sys.argv[1])
BOT, PORT = SS.BOT, 8969
belgi, kut = SS.belgi, SS.kut


class Mijoz(SS.Soxta):
    """TelegramClient o'rnida: ulanish navbatdagi xatoni beradi yoki ulanadi."""
    xatolar = []            # connect() beradigan xatolar navbati
    kirish = []             # is_user_authorized() / get_me() beradigan xatolar yoki javoblar
    urinish = []            # connect() chaqirilgan vaqtlar
    nusxa = []

    def __init__(self, sess, api_id, api_hash, **k):
        super().__init__(300)
        self.ulangan, self.token = False, None
        Mijoz.nusxa.append(self)

    async def connect(self):
        Mijoz.urinish.append(time.monotonic())
        await asyncio.sleep(0.01)
        if Mijoz.xatolar:
            raise Mijoz.xatolar.pop(0)
        self.ulangan = True

    def is_connected(self):
        return self.ulangan

    async def disconnect(self):
        self.ulangan = False

    async def is_user_authorized(self):
        if Mijoz.kirish and Mijoz.kirish[0] is False:
            Mijoz.kirish.pop(0)
            return False
        return True

    async def sign_in(self, bot_token):
        self.token = int(bot_token.split(":")[0])

    async def get_me(self):
        if Mijoz.kirish:
            raise Mijoz.kirish.pop(0)
        return types.User(id=BOT, bot=True, first_name="Sinov boti", username="sinov_bot", photo=types.UserProfilePhoto(photo_id=777, dc_id=2))

    def add_event_handler(self, f, ev):
        pass


def tozala():
    Mijoz.xatolar, Mijoz.kirish, Mijoz.urinish = [], [], []


async def yangi_ilova():
    """Bitta boti bor ilova: xuddi ishga tushgandagidek — sessiya fayli bor, ulanish fonda boshlanadi."""
    il = I.Ilova(PAPKA, True)
    il.api = (1, "x")
    il.boshla()
    return il, il.botlar[BOT]


async def main():
    shutil.rmtree(PAPKA, ignore_errors=True)
    os.makedirs(PAPKA)
    open(os.path.join(PAPKA, "%d.session" % BOT), "ab").close()
    tg.TelegramClient = Mijoz
    I.QAYTA_BOSH, I.QAYTA_ENG = 0.3, 1.0

    # 1. internet yo'q paytda ishga tushdi: uch marta ulanmadi, to'rtinchisida ulandi
    tozala()
    Mijoz.xatolar = [ConnectionError("tarmoq yo'q"), OSError(11001, "getaddrinfo failed"), asyncio.TimeoutError()]
    il, b = await yangi_ilova()
    kutyapti = await kut(lambda: b.holat == "xato" and b.qayta > time.time(), 5)
    q = b.qisqa()
    belgi("ulanmadi: holat «xato», qayta urinish vaqti belgilangan", kutyapti and q["qayta"] > 0 and "Internetni tekshiring" in (q["xato"] or ""), "%s" % q)
    ulandi = await kut(lambda: b.holat == "tayyor", 10)
    u = Mijoz.urinish
    oraliq = [round(u[i + 1] - u[i], 2) for i in range(len(u) - 1)]
    belgi("o'zi qayta urinib ulandi (4 urinish)", ulandi and len(u) == 4 and b.qisqa()["qayta"] == 0, "urinishlar %d, holat %s" % (len(u), b.holat))
    belgi("botning ismi va rasmining raqami ulanishda olinadi", (b.men["ism"], b.men["username"], b.men.get("rasm")) == ("Sinov boti", "sinov_bot", 777), "%s" % sorted(b.men))
    belgi("urinishlar orasi uzayib boradi (0,3 → 0,6 → 1,0)", len(oraliq) == 3 and oraliq[0] >= 0.3 and oraliq[1] >= 0.6 and oraliq[2] >= 1.0 and oraliq[2] < 1.6, "%s" % oraliq)
    belgi("ulangach xabarlar o'qildi", await kut(lambda: len(SS.bazada(b, 250, 300)) > 40, 10), "%d" % len(SS.bazada(b, 250, 300)))
    await asyncio.sleep(1.3)
    belgi("ulangandan keyin ortiqcha urinish yo'q", len(Mijoz.urinish) == 4, "%d" % len(Mijoz.urinish))
    await il.yop()

    # 2. kutish paytida «Hozir urinish» bosildi (HTTP orqali): navbat kutilmaydi
    tozala()
    I.QAYTA_BOSH, I.QAYTA_ENG = 30.0, 60.0
    Mijoz.xatolar = [ConnectionError("tarmoq yo'q")]
    il, b = await yangi_ilova()
    il.hostlar = {"127.0.0.1:%d" % PORT}
    r = web.AppRunner(I.ilova_qur(il), access_log=None)
    await r.setup()
    await web.TCPSite(r, "127.0.0.1", PORT).start()
    await kut(lambda: b.holat == "xato" and b.qayta > 0, 5)
    async with aiohttp.ClientSession(headers={"X-Bot-Oyna": "1"}) as h:
        async with h.get("http://127.0.0.1:%d/api/kut?bot=%d&rev=0" % (PORT, BOT)) as j:
            d = await j.json()
        belgi("API: holatda qayta urinish vaqti bor (30 s atrofida)", d["holat"] == "xato" and 20 < d["qayta"] - time.time() < 31, "%s" % {k: d.get(k) for k in ("holat", "xato", "qayta")})
        async with h.get("http://127.0.0.1:%d/api/holat" % PORT) as j:
            d = await j.json()
        belgi("API: botlar ro'yxatida ham bor", [x.get("qayta", 0) > 0 for x in d["botlar"]] == [True], "%s" % [sorted(x) for x in d["botlar"]])
        t = time.monotonic()
        async with h.post("http://127.0.0.1:%d/api/ulan" % PORT, json={"bot": BOT}) as j:
            s1 = j.status
        ulandi = await kut(lambda: b.holat == "tayyor", 5)
        belgi("tugma: 30 s kutmasdan darrov ulandi", s1 == 200 and ulandi and time.monotonic() - t < 3 and len(Mijoz.urinish) == 2, "%.1f s, urinish %d" % (time.monotonic() - t, len(Mijoz.urinish)))
        async with h.post("http://127.0.0.1:%d/api/ulan" % PORT, json={"bot": BOT}) as j:
            await j.read()
        await asyncio.sleep(0.3)
        belgi("ulangan botda tugma hech narsa qilmaydi", b.holat == "tayyor" and len(Mijoz.urinish) == 2, "%d" % len(Mijoz.urinish))
    await r.cleanup()
    await il.yop()

    # 3. Telegram kutishni so'radi: o'sha muddatdan oldin urinilmaydi
    tozala()
    I.QAYTA_BOSH, I.QAYTA_ENG = 0.2, 1.0
    Mijoz.kirish = [errors.FloodWaitError(request=None, capture=1)]
    il, b = await yangi_ilova()
    await kut(lambda: b.holat == "xato" and b.qayta > 0, 5)
    matn = b.xato or ""
    ulandi = await kut(lambda: b.holat == "tayyor", 6)
    u = Mijoz.urinish
    belgi("FLOOD: Telegram so'ragan muddat (1 s + 1) kutildi", ulandi and len(u) == 2 and u[1] - u[0] >= 2.0 and "kutishni so'radi" in matn, "%s %s" % ([round(x - u[0], 2) for x in u], matn))
    await il.yop()

    # 4. token yoki api xatosida o'zi urinmaydi
    for nom, tayyorla, holat in (("sessiya tugagan", lambda: Mijoz.kirish.append(False), "token"),
                                 ("api_id noto'g'ri", lambda: Mijoz.kirish.append(errors.ApiIdInvalidError(request=None)), "xato"),
                                 ("kutilmagan xato", lambda: Mijoz.kirish.append(ValueError("boshqa xato")), "xato")):
        tozala()
        tayyorla()
        il, b = await yangi_ilova()
        await kut(lambda: b.holat == holat, 5)
        await asyncio.sleep(0.9)
        belgi("%s: holat «%s», qayta urinilmaydi" % (nom, holat), b.holat == holat and len(Mijoz.urinish) == 1 and b.qisqa()["qayta"] == 0, "holat %s, urinish %d, %s" % (b.holat, len(Mijoz.urinish), b.xato))
        await il.yop()

    # 5. kutish paytida bot olib tashlandi yoki ilova yopildi: urinish to'xtaydi
    tozala()
    I.QAYTA_BOSH = 0.3
    Mijoz.xatolar = [ConnectionError("x")] * 50
    il, b = await yangi_ilova()
    await kut(lambda: len(Mijoz.urinish) >= 2, 5)
    il.botlar.pop(b.id)
    il.ulan_toxtat(b)
    n = len(Mijoz.urinish)
    await asyncio.sleep(1.5)
    belgi("bot olib tashlangach urinish to'xtadi", len(Mijoz.urinish) == n and b.qayta == 0, "%d -> %d" % (n, len(Mijoz.urinish)))
    await b.toxta()
    tozala()
    Mijoz.xatolar = [ConnectionError("x")] * 50
    il, b = await yangi_ilova()
    await kut(lambda: len(Mijoz.urinish) >= 2, 5)
    await il.yop()
    n = len(Mijoz.urinish)
    await asyncio.sleep(1.5)
    belgi("ilova yopilgach urinish to'xtadi", len(Mijoz.urinish) == n and not il.ulash, "%d -> %d" % (n, len(Mijoz.urinish)))

    # 6. tarixi boshqa kompyuterdan fayl bilan kelgan bot: ro'yxatda turadi, token kiritilsa ulanadi va eskisini qaytadan o'qimaydi
    tozala()
    il, b = await yangi_ilova()
    await kut(lambda: b.holat == "tayyor" and b.skan()["hol"] in ("tugadi", "chegara") and not b.skan()["qoldi"], 10)
    bor = dict(b.oq.execute("SELECT id, text FROM messages").fetchall())
    yol = os.path.join(PAPKA, "kochir.bottarix")
    TX.saqla(yol, [(b.id, b.db_yol, b.men, PAPKA)], "sinov")
    await il.yop()
    papka2 = os.path.join(PAPKA, "ikkinchi")
    os.makedirs(papka2)
    tozala()
    il = I.Ilova(papka2, True)
    il.api = (1, "x")
    il.boshla()
    il.tarix_fayl["k"] = yol
    il.tarix_och("k", {BOT})
    await kut(lambda: il.tarix["hol"] != "ketyapti", 10)
    h1 = (il.tarix["hol"], il.botlar[BOT].holat, il.tarix["natija"][0]["yangi"] if il.tarix.get("natija") else il.tarix)
    await il.yop()
    il = I.Ilova(papka2, True)
    il.api = (1, "x")
    il.boshla()
    b = il.botlar.get(BOT)
    ochildi = b is not None and b.holat == "token" and b.men["username"] == "sinov_bot" and not Mijoz.urinish
    belgi("tarixi fayldan ochilgan bot ilova qayta ochilganda ham ro'yxatda, o'zi ulanishga urinmaydi", h1 == ("tayyor", "token", True) and ochildi, "%s" % (h1,))
    Mijoz.kirish = [False]
    b2 = await il.kir("%d:AAE%s" % (BOT, "x" * 32))
    await kut(lambda: not b2.skan()["qoldi"], 5)
    c = b2.client
    bor2 = dict(b2.oq.execute("SELECT id, text FROM messages").fetchall())
    belgi("token kiritilgach ulanadi: yozishmalari joyida, eskisi qaytadan so'ralmaydi", b2 is b and b.holat == "tayyor" and c.token == BOT and b.baza.meta("tarixdan") is None and all(bor2.get(i) == t for i, t in bor.items()) and len(bor) > 40
          and sum(x[1] for x in c.jurnal) < 60, "%d xabar, qaytadan so'ralgani %d ta" % (len(bor2), sum(x[1] for x in c.jurnal)))
    await il.yop()

    # 6. kutish paytida token bilan kirildi: fon urinishi bilan to'qnashmaydi
    tozala()
    I.QAYTA_BOSH = 30.0
    Mijoz.xatolar = [ConnectionError("x")]
    il, b = await yangi_ilova()
    await kut(lambda: b.holat == "xato" and b.qayta > 0, 5)
    b2 = await il.kir("%d:%s" % (BOT, "A" * 35))
    await asyncio.sleep(0.3)
    belgi("token bilan kirildi: bitta ulanish, kutayotgan urinish bekor", b2 is b and b.holat == "tayyor" and len(Mijoz.urinish) == 2 and il.ulash == {} and b.qayta == 0,
          "holat %s, urinish %d, vazifa %d" % (b.holat, len(Mijoz.urinish), len(il.ulash)))
    await il.yop()
    print("NATIJA: %d/%d" % (sum(SS.OK), len(SS.OK)))


if __name__ == "__main__":
    asyncio.run(main())
